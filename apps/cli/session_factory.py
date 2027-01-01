"""
Session factory — assembles the agent + tools + logger + stream handler that
both the CLI and the GUI need at startup.

Extracted from apps/cli/main.py so the GUI can reuse the exact same wiring
with a different ConfirmationHandler injected. The CLI passes
CLIConfirmationHandler(); the GUI passes WebConfirmationHandler() per turn.

Behavior parity with the previous in-line wiring is intentional. If you
change something here, run the CLI smoke test (`uv run jarvis`) to verify.
"""

from __future__ import annotations

import platform
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

from apps.cli.display import print_system
from packages.agents.base import agent_from_meta
from packages.agents.jarvis.agent import JarvisAgent
from packages.agents.prompt_includes import format_issue, read_canonical_include, validate_agent_includes
from packages.agents.registry import AgentMeta, discover_agents
from packages.core.context_builder import build_system_prompt_with_metadata, parse_frontmatter
from packages.core.cost_ledger import CostLedger
from packages.core.filesystem_access import load_filesystem_guard
from packages.core.llm_client import LLMClient
from packages.core.memory import ConversationLogger, generate_conversation_id, hash_content
from packages.core.model_resolver import collect_api_keys, get_api_key, resolve_model, session_extra_body
from packages.core.pricing import ModelPricing, get_model_pricing
from packages.core.settings import ContextFilesSettings, MCPServerSettings, ModelsSettings, Settings
from packages.core.stream_handler import StreamHandler
from packages.core.tools.base import ToolDefinition
from packages.core.tools.outbound import check_rule_of_two, confirm_outbound
from packages.integrations.obsidian.vault import load_vault_config
from packages.integrations.obsidian.writer import ConfirmationHandler
from packages.integrations.things3.task_sync import sync_tasks_to_file
from packages.skills.registry import discover_skills
from packages.telemetry.metrics import MetricsTracker

try:
    CLIENT_VERSION = version("jarvis")
except PackageNotFoundError:
    CLIENT_VERSION = "dev"


@dataclass
class SessionComponents:
    """Everything the chat loop (CLI or GUI) needs to handle a turn.

    Intentionally a bag-of-fields: the alternative is passing 14 args to
    every helper. The chat loop reads what it needs.
    """

    settings: Settings
    args: Any  # argparse.Namespace or a GUI-shim equivalent
    jarvis_dir: Path
    context_dir: Path
    conversations_dir: Path
    model_id: str
    provider: str
    api_keys: dict[str, str]
    client: LLMClient
    pricing: ModelPricing | None
    metrics_tracker: MetricsTracker
    stream_handler: StreamHandler
    logger: ConversationLogger
    conversation_id: str
    system_prompt: str
    context_metadata: Any
    agent_registry: dict[str, AgentMeta]
    skill_registry: dict[str, Any]
    shared_tools: list[Any] = field(default_factory=list)
    tool_groups: dict[str, list[Any]] = field(default_factory=dict)
    card_search_tool: Any = None
    vault_config: Any = None
    fs_guard: Any = None
    active_agent: Any = None
    agent_name: str = "JARVIS"
    mcp_manager: Any = None
    client_label: str = "cli"
    # Set by the GUI session to route per-turn confirmation prompts back to
    # the WS client. Unused by the CLI.
    _deferred_handler: Any = None


def _warn_on_prompt_include_issues(agent_registry: dict[str, AgentMeta]) -> None:
    meta_paths = [m.meta_path for m in agent_registry.values() if m.meta_path is not None]
    issues = validate_agent_includes(meta_paths)
    if not issues:
        return
    print_system("\n[prompt_includes] Non-canonical include resolution:")
    for issue in issues:
        print_system(f"  - {format_issue(issue)}")
    print_system("")


