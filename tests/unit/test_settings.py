"""Unit tests for ``packages.core.settings``.

Covers each section's model independently. End-to-end YAML-loading
parity is covered later in PR-8a (commit 8 wires the YAML source loader).
"""

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from packages.core.settings import (
    HOT_APPLY_PATHS,
    AccessRuleSettings,
    CliSettings,
    EvaluationSettings,
    FilesystemSettings,
    GuiSettings,
    MCPServerSettings,
    MCPSettings,
    ModelPresets,
    ModelsSettings,
    ObsidianDailyNotesSettings,
    ObsidianSettings,
    ObsidianWritingSettings,
    ObsidianWritingTargetSettings,
    OutcomesSettings,
    PathsSettings,
    PatternCardImageGenerationSettings,
    PatternCardsSettings,
    RagSettings,
    ReadwiseSettings,
    RoutingSettings,
    Settings,
    SummarizationSettings,
    Things3Settings,
    classify_changes,
    deep_merge,
    get_project_root,
    load_config,
    read_yaml_layers,
)


class TestModelsSettings:
    def test_defaults_match_default_yaml(self) -> None:
        settings = ModelsSettings()
        assert settings.default == "openrouter/openai/gpt-6-luna"
        assert settings.default_max_tokens == 16384
        assert settings.streaming is True

    def test_presets_default_factory_runs(self) -> None:
        presets = ModelsSettings().presets
        assert presets.fast == "openrouter/openai/gpt-6-luna"
        assert presets.quality == "openrouter/anthropic/claude-opus-5.5"
        assert presets.balanced == "openrouter/openai/gpt-6-luna"

    def test_extra_body_turns_off_qwen_reasoning_by_default(self) -> None:
        extra_body = ModelsSettings().extra_body
        assert extra_body == {"openrouter/qwen/qwen3.5-flash-02-23": {"reasoning": {"effort": "none"}}}

    def test_extra_body_matches_default_yaml(self) -> None:
        assert load_config().models.extra_body["openrouter/qwen/qwen3.5-flash-02-23"] == {
            "reasoning": {"effort": "none"}
        }

    def test_override_default_model(self) -> None:
        settings = ModelsSettings(default="anthropic/claude-haiku-4.5")
        assert settings.default == "anthropic/claude-haiku-4.5"

    def test_streaming_can_be_disabled(self) -> None:
        settings = ModelsSettings(streaming=False)
        assert settings.streaming is False

    def test_max_tokens_must_be_int(self) -> None:
        with pytest.raises(ValidationError):
            ModelsSettings(default_max_tokens="lots")  # type: ignore[arg-type]

    def test_presets_overrideable_per_field(self) -> None:
        presets = ModelPresets(fast="openrouter/test/fast")
        assert presets.fast == "openrouter/test/fast"
        assert presets.quality == "openrouter/anthropic/claude-opus-5.5"


class TestPathsSettings:
    def test_defaults(self) -> None:
        paths = PathsSettings()
        assert paths.context_dir == "data/context"
        assert paths.conversations_dir == "data/conversations"
        assert paths.prompt_history_dir == "data/prompt-history"

    def test_override(self) -> None:
        paths = PathsSettings(context_dir="custom/context")
        assert paths.context_dir == "custom/context"

    def test_context_file_and_tasks_defaults_are_todays_names(self) -> None:
        paths = PathsSettings()
        assert paths.context_files.model_dump() == {
            "soul": "soul.md",
            "personal": "personal_context.md",
            "professional": "professional_context.md",
            "preferences": "preferences.md",
            "focus": "current_focus.md",
            "reading": "reader_persona.md",
        }
        assert paths.tasks_file == "data/context/tasks.md"

    def test_default_yaml_matches_context_file_defaults(self) -> None:
        raw = yaml.safe_load((Path(__file__).parents[2] / "config" / "default.yaml").read_text())
        assert raw["paths"]["context_files"] == PathsSettings().context_files.model_dump()
        assert raw["paths"]["tasks_file"] == "data/context/tasks.md"

    def test_partial_context_files_override_keeps_other_defaults(self) -> None:
        paths = PathsSettings.model_validate(
            {
                "context_files": {"soul": "JARVIS Soul.md", "personal": "Memory/Personal Context.md"},
                "tasks_file": "/Users/me/Library/Caches/JARVIS/tasks.md",
            }
        )
        assert paths.context_files.soul == "JARVIS Soul.md"
        assert paths.context_files.personal == "Memory/Personal Context.md"
        assert paths.context_files.focus == "current_focus.md"
        assert paths.tasks_file == "/Users/me/Library/Caches/JARVIS/tasks.md"


