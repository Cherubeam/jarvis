"""Typed configuration for JARVIS.

Replaces dict-based ``load_config`` with a ``pydantic-settings`` model.
Loaded from ``config/default.yaml`` deep-merged with ``config/local.yaml``.
See ADR-032 in ``docs/product/decisions.md``.
"""

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, model_validator
from pydantic_settings import BaseSettings


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge ``override`` into ``base``.

    Semantics (unchanged from ``apps.cli.main._deep_merge``):
    - Nested dicts merge key-by-key.
    - Lists replace wholesale (not concatenated) — matches user expectation
      for keys like ``mcp.servers`` or ``filesystem.access_rules``.
    - Any non-dict override replaces the base value at that key.

    Returns a new dict; inputs are not mutated.
    """
    result = dict(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def read_yaml_layers(default_path: Path, local_path: Path | None = None) -> dict[str, Any]:
    """Read ``default.yaml`` and optionally deep-merge ``local.yaml`` on top.

    Missing files are treated as empty dicts. Returns the merged dict the
    ``Settings`` model will consume. Keeps filesystem I/O isolated from
    model construction so callers can supply their own dicts in tests.
    """
    if default_path.exists():
        with default_path.open() as f:
            merged = yaml.safe_load(f) or {}
    else:
        merged = {}

    if local_path and local_path.exists():
        with local_path.open() as f:
            local = yaml.safe_load(f) or {}
        merged = deep_merge(merged, local)

    return merged


class ModelPresets(BaseModel):
    """Named model aliases used across agents."""

    fast: str = Field(
        default="openrouter/openai/gpt-6-luna",
        description="Cheap, low-latency model for simple turns.",
    )
    quality: str = Field(
        default="openrouter/anthropic/claude-opus-5.5",
        description="Highest-capability model for complex reasoning.",
    )
    balanced: str = Field(
        default="openrouter/openai/gpt-6-luna",
        description="Mid-tier model balancing cost and quality.",
    )


class AutoRouterSettings(BaseModel):
    """OpenRouter Auto Router (`openrouter/auto`) as an opt-in session model."""

    enabled: bool = Field(
        default=False,
        description=(
            "Use OpenRouter's Auto Router instead of models.default and JARVIS's own routing. "
            "Agents that name a model in meta.yaml keep it. Auto turns don't stream."
        ),
    )
    cost_tier: Literal["low", "medium", "high", "xhigh", "max"] = Field(
        default="low",
        description=(
            "OpenRouter cost band the router picks from (a band, not a ceiling). "
            "Values per openrouter.ai/docs/guides/routing/auto-model-selection; OpenRouter's own default ≈ low."
        ),
    )
    excluded_models: list[str] = Field(
        default_factory=list,
        description='OpenRouter model patterns the router must never pick, e.g. "google/gemini-3.5-flash-lite".',
    )


class ModelsSettings(BaseModel):
    """LLM model defaults and named presets."""

    default: str = Field(
        default="openrouter/openai/gpt-6-luna",
        description="LiteLLM-routable model id used when no preset is requested.",
    )
    default_max_tokens: int = Field(
        default=16384,
        description="Maximum response tokens when an agent does not override.",
    )
    streaming: bool = Field(
        default=True,
        description="Stream model output token-by-token. Disable for OpenRouter prompt caching.",
    )
    presets: ModelPresets = Field(
        default_factory=ModelPresets,
        description="Named model aliases consumed by agents and the model router.",
    )
    extra_body: dict[str, dict[str, Any]] = Field(
        default_factory=lambda: {"openrouter/qwen/qwen3.5-flash-02-23": {"reasoning": {"effort": "none"}}},
        description=(
            "Per-model request fields sent verbatim in the provider request body, keyed by full "
            "model id (e.g. OpenRouter's `reasoning`). Applies to every call made with that model."
        ),
    )
    auto_router: AutoRouterSettings = Field(
        default_factory=AutoRouterSettings,
        description="OpenRouter Auto Router mode (off by default).",
    )


class ContextFilesSettings(BaseModel):
    """File names of the context files JARVIS loads into its system prompt.

    Each value is a path relative to ``paths.context_dir``; subfolders work
    (e.g. ``Memory/Personal Context.md``). A missing file is skipped.
    """

    soul: str = Field(default="soul.md", description="JARVIS identity; placed first in the prompt.")
    personal: str = Field(default="personal_context.md", description="About the person.")
    professional: str = Field(default="professional_context.md", description="Professional context.")
    preferences: str = Field(default="preferences.md", description="Their preferences.")
    focus: str = Field(default="current_focus.md", description="Current focus.")
    reading: str = Field(default="reader_persona.md", description="Reading profile.")


class PathsSettings(BaseModel):
    """Project-relative data paths."""

    context_dir: str = Field(
        default="data/context",
        description="Directory holding user/personal context markdown files.",
    )
    context_files: ContextFilesSettings = Field(
        default_factory=ContextFilesSettings,
        description="Context file names, relative to context_dir (subfolders allowed).",
    )
    tasks_file: str = Field(
        default="data/context/tasks.md",
        description="Markdown file the Things 3 sync writes and the system prompt reads tasks from.",
    )
    conversations_dir: str = Field(
        default="data/conversations",
        description="Root directory for persisted conversation logs (organized by year).",
    )
    prompt_history_dir: str = Field(
        default="data/prompt-history",
        description="Directory for snapshots of edited agent prompts.",
    )
    imports_dir: str = Field(
        default="data/imports",
        description="Raw exports kept as the record of origin, plus import decision logs (ADR-041).",
    )


class CliSettings(BaseModel):
    """Interactive CLI display preferences."""

    colors: bool = Field(default=True, description="Enable Rich color output in the CLI.")
    history_file: str = Field(
        default="data/.cli_history",
        description="File where prompt-toolkit persists CLI input history.",
    )


class OutcomesSettings(BaseModel):
    """Outcome tracking — closed loop on advice JARVIS gives."""

    enabled: bool = Field(
        default=True,
        description="Auto-capture concrete recommendations and surface them in /outcomes.",
    )
    dir: str = Field(
        default="data/outcomes",
        description="Directory under which tracked outcomes are persisted as markdown.",
    )


class Things3Settings(BaseModel):
    """Things 3 task integration."""

    enabled: bool = Field(default=True, description="Sync Things 3 tasks into JARVIS context.")
    sync_on_startup: bool = Field(
        default=True,
        description="Refresh tasks each time the CLI starts (otherwise only on demand).",
    )
    cache_ttl_seconds: int = Field(
        default=300,
        description="How long cached task data remains valid before re-sync.",
    )
    lists_to_include: list[str] = Field(
        default_factory=lambda: ["Today", "Upcoming", "Inbox"],
        description="Things 3 list names to pull into context.",
    )
    max_tasks_per_list: int = Field(
        default=50,
        description="Cap per list to keep context windows from bloating.",
    )


class EvaluationSettings(BaseModel):
    """LLM-as-judge evaluation settings."""

    judge_model: str = Field(
        default="anthropic/claude-opus-5.5",
        description="OpenRouter model id (no openrouter/ prefix) used for grading golden conversations.",
    )
    quality_threshold: float = Field(
        default=0.70,
        description="Pass mark (0-1) for a golden case; default of --quality-threshold.",
    )
    category_thresholds: dict[str, float] = Field(
        default_factory=lambda: {
            "reasoning": 0.75,
            "context_recall": 0.70,
            "personalization": 0.70,
            "edge_cases": 0.65,
        },
        description="Per-category pass marks overriding quality_threshold (ignored when --quality-threshold is given).",
    )
    results_dir: str = Field(
        default="tests/golden/results",
        description="Directory (relative to the repo root) where golden evaluation runs persist their results.",
    )


class RagSettings(BaseModel):
    """RAG layer — recall over scored outcomes and deck-skill cards (ChromaDB + LiteLLM).

    Conversation recall moved to Cortex (`search_conversations` via the shared
    `cortex` MCP server, HUB-02).
    """

    enabled: bool = Field(
        default=True,
        description="Enable retrieval over scored outcomes and indexed cards.",
    )
    db_path: str = Field(
        default="data/rag/chroma",
        description="Filesystem path for the ChromaDB persistent store.",
    )
    embedding_model: str = Field(
        default="openrouter/openai/text-embedding-3-small",
        description="LiteLLM-routable embedding model id used for indexing and queries.",
    )
    index_cards: bool = Field(
        default=True,
        description="Index deck-skill cards when RAG is enabled.",
    )


class RoutingSettings(BaseModel):
    """Intelligent model routing — route by query complexity."""

    enabled: bool = Field(
        default=False,
        description="Route simple queries to fast models and complex ones to quality models.",
    )
    simple_threshold: int = Field(
        default=200,
        description="Character count below which a query is classified as simple.",
    )
    complex_threshold: int = Field(
        default=800,
        description="Character count above which a query is classified as complex.",
    )


class BudgetSettings(BaseModel):
    """Spend limits and the cost ledger (AON-01)."""

    enabled: bool = Field(default=True, description="Write the cost ledger and apply the limits below.")
    max_turn_usd: float = Field(
        default=1.0,
        ge=0,
        description="A turn's tool loop stops before its next model call once it has cost this much (0 = off).",
    )
    monthly_usd: float = Field(
        default=20.0,
        ge=0,
        description="Warn at 80% of this month's spend; above it the CLI asks before each turn (0 = off).",
    )
    ledger_dir: str = Field(
        default="data/ledger",
        description="Directory for the monthly spend ledger (one JSONL file per month).",
    )


class BriefingSettings(BaseModel):
    """Morning briefing job (AON-02)."""

    dir: str = Field(default="data/briefings", description="Directory for saved briefings, one file per day.")
    model: str = Field(default="fast", description="Preset or model id that writes the briefing.")
    reading_items: int = Field(default=10, ge=1, description="Newest items fetched from each Reader list.")
    journal_days_ahead: int = Field(
        default=7, ge=0, description="A decision-journal review date is named this many days before it is due."
    )


class SummarizationSettings(BaseModel):
    """History summarization — compress old turns to limit token use."""

    enabled: bool = Field(
        default=False,
        description="Compress old conversation history once a token threshold is exceeded.",
    )
    token_threshold: int = Field(
        default=40000,
        description="Approximate token count that triggers summarization.",
    )
    keep_recent: int = Field(
        default=10,
        description="Number of recent messages preserved verbatim after summarization.",
    )


class ObsidianDailyNotesSettings(BaseModel):
    """Daily-notes path conventions inside the vault."""

    path_format: str = Field(
        default="Daily Notes/%Y-%m-%d",
        description="strftime template (relative to vault_path) used for daily notes.",
    )


class ObsidianWritingTargetSettings(BaseModel):
    """Per-writing-mode target directory + template within the vault."""

    target_dir: str = Field(
        default="",
        description="Vault-relative directory where this writing mode saves new notes.",
    )
    template_path: str = Field(
        default="",
        description="Vault-relative path to the markdown template seeded into new notes.",
    )


class ObsidianWritingSettings(BaseModel):
    """Writing-mode targets for blog, patterns, and slip-box."""

    blog_dir: str = Field(
        default="",
        description="Vault-relative directory where blog drafts are written.",
    )
    template_path: str = Field(
        default="",
        description="Vault-relative path to the blog post template.",
    )
    patterns: ObsidianWritingTargetSettings = Field(
        default_factory=ObsidianWritingTargetSettings,
        description="Pattern-card writing target inside the vault.",
    )
    slip_box: ObsidianWritingTargetSettings = Field(
        default_factory=ObsidianWritingTargetSettings,
        description="Permanent-note (slip-box) writing target inside the vault.",
    )


class ObsidianSettings(BaseModel):
    """Obsidian vault integration."""

    enabled: bool = Field(default=False, description="Enable Obsidian vault read/write tools.")
    vault_path: str = Field(
        default="",
        description="Absolute filesystem path to the user's Obsidian vault.",
    )
    daily_notes: ObsidianDailyNotesSettings = Field(
        default_factory=ObsidianDailyNotesSettings,
        description="Daily-notes path conventions.",
    )
    writing: ObsidianWritingSettings = Field(
        default_factory=ObsidianWritingSettings,
        description="Per-mode writing targets within the vault.",
    )
    prompts_dir: str = Field(
        default="data/prompts/obsidian",
        description="Project-relative directory storing per-vault editable prompt overrides.",
    )


class MCPServerSettings(BaseModel):
    """One MCP (Model Context Protocol) server entry.

    Mirrors the validation that ``packages.integrations.mcp.config.MCPServerConfig``
    used to perform: transport must be a known value, stdio requires a
    ``command``, sse/streamable_http require a ``url``. Server names must
    not contain ``__`` because that's the namespace separator inside tool
    names exposed to agents.
    """

    transport: Literal["stdio", "sse", "streamable_http"] = Field(
        description="Wire protocol used to talk to this server.",
    )
    tool_group: str = Field(
        default="",
        description=("Tool group name agents reference in meta.yaml. Defaults to the server name when empty."),
    )
    shared: bool = Field(
        default=False,
        description=(
            "When true, this server's tools join the shared toolset every agent "
            "receives automatically, instead of forming an opt-in tool group."
        ),
    )
    allowed_tools: list[str] | None = Field(
        default=None,
        description=(
            "Exact names of this server's tools that JARVIS may use; all others are "
            "never loaded. Unset loads every tool, an empty list loads none."
        ),
    )
    capabilities: list[Literal["untrusted_input", "private_data", "outbound"]] | None = Field(
        default=None,
        description=(
            "What this server's tools can do. With 'outbound', each call asks for confirmation. "
            "Unset assumes all three, except for the server named 'cortex' (reads only)."
        ),
    )
    timeout_seconds: float = Field(
        default=30.0,
        description="Per-request timeout for this server.",
    )
    command: str | None = Field(
        default=None,
        description="Executable for stdio transport (required when transport=stdio).",
    )
    args: list[str] = Field(
        default_factory=list,
        description="Command-line arguments passed to the stdio command.",
    )
    env: dict[str, str] | None = Field(
        default=None,
        description="Environment variables injected into the stdio process.",
    )
    cwd: str | None = Field(
        default=None,
        description="Working directory for the stdio process.",
    )
    url: str | None = Field(
        default=None,
        description="HTTP endpoint for sse / streamable_http transports.",
    )
    headers: dict[str, str] | None = Field(
        default=None,
        description="HTTP headers sent on every request to sse / streamable_http servers.",
    )

    @model_validator(mode="after")
    def _validate_transport_fields(self) -> "MCPServerSettings":
        if self.transport == "stdio" and not self.command:
            raise ValueError("stdio transport requires 'command'.")
        if self.transport in ("sse", "streamable_http") and not self.url:
            raise ValueError(f"{self.transport} transport requires 'url'.")
        return self


class MCPSettings(BaseModel):
    """MCP integration — connect to external MCP tool servers."""

    enabled: bool = Field(
        default=False,
        description="Master switch for the MCP subsystem.",
    )
    servers: dict[str, MCPServerSettings] = Field(
        default_factory=dict,
        description="Server name -> server config. Names must not contain '__'.",
    )

    @model_validator(mode="after")
    def _validate_server_names(self) -> "MCPSettings":
        for name in self.servers:
            if "__" in name:
                raise ValueError(
                    f"MCP server name '{name}' must not contain '__' (reserved as namespace separator in tool names)."
                )
        return self


class AccessRuleSettings(BaseModel):
    """One filesystem access rule.

    Pure-YAML half of ``packages.core.filesystem_access.AccessRule``.
    The ``FilesystemGuard`` runtime wrapper consumes a list of these and
    enforces most-specific-path-wins resolution at call time. Path
    expansion / resolution stays in the runtime wrapper to keep this
    schema portable.
    """

    path: str = Field(
        description="Filesystem path (~ allowed) the rule applies to.",
    )
    access: Literal["deny", "read", "write", "read-write"] = Field(
        description="Permission level granted to subpaths of 'path'.",
    )


class FilesystemSettings(BaseModel):
    """Per-path filesystem access rules consumed by FilesystemGuard."""

    access_rules: list[AccessRuleSettings] = Field(
        default_factory=list,
        description=("List of path/access rules. Most-specific path wins; missing paths default to deny."),
    )


class ReadwiseSettings(BaseModel):
    """Readwise integration — reading list, highlights, and persona."""

    enabled: bool = Field(default=False, description="Enable Readwise tools and persona ingestion.")
    cache_ttl_seconds: int = Field(
        default=300,
        description="How long Readwise CLI tool results stay cached.",
    )


class PersonalIntelligenceSettings(BaseModel):
    """Personal Intelligence app over HTTP — career direction map and suite health (HUB-04, ADR-042).

    The Bearer token is never a setting: it is read from ``PI_API_TOKEN`` or the
    file named by ``token_file`` at call time, so ``GET /api/settings`` never
    hands it to a browser (same reasoning as ``GuiSettings``).
    """

    enabled: bool = Field(default=False, description="Give JARVIS the Personal Intelligence tools.")
    url: str = Field(
        default="http://127.0.0.1:8200",
        description="Base URL of the Personal Intelligence API.",
    )
    token_file: str = Field(
        default="~/Library/Application Support/PersonalIntelligence/api_token",
        description="File holding the API's Bearer token (mode 0600); PI_API_TOKEN overrides it. `~` is expanded.",
    )
    timeout_seconds: float = Field(default=10.0, description="Timeout for each API request.")


class PatternCardImageGenerationSettings(BaseModel):
    """API-based image generation settings for the pattern card generator.

    Mirrors ``packages.core.card_renderer.ImageGenerationConfig``. The
    runtime dataclass will be removed in a later commit once the renderer
    consumes this typed model directly.
    """

    enabled: bool = Field(
        default=False,
        description="Generate pattern card images via the LiteLLM image API instead of placeholders.",
    )
    model: str = Field(
        default="gemini/imagen-4.0-generate-001",
        description="LiteLLM-routable image model id.",
    )
    size: str = Field(
        default="1536x640",
        description="Output image dimensions as 'WIDTHxHEIGHT'.",
    )
    max_images_per_run: int = Field(
        default=10,
        description="Cap on images generated per invocation to bound cost.",
    )


class PatternCardsSettings(BaseModel):
    """Pattern card generator output + image-generation knobs."""

    output_dir: str = Field(
        default="data/pattern-cards",
        description="Directory where rendered pattern cards are written.",
    )
    image_generation: PatternCardImageGenerationSettings = Field(
        default_factory=PatternCardImageGenerationSettings,
        description="API image-generation knobs for pattern cards.",
    )


class GuiSettings(BaseModel):
    """GUI server — browser-facing origin policy and token location. Holds no secrets.

    The auth token deliberately lives outside Settings (in the file named by
    ``token_file``, or ``JARVIS_GUI_TOKEN``): ``GET /api/settings`` dumps this
    whole tree to the browser, so a credential here would be handed to every
    client. The file's *path* is fine there; its contents are not.

    Not surfaced in the Settings GUI — ``apps/gui/web/src/components/settings/
    sections.ts`` is a hand-maintained list. Edit ``config/local.yaml`` directly.
    The value still survives a settings save because SettingsView PUTs the whole
    settings dict back unchanged.
    """

    allowed_origins: list[str] = Field(
        default_factory=list,
        description=(
            "Extra browser origins allowed to reach the GUI server, as "
            "scheme://host:port. Additive: the server's own origin and the Vite "
            "dev origins are always allowed on top of this list. Needed when "
            "binding to a non-loopback host with --host. Restart required."
        ),
    )
    token_file: str = Field(
        default="data/.gui_token",
        description=(
            "File holding the GUI auth token, joined onto the project root "
            "(absolute paths work). Created at mode 0600 on first start; "
            "JARVIS_GUI_TOKEN overrides it. Restart required."
        ),
    )


class Settings(BaseSettings):
    """Top-level JARVIS configuration model.

    Sections will be added incrementally during PR-8a. Once complete this
    model will replace the dict returned by ``apps.cli.main.load_config``.
    """

    models: ModelsSettings = Field(default_factory=ModelsSettings)
    paths: PathsSettings = Field(default_factory=PathsSettings)
    cli: CliSettings = Field(default_factory=CliSettings)
    outcomes: OutcomesSettings = Field(default_factory=OutcomesSettings)
    things3: Things3Settings = Field(default_factory=Things3Settings)
    evaluation: EvaluationSettings = Field(default_factory=EvaluationSettings)
    rag: RagSettings = Field(default_factory=RagSettings)
    routing: RoutingSettings = Field(default_factory=RoutingSettings)
    summarization: SummarizationSettings = Field(default_factory=SummarizationSettings)
    budget: BudgetSettings = Field(default_factory=BudgetSettings)
    briefing: BriefingSettings = Field(default_factory=BriefingSettings)
    obsidian: ObsidianSettings = Field(default_factory=ObsidianSettings)
    mcp: MCPSettings = Field(default_factory=MCPSettings)
    filesystem: FilesystemSettings = Field(default_factory=FilesystemSettings)
    readwise: ReadwiseSettings = Field(default_factory=ReadwiseSettings)
    personal_intelligence: PersonalIntelligenceSettings = Field(default_factory=PersonalIntelligenceSettings)
    pattern_cards: PatternCardsSettings = Field(default_factory=PatternCardsSettings)
    gui: GuiSettings = Field(default_factory=GuiSettings)

    jarvis_dir: Path = Field(
        default_factory=Path.cwd,
        exclude=True,
        description=("Project root directory. Runtime-injected by load_typed_config; never loaded from YAML."),
    )


def get_project_root() -> Path:
    """Project root inferred from this module's location."""
    return Path(__file__).resolve().parent.parent.parent