def make_agent_vault_tools(
    meta: AgentMeta,
    settings: Settings,
    vault_config: Any,
    confirmation_handler: ConfirmationHandler,
) -> list[Any]:
    """Create vault write tools scoped to an agent's `vault_writing` config section."""
    if vault_config is None or not meta.vault_writing:
        return []
    section = getattr(settings.obsidian.writing, meta.vault_writing, None)
    if section is None:
        return []
    target_dir = section.target_dir
    template_path = section.template_path
    if not target_dir:
        return []
    try:
        from packages.core.tools.vault_write_tools import make_vault_write_tools

        return make_vault_write_tools(
            vault_config,
            confirmation_handler,
            target_dir=target_dir,
            template_path=template_path,
        )
    except Exception:
        return []


def format_mcp_summary(servers: dict[str, MCPServerSettings], tool_counts: dict[str, int]) -> str:
    """Startup line with the tool count per server, so a missing ``allowed_tools`` is easy to spot."""
    parts = []
    for name, server in servers.items():
        if name not in tool_counts:
            parts.append(f"{name} failed to connect")
        else:
            parts.append(f"{name} {tool_counts[name]}{' (shared)' if server.shared else ''}")
    return f"[MCP] Tools per server: {', '.join(parts)}."


def assemble_agent_tools(
    meta: AgentMeta,
    shared_tools: list[Any],
    tool_groups: dict[str, list[Any]],
    only_tool_groups: set[str] | None = None,
    include_shared: bool = True,
) -> list[Any]:
    """Assemble tools for an agent from shared_tools + its declared tool_groups."""
    agent_tools = list(shared_tools) if include_shared else []
    groups = only_tool_groups if only_tool_groups is not None else set(meta.tool_groups)
    for group_name in groups:
        if group_name in tool_groups:
            agent_tools.extend(tool_groups[group_name])
    return agent_tools


def instantiate_agent(
    meta: AgentMeta,
    client: LLMClient,
    model_id: str,
    extra_tools: list[Any] | None = None,
    skill_registry: dict[str, Any] | None = None,
    card_search_tool: ToolDefinition | None = None,
    skill_names_override: list[str] | None = None,
    prompt_includes_override: dict[str, str] | None = None,
    models: ModelsSettings | None = None,
) -> Any:
    """Create an agent from its meta.yaml.

    An agent that names a ``model`` (preset or model id) runs on it; all others run on
    ``model_id``, the session model. Presets resolve against ``models`` (the loaded
    config), falling back to the built-in defaults.
    """
    if meta.meta_path is None:
        raise ValueError(f"AgentMeta {meta.name!r} has no meta_path; cannot instantiate")
    if meta.model:
        model_id = resolve_model(meta.model, models or ModelsSettings()).model_id
    agent = agent_from_meta(
        meta.meta_path,
        client,
        model_id,
        extra_tools=extra_tools or None,
        skill_registry=skill_registry,
        card_search_tool=card_search_tool,
        skill_names_override=skill_names_override,
        prompt_includes_override=prompt_includes_override,
        model_pinned=bool(meta.model),
    )
    check_rule_of_two(agent.config.tools)
    return agent


def session_model_source(cli_model: str | None, models: ModelsSettings) -> str:
    """--model wins; otherwise the Auto Router when enabled, else models.default."""
    return cli_model or ("auto" if models.auto_router.enabled else models.default)


def _snapshot_path(path: Path, jarvis_dir: Path) -> str:
    """Project-relative path when ``path`` is inside the repo, else absolute (e.g. a vault folder)."""
    try:
        return str(path.relative_to(jarvis_dir))
    except ValueError:
        return str(path)