class TestCliSettings:
    def test_defaults(self) -> None:
        cli = CliSettings()
        assert cli.colors is True
        assert cli.history_file == "data/.cli_history"

    def test_disable_colors(self) -> None:
        cli = CliSettings(colors=False)
        assert cli.colors is False


class TestOutcomesSettings:
    def test_defaults_match_default_yaml(self) -> None:
        outcomes = OutcomesSettings()
        assert outcomes.enabled is True
        assert outcomes.dir == "data/outcomes"

    def test_can_be_disabled(self) -> None:
        outcomes = OutcomesSettings(enabled=False)
        assert outcomes.enabled is False


class TestGuiSettings:
    def test_defaults_match_default_yaml(self) -> None:
        gui = GuiSettings()
        assert gui.allowed_origins == []
        assert gui.token_file == "data/.gui_token"

    def test_token_file_override(self) -> None:
        gui = GuiSettings(token_file="/Users/someone/Documents/03 Resources/JARVIS/data/.gui_token")
        assert gui.token_file == "/Users/someone/Documents/03 Resources/JARVIS/data/.gui_token"

    def test_allowed_origins_default_is_independent(self) -> None:
        a = GuiSettings()
        b = GuiSettings()
        a.allowed_origins.append("http://mutated:1")
        assert b.allowed_origins == []

    def test_allowed_origins_override(self) -> None:
        gui = GuiSettings(allowed_origins=["https://jarvis.example.ts.net"])
        assert gui.allowed_origins == ["https://jarvis.example.ts.net"]

    def test_holds_no_secret_fields(self) -> None:
        """GET /api/settings dumps this tree to the browser — no credentials here.

        The auth token lives in the gui.token_file file / $JARVIS_GUI_TOKEN
        instead; only the file's path is a setting.
        """
        assert set(GuiSettings.model_fields) == {"allowed_origins", "token_file"}


class TestThings3Settings:
    def test_defaults_match_default_yaml(self) -> None:
        t = Things3Settings()
        assert t.enabled is True
        assert t.sync_on_startup is True
        assert t.cache_ttl_seconds == 300
        assert t.lists_to_include == ["Today", "Upcoming", "Inbox"]
        assert t.max_tasks_per_list == 50

    def test_custom_lists(self) -> None:
        t = Things3Settings(lists_to_include=["Anytime"])
        assert t.lists_to_include == ["Anytime"]


class TestEvaluationSettings:
    def test_defaults_match_default_yaml(self) -> None:
        e = EvaluationSettings()
        assert e.judge_model == "anthropic/claude-opus-5.5"
        assert e.quality_threshold == 0.70
        assert e.results_dir == "tests/golden/results"

    def test_category_thresholds_defaults(self) -> None:
        e = EvaluationSettings()
        assert e.category_thresholds == {
            "reasoning": 0.75,
            "context_recall": 0.70,
            "personalization": 0.70,
            "edge_cases": 0.65,
        }

    def test_threshold_must_be_float(self) -> None:
        with pytest.raises(ValidationError):
            EvaluationSettings(quality_threshold="high")  # type: ignore[arg-type]


class TestRagSettings:
    def test_defaults_match_default_yaml(self) -> None:
        r = RagSettings()
        assert r.enabled is True
        assert r.db_path == "data/rag/chroma"
        assert r.embedding_model == "openrouter/openai/text-embedding-3-small"
        assert r.index_cards is True


class TestRoutingSettings:
    def test_defaults_match_default_yaml(self) -> None:
        r = RoutingSettings()
        assert r.enabled is False
        assert r.simple_threshold == 200
        assert r.complex_threshold == 800

    def test_thresholds_overrideable(self) -> None:
        r = RoutingSettings(simple_threshold=100, complex_threshold=500)
        assert r.simple_threshold == 100
        assert r.complex_threshold == 500


class TestSummarizationSettings:
    def test_defaults_match_default_yaml(self) -> None:
        s = SummarizationSettings()
        assert s.enabled is False
        assert s.token_threshold == 40000
        assert s.keep_recent == 10