def load_config(project_root: Path | None = None) -> Settings:
    """Load default.yaml + local.yaml from ``<project_root>/config/`` into Settings.

    The runtime-only ``jarvis_dir`` field is injected after construction so the
    pydantic schema stays purely YAML-shaped.
    """
    root = project_root if project_root is not None else get_project_root()
    config_dir = root / "config"
    merged = read_yaml_layers(config_dir / "default.yaml", config_dir / "local.yaml")
    settings = Settings.model_validate(merged)
    settings.jarvis_dir = root
    return settings


def diff_from_defaults(settings: Settings) -> dict[str, Any]:
    """Return the minimal dict that, deep-merged onto ``Settings()`` defaults, reproduces ``settings``.

    Used by the Settings GUI to write a compact ``config/local.yaml`` — only the
    user-customised fields appear on disk. Round-trip parity with
    :func:`read_yaml_layers` + ``Settings.model_validate`` is pinned by tests.

    Semantics:
    - Scalars / None: kept iff ``current != default``.
    - Nested dicts: recurse; empty subtrees drop out.
    - Lists: replace wholesale (matches ``deep_merge``). One item added → whole list kept.
    - Keys present in ``current`` but absent from ``defaults`` (dynamic-keyed
      dicts like ``mcp.servers["n8n"]``) are kept wholesale.
    """
    current = settings.model_dump()
    defaults = Settings().model_dump()
    return _diff_dict(current, defaults)