def _snapshot_context_files(
    jarvis_dir: Path,
    context_dir: Path,
    context_files: ContextFilesSettings,
    tasks_file: Path,
) -> list[dict[str, Any]]:
    """Record the context files this session loaded, in prompt order, plus ``projects/*.md``.

    Only the configured files are recorded (missing ones are skipped), so a
    context_dir that is a vault folder with other notes and subfolders is fine.
    """
    configured = [
        context_dir / context_files.soul,
        context_dir / context_files.personal,
        context_dir / context_files.professional,
        context_dir / context_files.preferences,
        context_dir / context_files.focus,
        tasks_file,
        context_dir / context_files.reading,
    ]
    entries: list[dict[str, Any]] = []
    for f in configured:
        if not f.is_file():
            continue
        content = f.read_text(encoding="utf-8")
        size_bytes = f.stat().st_size
        entries.append(
            {
                "path": _snapshot_path(f, jarvis_dir),
                "hash": f"sha256:{hash_content(content)}",
                "size_bytes": size_bytes,
                "approx_tokens": size_bytes // 4,
            }
        )

    projects_dir = context_dir / "projects"
    if projects_dir.is_dir():
        for f in sorted(projects_dir.glob("*.md")):
            content = f.read_text(encoding="utf-8")
            meta_fm, _ = parse_frontmatter(content)
            size_bytes = f.stat().st_size
            entry: dict[str, Any] = {
                "path": _snapshot_path(f, jarvis_dir),
                "hash": f"sha256:{hash_content(content)}",
                "size_bytes": size_bytes,
                "approx_tokens": size_bytes // 4,
                "active": meta_fm.get("active", True),
            }
            if meta_fm:
                entry["frontmatter"] = meta_fm
            entries.append(entry)
    return entries