class TestObsidianSettings:
    def test_defaults_match_default_yaml(self) -> None:
        o = ObsidianSettings()
        assert o.enabled is False
        assert o.vault_path == ""
        assert o.daily_notes.path_format == "Daily Notes/%Y-%m-%d"
        assert o.writing.blog_dir == ""
        assert o.writing.template_path == ""
        assert o.writing.patterns.target_dir == ""
        assert o.writing.patterns.template_path == ""
        assert o.writing.slip_box.target_dir == ""
        assert o.writing.slip_box.template_path == ""
        assert o.prompts_dir == "data/prompts/obsidian"

    def test_local_yaml_shape(self) -> None:
        o = ObsidianSettings(
            enabled=True,
            vault_path="/Users/me/Vault",
            daily_notes=ObsidianDailyNotesSettings(path_format="06/%Y/%Y-%m-%d"),
            writing=ObsidianWritingSettings(
                blog_dir="03/02 Substack",
                template_path="99/00/(TEMPLATE) Blog Post.md",
                patterns=ObsidianWritingTargetSettings(target_dir="04/06 Patterns"),
                slip_box=ObsidianWritingTargetSettings(
                    target_dir="05 Slip-Box",
                    template_path="99/00/(TEMPLATE) Permanent Note",
                ),
            ),
        )
        assert o.enabled is True
        assert o.vault_path == "/Users/me/Vault"
        assert o.daily_notes.path_format == "06/%Y/%Y-%m-%d"
        assert o.writing.patterns.target_dir == "04/06 Patterns"
        assert o.writing.slip_box.template_path == "99/00/(TEMPLATE) Permanent Note"

    def test_nested_dict_construction(self) -> None:
        o = ObsidianSettings.model_validate(
            {
                "enabled": True,
                "vault_path": "/v",
                "writing": {
                    "patterns": {"target_dir": "p"},
                    "slip_box": {"target_dir": "s"},
                },
            }
        )
        assert o.writing.patterns.target_dir == "p"
        assert o.writing.slip_box.target_dir == "s"
        assert o.writing.blog_dir == ""


class TestMCPServerSettings:
    def test_stdio_requires_command(self) -> None:
        with pytest.raises(ValidationError) as exc:
            MCPServerSettings(transport="stdio")
        assert "stdio transport requires 'command'" in str(exc.value)

    def test_stdio_with_command_ok(self) -> None:
        s = MCPServerSettings(transport="stdio", command="npx", args=["-y", "thing"])
        assert s.command == "npx"
        assert s.args == ["-y", "thing"]
        assert s.timeout_seconds == 30.0
        assert s.url is None

    def test_shared_defaults_to_false(self) -> None:
        s = MCPServerSettings(transport="stdio", command="uv")
        assert s.shared is False

    def test_shared_flag_parsed(self) -> None:
        s = MCPServerSettings(transport="stdio", command="uv", shared=True)
        assert s.shared is True

    def test_allowed_tools_defaults_to_none(self) -> None:
        s = MCPServerSettings(transport="stdio", command="uv")
        assert s.allowed_tools is None

    def test_allowed_tools_keeps_empty_list_distinct_from_unset(self) -> None:
        s = MCPServerSettings(transport="stdio", command="uv", allowed_tools=[])
        assert s.allowed_tools == []

    def test_sse_requires_url(self) -> None:
        with pytest.raises(ValidationError) as exc:
            MCPServerSettings(transport="sse")
        assert "sse transport requires 'url'" in str(exc.value)

    def test_streamable_http_requires_url(self) -> None:
        with pytest.raises(ValidationError) as exc:
            MCPServerSettings(transport="streamable_http")
        assert "streamable_http transport requires 'url'" in str(exc.value)

    def test_sse_with_url_ok(self) -> None:
        s = MCPServerSettings(transport="sse", url="https://x")
        assert s.url == "https://x"
        assert s.command is None

    def test_invalid_transport_raises(self) -> None:
        with pytest.raises(ValidationError):
            MCPServerSettings(transport="grpc")  # type: ignore[arg-type]

    def test_env_and_headers_optional(self) -> None:
        s = MCPServerSettings(
            transport="stdio",
            command="npx",
            env={"TOKEN": "abc"},
        )
        assert s.env == {"TOKEN": "abc"}
        assert s.headers is None