def _diff_dict(current: dict[str, Any], defaults: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in current.items():
        if key not in defaults:
            result[key] = value
            continue
        default_value = defaults[key]
        if isinstance(value, dict) and isinstance(default_value, dict):
            sub = _diff_dict(value, default_value)
            if sub:
                result[key] = sub
        elif value != default_value:
            result[key] = value
    return result


# ---------------------------------------------------------------------------
# Hot-apply classification
#
# Most fields are captured at startup by ``build_session()`` into
# ``LLMClient``, tool closures, ``FilesystemGuard``, and MCP subprocesses
# — changing them at runtime is a no-op until restart.
#
# A small set of fields is re-read per request from ``session.components.settings``
# (e.g. the GUI bridge reads ``summarization.*`` at the top of each turn;
# ``/api/agents/*/prompt*`` resolves ``paths.prompt_history_dir`` on every
# call). Those are "hot-apply" — when the Settings GUI rebinds
# ``components.settings`` after a save, they take effect immediately.
#
# Before adding an entry, grep for the field in ``apps/gui/server``,
# ``apps/cli/main.py``, and ``packages/core`` to confirm it's read per
# request (not captured into a closure at ``build_session()`` time).
#
# ``outcomes.*`` is deliberately NOT hot: toggling ``outcomes.enabled`` true
# mid-session doesn't register the ``track_recommendation`` tool (that
# happens at ``build_session()`` time), so the user-facing change needs a
# restart even though the /api/outcomes view reads the flag per request.
#
# ``briefing.*`` is hot: ``GET /api/home`` reads ``briefing.dir`` per request, and
# ``jarvis run-job`` is its own process that loads the config on every run.


HOT_APPLY_PATHS: frozenset[str] = frozenset(
    {
        "summarization",
        "paths.prompt_history_dir",
        "briefing",
    }
)


def classify_changes(
    current: dict[str, Any],
    new: dict[str, Any],
) -> dict[str, Any]:
    """Diff ``current`` vs ``new`` and split changed leaves by hot-apply eligibility.

    Returns a dict with three keys:

    - ``hot_applied_fields``: sorted list of dotted paths that take effect
      immediately once ``components.settings`` is rebound.
    - ``restart_required_fields``: sorted list of dotted paths that need
      a JARVIS restart before they take effect.
    - ``restart_required``: ``True`` iff ``restart_required_fields`` is non-empty.

    Both inputs must be the shape of ``Settings().model_dump()`` — fully
    materialized nested dicts, no ``$ref``.
    """
    changed = sorted(_diff_paths(current, new))
    hot: list[str] = []
    cold: list[str] = []
    for path in changed:
        if _is_hot_apply(path):
            hot.append(path)
        else:
            cold.append(path)
    return {
        "hot_applied_fields": hot,
        "restart_required_fields": cold,
        "restart_required": bool(cold),
    }


def _is_hot_apply(path: str) -> bool:
    """True iff ``path`` matches any ``HOT_APPLY_PATHS`` entry as itself or a prefix."""
    return any(path == prefix or path.startswith(prefix + ".") for prefix in HOT_APPLY_PATHS)


def _diff_paths(current: Any, new: Any, prefix: str = "") -> list[str]:
    """Return dotted leaf paths where ``current`` and ``new`` differ.

    Nested dicts recurse; everything else (scalars, lists, None) is treated
    as an atomic leaf — a list replacement is one path, not per-index.
    Keys present in only one side are still leaves.
    """
    if isinstance(current, dict) and isinstance(new, dict):
        result: list[str] = []
        for key in set(current) | set(new):
            sub_prefix = f"{prefix}.{key}" if prefix else key
            if key not in current or key not in new:
                result.append(sub_prefix)
                continue
            result.extend(_diff_paths(current[key], new[key], sub_prefix))
        return result
    if current != new:
        return [prefix] if prefix else [""]
    return []


def dereferenced_schema() -> dict[str, Any]:
    """Return ``Settings.model_json_schema()`` with every ``$ref`` inlined.

    The GUI consumes this schema to render field descriptions, enum choices,
    and numeric bounds. Keeping the schema ``$ref``-free means the frontend
    doesn't need a JSON-Schema resolver.
    """
    raw = Settings.model_json_schema()
    defs = raw.pop("$defs", {}) or {}  # pragma: no mutate
    inlined = _inline_refs(raw, defs)
    assert isinstance(inlined, dict)
    return inlined


def _inline_refs(node: Any, defs: dict[str, Any], seen: frozenset[str] = frozenset()) -> Any:
    """Recursively replace ``{"$ref": "#/$defs/X"}`` with ``defs["X"]``.

    Cycles (a model recursively referencing itself) are broken by returning
    the ref unchanged — Settings has no self-referential models today, but
    the guard keeps this helper safe against future additions.
    """
    if isinstance(node, dict):
        if "$ref" in node and isinstance(node["$ref"], str):
            ref = node["$ref"]
            if ref.startswith("#/$defs/"):
                name = ref[len("#/$defs/") :]
                if name in seen:
                    return dict(node)
                target = defs.get(name)
                if target is not None:
                    return _inline_refs(target, defs, seen | {name})
        return {key: _inline_refs(value, defs, seen) for key, value in node.items()}
    if isinstance(node, list):
        return [_inline_refs(item, defs, seen) for item in node]
    return node