def build_session(
    args: Any,
    settings: Settings,
    confirmation_handler: ConfirmationHandler,
    *,
    on_tool_call: Callable[[str], None] | None = None,
    client_label: str = "cli",
) -> SessionComponents:
    """Build everything the chat loop (CLI or GUI) needs.

    Args:
        args: argparse.Namespace (CLI) or any duck-typed equivalent (GUI).
            Reads: args.model, args.agent.
        config: Loaded config dict (from load_config()).
        confirmation_handler: CLIConfirmationHandler() for CLI; a
            WebConfirmationHandler() (or per-turn factory) for GUI.
        on_tool_call: Optional callback(tool_name) for stream-handler tool
            announcements. CLI passes print_tool_feedback. GUI passes None
            (events go via the typed on_event bus instead).
        client_label: 'cli' or 'gui' — recorded in conversation env metadata.
    """
    jarvis_dir = settings.jarvis_dir
    api_keys = collect_api_keys()

    model_source = session_model_source(getattr(args, "model", None), settings.models)
    resolved = resolve_model(model_source, settings.models)
    model_id = resolved.model_id

    if not get_api_key(resolved.provider, api_keys):
        raise RuntimeError(
            f"No API key for provider '{resolved.provider}'. Set {resolved.provider.upper()}_API_KEY in your .env file."
        )

    context_dir = jarvis_dir / settings.paths.context_dir
    conversations_dir = jarvis_dir / settings.paths.conversations_dir

    context_files = settings.paths.context_files
    tasks_file = jarvis_dir / settings.paths.tasks_file

    sync_tasks_to_file(tasks_file, settings.things3)

    system_prompt, context_metadata = build_system_prompt_with_metadata(context_dir, context_files, tasks_file)

    conversation_id = generate_conversation_id()
    client = LLMClient(
        api_keys=api_keys,
        default_model=model_id,
        extra_body=session_extra_body(settings.models, session_id=conversation_id),
    )

    agent_registry = discover_agents()
    skill_registry = discover_skills()
    _warn_on_prompt_include_issues(agent_registry)

    shared_tools: list[Any] = []
    tool_groups: dict[str, list[Any]] = {}
    card_search_tool = None

    # Conversation recall is Cortex's `search_conversations`, reached through
    # the shared `cortex` MCP server (HUB-02: one conversation index). The
    # local RAG store keeps outcomes and deck cards.
    if settings.rag.enabled:
        try:
            db_path = jarvis_dir / settings.rag.db_path
            embedding_model = settings.rag.embedding_model
            rag_api_key = get_api_key("openrouter", api_keys) or ""

            if settings.outcomes.enabled:
                from packages.core.rag.outcome_indexer import OutcomeIndexer

                outcomes_dir_for_index = jarvis_dir / settings.outcomes.dir
                outcome_indexer = OutcomeIndexer(db_path, embedding_model, rag_api_key)
                n_outcomes = outcome_indexer.index_new(outcomes_dir_for_index)
                if n_outcomes:
                    print_system(f"[RAG] Indexed {n_outcomes} new outcome(s).")

            if settings.rag.index_cards:
                deck_dirs = [meta.path for meta in skill_registry.values() if (meta.path / "deck.yaml").is_file()]
                if deck_dirs:
                    from packages.core.rag.card_indexer import CardIndexer
                    from packages.core.tools.card_search import make_card_search_tool

                    card_indexer = CardIndexer(db_path, embedding_model, rag_api_key)
                    n_cards = card_indexer.index_new(deck_dirs)
                    if n_cards:
                        print_system(f"[RAG] Indexed {n_cards} new card(s).")
                    card_search_tool = make_card_search_tool(db_path, embedding_model, rag_api_key)
                    tool_groups["card_search"] = [card_search_tool]
        except ImportError:
            print_system("[RAG] chromadb not installed — recall disabled.")
        except Exception as e:
            print_system(f"[RAG] Startup failed — recall disabled. ({e})")

    fs_guard = load_filesystem_guard(settings.filesystem)
    vault_config = load_vault_config(settings.obsidian, filesystem_guard=fs_guard)

    if vault_config is not None:
        try:
            from packages.core.tools.vault_read_tools import make_vault_read_tools

            vault_read_tools = make_vault_read_tools(vault_config)
            shared_tools.extend(vault_read_tools)
            print_system(f"[Vault] {len(vault_read_tools)} vault read tools loaded.")
        except Exception as e:
            print_system(f"[Vault] Startup failed — vault read tools disabled. ({e})")

    if settings.outcomes.enabled:
        try:
            from packages.core.tools.outcome_tools import make_outcome_tools

            outcomes_dir = jarvis_dir / settings.outcomes.dir
            outcomes_dir.mkdir(parents=True, exist_ok=True)
            shared_tools.extend(make_outcome_tools(outcomes_dir, fs_guard, conversation_id))
        except Exception as e:
            print_system(f"[Outcomes] Startup failed — track_recommendation disabled. ({e})")

        if settings.rag.enabled:
            try:
                from packages.core.tools.outcome_recall import make_outcome_recall_tool

                db_path_for_outcomes = jarvis_dir / settings.rag.db_path
                outcomes_api_key = get_api_key("openrouter", api_keys) or ""
                shared_tools.append(
                    make_outcome_recall_tool(
                        db_path_for_outcomes,
                        settings.rag.embedding_model,
                        outcomes_api_key,
                    )
                )
            except Exception as e:
                print_system(f"[Outcomes] Recall tool failed — disabled. ({e})")

    if vault_config is not None:
        try:
            from packages.core.tools.blog_tools import make_blog_tools

            blog_dir = settings.obsidian.writing.blog_dir
            template_path = settings.obsidian.writing.template_path
            if blog_dir:
                blog_tools = make_blog_tools(
                    vault_config,
                    confirmation_handler,
                    blog_dir,
                    template_path,
                )
                tool_groups["blog_tools"] = blog_tools
                print_system(f"[Blog] {len(blog_tools)} blog tools loaded.")
        except Exception as e:
            print_system(f"[Blog] Startup failed — blog tools disabled. ({e})")

    skill_dir = jarvis_dir / "packages" / "skills" / "content-evaluator"
    if (skill_dir / "SKILL.md").is_file():
        try:
            from packages.core.tools.content_evaluator import make_content_evaluator_tool

            voice_profile = read_canonical_include(skill_dir, "voice-profile")
            tool_groups["content_evaluator"] = [
                make_content_evaluator_tool(skill_dir, client, voice_profile=voice_profile)
            ]
            voice_note = "with voice profile" if voice_profile else "without voice profile (generic voice lens)"
            print_system(f"[Tools] Content evaluator loaded {voice_note}.")
        except Exception as e:
            print_system(f"[Tools] Content evaluator failed: {e}")

    if vault_config is not None:
        try:
            from packages.core.tools.suggest_improvements import make_suggest_improvements_tool

            tool_groups["suggest_improvements"] = [make_suggest_improvements_tool(vault_config, confirmation_handler)]
            print_system("[Tools] Suggest improvements loaded.")
        except Exception as e:
            print_system(f"[Tools] Suggest improvements failed: {e}")

    from packages.core.tools.web_fetch import FETCH_URL_TOOL
    from packages.core.tools.web_search import WEB_SEARCH_TOOL

    tool_groups["web_tools"] = confirm_outbound([WEB_SEARCH_TOOL, FETCH_URL_TOOL], confirmation_handler)
    print_system("[Tools] Web search + fetch loaded.")

    if settings.readwise.enabled:
        try:
            from packages.core.tools.readwise_tools import make_readwise_tools

            readwise_tools = confirm_outbound(make_readwise_tools(settings.readwise), confirmation_handler)
            if readwise_tools:
                tool_groups["readwise_tools"] = readwise_tools
                print_system(f"[Tools] {len(readwise_tools)} Readwise tools loaded.")
        except Exception as e:
            print_system(f"[Tools] Readwise tools failed: {e}")

    if settings.personal_intelligence.enabled:
        from packages.core.tools.personal_intelligence_tools import make_personal_intelligence_tools

        tool_groups["personal_intelligence"] = make_personal_intelligence_tools(settings.personal_intelligence)
        print_system("[Tools] Personal Intelligence tools loaded.")

    if vault_config is not None:
        patterns_dir = settings.obsidian.writing.patterns.target_dir
        if patterns_dir:
            try:
                from packages.core.tools.card_generator_tools import make_card_generator_tools

                card_output = jarvis_dir / settings.pattern_cards.output_dir
                img_config = settings.pattern_cards.image_generation
                card_gen_tools = make_card_generator_tools(
                    vault_config,
                    patterns_dir,
                    card_output,
                    image_config=img_config,
                )
                tool_groups["card_generator"] = card_gen_tools
                img_status = "enabled" if img_config.enabled else "prompts only"
                print_system(f"[Cards] {len(card_gen_tools)} card generator tools loaded (images: {img_status}).")
            except Exception as e:
                print_system(f"[Cards] Startup failed — card generator disabled. ({e})")

    mcp_manager = None
    try:
        if settings.mcp.enabled and settings.mcp.servers:
            from packages.integrations.mcp import MCPManager

            mcp_manager = MCPManager()
            mcp_tool_groups = {
                group: confirm_outbound(definitions, confirmation_handler)
                for group, definitions in mcp_manager.start(settings.mcp.servers).items()
            }

            # Servers marked `shared: true` contribute to every agent's
            # toolset instead of forming an opt-in tool group (e.g. the
            # Cortex vault-search server, HUB-01).
            shared_group_names = {
                server.tool_group or name for name, server in settings.mcp.servers.items() if server.shared
            }
            for group_name in shared_group_names:
                definitions = mcp_tool_groups.pop(group_name, None)
                if definitions:
                    shared_tools.extend(definitions)

            tool_groups.update(mcp_tool_groups)
            print_system(format_mcp_summary(settings.mcp.servers, mcp_manager.tool_counts))
    except Exception as e:
        print_system(f"[MCP] Startup failed: {e}")

    requested_agent = getattr(args, "agent", None)
    if requested_agent:
        if requested_agent not in agent_registry:
            available = ", ".join(sorted(agent_registry)) or "(none)"
            raise RuntimeError(f"Unknown agent '{requested_agent}'. Available: {available}")
        meta = agent_registry[requested_agent]
        all_agent_tools = assemble_agent_tools(meta, shared_tools, tool_groups)
        all_agent_tools.extend(make_agent_vault_tools(meta, settings, vault_config, confirmation_handler))
        active_agent = instantiate_agent(
            meta,
            client,
            model_id,
            all_agent_tools,
            skill_registry=skill_registry,
            card_search_tool=card_search_tool,
            models=settings.models,
        )
        agent_name = meta.name
    else:
        available_agents = [{"name": meta.name, "description": meta.description} for meta in agent_registry.values()]
        jarvis_tools = (
            list(shared_tools)
            + tool_groups.get("web_tools", [])
            + tool_groups.get("readwise_tools", [])
            + tool_groups.get("personal_intelligence", [])
            + tool_groups.get("things", [])  # Things 3 MCP server, if declared (ADR-044)
        )
        active_agent = JarvisAgent(
            llm_client=client,
            context_dir=context_dir,
            model=model_id,
            extra_tools=jarvis_tools or None,
            available_agents=available_agents or None,
            context_files=context_files,
            tasks_file=tasks_file,
        )
        check_rule_of_two(active_agent.config.tools)
        agent_name = "JARVIS"

    model_config = {
        "id": model_id,
        "provider": resolved.provider,
        "parameters": {},
    }
    logger_agent_config = {
        "name": agent_name,
        "system_prompt_hash": f"sha256:{hash_content(active_agent.config.system_prompt)}",
        "tools": [],
        "metadata": {},
    }

    context_snapshot = {
        "files_loaded": _snapshot_context_files(jarvis_dir, context_dir, context_files, tasks_file),
        "metadata": {},
    }

    environment = {
        "client": client_label,
        "client_version": CLIENT_VERSION,
        "platform": sys.platform,
        "python_version": platform.python_version(),
        "metadata": {},
    }

    logger = ConversationLogger(
        conversations_dir,
        model_config=model_config,
        agent_config=logger_agent_config,
        context_snapshot=context_snapshot,
        environment=environment,
        context_metadata=context_metadata,
        conversation_id=conversation_id,
    )
    logger.billing_api_key = get_api_key("openrouter", api_keys)
    metrics_tracker = MetricsTracker()

    pricing = get_model_pricing(model_id)

    stream_handler = StreamHandler(
        client,
        metrics_tracker,
        pricing,
        model_id,
        on_tool_call=on_tool_call,
        max_tokens=settings.models.default_max_tokens,
        streaming=settings.models.streaming,
    )
    if settings.budget.enabled:
        client.ledger = CostLedger(jarvis_dir / settings.budget.ledger_dir, lambda: logger.conversation_id)
        stream_handler.max_turn_usd = settings.budget.max_turn_usd
        stream_handler.monthly_usd = settings.budget.monthly_usd

    return SessionComponents(
        settings=settings,
        args=args,
        jarvis_dir=jarvis_dir,
        context_dir=context_dir,
        conversations_dir=conversations_dir,
        model_id=model_id,
        provider=resolved.provider,
        api_keys=api_keys,
        client=client,
        pricing=pricing,
        metrics_tracker=metrics_tracker,
        stream_handler=stream_handler,
        logger=logger,
        conversation_id=conversation_id,
        system_prompt=system_prompt,
        context_metadata=context_metadata,
        agent_registry=agent_registry,
        skill_registry=skill_registry,
        shared_tools=shared_tools,
        tool_groups=tool_groups,
        card_search_tool=card_search_tool,
        vault_config=vault_config,
        fs_guard=fs_guard,
        active_agent=active_agent,
        agent_name=agent_name,
        mcp_manager=mcp_manager,
        client_label=client_label,
    )