class TestMCPSettings:
    def test_defaults(self) -> None:
        m = MCPSettings()
        assert m.enabled is False
        assert m.servers == {}

    def test_double_underscore_in_name_raises(self) -> None:
        with pytest.raises(ValidationError) as exc:
            MCPSettings(
                enabled=True,
                servers={"foo__bar": MCPServerSettings(transport="stdio", command="x")},
            )
        assert "must not contain '__'" in str(exc.value)

    def test_local_yaml_shape(self) -> None:
        m = MCPSettings.model_validate(
            {
                "enabled": True,
                "servers": {
                    "n8n": {
                        "transport": "stdio",
                        "tool_group": "n8n",
                        "timeout_seconds": 30,
                        "command": "npx",
                        "args": ["-y", "n8n-mcp"],
                        "env": {"N8N_API_URL": "https://x", "N8N_API_KEY": "abc"},
                    }
                },
            }
        )
        assert m.enabled is True
        n8n = m.servers["n8n"]
        assert n8n.transport == "stdio"
        assert n8n.tool_group == "n8n"
        assert n8n.command == "npx"
        assert n8n.env == {"N8N_API_URL": "https://x", "N8N_API_KEY": "abc"}


class TestFilesystemSettings:
    def test_default_rules_empty(self) -> None:
        f = FilesystemSettings()
        assert f.access_rules == []

    def test_default_yaml_shape(self) -> None:
        f = FilesystemSettings.model_validate({"access_rules": [{"path": "data/outcomes", "access": "read-write"}]})
        assert len(f.access_rules) == 1
        assert f.access_rules[0].path == "data/outcomes"
        assert f.access_rules[0].access == "read-write"

    def test_local_yaml_shape(self) -> None:
        f = FilesystemSettings.model_validate(
            {
                "access_rules": [
                    {"path": "/Users/me/Vault", "access": "read"},
                    {"path": "/Users/me/Vault/06 – Journals", "access": "read-write"},
                ]
            }
        )
        assert [r.access for r in f.access_rules] == ["read", "read-write"]

    def test_invalid_access_level_raises(self) -> None:
        with pytest.raises(ValidationError):
            AccessRuleSettings(path="/x", access="execute")  # type: ignore[arg-type]

    def test_path_required(self) -> None:
        with pytest.raises(ValidationError):
            AccessRuleSettings(access="read")  # type: ignore[call-arg]


class TestReadwiseSettings:
    def test_defaults_match_default_yaml(self) -> None:
        r = ReadwiseSettings()
        assert r.enabled is False
        assert r.cache_ttl_seconds == 300


class TestPatternCardsSettings:
    def test_defaults_match_default_yaml(self) -> None:
        p = PatternCardsSettings()
        assert p.output_dir == "data/pattern-cards"
        assert p.image_generation.enabled is False
        assert p.image_generation.model == "gemini/imagen-4.0-generate-001"
        assert p.image_generation.size == "1536x640"
        assert p.image_generation.max_images_per_run == 10

    def test_image_generation_overrides(self) -> None:
        p = PatternCardsSettings(
            image_generation=PatternCardImageGenerationSettings(enabled=True, max_images_per_run=5)
        )
        assert p.image_generation.enabled is True
        assert p.image_generation.max_images_per_run == 5


class TestDeepMerge:
    def test_flat_override(self) -> None:
        merged = deep_merge({"a": 1, "b": 2}, {"b": 20})
        assert merged == {"a": 1, "b": 20}

    def test_nested_merge(self) -> None:
        merged = deep_merge({"a": {"x": 1, "y": 2}}, {"a": {"y": 20, "z": 30}})
        assert merged == {"a": {"x": 1, "y": 20, "z": 30}}

    def test_lists_replace_wholesale(self) -> None:
        merged = deep_merge({"items": [1, 2, 3]}, {"items": [9]})
        assert merged == {"items": [9]}

    def test_input_not_mutated(self) -> None:
        base = {"a": {"x": 1}}
        deep_merge(base, {"a": {"y": 2}})
        assert base == {"a": {"x": 1}}

    def test_empty_override(self) -> None:
        merged = deep_merge({"a": 1}, {})
        assert merged == {"a": 1}

    def test_new_key_added(self) -> None:
        merged = deep_merge({"a": 1}, {"b": 2})
        assert merged == {"a": 1, "b": 2}

    def test_dict_replaces_scalar(self) -> None:
        merged = deep_merge({"a": 1}, {"a": {"nested": True}})
        assert merged == {"a": {"nested": True}}

    def test_scalar_replaces_dict(self) -> None:
        merged = deep_merge({"a": {"nested": True}}, {"a": 1})
        assert merged == {"a": 1}


class TestReadYamlLayers:
    def test_missing_default_returns_empty(self, tmp_path: Path) -> None:
        merged = read_yaml_layers(tmp_path / "missing.yaml")
        assert merged == {}

    def test_default_only(self, tmp_path: Path) -> None:
        default = tmp_path / "default.yaml"
        default.write_text("models:\n  default: a\n")
        merged = read_yaml_layers(default)
        assert merged == {"models": {"default": "a"}}

    def test_local_deep_merges(self, tmp_path: Path) -> None:
        default = tmp_path / "default.yaml"
        local = tmp_path / "local.yaml"
        default.write_text("obsidian:\n  enabled: false\n  vault_path: ''\n  prompts_dir: default\n")
        local.write_text("obsidian:\n  enabled: true\n  vault_path: /v\n")
        merged = read_yaml_layers(default, local)
        assert merged == {
            "obsidian": {"enabled": True, "vault_path": "/v", "prompts_dir": "default"},
        }

    def test_empty_yaml_safe(self, tmp_path: Path) -> None:
        default = tmp_path / "default.yaml"
        local = tmp_path / "local.yaml"
        default.write_text("")
        local.write_text("")
        merged = read_yaml_layers(default, local)
        assert merged == {}

    def test_real_config_files_validate_against_settings(self) -> None:
        repo_root = Path(__file__).parent.parent.parent
        default = repo_root / "config" / "default.yaml"
        local = repo_root / "config" / "local.yaml"
        merged = read_yaml_layers(default, local if local.exists() else None)
        settings = Settings.model_validate(merged)
        assert settings.models.default.startswith("openrouter/")
        # The repo default; a local.yaml may move it to the data home (ADR-041).
        defaults_only = Settings.model_validate(read_yaml_layers(default, None))
        assert defaults_only.outcomes.dir == "data/outcomes"


class TestGetProjectRoot:
    def test_resolves_to_repo_root(self) -> None:
        """get_project_root() returns three parents up from packages/core/settings.py."""
        root = get_project_root()
        assert (root / "pyproject.toml").is_file()
        assert (root / "packages" / "core" / "settings.py").is_file()


class TestLoadConfigFunction:
    def test_loads_real_repo_config(self) -> None:
        """Default invocation loads default.yaml + local.yaml from project root."""
        settings = load_config()
        assert isinstance(settings, Settings)
        assert settings.jarvis_dir == get_project_root()
        assert settings.models.default.startswith("openrouter/")

    def test_explicit_project_root_overrides_inference(self, tmp_path: Path) -> None:
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        (config_dir / "default.yaml").write_text('models:\n  default: "test/model"\n')
        settings = load_config(tmp_path)
        assert settings.models.default == "test/model"
        assert settings.jarvis_dir == tmp_path

    def test_missing_config_dir_returns_defaults(self, tmp_path: Path) -> None:
        settings = load_config(tmp_path)
        assert settings.models.default == "openrouter/openai/gpt-6-luna"
        assert settings.outcomes.enabled is True
        assert settings.jarvis_dir == tmp_path

    def test_jarvis_dir_excluded_from_model_dump(self, tmp_path: Path) -> None:
        """jarvis_dir is runtime-injected and must not leak into model_dump output."""
        settings = load_config(tmp_path)
        dumped = settings.model_dump()
        assert "jarvis_dir" not in dumped

    def test_load_config_applies_local_overrides(self, tmp_path: Path) -> None:
        """load_config must read local.yaml and let it override default.yaml.

        Guards against a regression where load_config calls read_yaml_layers
        without the local_path argument (or with the wrong filename) — those
        mutations would silently fall back to defaults and never be caught
        without an end-to-end override assertion at this layer.
        """
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        (config_dir / "default.yaml").write_text('models:\n  default: "openrouter/original/model"\n')
        (config_dir / "local.yaml").write_text('models:\n  default: "openrouter/overridden/model"\n')
        settings = load_config(tmp_path)
        assert settings.models.default == "openrouter/overridden/model"


class TestSettingsAggregator:
    def test_empty_construction_uses_section_defaults(self) -> None:
        settings = Settings()
        assert settings.models.default == "openrouter/openai/gpt-6-luna"
        assert settings.paths.context_dir == "data/context"
        assert settings.cli.colors is True
        assert settings.outcomes.enabled is True
        assert settings.things3.enabled is True
        assert settings.evaluation.judge_model == "anthropic/claude-opus-5.5"
        assert settings.rag.enabled is True
        assert settings.routing.enabled is False
        assert settings.summarization.enabled is False
        assert settings.obsidian.enabled is False
        assert settings.mcp.enabled is False
        assert settings.filesystem.access_rules == []
        assert settings.readwise.enabled is False
        assert settings.pattern_cards.output_dir == "data/pattern-cards"
        assert settings.gui.allowed_origins == []
        assert settings.gui.token_file == "data/.gui_token"

    def test_retired_developer_section_is_rejected(self) -> None:
        """The developer agent was retired (ADR-039); a leftover local.yaml block fails loudly."""
        with pytest.raises(ValidationError, match="developer"):
            Settings.model_validate({"developer": {"enabled": True}})

    def test_partial_section_override_via_dict(self) -> None:
        settings = Settings(models={"streaming": False})  # type: ignore[arg-type]
        assert settings.models.streaming is False
        assert settings.models.default == "openrouter/openai/gpt-6-luna"

    def test_model_dump_round_trip(self) -> None:
        original = Settings()
        rebuilt = Settings(**original.model_dump())
        assert rebuilt.model_dump() == original.model_dump()


class TestClassifyChanges:
    """Field-level hot-apply gating.

    ``HOT_APPLY_PATHS`` is a curated whitelist of dotted prefixes that the
    running session re-reads off ``session.components.settings`` per turn.
    Everything else is captured at startup by ``build_session()`` and needs
    a restart before the change takes effect.
    """

    def test_hot_apply_paths_pin(self) -> None:
        """Pins the exact set so additions get a deliberate review."""
        expected = frozenset(
            {
                "summarization",
                "paths.prompt_history_dir",
                "briefing",
            }
        )
        assert expected == HOT_APPLY_PATHS

    def test_gui_allowed_origins_requires_restart(self) -> None:
        """Read once at GuiAuth.create() and frozen into the middleware stack —
        Starlette cannot rebuild it after startup, so it must never be hot."""
        current = Settings().model_dump()
        new = Settings().model_dump()
        new["gui"]["allowed_origins"] = ["https://jarvis.example.ts.net"]
        result = classify_changes(current, new)
        assert result["restart_required"] is True
        assert result["restart_required_fields"] == ["gui.allowed_origins"]
        assert result["hot_applied_fields"] == []

    def test_gui_token_file_requires_restart(self) -> None:
        """Read once at GuiAuth.create() before the app exists — the token is
        fixed for the process, so a new path only applies after a restart."""
        current = Settings().model_dump()
        new = Settings().model_dump()
        new["gui"]["token_file"] = "/srv/jarvis/.gui_token"
        result = classify_changes(current, new)
        assert result["restart_required"] is True
        assert result["restart_required_fields"] == ["gui.token_file"]
        assert result["hot_applied_fields"] == []

    def test_no_change_empty_buckets(self) -> None:
        current = Settings().model_dump()
        result = classify_changes(current, current)
        assert result == {
            "hot_applied_fields": [],
            "restart_required_fields": [],
            "restart_required": False,
        }

    def test_hot_field_only_does_not_require_restart(self) -> None:
        current = Settings().model_dump()
        new = Settings().model_dump()
        new["summarization"]["token_threshold"] = 99_999
        result = classify_changes(current, new)
        assert result == {
            "hot_applied_fields": ["summarization.token_threshold"],
            "restart_required_fields": [],
            "restart_required": False,
        }

    def test_cold_field_requires_restart(self) -> None:
        current = Settings().model_dump()
        new = Settings().model_dump()
        new["models"]["streaming"] = False
        result = classify_changes(current, new)
        assert result == {
            "hot_applied_fields": [],
            "restart_required_fields": ["models.streaming"],
            "restart_required": True,
        }

    def test_outcomes_changes_require_restart(self) -> None:
        """``outcomes.*`` is deliberately cold: tool registration happens at startup."""
        current = Settings().model_dump()
        new = Settings().model_dump()
        new["outcomes"]["enabled"] = False
        result = classify_changes(current, new)
        assert result["hot_applied_fields"] == []
        assert result["restart_required_fields"] == ["outcomes.enabled"]
        assert result["restart_required"] is True

    def test_prompt_history_dir_is_hot(self) -> None:
        current = Settings().model_dump()
        new = Settings().model_dump()
        new["paths"]["prompt_history_dir"] = "data/prompt-history-alt"
        result = classify_changes(current, new)
        assert result == {
            "hot_applied_fields": ["paths.prompt_history_dir"],
            "restart_required_fields": [],
            "restart_required": False,
        }

    def test_other_paths_fields_are_cold(self) -> None:
        """Only prompt_history_dir is hot under paths — siblings still need restart."""
        current = Settings().model_dump()
        new = Settings().model_dump()
        new["paths"]["context_dir"] = "data/context-alt"
        result = classify_changes(current, new)
        assert result == {
            "hot_applied_fields": [],
            "restart_required_fields": ["paths.context_dir"],
            "restart_required": True,
        }

    def test_context_files_and_tasks_file_are_cold(self) -> None:
        """Read once by build_session(), like paths.context_dir — a restart applies them."""
        current = Settings().model_dump()
        new = Settings().model_dump()
        new["paths"]["context_files"]["soul"] = "JARVIS Soul.md"
        new["paths"]["tasks_file"] = "/tmp/tasks.md"
        result = classify_changes(current, new)
        assert result == {
            "hot_applied_fields": [],
            "restart_required_fields": ["paths.context_files.soul", "paths.tasks_file"],
            "restart_required": True,
        }

    def test_mixed_change_splits_into_both_buckets(self) -> None:
        current = Settings().model_dump()
        new = Settings().model_dump()
        new["summarization"]["enabled"] = True
        new["models"]["default"] = "anthropic/claude-haiku-4.5"
        result = classify_changes(current, new)
        assert result == {
            "hot_applied_fields": ["summarization.enabled"],
            "restart_required_fields": ["models.default"],
            "restart_required": True,
        }

    def test_summarization_nested_subtree_all_hot(self) -> None:
        """Prefix match: every summarization.* field counts as hot."""
        current = Settings().model_dump()
        new = Settings().model_dump()
        new["summarization"]["enabled"] = True
        new["summarization"]["token_threshold"] = 10_000
        new["summarization"]["keep_recent"] = 5
        result = classify_changes(current, new)
        assert set(result["hot_applied_fields"]) == {
            "summarization.enabled",
            "summarization.token_threshold",
            "summarization.keep_recent",
        }
        assert result["restart_required_fields"] == []
        assert result["restart_required"] is False

    def test_list_diff_is_single_leaf(self) -> None:
        """A changed list is one leaf path, not per-index diffs."""
        current = Settings().model_dump()
        new = Settings().model_dump()
        new["things3"]["lists_to_include"] = ["Today", "Inbox"]
        result = classify_changes(current, new)
        assert result["restart_required_fields"] == ["things3.lists_to_include"]

    def test_fields_sorted_deterministically(self) -> None:
        """Buckets are sorted so test assertions don't flap by dict ordering."""
        current = Settings().model_dump()
        new = Settings().model_dump()
        new["models"]["streaming"] = False
        new["routing"]["enabled"] = True
        new["cli"]["colors"] = False
        result = classify_changes(current, new)
        assert result["restart_required_fields"] == [
            "cli.colors",
            "models.streaming",
            "routing.enabled",
        ]

    def test_new_dynamic_key_counts_as_change(self) -> None:
        """Adding ``mcp.servers["n8n"]`` at runtime surfaces the whole server as a leaf."""
        current = Settings().model_dump()
        new = Settings().model_dump()
        new["mcp"]["servers"]["n8n"] = {
            "transport": "stdio",
            "tool_group": "n8n",
            "timeout_seconds": 30.0,
            "command": "npx",
            "args": [],
            "env": None,
            "cwd": None,
            "url": None,
            "headers": None,
        }
        result = classify_changes(current, new)
        # Not a prefix of HOT_APPLY_PATHS → cold.
        assert result["restart_required"] is True
        assert "mcp.servers.n8n" in result["restart_required_fields"]
        assert result["hot_applied_fields"] == []
