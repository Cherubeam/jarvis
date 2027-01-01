# Architecture Decision Records (ADRs)

> Documenting key technical decisions, their context, and tradeoffs.

---

## ADR-001: Use OpenRouter for Multi-Provider Access

**Date**: 2026-01-07
**Status**: ✅ Accepted

### Context

Need access to multiple LLM providers (Claude, GPT-4, Gemini, etc.) without implementing separate integrations for each. Want to avoid vendor lock-in at the API level.

### Decision

Use [OpenRouter](https://openrouter.ai/) as a unified API gateway to multiple LLM providers.

### Alternatives Considered

1. **Direct provider APIs** (Anthropic, OpenAI, Google)
   - ❌ Requires separate code for each provider
   - ❌ Different authentication mechanisms
   - ❌ Harder to switch providers

2. **LangChain**
   - ❌ Too heavy, complex abstractions
   - ❌ Frequent breaking changes
   - ❌ Over-engineered for our needs

3. **LiteLLM** (later adopted, see ADR-003)
   - ⚠️ Initially considered too abstract
   - ✅ Later adopted for better provider support

### Consequences

**Benefits:**
- ✅ Provider switching = single config change
- ✅ Access to 100+ models through one API
- ✅ No vendor lock-in
- ✅ Unified pricing API

**Drawbacks:**
- ⚠️ Additional dependency on OpenRouter service
- ⚠️ Slightly higher cost than direct provider APIs (~10-20% markup)
- ⚠️ Adds latency (proxy layer)

**Mitigation:**
- OpenRouter is reliable and well-maintained
- Can easily switch to direct APIs later if needed (via LiteLLM)

---

## ADR-002: Markdown for Context Files

**Date**: 2026-01-07
**Status**: ✅ Accepted

### Context

Need to store user context (profile, preferences, current focus) in a format that is:
- Human-readable and editable
- Version-controllable with git
- No proprietary lock-in
- Simple to implement

### Decision

Use markdown files for all user context storage:
- `personal_context.md` - Who the user is (personal background)
- `professional_context.md` - Professional background and skills
- `preferences.md` - How the assistant should behave
- `current_focus.md` - Current projects and priorities
- `projects/*.md` - Project-specific context

### Alternatives Considered

1. **JSON/YAML**
   - ✅ Machine-readable
   - ❌ Less pleasant for humans to edit
   - ❌ Harder to write long-form content

2. **Database (SQLite, PostgreSQL)**
   - ✅ Query capabilities
   - ❌ Not human-readable
   - ❌ Adds complexity
   - ❌ Lock-in to database format

3. **Plain text**
   - ✅ Simple
   - ❌ No structure
   - ❌ Harder to parse

### Consequences

**Benefits:**
- ✅ Git-friendly (diffable, versionable)
- ✅ Editable in any text editor
- ✅ No database lock-in
- ✅ Human-readable and writable
- ✅ Easy to backup and migrate

**Drawbacks:**
- ⚠️ No built-in query capabilities
- ⚠️ Manual parsing required
- ⚠️ No schema validation

**Mitigation:**
- At personal-use scale, file system is sufficient
- Can add structured extraction later if needed
- Simple string concatenation works fine

---

## ADR-003: Migrate to LiteLLM

**Date**: 2026-01-14
**Status**: ✅ Accepted

### Context

Initial implementation used raw HTTP requests (`requests` library) to OpenRouter. As we plan for future agentic capabilities, we need:
- Easy provider switching (OpenRouter → Anthropic → OpenAI)
- Function calling support for tool use
- Automatic retries and error handling
- Better cost tracking across providers

### Decision

Migrate from raw HTTP to [LiteLLM](https://github.com/BerriAI/litellm) wrapper.

### Code Impact

**Before** (112 lines, manual SSE parsing):
```python
response = requests.post(
    "https://openrouter.ai/api/v1/chat/completions",
    headers=headers, json=payload, stream=True
)
for line in response.iter_lines():
    # Manual SSE parsing...
```

**After** (117 lines, LiteLLM handles complexity):
```python
response = litellm.completion(
    model=model_to_use, messages=messages,
    stream=True, api_key=self.api_key
)
for chunk in response:
    # LiteLLM handles SSE parsing
```

### Alternatives Considered

1. **Keep raw HTTP**
   - ✅ Minimal dependencies
   - ✅ Full control
   - ❌ Manual implementation of function calling
   - ❌ Manual retry logic
   - ❌ Provider-specific quirks to handle

2. **OpenAI SDK**
   - ✅ Official SDK quality
   - ⚠️ Primarily designed for OpenAI
   - ❌ Less clean for multi-provider use
   - ❌ Heavier than LiteLLM

3. **LangChain**
   - ❌ Way too heavy for our needs
   - ❌ Complex abstractions
   - ❌ Frequent breaking changes

### Consequences

**Benefits:**
- ✅ Provider-agnostic interface
- ✅ Function calling support ready (for Phase 5)
- ✅ Built-in retries and fallbacks
- ✅ Cost tracking across providers
- ✅ Simpler streaming implementation
- ✅ Maintained by active community

**Drawbacks:**
- ⚠️ Additional dependency (~10MB, includes OpenAI SDK)
- ⚠️ Slight abstraction over raw API
- ⚠️ Need to stay up-to-date with LiteLLM changes

**Mitigation:**
- LiteLLM is well-maintained and widely used
- Can still access raw responses if needed
- Provider switching now takes 1 line of config

### Impact on Existing Code

- `llm_client.py`: Simplified from 112 → 117 lines (cleaner logic)
- `pricing.py`: Added LiteLLM cost calculation as fallback
- `cli.py`: No changes to user-facing behavior
- All functionality preserved, more flexible foundation

---

## ADR-004: JSON for Conversation Logs

**Date**: 2026-01-07
**Status**: ✅ Accepted

### Context

Need to store conversation history with:
- Messages (role, content, timestamp)
- Metadata (tokens, cost, model used)
- Programmatic access for future features (search, analysis)

### Decision

Use JSON format for conversation logs, one file per session:
- Filename: `YYYY-MM-DD_HH-MM-SS_<model>.json`
- Structured format with messages array + session metadata
- Human-readable but also machine-parseable

### Alternatives Considered

1. **Markdown**
   - ✅ Human-readable
   - ❌ Hard to parse programmatically
   - ❌ No structure for metadata

2. **SQLite database**
   - ✅ Query capabilities
   - ❌ Not human-readable
   - ❌ Adds complexity
   - ❌ Single point of failure

3. **CSV**
   - ✅ Simple
   - ❌ Hard to represent nested data
   - ❌ Poor for multi-turn conversations

### Consequences

**Benefits:**
- ✅ Structured enough for programmatic access
- ✅ Human-readable (can inspect in editor)
- ✅ One file per session = easy to manage
- ✅ Git-friendly with proper formatting
- ✅ Easy to export / migrate

**Drawbacks:**
- ⚠️ No built-in indexing for search
- ⚠️ Need to scan all files for global search
- ⚠️ Can grow large for long conversations

**Mitigation:**
- At personal scale, file count is manageable
- Can add indexing/database later if needed
- Compression available if file size becomes issue

---

## ADR-005: Start Without Database, Plan RAG Transition

**Date**: 2026-01-07 (Updated: 2026-01-14)
**Status**: ✅ Accepted (Evolving)

### Context

Personal assistant tool, single user, local machine. Initially simple needs, but recognized early that:
- Conversation history grows unbounded
- Putting all history in context window is expensive (token costs)
- Long context degrades model performance
- Need intelligent retrieval, not "dump everything"

### Decision

**Phase 1 (Current)**: Start with filesystem only
- Simple, gets product working
- No premature optimization
- Learn what retrieval patterns we actually need

**Phase 2 (Planned)**: Add RAG + Vector Store
- Embed conversation history locally
- Semantic search for relevant past context
- Hybrid approach: filesystem + vector index
- Keep human-readable files as source of truth

### Why Not Database From Day 1?

1. **Learn before optimizing**: Need to understand access patterns first
2. **Simplicity wins early**: Ship fast, iterate based on real usage
3. **Different problem**: Not CRUD operations, need semantic similarity
4. **RAG > Database**: Semantic search better than SQL for conversations

### Planned Architecture (Phase 2-4)

```
Filesystem (Source of Truth)
    ├── conversations/*.json         [Human-readable logs]
    ├── context/*.md                 [Human-editable context]
    └── learned_facts.md            [Extracted knowledge]
           ↓
    Vector Store (Index)
    ├── Conversation embeddings      [Semantic search]
    ├── Fast retrieval (<200ms)
    └── Local model (no API calls)
```

### Current Problems This Will Solve

1. **Token cost explosion**: Currently send entire conversation history every request
2. **Context window limits**: Models have 128-200k token limits
3. **Performance degradation**: Long context = slower, less accurate responses
4. **Relevant retrieval**: Need past context, not entire history

### When to Transition

Triggers for adding RAG (likely Phase 3-4):
- [ ] Conversation history > 50k tokens
- [ ] Token costs exceed $20/month
- [ ] Users report slow/irrelevant responses
- [ ] Need to reference conversations > 1 week old

### Alternatives Considered

1. **Traditional Database (PostgreSQL, SQLite)**
   - ✅ Good for structured queries
   - ❌ Poor for semantic similarity
   - ❌ No natural language search
   - ❌ Wrong tool for the problem

2. **Vector DB + pgvector**
   - ✅ Combines SQL + embeddings
   - ⚠️ More complex than needed
   - ⚠️ Still requires database setup

3. **Managed vector services (Pinecone, Weaviate)**
   - ❌ Violates local-first principle
   - ❌ Subscription costs
   - ❌ Data leaves user's machine

4. **Local vector store (ChromaDB, FAISS)**
   - ✅ Fully local, private
   - ✅ Purpose-built for embeddings
   - ✅ Easy Python integration
   - ✅ **Selected for Phase 4**

### Implementation Plan

**Phase 3: Preparation**
- Conversation search with simple text matching
- Understand what users actually search for
- Define retrieval success metrics

**Phase 4: RAG Implementation**
- Choose local embedding model (e.g., sentence-transformers)
- Implement ChromaDB or FAISS locally
- Embed historical conversations
- Semantic retrieval + hybrid search
- A/B test: full history vs. retrieved context

**Phase 5: Optimization**
- Intelligent chunking strategies
- Retrieval confidence scoring
- Dynamic context window management
- Cache embeddings, incremental updates

### Consequences

**Benefits:**
- ✅ Started simple, shipped fast
- ✅ Learned real usage patterns before optimization
- ✅ Filesystem remains human-readable source of truth
- ✅ Can add RAG incrementally without breaking changes
- ✅ No premature database complexity

**Current Limitations:**
- ⚠️ All conversation history in context (expensive)
- ⚠️ No semantic search yet
- ⚠️ Limited to model's context window
- ⚠️ Token costs will increase with usage

**Mitigation Plan:**
- Monitor token usage and costs (✅ implemented)
- Plan RAG transition before hitting limits
- Keep filesystem as authoritative source
- Vector index is just an optimization layer

### Related Decisions
- Complements: ADR-004 (JSON conversation logs)
- Enables: Future ADR on RAG implementation
- Relates to: Phase 4 roadmap (Semantic Search & RAG)

**Current Status**: Phase 1 complete, monitoring for transition triggers.

---

## ADR-006: Python 3.13+ as Minimum Version

**Date**: 2026-01-07
**Status**: ✅ Accepted

### Context

Need modern Python features and type system for clean code.

### Decision

Require Python 3.13+ for:
- Modern type hints (`list[dict]`, `str | None`)
- Pattern matching (future use)
- Performance improvements
- Latest async features

### Consequences

**Benefits:**
- ✅ Clean, modern syntax
- ✅ Better type checking
- ✅ Faster execution
- ✅ Latest standard library

**Drawbacks:**
- ⚠️ Some users may not have 3.13 yet
- ⚠️ Need to document installation

**Mitigation:**
- Python 3.13 is widely available (released Oct 2024)
- Installation instructions in README
- Target audience is technical users

---

## ADR-007: Local-First Architecture

**Date**: 2026-01-07
**Status**: ✅ Accepted

### Context

Core value: user data ownership and privacy.

### Decision

All data lives locally on user's machine:
- No cloud storage dependencies
- No external services except LLM APIs
- Fully functional offline (except LLM calls)
- User owns and controls all data

### Consequences

**Benefits:**
- ✅ Complete data ownership
- ✅ Privacy by default
- ✅ Works without internet (mostly)
- ✅ No subscription costs for storage
- ✅ Easy backup and migration

**Drawbacks:**
- ⚠️ No sync across devices (yet)
- ⚠️ User responsible for backups
- ⚠️ No collaborative features

**Future Considerations:**
- Optional end-to-end encrypted cloud sync
- But always local-first, cloud as backup

---

## ADR-008: Things 3 Integration via Direct AppleScript

**Date**: 2026-01-20
**Status**: ⚠️ Superseded by SQLite approach (2026-03-12)

### Context

Jarvis needs access to the user's task list from Things 3 to provide context-aware assistance. The integration needs to:
- Automatically sync tasks on startup (Phase A: read-only context)
- Support localized Things 3 installations (German, French, Spanish, Italian, English)
- Lay groundwork for future interactive task management (Phase B: write operations)

Initial plan was to use [mcp-server-things3](https://github.com/jonagill/mcp-server-things3) directly. However, Things 3 localizes internal list names based on system language (e.g., "Inbox" → "Eingang" in German), and the MCP server uses hardcoded English list names, causing it to fail on non-English installations.

### Decision

**Phase A (Current)**: Use direct AppleScript with automatic language detection
- Implement `task_sync.py` module (~520 lines) with AppleScript interface
- Auto-detect Things 3 language by querying list names on first run
- Sync tasks to `data/context/tasks.md` on startup
- Cache results for 5 minutes to avoid repeated queries
- Preserve `MCPThings3Client` class structure for Phase B compatibility

**Phase B (Future - Phase 5)**: Migrate to mcp-server-things3 for interactive features
- Add, complete, update, and search tasks
- Wait for upstream MCP server to add localization support OR
- Implement localization wrapper on our side
- Use existing MCP infrastructure already planned

### Alternatives Considered

1. **Use mcp-server-things3 directly (Phase A)**
   - ✅ Clean MCP integration
   - ✅ Maintained upstream
   - ❌ **Fails on non-English systems** (hardcoded "Inbox", "Today", etc.)
   - ❌ Not suitable for read-only sync

2. **Build full MCP wrapper with localization**
   - ✅ Would work for all languages
   - ❌ Premature for Phase A (read-only)
   - ❌ Complex for simple task sync
   - ⚠️ Better suited for Phase B (interactive features)

3. **Use Things URL scheme**
   - ✅ Official supported interface
   - ❌ Limited to creating/showing tasks
   - ❌ Cannot read task data
   - ❌ Not suitable for context sync

4. **Direct AppleScript (chosen for Phase A)**
   - ✅ Works with all localized Things 3 installations
   - ✅ Can auto-detect language
   - ✅ Full read access to task database
   - ✅ Matches Phase A scope (read-only)
   - ⚠️ macOS-only (acceptable for personal tool)
   - ⚠️ Fragile if Things 3 changes AppleScript API

### Implementation Details

**Language Detection:**
```applescript
tell application "Things3"
    set listNames to name of every list
end tell
```
Maps detected names to canonical keys (inbox, today, anytime, upcoming, etc.)

**Task Fetching:**
```applescript
tell application "Things3"
    set todayTasks to to dos of list "Today"
    -- (or localized equivalent: "Heute", "Aujourd'hui", etc.)
end tell
```

**Supported Languages:**
- English: Inbox, Today, Anytime, Upcoming, Someday, Logbook
- German: Eingang, Heute, Irgendwann, Bevorstehend, Irgendwann, Logbuch
- French: Boîte de réception, Aujourd'hui, À un moment donné, À venir, Un jour, Journal
- Spanish: Bandeja de entrada, Hoy, En cualquier momento, Próximos, Algún día, Registro
- Italian: Casella in arrivo, Oggi, In qualsiasi momento, Prossimi, Un giorno, Registro

### Consequences

**Benefits:**
- ✅ Works on all localized Things 3 installations
- ✅ Automatic language detection (no user configuration)
- ✅ Simple, focused implementation for Phase A
- ✅ MCP architecture preserved for Phase B
- ✅ Clear separation: AppleScript for reads, MCP for writes
- ✅ Fast startup sync with caching

**Drawbacks:**
- ⚠️ macOS-only (by design - Things 3 is macOS/iOS only)
- ⚠️ Two different interfaces for read/write (Phase A/B)
- ⚠️ AppleScript fragility (could break with Things updates)
- ⚠️ Requires Things 3 running in background

**Mitigation:**
- AppleScript is official Things 3 API (stable)
- Error handling with graceful degradation (CLI works without Tasks)
- Can switch to MCP server for all operations in Phase B once localization solved
- Cache prevents performance impact from repeated queries

### Testing

Added comprehensive test coverage:
- 26 unit tests: Language detection, AppleScript generation, task parsing
- 8 integration tests: End-to-end task sync with mocked AppleScript
- Covers all 5 supported languages
- Tests cache behavior and error handling

### Future Migration (Phase B)

When implementing interactive task management:
1. **If MCP server adds localization**: Switch entirely to MCP
2. **If not**: Wrap MCP calls with language translation layer
3. Continue using direct AppleScript as fallback

### Related ADRs
- Complements: ADR-001 (provider flexibility philosophy)
- Relates to: Phase 5 roadmap (Agent Capabilities)

**Current Status**: Phase A implemented and tested. Phase B planned for Phase 5.

### Update (2026-03-12)

This ADR has been **superseded** by a SQLite-based approach using `things.py`.

**Why the change:**
- AppleScript required Things 3 to launch, causing ~5s timeouts on first sync
- Language detection was fragile — relied on querying localized list names
- `things.py` reads the Things 3 SQLite database directly — no app launch, no localization issues

**What changed:**
- Removed: `detect_things3_language`, `fetch_tasks_applescript_direct`, `MCPThings3Client`, `parse_task_response`
- Added: `area` field on `Task`, rich task data (project, tags, due dates, notes), grouped markdown output (area > project > tasks)
- Removed `asyncio` dependency from task sync, removed `projects_to_include` config key
- Module simplified from ~520 lines to ~290 lines

**What remains relevant:**
- Phase B (MCP for write operations) is still a valid future option, though now simpler since `things.py` already provides full read access without localization concerns

---

## ADR-009: Scalable Monorepo Structure

**Date**: 2026-01-22
**Status**: ✅ Accepted

### Context

The original project structure mixed user data with application code in `personal-context/`:

```
jarvis/
├── personal-context/          # Mixed: user data + source code
│   ├── context/               # User's personal data
│   ├── memory/                # User's conversations
│   └── src/                   # Application code (confusing location)
├── tests/
└── docs/
```

Problems with this structure:
1. **Code/data mixing**: Personal data (`context/`, `memory/`) mixed with application code (`src/`)
2. **No multi-agent support**: No clear structure for adding new agents
3. **No web interface support**: No separation for backend/frontend
4. **Deployment complexity**: Hard to share code without sharing personal data
5. **Scaling concerns**: As features grow (RAG, telemetry, integrations), flat structure becomes unmanageable

### Decision

Adopt a scalable monorepo structure with clear separation of concerns:

```
jarvis/
├── apps/                       # Deployable applications
│   ├── cli/                    # CLI entry point
│   └── web/                    # Web application (Phase 3)
│       ├── backend/            # FastAPI backend
│       └── frontend/           # React frontend
│
├── packages/                   # Shared libraries (reusable across apps)
│   ├── core/                   # Core functionality (LLM, context, memory, pricing)
│   ├── agents/                 # Agent implementations
│   │   ├── base.py             # Base agent class
│   │   └── jarvis/             # Main JARVIS agent
│   ├── integrations/           # External services (Things 3, future: calendar, email)
│   │   └── things3/
│   └── telemetry/              # Metrics, evaluation, monitoring
│
├── data/                       # User data (gitignored where appropriate)
│   ├── context/                # Personal context files
│   └── conversations/          # Session logs
│
├── config/                     # Configuration
│   ├── default.yaml            # Default configuration
│   └── local.yaml              # Local overrides (gitignored)
│
├── tests/                      # Test suite
├── docs/                       # Documentation
└── scripts/                    # Utility scripts
```

### Alternatives Considered

1. **Keep `personal-context/` structure**
   - ✅ No migration effort
   - ❌ Continues mixing code/data
   - ❌ Hard to add web interface
   - ❌ No clear agent structure
   - ❌ Doesn't scale

2. **Separate repositories (monorepo split)**
   - ✅ Complete isolation
   - ❌ Over-engineering for single-developer project
   - ❌ Harder to share code between CLI and web
   - ❌ Complex versioning across repos

3. **Flat structure with prefixes**
   - ✅ Simple
   - ❌ No logical grouping
   - ❌ Doesn't support nested modules (agents, integrations)
   - ❌ Import paths become verbose

4. **Monorepo with apps/packages/data (chosen)**
   - ✅ Clear separation of concerns
   - ✅ Multi-agent ready
   - ✅ Web interface ready
   - ✅ Reusable packages across apps
   - ✅ User data isolated and protectable
   - ✅ Follows industry best practices (Turborepo, Nx patterns)

### Implementation

**Migration steps executed:**
1. Created new directory structure
2. Moved `personal-context/src/*.py` → `packages/core/`
3. Moved `personal-context/src/cli.py` → `apps/cli/main.py`
4. Moved `personal-context/src/task_sync.py` → `packages/integrations/things3/`
5. Created `packages/agents/base.py` and `packages/agents/jarvis/agent.py`
6. Created `packages/telemetry/metrics.py` with MetricsTracker
7. Moved `personal-context/context/` → `data/context/`
8. Moved `personal-context/memory/` → `data/conversations/`
9. Updated all imports to use package paths
10. Updated `pyproject.toml` with new package structure
11. Updated tests with backward-compatible imports
12. Created `config/default.yaml` with updated paths

**Import pattern:**
```python
# New package-based imports
from packages.core.llm_client import LLMClient
from packages.core.context_builder import build_system_prompt
from packages.integrations.things3.task_sync import sync_tasks_to_file
from packages.agents.base import BaseAgent
```

**Backward compatibility:**
Tests use try/except pattern to support both old and new import paths during transition:
```python
try:
    from packages.core.llm_client import LLMClient
except ImportError:
    from llm_client import LLMClient
```

### Consequences

**Benefits:**
- ✅ Clear separation: code (`apps/`, `packages/`) vs data (`data/`) vs config (`config/`)
- ✅ Multi-agent ready: `packages/agents/` has clear structure for adding agents
- ✅ Web interface ready: `apps/web/` prepared for FastAPI backend + React frontend
- ✅ Reusable packages: `packages/core/` shared between CLI and web
- ✅ Integration home: `packages/integrations/` for Things 3, calendar, email, etc.
- ✅ Telemetry home: `packages/telemetry/` for metrics, evaluation, RAG
- ✅ Data protection: `data/` can be gitignored and backed up separately
- ✅ Industry standard: Follows monorepo patterns used by large-scale projects
- ✅ All 149 tests passing with updated imports

**Drawbacks:**
- ⚠️ Migration required (one-time effort)
- ⚠️ Longer import paths (`packages.core.llm_client` vs `llm_client`)
- ⚠️ Old `personal-context/` folder deprecated (can be removed after verification)

**Mitigation:**
- Migration completed with backward-compatible imports
- Old structure preserved temporarily for safety
- Clear documentation updated (AGENTS.md, architecture.md)
- Tests verify both old and new paths work

### Related ADRs
- Enables: Future ADR on multi-agent orchestration (Phase 5)
- Enables: Future ADR on web interface architecture (Phase 3)
- Relates to: ADR-007 (Local-first architecture - data still local)
- Relates to: ADR-002 (Markdown context files - preserved in data/context/)

**Current Status**: Migration complete. Old `personal-context/` folder can be removed after user verification.

---

## ADR-010: Future-Proof Conversation Schema (v1.0.0)

**Date**: 2026-02-06
**Status**: ✅ Accepted

### Context

The conversation JSON schema (`data/conversations/*.json`) had drifted through ~3 informal versions (no metrics, metrics without latency, metrics with latency) with no way to distinguish them. The schema lacked conversation identity, topic classification, model info, agent config, context snapshots, extensible metadata, and typed content blocks. Every new feature (topics, tool use, multi-modal, feedback, error tracking) would require a structural change.

### Decision

Redesign the conversation schema once with extensibility primitives so that no future feature ever requires a structural change:

1. **Schema versioning** (`schema_version: "1.0.0"`) — readers branch on major version; minor adds optional fields only
2. **Conversation identity** — unique `id` (`conv_{YYYYMMDD}_{HHMMSS}_{6hex}`), `title`, `topic`, `tags`
3. **Model configuration** — `model.id`, `model.provider`, `model.parameters` (open object)
4. **Agent / persona tracking** — `agent.name`, `agent.system_prompt_hash`, `agent.tools`
5. **Context snapshot** — `context.files_loaded` with hashes, `context.system_prompt_prefix`
6. **Environment info** — `environment.client`, `environment.platform`, `environment.python_version`
7. **Typed content blocks** — `content` as array of `{type, ...}` objects instead of plain strings. Supports `text`, `tool_use`, `tool_result`, `thinking`, `image`, `audio`, `file`, `code` — new types added without schema changes
8. **Message identity** — sequential `id` (`msg_001`), `parent_id` for branching, `status`, `error`, `stop_reason`
9. **Extended usage** — `cache_read_tokens`, `cache_write_tokens`, `thinking_tokens`, `cost_usd`
10. **`metadata: {}` at every level** — escape hatch for unforeseen data at conversation, metrics, message, and usage levels
11. **Session feedback** — nullable `feedback` with `overall_rating`, `helpful`, `notes`
12. **Read-time migration** — `migrate_conversation()` normalizes any old format to v1.0.0 when loaded; existing files never modified on disk

### Alternatives Considered

1. **Incremental patching of existing schema**
   - ✅ Smaller change
   - ❌ Continues drift without versioning
   - ❌ No extensibility story

2. **Database-backed storage (SQLite)**
   - ✅ Query capabilities
   - ❌ Violates local-first / human-readable principle
   - ❌ Much larger scope change

3. **One-time schema redesign with extensibility primitives (chosen)**
   - ✅ Future features require zero structural changes
   - ✅ Backward-compatible read-time migration
   - ✅ Preserves JSON / human-readable format

### Consequences

**Benefits:**
- ✅ Schema versioning prevents silent drift
- ✅ Typed content blocks support tool use, multi-modal, thinking without schema changes
- ✅ `metadata: {}` escape hatches at every level for unforeseen data
- ✅ Read-time migration means zero data loss, no batch conversion needed
- ✅ Conversation identity enables cross-system referencing
- ✅ Environment + model + agent info enables reproducibility

**Drawbacks:**
- ⚠️ Larger JSON files (more fields, even when null)
- ⚠️ Existing tools reading raw JSON need updating

**Mitigation:**
- Null fields compress well; file size increase is minimal
- `ConversationLogger.load()` provides migration-aware reading

### Impact

- `packages/core/memory.py`: Major rewrite — new schema, content blocks, migration
- `apps/cli/main.py`: Constructs model, agent, context, environment configs
- `tests/unit/test_memory.py`: Expanded from 15 to 52 tests
- `tests/integration/test_full_conversation_flow.py`: 2 new schema verification tests

### Related ADRs
- Supersedes: ADR-004 (JSON for Conversation Logs — format updated, decision still valid)
- Relates to: ADR-005 (Start Without Database — filesystem format improved)

**Current Status**: Implemented and tested.

---

## ADR-011: ChatGPT Import Strategy

**Date**: 2026-02-07
**Status**: ✅ Accepted

### Context

147 ChatGPT conversations (March 2023 - February 2026, 13.8 MB) need to be migrated to Jarvis to support vendor independence. Conversations are exported as a single `conversations.json` file using ChatGPT's data export feature. The export uses a tree-structured message mapping (supporting conversation branching in ChatGPT's UI) with various content types (text, multimodal, code, thoughts, browsing results, etc.).

### Decision

Implement a bulk import with CLI filters rather than a per-conversation selection UI:

1. **Reusable conversion module** (`packages/core/importers/chatgpt.py`) — pure conversion logic in an extensible `importers/` subpackage
2. **Thin CLI script** (`scripts/import_chatgpt.py`) — `--dry-run`, `--date-from/to`, `--model`, `--include-archived` filters
3. **Same target directory** (`data/conversations/YYYY/`) — imported files interleave with native Jarvis conversations in year-based subdirectories, distinguished by tags and metadata
4. **Deterministic IDs** — `conv_id` derived from SHA-256 of ChatGPT UUID, enabling idempotent re-imports
5. **Idempotent skip** — existing imports detected by `chatgpt_id` in metadata, not by filename

### Alternatives Considered

1. **Per-conversation selection UI**
   - ✅ Fine-grained control
   - ❌ Over-engineering for a one-time 147-conversation import
   - ❌ `data/conversations/YYYY/` is gitignored, so deleting unwanted files is trivial

2. **Separate `data/imported/` directory**
   - ✅ Clear separation
   - ❌ Breaks existing glob/load patterns in `ConversationLogger`
   - ❌ Tags and metadata already distinguish origin

3. **Database-backed import tracking**
   - ✅ Efficient skip-existing checks
   - ❌ Adds database dependency for a one-time operation
   - ❌ Scanning existing JSON files is fast enough for <1000 conversations

### Consequences

**Benefits:**
- ✅ Vendor independence — conversations no longer locked in ChatGPT
- ✅ Extensible `importers/` subpackage for future providers (Claude, Gemini, etc.)
- ✅ Idempotent — safe to re-run without duplicates
- ✅ All content types preserved with metadata markers
- ✅ Imported files work with existing `ConversationLogger.load()`

**Drawbacks:**
- ⚠️ Images stored as `[Image not available]` placeholders (ChatGPT export doesn't include image data)
- ⚠️ No usage/cost data (ChatGPT export doesn't include token counts)
- ⚠️ Tree linearization loses branching information (only follows `current_node` path)

**Mitigation:**
- Image metadata preserved for potential future re-fetch
- Empty metrics clearly indicate imported conversations
- Primary conversation path is the most meaningful one

### Related ADRs
- Builds on: ADR-010 (Conversation Schema v1.0.0 — target format for imports)
- Relates to: ADR-004 (JSON for Conversation Logs — same format, same directory)
- Relates to: ADR-007 (Local-first — imported data stays local)

**Current Status**: Implemented and tested.

---

## ADR-012: Selective Context Loading via Frontmatter

**Date**: 2026-02-08
**Status**: ✅ Accepted

### Context

All context files (~11K tokens: ~6.5K core + ~4.5K projects) are loaded into every system prompt regardless of conversation topic. At 4 project files this is manageable (~5.5% of the 200K context window), but as projects grow to 10-20, blindly loading everything wastes tokens and money.

The question arose: should context files go into future conversation RAG infrastructure? Analysis showed context files and conversations need different strategies:

- **Context files**: Small volume (10-20 files), slow-changing, curated — RAG overhead (embedding, indexing, retrieval) adds complexity without proportional benefit
- **Conversations**: Large volume (hundreds → thousands), fast-changing, unstructured — good RAG candidate

### Decision

Use **annotated selective loading** via YAML frontmatter on project files instead of RAG:

```yaml
---
active: true
topics: [python, ai-engineering]
summary: "One-line project description"
---
```

- **`active`** (bool): Controls full content loading. Files without frontmatter default to `true`.
- **`topics`** (list[str]): Keywords for future topic-based auto-activation. Stored but not used yet.
- **`summary`** (str): One-line description shown in the project index.

Core identity files (personal, professional, preferences, current_focus, tasks) stay always-loaded — they're small and define who the user is.

**Project index**: A new section (~100 tokens) lists all projects so the LLM knows they exist, even when inactive projects are not fully loaded.

### Alternatives Considered

1. **RAG for context files**
   - ✅ Unified infrastructure with conversation RAG
   - ❌ Over-engineering for 10-20 small, curated files
   - ❌ Embedding/retrieval overhead without proportional benefit
   - ❌ Loses deterministic control over what's loaded

2. **Topic-based auto-activation** (keyword matching or embeddings)
   - ✅ Automatic, no manual toggling
   - ⚠️ More complex, potential for false positives/negatives
   - ⚠️ Deferred to future extension — `topics` field stored for this purpose

3. **Manual frontmatter toggle (chosen)**
   - ✅ Simple, predictable, zero-overhead
   - ✅ User controls exactly what's loaded
   - ✅ `topics` field enables future auto-activation without schema change
   - ⚠️ Requires manual toggle when switching between projects

### Consequences

**Benefits:**
- ✅ Token savings: inactive projects contribute ~100 tokens (summary) instead of ~1-4K tokens each
- ✅ Backwards compatible: files without frontmatter default to active
- ✅ No new dependencies (uses PyYAML already in dependency tree)
- ✅ Project index keeps LLM aware of all projects
- ✅ `topics` field provides extensibility for future auto-activation

**Drawbacks:**
- ⚠️ Manual toggle required (user must edit frontmatter)
- ⚠️ No automatic topic detection (deferred)

**Mitigation:**
- Manual toggling is rare (project relevance changes slowly)
- Future topic-based auto-activation can use stored `topics` field

### Impact

- `packages/core/context_builder.py`: Added `parse_frontmatter()`, modified `build_system_prompt()` for tiered loading + project index
- `apps/cli/main.py`: Context snapshot tracks `active` and `frontmatter` per project file
- `data/context/projects/*.md`: All 4 project files annotated with frontmatter
- `tests/unit/test_context_builder.py`: 19 new tests (8 frontmatter, 5 filtering, 6 project index)

### Related ADRs
- Extends: ADR-002 (Markdown for Context Files — adds optional frontmatter)
- Relates to: ADR-005 (Start Without Database — context files stay filesystem-based, RAG reserved for conversations)

**Current Status**: Implemented and tested. Future extension: topic-based auto-activation.

---

## ADR-013: Obsidian Vault Integration Architecture

**Date**: 2026-02-09
**Status**: ✅ Accepted

### Context

JARVIS needs to read from and write to an Obsidian vault for daily note summaries and future note management. Writes must be safe (diff + confirmation), the design must be GUI-ready, and vault access must be restricted to configured directories.

### Decision

Five focused modules under `packages/integrations/obsidian/`:
1. `vault.py` — Single enforcement point for all vault I/O with path validation
2. `callout.py` — Pure string operations for `> [!JARVIS]` callout blocks (no I/O)
3. `diff.py` — UI-agnostic diff computation using stdlib `difflib`
4. `writer.py` — Write orchestration with `ConfirmationHandler` ABC
5. `prompts.py` — On-demand prompt loading from `data/prompts/obsidian/`

GUI-readiness achieved through the `ConfirmationHandler` abstract base class. CLI implements `CLIConfirmationHandler`; future web/GUI would implement their own handler.

### Alternatives Considered

1. **Single monolithic module**
   - ✅ Simpler file structure
   - ❌ Mixes I/O, parsing, and UI concerns
   - ❌ Hard to test callout parsing in isolation

2. **Function-calling / tool-based approach**
   - ✅ Automatic invocation by LLM
   - ❌ JARVIS doesn't have function calling yet
   - ❌ Less explicit user control
   - ⚠️ Easy to convert later when function calling arrives

3. **Five focused modules (chosen)**
   - ✅ Clean separation: I/O, parsing, diffing, confirmation, prompts
   - ✅ Callout module is pure (no I/O), highly testable
   - ✅ GUI-ready via ConfirmationHandler ABC
   - ✅ No new dependencies (stdlib only)

### Consequences

**Benefits:**
- ✅ All vault I/O through single `vault.py` module with path validation
- ✅ Symlink/traversal attacks blocked by `Path.resolve()`
- ✅ Every write shows a diff and requires explicit confirmation
- ✅ GUI can swap in a different `ConfirmationHandler` without touching integration code
- ✅ 83 tests including security boundary tests

**Drawbacks:**
- ⚠️ Five modules for a focused feature (more files than a monolithic approach)
- ⚠️ `/daily-summary` requires manual command (no automatic triggers)

**Mitigation:**
- Module boundaries match responsibility boundaries, keeping each module small and testable
- Manual command is intentional: user controls when summaries are generated

### Impact

- `packages/integrations/obsidian/`: 5 new modules + `__init__.py`
- `data/prompts/obsidian/`: 2 prompt files (daily_note_entry.md, general_writing.md)
- `config/default.yaml`: New `obsidian` section (disabled by default)
- `apps/cli/main.py`: `/daily-summary` command handler (~30 lines)
- `tests/conftest.py`: 3 new fixtures (temp_vault, sample_vault_config, daily_note_with_callout)

### Related ADRs
- Follows pattern of: ADR-008 (Things 3 Integration — similar integration structure)
- Relates to: ADR-009 (Scalable Monorepo — new package under `packages/integrations/`)

---

## Template for Future ADRs

```markdown
## ADR-XXX: [Title]

**Date**: YYYY-MM-DD
**Status**: 🟡 Proposed | ✅ Accepted | ⚠️ Deprecated | 🔴 Superseded

### Context
What's the situation and problem?

### Decision
What are we doing?

### Alternatives Considered
1. Option A
   - ✅ Benefits
   - ❌ Drawbacks

2. Option B
   - ✅ Benefits
   - ❌ Drawbacks

### Consequences

**Benefits:**
- ✅ Positive impact 1
- ✅ Positive impact 2

**Drawbacks:**
- ⚠️ Risk/cost 1
- ❌ Significant drawback

**Mitigation:**
How we address the drawbacks.

### Related ADRs
- Supersedes: ADR-XXX
- Relates to: ADR-YYY
```

---

## ADR-014: Agent Framework — Convention-Based Discovery

**Date**: 2026-02-13
**Status**: Accepted

### Context

JARVIS had a `BaseAgent` ABC and `JarvisAgent` class, but neither was used — the CLI called `LLMClient` directly. To support specialized agents (Writing, Research, Clarity) with minimal friction, we needed to wire the agent layer into the CLI and establish conventions for adding new agents.

### Decision

Convention-based agent framework with filesystem discovery:

1. **Each agent** lives in `packages/agents/<name>/` with `agent.py`, `prompts/system.md`, and an `__init__.py` exporting `AGENT_META`.
2. **Registry** (`registry.py`) scans agent directories at startup, builds a command-to-agent lookup table.
3. **Routing**: Slash commands first (zero LLM overhead), LLM-based auto-routing deferred to Phase C.
4. **StreamHandler** extracted from `main.py` to `packages/core/stream_handler.py` — shared by all agents.
5. **History management**: `ConversationLogger` remains the source of truth; agents receive `messages_override` to avoid duplicate state.
6. **Standalone mode**: `--agent <name>` CLI flag bypasses JARVIS and runs a specialist directly.

### Alternatives Considered

1. **Config-based agent registration** (YAML listing)
   - Requires updating config every time an agent is added
   - More steps = more friction

2. **Decorator-based registration** (`@register_agent`)
   - Requires importing all agent modules at startup
   - Harder to reason about load order

3. **Plugin system** (entry points / setuptools)
   - Over-engineered for a single-repo project
   - Adds packaging complexity

### Consequences

**Benefits:**
- Adding an agent = drop a folder with `agent.py` + `prompts/system.md`, zero config changes
- Prompts live next to agent code (self-contained, portable)
- Slash commands work today with no LLM overhead
- Clean separation: StreamHandler shared, agents pluggable

**Drawbacks:**
- Filesystem scan on startup (negligible for < 20 agents)
- Agent prompts not in the centralized `data/prompts/` location

### Related ADRs
- Extends: ADR-009 (Scalable Monorepo Structure)

---

---

## ADR-015: Tool Calling — Non-Streaming Intermediate Calls + Streaming Final Answer

**Date**: 2026-02-27
**Status**: Accepted

### Context

JARVIS needed the ability to fetch and read web content (articles, docs, links) on demand. LiteLLM already supports function calling; the missing pieces were a tool execution layer and agentic loop wiring. The key design question: where to put the agentic loop and whether to use streaming for tool-calling turns.

### Decision

1. **Non-streaming for tool calls**: Intermediate LLM calls (those that produce `finish_reason == "tool_calls"`) use `LLMClient.complete()` (non-streaming). Only the final answer is streamed. This avoids complex delta-accumulation logic for detecting tool call boundaries in a stream.
2. **Agentic loop in `StreamHandler`**: The loop lives in `stream_handler.py` (`_run_agentic_loop()`) rather than in individual agents or the CLI. All agents get tool calling "for free" without changing their `run()` signature.
3. **`ToolRegistry` passed at call time**: Agents build a `ToolRegistry` in `__init__` from `AgentConfig.tools`; `BaseAgent.run()` passes it to `stream_handler.stream(tool_registry=...)`. No global registry.
4. **Errors returned as strings**: All tool failures (network, HTTP, exception) are returned as error strings inside tool result messages — never raised — so the LLM can reason about and report them gracefully.
5. **`httpx` + `trafilatura`** for web fetch: `trafilatura` extracts clean article text; raw HTML fallback used when extraction yields nothing. 50KB cap with truncation notice.
6. **Max 5 iterations** per agentic loop to prevent runaway tool call chains.

### Alternatives Considered

1. **Streaming tool call detection** (parse `delta.tool_calls` chunks)
   - More complex, error-prone across providers
   - No user-visible benefit (tool call turns are fast, not streamed to user anyway)

2. **CLI-level agentic loop** (in `main.py`)
   - Duplicated across CLI and `--agent` mode
   - Tool calling becomes CLI-specific, breaking agent reuse

3. **Global tool registry** (singleton)
   - Harder to test, implicit coupling
   - Per-agent registries allow different tool sets per agent

4. **Playwright for JS pages** (deferred)
   - Not needed for the immediate use case (articles, docs)
   - Added complexity; deferred to a future phase

### Consequences

**Benefits:**
- Backward compatible: `tool_registry=None` (default) → existing code path unchanged
- Clean separation: tool definition, execution, and looping are independent modules
- Agents declare tools declaratively in `AgentConfig.tools`; no imperative wiring
- All tool errors safe to show to the LLM and user

**Drawbacks:**
- Non-streaming intermediate calls add one round-trip latency per tool use
- `_intermediate_usage` on `StreamHandler` is instance state (not thread-safe for concurrent use)

### Related ADRs
- Extends: ADR-014 (Agent Framework)

---

---

## ADR-016: Agentic Loop — Eliminate Redundant "Stop Check" Call

**Date**: 2026-02-27
**Status**: Accepted

### Context

After shipping ADR-015's agentic loop, a cost investigation revealed that a tool-use turn was making **3 API calls** instead of the expected 2:

1. `complete()` → `finish_reason == "tool_calls"` → execute tool
2. `complete()` → `finish_reason == "stop"` ← **redundant: result immediately discarded**
3. `chat_stream()` → final answer (regenerates the same output as call #2)

Call #2 was also double-counting its usage: the response was appended to `_intermediate_usage`, and then `chat_stream()` counted the same input/output tokens again. For a typical Substack article fetch this produced ~23k reported tokens (~$0.09) instead of ~16k (~$0.05).

### Decision

Two minimal changes to `_run_agentic_loop()`:

1. **Move usage accumulation after the `finish_reason` check**: Only accumulate for `"tool_calls"` responses. When the model returns `"stop"`, its usage is covered by the subsequent `chat_stream()` call — don't add it to `_intermediate_usage` too.

2. **`break` immediately after tool execution**: After executing tool calls and appending results to messages, break out of the loop. This eliminates call #2 entirely; `chat_stream()` in `_stream_simple()` handles the final answer directly.

Corrected flow for a single tool-use turn:
```
complete([system, user], tools)    → "tool_calls" → accumulate ✓ → execute → break
chat_stream([..., tool_result])    → stream final answer → streaming_usage

Total = tool_calls_usage + streaming_usage  ← correct, no double-counting
```

### Alternatives Considered

1. **Skip the agentic loop for non-tool queries** (streaming tool call detection)
   - Would eliminate the `complete()` call entirely for queries that don't use tools
   - Requires parsing `delta.tool_calls` chunks — complex, deferred (noted as known remaining limitation)

2. **Return the "stop" content directly** (skip `chat_stream()` when `finish_reason == "stop"`)
   - Would save the streaming call but lose progressive rendering for users
   - The streaming UX is a core product requirement

### Consequences

**Benefits:**
- Eliminates one billable API call per tool-use turn (~33% reduction in call count)
- Fixes token double-counting — displayed usage now matches actual billing
- Simpler loop logic: no need for a second `complete()` just to detect "stop"

**Drawbacks:**
- Multi-step sequential tool use (tool → inspect result → call another tool) now requires the model to plan ahead and call multiple tools in a single turn. Acceptable for the current single-step `fetch_url` use case.

### Known Remaining Limitation

JARVIS always has a non-empty `ToolRegistry` (contains `FETCH_URL_TOOL`), so `_run_agentic_loop()` is always entered, making one `complete()` call even for queries that don't use URL fetching. After the fix, the "stop" call's usage is no longer double-counted, but the unnecessary call still happens (~$0.002 overhead per query). Fixing this properly requires streaming tool-call detection — deferred to a future phase.

### Related ADRs
- Fixes: ADR-015 (Tool Calling — Non-Streaming Intermediate Calls)

---

## ADR-024: Conversation Recall via ChromaDB + LiteLLM Embeddings (RAG)

**Date**: 2026-02-27
**Status**: ✅ Accepted — conversation part superseded 2026-10-06 (HUB-02): Cortex indexes and searches conversations (`search_conversations` via the shared MCP server, one index); JARVIS's `ConversationIndexer`, `ConversationSearcher` and `recall_conversations` were removed. The ChromaDB + LiteLLM approach still holds for outcomes and cards.

### Context

Jarvis stores every session as a JSON file in `data/conversations/` (153+ files). When the user asks "what did we discuss this week?" or "remind me what we decided about X", the assistant has no access to any prior session. All historical context is lost.

### Decision

Add a `recall_conversations` tool backed by **ChromaDB** (local persistent vector store) and **LiteLLM embeddings** (via the existing OpenRouter key) that plugs into the agentic loop introduced in ADR-015.

**Architecture:**

1. At startup, `ConversationIndexer` recursively scans `data/conversations/YYYY/*.json`, skips already-indexed conv_ids, embeds new message-pair chunks, and upserts them into ChromaDB's `"conversations"` collection.
2. At runtime, the LLM can call `recall_conversations(query, date_from?, date_to?)`. `ConversationSearcher` embeds the query, does a cosine similarity lookup in ChromaDB, and returns formatted snippets back to the LLM.

**Chunking strategy — message pairs:**

Each chunk is a consecutive user + assistant exchange:

```
User: <user turn text>
Assistant: <assistant turn text>
```

This preserves the full conversational context — the question and its answer together — which is more semantically meaningful than indexing individual messages.

**Key implementation details:**
- `chromadb>=0.6.0` in optional `[rag]` dependency group (not installed by default)
- Embedding model: `openrouter/openai/text-embedding-3-small` (cheap, fast, good quality)
- LiteLLM routes to OpenRouter using the existing `OPENROUTER_API_KEY`
- ChromaDB persisted at `data/rag/chroma/` (gitignored)
- `rag.enabled: false` in `default.yaml` — user opts in via `local.yaml`
- Startup indexing is incremental: already-indexed conv_ids are skipped

### Alternatives Considered

1. **Full-text keyword search (grep over JSON)**
   - ✅ Zero dependencies, works offline
   - ❌ No semantic understanding — misses synonyms, paraphrases
   - ❌ 'What did we talk about this week?' requires date-sorted grep, not semantic matching
   - ❌ Doesn't scale gracefully with 1,000+ conversations

2. **In-context window stuffing** (inject recent conversations into system prompt)
   - ✅ Simple, no new dependencies
   - ❌ Context window limits: even at 200K tokens, 153 full conversations don't fit
   - ❌ Noisy: injects irrelevant conversations alongside relevant ones
   - ❌ Quadratic cost growth as conversation count grows

3. **SQLite FTS (full-text search)**
   - ✅ Local, fast, no API calls for indexing
   - ❌ Keyword-only, no semantic search
   - ❌ Adds an FTS schema maintenance burden

4. **Local embeddings (sentence-transformers)**
   - ✅ Fully offline, no embedding API cost
   - ❌ Requires ~100-500MB model download
   - ❌ PyTorch dependency is heavy and platform-specific
   - ⚠️ Can be added later as a config option if offline use becomes a priority

### Consequences

**Benefits:**
- ✅ Semantic recall: 'what did we discuss about the digital twin?' finds relevant sessions even if exact words differ
- ✅ Incremental: startup overhead is proportional to *new* conversations only
- ✅ Optional: disabled by default; no impact on users who don't enable it
- ✅ Reuses existing OpenRouter API key — no new credentials
- ✅ `data/rag/chroma/` is gitignored — no accidental commit of indexed personal data

**Drawbacks:**
- ⚠️ Requires `uv add chromadb` and `rag.enabled: true` — not zero-config
- ⚠️ Embedding API calls cost money (text-embedding-3-small: ~$0.02/1M tokens — minimal for personal use)
- ⚠️ Embedding provider dependency: if OpenRouter changes its embeddings API, the model string needs updating

**Mitigation:**
- Opt-in design keeps the default path clean
- Local embedding support is a future option via config (`embedding_model: 'ollama/...'`)

### Related
- Extends: ADR-015 (Tool Calling — tools are the runtime hook for recall)
- Extends: ADR-003 (LiteLLM — reused for embedding() calls)

---

## ADR-017: Skills — SKILL.md-First, Vendor-Portable Design

**Date**: 2026-03-01
**Status**: Accepted

### Context

Phase 5A calls for task-specific skills (distinct from general-purpose agents). The initial plan mirrored the agent pattern: Python-class-centric modules with `SKILL_META` in `__init__.py`, a required `skill.py`, and a `prompt.md` for the prompt template. This would tightly couple skill definitions to the JARVIS Python runtime — you couldn't take a JARVIS skill and use it with Claude, ChatGPT, or hand it to a colleague.

Meanwhile, Claude's SKILL.md format proves that markdown-first, YAML-frontmatter-driven skill definitions work in production.

### Decision

Make SKILL.md the primary artifact, not Python code:

1. **SKILL.md is the portable capability spec.** YAML frontmatter has exactly two fields — `name` and `description` — matching Claude's specification. The markdown body serves as both documentation and system prompt.
2. **Filesystem-based discovery.** Registry scans `packages/skills/*/SKILL.md` instead of importing Python modules. No `__init__.py` or `SKILL_META` dict needed.
3. **Two modes.** Mode 1: SKILL.md only (zero Python, simple skills). Mode 2: SKILL.md + optional `skill.py` with `SKILL_CONFIG` dict for tools, model, temperature, command overrides.
4. **No JARVIS-specific frontmatter.** Execution config lives in `skill.py`, not frontmatter. This keeps SKILL.md vendor-neutral.
5. **Command derived from name.** `content-evaluator` → `/content-evaluator`. Override via `SKILL_CONFIG["command"]` if needed.

### Alternatives Considered

1. **Mirror agent pattern** (Python-import-based, `SKILL_META` dict)
   - ✅ Consistent with agent conventions
   - ❌ Not portable — useless outside JARVIS runtime
   - ❌ Requires Python code for every skill, even simple ones

2. **Extended frontmatter** (add `command`, `tools`, `version` to YAML)
   - ✅ All metadata in one place
   - ❌ Breaks compatibility with Claude's native SKILL.md format
   - ❌ Mixes capability spec with execution config

3. **JSON/YAML skill definitions** (structured config files)
   - ✅ Machine-parseable
   - ❌ Not human-readable as prompts
   - ❌ Not compatible with any existing LLM skill format

### Consequences

**Benefits:**
- Drop a SKILL.md into Claude's `.claude/skills/` — works without modification
- Paste the markdown body into ChatGPT Custom GPT instructions — works directly
- Adding a simple skill = create a folder with one markdown file, zero Python
- Separates portable spec (what) from JARVIS-specific execution (how)

**Drawbacks:**
- Two places to look for skill config (SKILL.md + skill.py) in Mode 2
- Dynamic import of `skill.py` modules adds a code path to maintain

### Related
- Extends: ADR-014 (Agent Framework — convention-based discovery)
- Extends: ADR-009 (Scalable Monorepo Structure)

---

## ADR-018: Pip Decks Integration — Deck-Skills + RAG + TacticsAgent

**Date**: 2026-03-03
**Status**: Accepted

### Context

Pip Decks (Storyteller Tactics, Workshop Tactics, Idea Tactics — 200+ cards total) are structured reference content ideal for RAG. Primary use cases are multi-turn: iterating on narratives, developing pitches, refining business ideas. Card content is proprietary and lives in a private repository, symlinked via `link_skills.sh`.

### Decision

Three-layer architecture:

1. **Each deck = a skill** (private repo, symlinked). `SKILL.md` for deck-specific coaching personality, `skill.py` with `retrieve_cards` tool, `deck.yaml` for card index metadata, `resources/cards/*.md` for individual card content.
2. **TacticsAgent = cross-deck orchestrator** (main repo). A `BaseAgent` subclass that uses `search_tactics` RAG tool to find cards across all decks and coach users through multi-turn sessions.
3. **CardIndexer + CardSearcher** (main repo). Separate ChromaDB collection (`"pip_deck_cards"`), auto-discovers deck-skills by `deck.yaml` presence, embeds full card markdown.

### Key Tradeoff

Deck-skills include a `skill.py` (JARVIS-specific) rather than being pure markdown (portable). Chose depth over portability: standalone mode with `retrieve_cards` tool provides richer card retrieval than a plain SKILL.md prompt could offer.

### Alternatives Considered

1. **Cards as context files** (data/context/)
   - ❌ No semantic search — all cards in prompt = token bloat
   - ❌ Can't scale to 200+ cards

2. **Cards embedded in SKILL.md body**
   - ❌ Single-deck only, no cross-deck search
   - ❌ Context window limits at ~50 cards

3. **Agent-to-skill delegation** for cross-deck queries
   - ✅ Leverages deck-specific coaching personality
   - ❌ Adds complexity and LLM API cost per delegation
   - ⏳ Deferred to separate branch (`feat/agent-skill-delegation`)

### Consequences

**Benefits:**
- Deck-skills auto-discovered — adding a new deck = copy template + add content + run `link_skills.sh`
- RAG search finds relevant cards across 200+ without token bloat
- Multi-turn coaching with conversation context
- Standalone mode (`/storyteller-tactics`) and orchestrated mode (`--agent tactics`) both work

**Drawbacks:**
- Proprietary content requires private repo + symlink workflow
- ChromaDB dependency for card indexing (already required for conversation recall)
- `skill.py` pattern is JARVIS-specific (SKILL.md body remains portable)

### Related
- Extends: ADR-024 (Conversation Recall via ChromaDB + RAG)
- Extends: ADR-017 (Skills — SKILL.md-First Design)
- Extends: ADR-014 (Agent Framework — Convention-Based Discovery)

---

## ADR-019: Writing Agent File Access via Scoped Vault Tools

**Date**: 2026-03-07
**Status**: ✅ Accepted

### Context

The writing agent (`/write`) can help draft and edit text but has no access to the Obsidian vault where blog posts live. Marco must manually copy-paste content between JARVIS and Obsidian. Adding file access tools lets the agent read, create, and edit blog posts directly, with diff-based confirmation before any write.

### Decision

Reuse existing `vault.py` path validation + add tool-level write guards. Factory pattern (`make_blog_tools()`) with closures captures `VaultConfig` and `ConfirmationHandler` — same pattern as `make_conversation_recall_tool()`.

Four tools scoped to the blog directory:
- `list_blog_posts`: List `.md` files (recursive)
- `read_blog_post`: Read file content
- `create_blog_post`: Create new post (optional template prepend)
- `edit_blog_post`: Full-file replacement with diff + reasoning *(changed 2026-09-29: takes a list of `old_text` → `new_text` passage edits instead, so the model outputs only what changes; see changelog)*

Write guards:
1. `validate_path()` enforces `allowed_dirs` from config
2. Template directory is additionally write-guarded at the tool level (`is_relative_to` check)
3. All writes go through `write_note()` which shows a diff and requires y/N confirmation

### Alternatives Considered

1. **General-purpose file tools for all agents**
   - ❌ Too broad — security risk, every agent would need scoping
   - ❌ Deferred to a separate feature

2. **Hardcoded paths in agent**
   - ❌ Not configurable
   - ❌ Breaks for different vault structures

### Consequences

- Writing agent can read/write blog posts without copy-paste
- Scoped, secure pattern reusable for future agent file access
- `extra_tools` injection via existing `_handle_agent_command` mechanism
- Template directory is read-only (protected from accidental edits)

### Related
- Extends: ADR-013 (Obsidian Vault Integration Architecture)
- Extends: ADR-014 (Agent Framework — Convention-Based Discovery)
- Extends: ADR-015 (Tool Calling)

---

## ADR-020: Agent Delegation via Tool Calling

**Date**: 2026-03-07
**Status**: ✅ Accepted

### Context

When a user asks JARVIS to review a blog post, JARVIS improvises a review instead of using the structured 5-lens content-evaluator skill. Two gaps cause this: (1) skills are CLI-only slash commands — agents can't invoke them programmatically, and (2) JARVIS has no mechanism to hand off tasks to specialized agents like the writing agent.

### Decision

**Delegation via tool calling**: JARVIS gets a `delegate_to_agent` tool with an enum constraint listing available agents. When the LLM decides a task is better handled by a specialist, it calls the tool. Post-stream, `main.py` checks `StreamResult.delegate_to` and launches the target agent session with `initial_message` pre-loaded.

**Skills as tools**: Skills can be wrapped as `ToolDefinition` objects via factory functions (e.g., `make_content_evaluator_tool()`). The tool calls `LLMClient.complete()` with the skill's system prompt and temperature — a nested LLM call within the agentic loop.

Key components:
- `DelegationState` dataclass — mutable state set by the delegate tool closure
- `make_delegate_tool()` factory — creates the tool with agent enum constraint
- `JarvisAgent.run()` override — resets state before, reads state after
- `StreamResult.delegate_to` / `delegate_task` — propagates delegation to main.py

### Alternatives Considered

1. **Rule-based routing (keyword matching)**
   - ❌ Brittle — can't handle nuanced or ambiguous requests
   - ❌ Requires maintaining keyword lists

2. **Direct agent invocation in JarvisAgent**
   - ❌ Couples JARVIS to agent instantiation logic
   - ❌ Breaks the clean separation between agents and CLI orchestration

3. **Two-pass classification (separate LLM call to decide routing)**
   - ❌ Extra latency and cost
   - ❌ Tool calling already provides this "classification" for free

### Consequences

- JARVIS delegates content work to the writing agent, which uses `evaluate_content` for structured reviews
- Delegation is LLM-driven (the model decides when to delegate), not rule-based
- Agent sessions from delegation support Ctrl+C to return to JARVIS
- Content-evaluator skill remains usable as a standalone slash command
- Delegated agents receive only `agent_only_tools` (specialist tools), not `extra_tools` (orchestration tools like recall). JARVIS gathers context before delegating; sub-agents don't need orchestration tools.

### Related
- Extends: ADR-014 (Agent Framework — Convention-Based Discovery)
- Extends: ADR-015 (Tool Calling)
- Extends: ADR-017 (Skills — SKILL.md-First Design)

---

## ADR-021: General Filesystem Access Control

**Date**: 2026-03-09
**Status**: ✅ Accepted

### Context

Obsidian vault access used a flat `allowed_dirs` list in `VaultConfig`. This provided coarse-grained path validation but no distinction between read and write access — a directory was either fully allowed or fully blocked. Use cases like "read the entire vault but only write to the blog directory" were impossible to express.

### Decision

Replace `allowed_dirs` with `FilesystemGuard`, a per-path access control layer:

1. **`AccessLevel` enum**: `read`, `write`, `deny` — where `write` implies `read`.
2. **`AccessRule` dataclass**: Pairs a `Path` with an `AccessLevel`.
3. **`FilesystemGuard` class**: Accepts a list of `AccessRule` entries. `check_read(path)` and `check_write(path)` resolve access using **most-specific-path-wins** — the rule whose path is the longest prefix of the target path determines the access level.
4. **`load_filesystem_guard(config)` factory**: Builds a `FilesystemGuard` from YAML config.
5. **`VaultConfig`**: `allowed_dirs` field replaced by `filesystem_guard: FilesystemGuard`.

### Alternatives Considered

1. **Extend `allowed_dirs` with per-entry modes** (e.g., `{"path": "...", "mode": "read"}`)
   - ✅ Backward-compatible shape
   - ❌ No path specificity resolution — ambiguous when paths overlap
   - ❌ Still a flat list with no hierarchy awareness

2. **OS-level ACLs** (delegate to filesystem permissions)
   - ✅ Zero application code
   - ❌ Requires system-level configuration per user
   - ❌ Not portable across macOS/Linux setups
   - ❌ Can't express JARVIS-specific rules (e.g., template dir read-only for agents)

### Consequences

**Benefits:**
- ✅ Whole-vault read access with selective write — enables agents to browse freely while restricting edits to specific directories
- ✅ Most-specific-path-wins is intuitive and predictable
- ✅ Single guard instance shared across all tools — consistent enforcement

**Drawbacks:**
- ⚠️ Breaking change: `allowed_dirs` removed from config and `VaultConfig`
- ⚠️ Existing `local.yaml` configs need migration to the new `filesystem_rules` format

### Related
- Replaces: ADR-019 (Writing Agent File Access — `allowed_dirs` + tool-level guards)
- Extends: ADR-013 (Obsidian Vault Integration Architecture)

---

## ADR-022: Capability Distribution — Orchestrator vs Subagent Tools

**Date**: 2026-03-09
**Status**: ✅ Accepted

### Context

As JARVIS gains integrations (vault, calendar, email), each new capability raises the question: does it belong on JARVIS directly, or on a specialized subagent? Without a clear framework, every integration becomes an ad-hoc decision.

### Decision

Four criteria determine where a capability belongs:

| Criterion | → JARVIS tool | → Subagent tool |
|-----------|--------------|-----------------|
| **Data direction** | Read (information gathering) | Write (content creation) |
| **Judgment required** | Mechanical / deterministic | Creative / voice-aware |
| **Interaction pattern** | One-shot (single tool call) | Multi-turn (refinement loop) |
| **Parallelism benefit** | Safe to parallelize (reads) | Needs sequencing (writes) |

**Core principle:** JARVIS owns general-purpose information retrieval; subagents own domain-specific creative transformation.

A capability meeting ≥3 left-column criteria → JARVIS. One meeting ≥2 right-column criteria → subagent.

**Refinement — downstream intent:** If a read operation only makes sense in the context of a creative task a subagent owns, it belongs with that subagent. Example: `search_tactics` is mechanically a read, but its purpose is always creative synthesis → TacticsAgent, not JARVIS. Contrast: `read_note` has many non-creative uses → general-purpose → JARVIS.

### Applying the Framework

| Capability | Owner | Rationale |
|-----------|-------|-----------|
| `read_note`, `search_notes`, `read_daily_note` | **JARVIS** (Tier 1) | General-purpose reads, mechanical, one-shot |
| `search_tactics` | **TacticsAgent** (agent-only) | Downstream intent is creative synthesis |
| Blog read/write tools | **WritingAgent** (agent-only) | Writing/editing context |
| `/daily-summary` | **CLI command** | LLM-generated write, stays as CLI command |

### Consequences

**Benefits:**
- ✅ JARVIS can answer "what's in my daily note?" without delegation overhead
- ✅ Clear, repeatable framework for future integrations (calendar, email, etc.)
- ✅ Tool count stays manageable: 6 JARVIS tools (well within ~10-tool accuracy threshold)

**Drawbacks:**
- ⚠️ `search_tactics` moved from JARVIS → agent-only; users must delegate or use `/tactics`

### Related
- Extends: ADR-020 (Agent Delegation), ADR-021 (Filesystem Access Control)
- Informs: future calendar/email integration decisions

---

## ADR-023: Runtime Model Switching

**Date**: 2026-03-10
**Status**: ✅ Accepted

### Context

Changing the GenAI model required editing `config/default.yaml` and restarting JARVIS. Users wanted to switch models at startup via a CLI flag and mid-session via a `/model` command. Additionally, supporting direct provider APIs (not just OpenRouter) and named presets (fast/quality/balanced) was desirable.

### Decision

1. **New `model_resolver.py` module** — Resolves preset names or literal model IDs into `ResolvedModel` objects with provider inference.
2. **`LLMClient` refactored** — Accepts `api_keys: dict[str, str]` instead of single `api_key`/`provider`. Provider inferred from model ID prefix. Added `set_model()` for mid-session switching.
3. **Config restructured** — Replaced `openrouter:` section with `models:` section containing `default` and `presets` map. Model IDs use full LiteLLM-routable format with provider prefix.
4. **LiteLLM pricing** — Replaced OpenRouter HTTP pricing call with `litellm.get_model_cost_map()`. Works offline, covers all providers.
5. **`--model` CLI flag** — Overrides config default at startup.
6. **`/model` slash command** — Shows current model + presets; `/model <name>` switches mid-session.

### Alternatives Considered

1. **Keep single provider** — Rejected; provider independence is a core principle.
2. **Separate provider flag** — Rejected; provider is redundant when model ID includes prefix.
3. **Keep OpenRouter HTTP pricing** — Rejected; network dependency, only covers OpenRouter models.

### Consequences

**Benefits:**
- ✅ Switch models without restarting
- ✅ Multi-provider support with zero code changes
- ✅ Offline pricing via LiteLLM cost map
- ✅ Named presets for common workflows (fast/quality/balanced)
- ✅ `requests` no longer needed in pricing module

**Drawbacks:**
- ⚠️ Breaking change: `LLMClient` constructor signature changed (all callers updated)
- ⚠️ Breaking change: `config/default.yaml` `openrouter:` → `models:` (local.yaml may need manual update)

### Related
- Extends: ADR-003 (LiteLLM for provider abstraction)
- Implements: Phase 9 model presets from roadmap

---

## ADR-025: Data-Driven Agents via meta.yaml

**Date**: 2026-03-12
**Status**: ✅ Accepted

### Context

6 of 8 JARVIS agents (clarity, research, navigator, obsidian_note_creator, okr_architect, pattern_language_expert) are identical boilerplate: load prompt → AgentConfig → standard process_message(). Only WritingAgent (prompt composition), TacticsAgent (extra_tools + temperature), and JARVIS (orchestrator) have custom logic.

### Decision

Replace boilerplate Python classes with a `meta.yaml` file per agent. A `DataDrivenAgent` class in `base.py` implements the standard `process_message()`. The `agent_from_meta()` factory builds agents from `meta.yaml` + `prompts/system.md`. The agent registry uses dual-path discovery: `meta.yaml` (preferred) then `__init__.py` AGENT_META (legacy).

### Alternatives Considered

1. **Keep Python classes**: Familiar but 460+ lines of identical boilerplate across 6 agents
2. **YAML-only (no Python fallback)**: Would require rewriting WritingAgent and TacticsAgent to fit YAML constraints
3. **Decorator-based**: `@agent(name="clarity")` on a function — less explicit than meta.yaml, harder to discover without reading Python

### Consequences

- **+** 460+ lines of boilerplate deleted (12 files: 6 × __init__.py + agent.py)
- **+** Adding a new simple agent = create meta.yaml + system.md (no Python needed)
- **+** Complex agents (writing, tactics) keep full Python class flexibility
- **+** Backward compatible — existing Python-class agents work unchanged
- **-** Two discovery paths to maintain (meta.yaml + __init__.py)

---

## ADR-026: Agent-Skill Binding and Delegation Context

**Date**: 2026-03-12
**Status**: ✅ Accepted

### Context

Two gaps existed in the agent architecture:

1. **No skill binding**: Skills (passive knowledge packs) had no mechanism to be automatically injected into agents. Agents that needed skill knowledge had to manually include it in their system prompt.
2. **No conversation handoff**: When JARVIS delegated to Agent A, then Agent B, Agent B had no knowledge of what happened in Agent A's session. Each delegation started fresh.

### Decision

**Agent-Skill Binding:**
- `meta.yaml` supports a `skills:` list declaring which skills an agent consumes
- `resolve_skills()` in `packages/skills/resolver.py` resolves skill names: simple skills append SKILL.md body to system prompt, deck-skills add card search tool
- `agent_from_meta()` accepts `skill_registry` and `card_search_tool` parameters
- CLI threads these through all agent instantiation paths

**Agent-to-Agent Handoff:**
- `DelegationState.context` carries JARVIS's pre-delegation summary (what the user discussed)
- `_run_agent_session()` returns full session history and accepts `context` and `prior_session` parameters
- `prior_session` passes the complete prior agent conversation verbatim (no summarization)
- `last_agent_session` variable in the main loop tracks the most recent agent session for handoff

### Alternatives Considered

1. **Skill content in system.md directly**: Copy-paste skill content into agent prompts — breaks DRY, requires manual sync
2. **Summarize prior sessions**: LLM-generated summaries of agent conversations — loses nuance, adds latency and cost
3. **Shared conversation database**: All agents read/write a shared store — complex, over-engineered for current needs

### Consequences

- **+** Agents automatically get skill knowledge without manual prompt duplication
- **+** Full conversation context flows between agents — no information loss
- **+** SKILL.md remains the canonical knowledge specification (single source of truth)
- **+** Backward compatible: agents without `skills:` and delegations without `context` work as before
- **-** Long prior sessions increase token usage for subsequent agents
- **-** Only the most recent agent session is passed (not all prior sessions)

---

## ADR-027: Per-Agent Vault Write Tool Routing via meta.yaml

**Date**: 2026-03-13
**Status**: ✅ Accepted

### Context

The vault write tools (`make_vault_write_tools()`) were created globally for the `patterns` config and dumped into `agent_only_tools` — a shared pool all agents receive. This caused two problems:
1. **Wrong scoping**: `obsidian-note-creator` got pattern-directory tools (or none if patterns isn't configured)
2. **Name collision**: Can't create a second `make_vault_write_tools()` instance without duplicate `create_note` tool names in the shared pool

### Decision

Each agent declares which `obsidian.writing.<key>` config section it uses via `vault_writing` in its `meta.yaml` (or `AGENT_META` dict for Python-class agents). At instantiation time, `_make_agent_vault_tools()` reads the declared config key, calls `make_vault_write_tools()` with the right `target_dir` and `template_path`, and adds the tools to that agent's tool list.

**Key design choices:**
- `vault_writing` is stored on `AgentMeta` during discovery, so the helper doesn't need to re-read the YAML
- No name collisions because each agent gets its own `ToolRegistry` — they never share a pool
- Agents without `vault_writing` get no vault write tools (correct behavior)
- New config sections (e.g. `slip_box`) can be added to `obsidian.writing` in `default.yaml` without code changes

### Alternatives Considered

1. **Keep global `agent_only_tools` with prefixed tool names**: Rename tools per agent (e.g. `patterns_create_note`, `slip_box_create_note`) — pollutes tool namespace, requires changes to vault_write_tools factory
2. **Per-agent config in `meta.yaml` directly**: Store `target_dir`/`template_path` in meta.yaml instead of referencing a config key — duplicates config, harder to override in `local.yaml`

### Consequences

- **+** Each agent gets vault write tools scoped to its own directory
- **+** New agents can opt in by adding one line to `meta.yaml` — no code changes
- **+** `make_vault_write_tools()` factory unchanged — still fully reusable
- **+** No name collisions between agents
- **-** Config indirection: agent → meta.yaml key → default.yaml section → local.yaml override

---

## ADR-028: Developer Agent — Git Sandbox, Scope Restrictions, and Extended Agentic Loop

**Date**: 2026-03-13
**Status**: 🔴 Superseded by [ADR-039](#adr-039-retire-the-developer-agent) (2026-09-30) — the developer agent was retired

### Context

A developer agent needs to read, modify, and test the codebase autonomously. This creates risks: unbounded file writes, accidental commits to the wrong branch, and runaway agentic loops consuming tokens and wall-clock time.

### Decision

Three interlocking constraints make the developer agent safe by default:

1. **Scope restrictions**: File write/edit tools (`write_file`, `edit_file`, `create_directory`) are restricted to configurable extensions (default: `.md`, `.yaml`, `.yml`). The agent reads any file but can only modify data-driven files in Phase 1. The restriction lives in `config/default.yaml` under `developer.allowed_extensions`.

2. **Git sandbox**: All git write operations (`git_add`, `git_commit`) require the active branch to carry a prefix (e.g. `feat/`, `fix/`). Committing on `main` is rejected. Commits are tagged `[JARVIS-auto]` for easy auditing. `git_branch` enforces the same prefix when creating branches.

3. **Extended agentic loop**: `StreamHandler.stream()` accepts a `max_iterations` parameter (default remains 5 for all other agents). `DeveloperAgent` sets `max_iterations=20` to allow multi-step edit-test-fix cycles without hitting the default limit.

### Alternatives Considered

1. **Subprocess sandboxing (chroot/Docker)**: Full isolation — rejected as too heavy for a personal tool; adds setup complexity with little practical gain given scope restrictions.
2. **Single global `max_iterations` constant**: Simpler — rejected because specialist agents with longer workflows (developer) need a higher limit without changing the default for simple agents.
3. **No scope restriction, rely on confirmation handler**: Prompts user for every write — rejected for unattended use; scope restriction is a hard guard, confirmation is a soft guard.

### Consequences

- **+** Agent can perform multi-step edit-test cycles autonomously without leaving safe defaults
- **+** `[JARVIS-auto]` tag makes all agent-authored commits auditable via `git log --grep`
- **+** `max_iterations` is now a per-agent concern, not a global constant
- **-** Phase 1 scope (`.md`, `.yaml`, `.yml` only) prevents the agent from modifying Python source — intentional until trust is established
- **-** `max_iterations=20` increases worst-case token spend for developer sessions

---

## ADR-029: Cortex — Shared Knowledge Layer for the Cherubeam Ecosystem

**Date**: 2026-03-20
**Status**: ✅ Accepted (Phase 1 complete)

### Context

JARVIS (CLI assistant) and the Obsidian Inbox Processor (Streamlit app) both perform semantic search over the same Obsidian vault using identical stacks (ChromaDB + `openai/text-embedding-3-small` via OpenRouter). Each maintains its own vector database independently. This creates three problems:

1. **Duplicate indexing** — both apps embed the same vault content separately
2. **No cross-app access** — JARVIS can't leverage the inbox processor's vault index (and vice versa)
3. **No extensibility** — adding a new knowledge source (Readwise articles, Zotero papers) means modifying each consumer

Additionally, JARVIS needs vault-level semantic search for insight generation and synthesis across notes — functionality the inbox processor already partially implements.

### Decision

Create a **Cortex** — a standalone local service that owns all knowledge indexing and provides unified semantic search via API.

**Architecture:**
```
cherubeam/
├── jarvis/                          # Consumer
├── obsidian-inbox-processor/        # Consumer (may be rewritten)
└── cortex/                          # New: shared RAG layer
    ├── sources/                     # Source plugins
    │   ├── obsidian.py              # File watcher + heading-based chunking
    │   ├── readwise.py              # API sync (unread articles)
    │   └── zotero.py                # Local DB/filesystem reader
    ├── core/
    │   ├── indexer.py               # Unified indexing pipeline
    │   ├── retriever.py             # Multi-source search + ranking
    │   ├── embeddings.py            # Shared embedding logic
    │   └── chunking.py              # Configurable chunking strategies
    └── api/
        └── server.py                # FastAPI + optional MCP interface
```

**Key design choices:**
- **Source plugin model**: Each knowledge source is a plugin that implements `fetch()`, `chunk()`, and `metadata()`. Core handles embedding and storage.
- **Knowledge tiers**: Results carry a tier label — `processed` (vault notes), `curated_unread` (Readwise articles, Zotero papers), `highlight` (extracted passages). Consumers can filter by tier.
- **Dual indexing mode**: File watcher for vault (real-time), periodic API polling for Readwise/Zotero, plus manual `POST /refresh` for on-demand re-indexing.
- **ChromaDB server mode**: Single ChromaDB instance, HTTP access for all consumers.
- **Local-first**: All data stays on the local machine. External calls only for embeddings (OpenRouter) and source APIs (Readwise).
- **MCP-ready**: The API can later be exposed as an MCP server so Claude Code can query the knowledge base.

**What stays in JARVIS:**
- Conversation recall (JARVIS-specific data, single consumer)
- Deck-skill card search (JARVIS-specific data, single consumer)

**What moves to the service:**
- Vault note indexing and search (currently duplicated across both apps)
- Chunking logic for vault notes (heading-based, from inbox processor)

### API Contract Sketch

> **Note**: This was the initial design sketch. The actual Phase 1 implementation uses `n_results` (not `top_k`), flat `min_score`/`path_prefix` parameters (not nested `filters`), and defers `sources`/`tiers` filtering to Phase 2+. See `cherubeam/cortex` for the live API.

**Endpoints:**

```
# Search across all indexed knowledge
POST /search
{
  "query": "decision-making under uncertainty",
  "top_k": 10,                                    // default: 10
  "sources": ["obsidian", "readwise"],             // optional filter, default: all
  "tiers": ["processed", "curated_unread"],        // optional filter, default: all
  "filters": {
    "path_prefix": "03 – Areas/",                  // source-specific, optional
    "min_score": 0.3                               // similarity threshold, default: 0.2
  }
}

→ Response:
{
  "results": [
    {
      "id": "abc123",
      "source": "obsidian",
      "tier": "processed",
      "score": 0.87,
      "title": "Mental Models for Decision-Making",
      "content": "...",                            // chunk text
      "metadata": {
        "path": "03 – Areas/Thinking/mental-models.md",
        "heading": "Under Uncertainty",
        "updated_at": "2026-02-15T10:30:00Z"
      }
    },
    {
      "id": "def456",
      "source": "readwise",
      "tier": "curated_unread",
      "score": 0.72,
      "title": "The Art of Decision Making in Complex Systems",
      "content": "...",                            // article summary/excerpt
      "metadata": {
        "url": "https://example.com/article",
        "author": "...",
        "saved_at": "2026-01-20T08:00:00Z",
        "reading_progress": 0
      }
    }
  ],
  "total": 2
}


# Trigger re-indexing
POST /index/refresh
{
  "sources": ["obsidian"]     // optional, default: all
}

→ Response:
{
  "status": "completed",
  "sources": {
    "obsidian": {"added": 12, "updated": 3, "removed": 1, "total": 847}
  }
}


# Service health + index stats
GET /status

→ Response:
{
  "status": "healthy",
  "sources": {
    "obsidian": {"indexed": 847, "last_indexed": "2026-03-20T14:00:00Z"},
    "readwise": {"indexed": 234, "last_synced": "2026-03-20T12:00:00Z"},
    "zotero": {"indexed": 56, "last_indexed": "2026-03-20T10:00:00Z"}
  }
}
```

### Implementation Order

**Phase 1: Vault-Only MVP (start here)**
1. Create `cherubeam/cortex` repo (Python 3.13+, uv, FastAPI)
2. Port vault indexing from `obsidian-inbox-processor` (`chroma_store.py`, `indexer.py`, `chunking.py`, `retrieval.py`)
3. Implement `POST /search` and `POST /index/refresh` endpoints
4. Add file watcher (watchdog) for automatic vault re-indexing
5. Wire JARVIS to call the service instead of its own vault read tools for semantic search
6. Verify: JARVIS can semantically search vault notes via the service

**Phase 2: Readwise Integration**
1. Add Readwise source plugin (API client for Reader articles)
2. Periodic sync (configurable interval)
3. Index article metadata + content excerpts
4. Results tagged as `curated_unread` tier
5. Verify: search returns both vault notes and unread Readwise articles

**Phase 3: Zotero Integration**
1. Add Zotero source plugin (read local SQLite DB + filesystem PDFs)
2. Extract paper metadata, abstracts, and annotations
3. Index with `curated_unread` tier (papers) and `highlight` tier (annotations)
4. Verify: search surfaces relevant papers alongside vault notes

**Phase 4: MCP Interface**
1. Add MCP server mode alongside FastAPI
2. Claude Code can query the knowledge service via MCP
3. This completes the ecosystem loop: Claude Code → Cortex → vault + Readwise + Zotero

**Phase 5: Obsidian Inbox Processor Rewrite**
1. Rewrite inbox processor as a consumer of the knowledge service
2. Remove its own ChromaDB/indexing code
3. It becomes a thin Streamlit UI that calls the service for link suggestions

### Alternatives Considered

1. **Extend JARVIS's existing RAG**
   - ✅ No new service to maintain
   - ❌ Couples vault indexing to JARVIS — inbox processor can't benefit
   - ❌ Adding Readwise/Zotero to JARVIS muddies its scope

2. **Extend the Obsidian Inbox Processor**
   - ✅ Already has vault indexing
   - ❌ Streamlit app — wrong shape for an API service
   - ❌ JARVIS would depend on a Streamlit app for knowledge access

3. **Standalone service (chosen)**
   - ✅ Single source of truth for vault knowledge — no duplicate embeddings
   - ✅ Both JARVIS and inbox processor consume the same API
   - ✅ Adding new sources happens in one place
   - ✅ MCP interface enables Claude Code integration
   - ⚠️ Another local service to run and maintain

### Consequences

**Benefits:**
- ✅ Single source of truth for vault knowledge — no duplicate embeddings
- ✅ JARVIS gains vault semantic search without implementing its own indexer
- ✅ Adding new sources (Readwise, Zotero) happens in one place
- ✅ MCP interface enables Claude Code integration
- ✅ Local-first: all data stays on the machine

**Drawbacks:**
- ⚠️ Another local service to run and maintain
- ⚠️ Network hop (localhost) adds marginal latency vs. in-process ChromaDB
- ⚠️ Source plugins need ongoing maintenance as APIs change

**Mitigation:**
- Service is simple (FastAPI + ChromaDB) — minimal maintenance surface
- Localhost latency is negligible for personal use
- Source plugins are isolated — one breaking doesn't affect others

### Related ADRs
- Extends: ADR-024 (Conversation Recall via ChromaDB — same tech stack, different scope)
- Relates to: ADR-005 (Start Without Database — this is the next evolution of the RAG story)
- Relates to: ADR-007 (Local-first Architecture — service stays fully local)
- Relates to: ADR-013 (Obsidian Vault Integration — vault access moves to shared service)

**Current Status**: Phase 1 (Vault-Only MVP) is complete. Cortex service lives at `cherubeam/cortex`. JARVIS client integration ships with `CortexClient`, `search_vault_semantic` tool, and 14 unit tests. Enabled via `cortex.enabled: true` in `local.yaml`.

---

*Last updated: 2026-03-20*

---

## ADR-030: Pattern Card Generator — WeasyPrint and Two-Track Image Generation

**Date**: 2026-04-02

### Context

JARVIS stores pattern language patterns as rich markdown notes in Obsidian. Users need visual "playing cards" from these patterns for workshop facilitation — both virtual (Miro, presentations) and physical (printed). This requires HTML-to-image rendering and optional AI image generation.

### Decision

**Rendering: WeasyPrint over Playwright.** Playwright would add ~200MB of Chromium binaries, require a post-install step (`playwright install chromium`), and is slow for simple card layouts. WeasyPrint is a pure-Python HTML/CSS-to-PNG/PDF renderer with no browser dependency. It handles the card layout (fixed dimensions, category colors, text truncation) without CSS3 features that would require a full browser engine.

**Images: Two-track approach.** Track A (default) generates image prompts to a markdown file for manual use in Gemini UI — zero cost, works immediately with the user's existing Google AI Pro subscription. Track B (opt-in) uses `litellm.image_generation()` for automated generation via the Gemini API. This avoids forcing API billing setup as a prerequisite.

**Module structure: flat.** A single `card_renderer.py` module contains the parser, templates (as string constants), and rendering functions. No nested `card_renderer/` package — consistent with the flat structure of `packages/core/`.

**Config reuse.** The patterns directory is already configured at `obsidian.writing.patterns.target_dir`. The card generator reads from there rather than duplicating the path in a separate config section.

### Consequences

- ✅ No heavy binary dependencies (WeasyPrint is pip-installable)
- ✅ Users can start generating cards immediately without API keys
- ✅ Image generation is cost-controlled and opt-in
- ⚠️ WeasyPrint has limited CSS3 support (no flexbox) — card layouts use block/inline positioning
- ⚠️ litellm version pin may need bumping for Gemini image generation support

### Related ADRs
- Relates to: ADR-017 (Skills Framework — pattern card generator is an agent, not a skill)
- Relates to: ADR-027 (Vault Write Routing — card generator is read-only, no vault writes needed)

---

## ADR-031: Mutation Testing via mutmut

**Date**: 2026-04-03
**Status**: ✅ Accepted

### Context

JARVIS has 1094+ tests with 97.5% coverage on core modules. High coverage is necessary but not sufficient — it doesn't reveal whether assertions are meaningful or if tests would catch real bugs. We need a way to audit test quality systematically and identify weak, redundant, or missing tests.

### Decision

Use **mutmut** as the mutation testing tool, integrated as a dev dependency and exposed through both direct CLI usage and developer agent tools.

### Alternatives Considered

1. **cosmic-ray**
   - ✅ More mutation operators (9 types)
   - ❌ Complex multi-step workflow (init → exec → report)
   - ❌ Steeper learning curve, more configuration

2. **pytest-gremlins**
   - ✅ Fastest, native pytest plugin
   - ❌ Least mature, limited mutation operators
   - ❌ Smaller community and ecosystem

3. **mutatest**
   - ✅ Doesn't modify source (only `__pycache__`)
   - ❌ Less ecosystem adoption
   - ❌ Weaker reporting than mutmut

### Consequences

**Benefits:**
- ✅ Simple CLI with excellent caching (SQLite `.mutmut-cache` for incremental runs)
- ✅ Module-by-module scoping via `--paths-to-mutate` keeps runs fast
- ✅ Developer agent can analyze surviving mutants with LLM reasoning
- ✅ Direct CLI usage requires zero JARVIS infrastructure

**Drawbacks:**
- ⚠️ Full-codebase mutation runs would take hours — must always target single files
- ⚠️ Some mutations may be equivalent (semantically identical) producing false positives

### Related ADRs
- Relates to: ADR-028 (Developer Agent — mutation tools extend the dev_tools group)

---

## ADR-032: Adopt pydantic-settings for Typed Configuration

**Date**: 2026-04-24
**Status**: ✅ Accepted and fully implemented
- PR-8a (runtime migration): branch `feat/jarvis-gui-phase-8-pydantic`, merged 2026-04-24
- PR-8b (Settings GUI consumer): branch `feat/jarvis-gui-phase-8-settings`, 2026-04-24 — `GET /api/settings/schema` returns the dereferenced JSON schema, `PUT /api/settings` writes a `diff_from_defaults` overlay to `config/local.yaml` with a managed-header guard

### Context

JARVIS's configuration is loaded from `config/default.yaml` + `config/local.yaml` into a `dict[str, Any]` via `load_config()`. Across 17 files, 63 call sites access this dict with the defensive pattern `config.get("section", {}).get("field", default)`. Four subsystems already hand-roll the "dataclass + `from_dict` validator + custom error messages" pattern: `MCPServerConfig` (packages/integrations/mcp/config.py), `AccessRule` (packages/core/filesystem_access.py), `VaultConfig` (packages/integrations/obsidian/vault.py), and `ImageGenerationConfig` (packages/core/card_renderer.py).

The forthcoming Settings GUI (GUI Phase 8b) needs:
1. A machine-readable schema to auto-derive form fields for every config setting.
2. Validation at write time so the GUI can't corrupt `local.yaml`.
3. A single source of truth shared between runtime config access and the UI — to prevent drift as new config fields are added.

The schema is also expected to be portable to sibling projects (e.g., `ai-hospitality-prototype`), which favors a library-backed declarative schema over project-specific hand-rolled code.

### Decision

Adopt `pydantic-settings` as the typed schema for all JARVIS configuration. Migrate `load_config()` to return a validated `Settings` model. Migrate all 63 call sites from dict access (`config.get(...)`) to attribute access (`settings.section.field`). Consolidate `MCPServerConfig` and `ImageGenerationConfig` (pure YAML) into the `Settings` model; retain `AccessRule`/`FilesystemGuard` and `VaultConfig` as runtime wrappers that compose validated config with behavior.

### Alternatives Considered

1. **Hand-rolled UI schema + dict runtime (Path A)**
   - ✅ No call-site migration
   - ❌ Duplicate schema between UI and runtime — drift guaranteed as new fields are added
   - ❌ Four existing hand-rolled typed configs stay scattered

2. **Hybrid — pydantic for validation + GUI, dict for runtime (Path C)**
   - ✅ Ships the Settings GUI without migrating call sites
   - ❌ Two representations (typed `Settings` + runtime `dict`) indefinitely — drift + cognitive overhead
   - ❌ Rejected: maintaining two representations invites errors that a typed-first migration avoids

3. **Full pydantic-settings migration (chosen, Path B)**
   - ✅ Single source of truth
   - ✅ `Field(description=...)` serves as schema documentation
   - ✅ mypy-enforced config access
   - ✅ IDE autocomplete
   - ✅ Portable to sibling projects
   - ⚠️ 1–2 days focused work; 63 call-site migrations are error-prone
   - Mitigations: ~20 rollback-safe commits (one per top-level section); introduce `load_typed_config() -> Settings` alongside old `load_config() -> dict`, migrate progressively, delete old function last; mutation testing (mutmut) at phase end to harden tests

4. **Attrs / dataclasses + jsonschema**
   - ❌ No built-in YAML source loading
   - ❌ No `.env` / env-var layering
   - ❌ Less ecosystem adoption for schema-to-form generation

### Consequences

**Benefits:**
- ✅ One schema powers runtime, GUI form generation, and validation-on-write
- ✅ `Field(description=...)` self-documents the schema (replaces comment-heavy `local.yaml`)
- ✅ Renames become one-shot, mypy-caught
- ✅ Adding a new integration is one `BaseModel` section, not scattered `.get(...)` calls
- ✅ Schema portable to `ai-hospitality-prototype` and other sibling projects
- ✅ Fail-fast on malformed `local.yaml` (named-field error vs downstream crash)

**Drawbacks:**
- ⚠️ +1 runtime dependency (pydantic-settings, ~5MB installed)
- ⚠️ +~50ms startup cost for schema build (one-time)
- ⚠️ Comments in `local.yaml` are stripped on GUI writes — mitigated by `Field(description=...)` as in-code docs and a `# Managed by JARVIS Settings` file header
- ⚠️ Credentials (e.g., `N8N_API_KEY` in `local.yaml`) remain plain-text on disk and in the GUI — acceptable for single-user, revisit if JARVIS gets distributed

### Related ADRs
- Relates to: ADR-003 (LiteLLM — the `models.*` config becomes typed under this ADR)
- Relates to: ADR-031 (Mutation testing — mutmut runs at PR-8a completion to harden the new Settings tests)

### Addendum — PR-8b consumer design (2026-04-24)

Two decisions that only matter once the Settings GUI is shipping.

**No in-process rebind on save.** `build_session()` captures settings values into `LLMClient`, tool closures, `FilesystemGuard`, `CortexClient`, and MCP subprocesses at startup. Only three code paths re-read `components.settings.*` per request (`outcomes.*`, `summarization.*`, `paths.prompt_history_dir`). A bare rebind after PUT would give users the false impression of hot-apply for ~95% of fields. Instead, PUT returns `restart_required: true` unconditionally and the GUI shows a restart banner. Per-field hot-apply gating is a follow-up once real usage identifies which toggles users flip most.

**Managed-header guard.** `PUT /api/settings` refuses to overwrite `config/local.yaml` when the file lacks the `# Managed by JARVIS Settings` sentinel as its first non-blank line, returning `409 Conflict`. The GUI surfaces an explicit overwrite dialog; only on user confirmation does `accept_overwrite: true` re-submit. Rationale: `local.yaml` historically contains hand-crafted YAML (including plain-text credentials per this ADR's no-masking decision). A naive first PUT would silently wipe any keys not represented in the Settings schema. The sentinel makes "this file was last written by the GUI" a machine-checkable property.

### Addendum — Field-level hot-apply gating (2026-04-24, follow-up to PR-8b)

PR-8b deliberately returned `restart_required: true` unconditionally because the always-honest answer is "nothing hot-applies until restart" — `build_session()` captures settings into closures at startup, and the route didn't rebind `session.components.settings` in memory either. Both halves were punted.

This follow-up closes the loop:

- **Selective rebind on save.** `PUT /api/settings` now replaces `session.components.settings` with the validated new instance (preserving the runtime-injected `jarvis_dir`). The rebind is what makes "hot-apply" real — without it, even fields that are re-read per turn would keep seeing the old object.
- **`HOT_APPLY_PATHS` whitelist.** A curated frozenset (`packages.core.settings.HOT_APPLY_PATHS`) of dotted prefixes that are truly hot because the running session reads them off `components.settings` every turn: currently `summarization.*` (read at the top of each `_run_one_turn` in `apps/gui/server/bridge.py`) and `paths.prompt_history_dir` (read in every `/api/agents/*/prompt*` route call). Additions require grepping for the field in `apps/gui/server`, `apps/cli/main.py`, and `packages/core` to confirm it isn't captured into a closure at `build_session()` time.
- **`outcomes.*` is deliberately cold,** even though the `/api/outcomes` view re-reads the flag per request. Toggling `outcomes.enabled` on mid-session does _not_ register the `track_recommendation` tool (that happens at startup), so the user-facing effect is partial — restart is the honest advice.
- **`classify_changes(current, new)`** is the single pure function that diffs two `Settings.model_dump()` shapes, splits changed leaf paths by hot-apply eligibility, and returns `{hot_applied_fields, restart_required_fields, restart_required}`. The PUT response passes these through directly. The frontend `SettingsFooter` branches on the two lists to render one of four messages: no changes, hot-only applied live, cold-only restart required, or a mixed split.
- **Why a whitelist, not a classifier driven by schema metadata.** Marking a pydantic field as "hot" would invite drift between metadata and reality the moment a new `build_session()` closure captures it. The whitelist forces each addition through a deliberate code-review of the read sites, which is the thing that actually has to be true for the "hot" label to be honest.

---

## ADR-033: Initiative & Milestone Naming Scheme

**Date**: 2026-07-05
**Status**: ✅ Accepted

### Context

The word "Phase" accumulated three independent, colliding numbering sequences:

1. **Product roadmap** (`docs/product/roadmap.md`) — Phase 1 through Phase 10.
2. **GUI build-out** (`docs/changelog.md`) — "GUI Phase 1" through "Phase 8", which are really sub-work of product Phase 6 (Web Interface).
3. **Developer Agent** (`docs/product/developer-agent-roadmap.md`) — its own Phase 1–3.

Plus informal sub-phases (`5A`, `5K`, Things 3 "Phase A/B"). A bare reference like "Phase 1" is ambiguous without knowing *which* sequence, and "Phase N" conflates two different things: a stable **identity** (which body of work) and a **position** (where in the sequence). Inserting or reordering work — e.g. "Things 3 Phase B moved to Phase 5C" — silently invalidates references across the docs. As the project is intended to be maintained for the long term, this ambiguity compounds.

The existing **ADR** convention already solves this for decisions: `ADR-NNN` is allocated once, never renumbered, never reused, and ordering lives outside the ID. This ADR applies the same discipline to workstreams.

### Decision

Adopt a two-tier scheme (ADRs remain the third, decision, tier):

- **Initiative** — a long-lived theme of work. Identified by a short **mnemonic code** (uppercase letters), allocated once and unique forever. Example: `AON`.
- **Milestone** — a shippable chunk inside an initiative, identified as `CODE-NN` (zero-padded): `AON-01`, `AON-02`. Numbers are allocated in creation order and **never renumbered or reused**. Priority and sequence are expressed by a `Status:` field and document order, **never** by the number.
- **Tasks** stay as checklist bullets / PRs that reference their milestone (`AON-01`). No third numeric tier.
- **Branches/commits/PRs** reference the milestone in lowercase: `feat/aon-01-websocket-auth`, PR title `feat(aon-01): …`.

**Crosswalk (legacy → code):**

| Legacy "Phase" | Code | Initiative |
|---|---|---|
| Phase 1 | `FND` | Foundation & Metrics |
| Phase 2 | `EVAL` | Evaluation & Quality Metrics |
| Phase 3 | `CTX` | Context & Integrations |
| Phase 4 | `AGENT` | Agent Framework |
| Phase 5 (5A…5K) | `CAP` | Agent Capabilities |
| Phase 6 + "GUI Phase 1–8" | `WEB` | Web Interface |
| Phase 7 | `TOK` | Context-Window Management & Search |
| Phase 8 | `OPS` | System Monitoring & Optimization |
| Phase 9 | `UX` | UX Enhancements |
| Phase 10 | `TUNE` | Fine-tuning (optional) |
| Developer Agent Phase 1–3 | `DEV` | Developer Agent |
| *(new)* | `AON` | Always-On & Loop Engineering |
| *(new, 2026-08-19)* | `HUB` | Context Hub — Cortex/memory via MCP (ADR-034) |

**Migration scope (deliberate).** The scheme is applied to **living** docs — `roadmap.md`, `AGENTS.md` conventions, and this ADR — which describe the *current* plan. **Historical ledgers are left intact**: shipped `changelog.md` entries, past ADR bodies, git tags, and GitHub releases keep the "Phase N" names they shipped under, because rewriting them would make the docs disagree with git history and release notes — a subtler staleness than the one being fixed. This ADR's crosswalk is the single source of truth that keeps any legacy "Phase N" reference resolvable. `developer-agent-roadmap.md` adopts `DEV-NN` when it is next revised.

### Alternatives Considered

1. **Keep "Phase N", just bump to the next free number (Phase 11+)** — ✅ minimal change; ❌ still a single shared number line across three workstreams, still conflates identity with position, ambiguity returns the moment two tracks advance in parallel.
2. **Purely sequential numeric initiatives (`INIT-011`, `M-042`, Jira-style)** — ✅ fully position-free; ❌ not self-describing — every reference requires a lookup to know the theme; poorer day-to-day readability for a solo maintainer.
3. **Namespaced "Phase" (`AON Phase 3`)** — ✅ least conceptual change; ❌ wordier and still leans on the term that caused the confusion.
4. **Mnemonic codes + never-renumbered milestone IDs (chosen)** — ✅ unambiguous anywhere (prefix carries the initiative), ✅ stable under insertion/reordering, ✅ reads well in branches/commits, ✅ mirrors the ADR discipline already trusted; ⚠️ a one-time migration of living docs + a crosswalk to maintain.

### Consequences

**Benefits:**
- ✅ Cross-workstream collision eliminated — GUI and Developer-Agent sequences become their own namespaced initiatives.
- ✅ IDs are stable references usable in roadmap, ADRs, branches, commits, and PR titles without renumbering churn.
- ✅ The crosswalk keeps historical "Phase N" references resolvable without rewriting history.

**Drawbacks:**
- ⚠️ Two naming worlds coexist during the transition (living docs use codes; historical ledgers use "Phase N") — mitigated by the crosswalk and by not rewriting history.
- ⚠️ New initiative codes must be chosen and recorded here when created (a light allocation step).

### Related ADRs
- Generalizes the ADR numbering convention itself (stable, allocate-once IDs) from decisions to workstreams.
- First application: initiative `AON` (Always-On & Loop Engineering), tracked in `roadmap.md`, motivated by the 2026-07-04 deep-research review.

---

## ADR-034: Context Hub Positioning — Rent Coding Harnesses, Own the Context

**Date**: 2026-08-19
**Status**: ✅ Accepted — §1 amended by [ADR-039](#adr-039-retire-the-developer-agent) (2026-09-30): the DEV-01 fast path is gone, coding goes to Claude Code directly; scope amended by [ADR-040](#adr-040-what-jarvis-is-for--an-owned-daily-assistant-and-a-place-to-learn) (2026-09-30): the commodity argument covers coding harnesses, not the assistant itself

### Context

Since JARVIS started, general-purpose **agent harnesses have become commodities**: Claude Code, OpenAI Codex, and OpenCode (coding, terminal-native, with sandboxing, permission policies, headless/CI modes, and subagents), Claude Cowork (non-coding knowledge work), and minimal open harnesses like Pi. These tools compete on the agentic loop itself and improve at a pace a solo project cannot match.

Parts of the JARVIS roadmap were drifting into that commodity territory:

1. **The developer agent (`DEV`)** — DEV-01 built a hand-rolled miniature coding harness (14 tools, git sandbox, scoped writes), and DEV-02/DEV-03 as originally specced (AutoConfirmationHandler, planning phase, heartbeat, PR creation) re-create what Claude Code already ships as headless mode (`claude -p`), the Agent SDK, hooks/permission policies, and scheduled agents.
2. **Context is trapped per-tool** — JARVIS's real assets (vault, context files, conversation history, typed memory, Cortex semantic search per ADR-029) are only reachable from inside JARVIS, so using any external harness means copy-pasting context by hand.

Meanwhile the interop layer has standardized: all of the harnesses above are **MCP clients**, and `AGENTS.md` has become the cross-tool convention for repo-level context (this repo's `CLAUDE.md` already just points at it). ADR-029 explicitly anticipated this: *"The API can later be exposed as an MCP server so Claude Code can query the knowledge base."*

### Decision

**Harnesses are commodities; the context is the moat.** JARVIS is positioned as the **personal context, memory, and workflow hub** — not a general agent platform.

1. **Delegate coding execution.** `/develop` becomes a thin dispatcher: JARVIS decides *what* to improve and composes the context/prompt, then delegates execution to an external coding harness (Claude Code headless / Agent SDK). The DEV-01 tool set is retained only for tiny scoped edits (`meta.yaml`, prompts) where a full harness is overkill. DEV-02/DEV-03 are rescoped accordingly in `developer-agent-roadmap.md` (IDs stay, content changes — they are unshipped).
2. **Export the context via MCP.** Cortex (ADR-029) is promoted from "MCP-ready someday" to the shared context backbone: a new initiative **`HUB`** tracks exposing Cortex + JARVIS context/memory as an **MCP server** consumable by every harness (Claude Code, Codex, OpenCode, Cowork). This flips JARVIS's most valuable asset from "locked inside JARVIS" into the shared memory layer of the whole toolchain — the strongest version of the anti-lock-in thesis.
3. **Scope guard for `AON`.** The `TurnRunner`/loop work in `AON` remains in scope because it serves JARVIS's *own* conversational sessions, front ends (CLI/GUI/Telegram), and read-only scheduled jobs — but harness-grade features beyond that (deep sandboxing for unattended code edits, long autonomous coding loops) are explicitly out of scope: delegate them.
4. **Keep building without guilt** everything no harness provides: workflow agents (writer, reading assistant, publisher …), voice profile, provider routing, token economics, integrations (Obsidian, Readwise, Things 3, Substack), and the GUI.

### Alternatives Considered

1. **Keep building the in-house coding harness (DEV-02/03 as specced)**
   - ❌ Permanently behind Claude Code/OpenCode on sandboxing, planning, and safety
   - ❌ Duplicates AON confirmation/safety work for a second consumer
   - ✅ Full control, no external dependency — not worth the treadmill for one user
2. **Adopt an external harness as JARVIS's core loop too**
   - ❌ Surrenders provider independence and the local-first conversational core — the part that *is* differentiated
   - ❌ JARVIS's loop needs (front ends, scheduled read-only jobs) are modest and already built
3. **Per-tool context bridges instead of MCP** (copy scripts, per-harness plugins)
   - ❌ N×M integrations, exactly the copy-paste problem being solved
   - ❌ Ignores that every relevant tool already speaks MCP
4. **Reposition as hub + delegate coding + MCP export (chosen)** — ✅ each tool does what it's best at; JARVIS's moat compounds instead of its harness lagging

### Consequences

**Benefits:**
- ✅ DEV-02/03 shrink from harness-building to prompt/context composition — less code, better results
- ✅ One canonical context store serves every tool; no more copy-paste between JARVIS, Claude Code, and friends
- ✅ Clear yes/no filter for future roadmap items: "is this hub work or commodity harness work?"

**Drawbacks:**
- ⚠️ Coding execution depends on an external tool's CLI/SDK surface (mitigated: the dispatcher is thin, and `AGENTS.md` keeps repo context tool-agnostic)
- ⚠️ An MCP server over personal vault data raises the exposure stakes — inherits the `AON-04` MCP transport policy (stdio/local-only by default) as a hard requirement

### Related ADRs
- Builds on ADR-029 (Cortex) — `HUB` is its "MCP-ready" clause made first-class.
- Rescopes ADR-028's follow-on milestones (developer agent DEV-02/03).
- Initiative `HUB` allocated per ADR-033; crosswalk updated there.

---

## ADR-035: GUI Authentication — Derived-Value Cookie + Origin Allowlist

**Date**: 2026-09-05
**Status**: Accepted — token file location is now the `gui.token_file` setting (default `data/.gui_token`); on Marco's machine it lives in `~/Library/Application Support/JARVIS/` (ADR-041, 2026-10-03)
**Milestone**: `AON-01`

### Context

The GUI server shipped with no authentication. `chat_ws.py` called
`websocket.accept()` unconditionally, and all 26 REST routes were open —
including `PUT /api/settings`, which rewrites `config/local.yaml`.

The load-bearing fact: **browsers do not enforce same-origin on WebSockets.**
There is no preflight and no CORS check on a WS handshake (Starlette's
`CORSMiddleware` short-circuits on non-HTTP scopes), so any page the user
visited could open `ws://127.0.0.1:8123/ws/chat` and drive the agent. The
attacker needed no network access — the user's own browser was the deputy. "It
binds to 127.0.0.1" was not a boundary; it was the assumption the attack relied
on. DNS rebinding is the same trick over plain HTTP.

`AON` exists to leave JARVIS running, and `AON-02` puts the GUI behind Tailscale
Serve, so the loopback bind stops being a control at all.

### Decision

Two independent checks, enforced by one raw-ASGI middleware covering HTTP and
WebSocket scopes alike:

1. **Origin allowlist** — the server's own origin plus the Vite dev origins,
   computed from the live host/port, unioned with `gui.allowed_origins`. A
   missing `Origin` header is allowed (non-browser clients have no ambient
   cookie jar); an exact-match failure is rejected.
2. **Token** — `$JARVIS_GUI_TOKEN`, else `data/.gui_token` (0600, gitignored,
   minted on first run and persisted so restarts don't log every tab out).

**Two credentials, not one.** Cookies are scoped by host but not by port, so a
signed-in browser sends the GUI cookie to every other `127.0.0.1:<port>`
listener. The cookie therefore carries `HMAC-SHA256(token, "jarvis-gui-cookie-v1")`:
`Authorization: Bearer` accepts only the raw token, the cookie only the derived
value. A local eavesdropper who reads one header gets a value that cannot be
replayed as a Bearer credential.

`GET /auth?token=` (the launcher's auto-opened URL) and `POST /auth` (the
server-rendered sign-in page) exchange the token for the cookie and 303 to a
constant `/`. `/`, `/auth`, `/favicon.ico` and `/assets/*` are exempt; `/` gates
itself, serving the sign-in page rather than a shell whose every fetch 403s.

### Alternatives Considered

- **`?token=` on the WebSocket URL** — rejected by `AON-01`'s own constraint:
  leaks into access logs, `Referer`, browser history and process listings.
- **`Sec-WebSocket-Protocol` carrying the token** (what the Kubernetes apiserver
  does) — legitimate and browser-native, but solves only the WebSocket. REST
  would still need a second mechanism, and it requires editing
  `web/src/lib/ws.ts` plus a rebuild of the committed `dist/`.
- **`localStorage` + an `Authorization` header on all ~20 fetch sites** — a
  frontend rewrite and a `dist` rebuild, and XSS-readable where an `HttpOnly`
  cookie is not.
- **Loopback bind as the sole control** — the deferral this whole class of bug
  punishes, and incompatible with `AON-02`.
- **A CSRF synchronizer token** — superseded by the Origin check at zero
  frontend cost.

The chosen design touches no file under `apps/gui/web/src/`.

### Consequences

- The bootstrap URL is the one place the token appears in a URL, by design. A
  logging filter scrubs it from uvicorn's access log; it still enters browser
  history, and `webbrowser.open` hands it to the OS. `POST /auth` from the
  sign-in page avoids URLs entirely.
- `localhost` and `127.0.0.1` are **distinct cookie hosts** — signing in on one
  does not sign in the other. Ports, by contrast, are *not* part of cookie
  scope, which is why `:5173` and `:8123` share a session and why `SameSite` is
  a weak layer here: any other loopback port is same-site, so **Origin is the
  load-bearing CSRF defense**, not SameSite.
- The absent-`Origin` allowance is safe only while every GET is side-effect
  free. Nothing in the code enforces that, so `test_app_factory.py` snapshots
  the exact GET route inventory; adding one fails the test deliberately.
- `--host 0.0.0.0` requires an explicit `gui.allowed_origins` entry — browsers
  arrive under some other hostname. The server warns at startup rather than
  auto-allowing.
- `gui.allowed_origins` is restart-only (frozen into the middleware constructor;
  Starlette cannot rebuild the stack after startup) and has no Settings-UI entry.
- **Behind a TLS-terminating proxy the cookie's `Secure` flag is not set**,
  because uvicorn's `forwarded_allow_ips` is left at its default. `AON-01` is
  http/loopback; `AON-02` must revisit this when Tailscale Serve lands.
- `/docs`, `/redoc` and `/openapi.json` are now gated.
- No rotation UI: revoke by deleting `data/.gui_token` and restarting.

### Related ADRs
- ADR-032 (typed settings) — where `GuiSettings` lands.
- ADR-033 (initiative naming) — `AON-01`.
- ADR-034 (context hub) — the vault is the moat, which is what makes the GUI
  worth protecting.

---

## ADR-036: OpenRouter Auto Router as an Opt-In Session Model

**Date**: 2026-09-27
**Status**: Accepted

### Context

JARVIS picks models itself: `models.default`, presets, `meta.yaml` `model:` per
agent (ADR-less, PR #50), and a length/keyword heuristic router. OpenRouter now
offers an Auto Router (`openrouter/auto`) that classifies each prompt into a task
type and picks from the models the OpenRouter market spends most on for it, within
a cost band. It could replace both the fixed default and the heuristic router.

Three facts shaped the decision (probes, 2026-09-25):
- Through LiteLLM, **streamed** auto responses report `model = "openrouter/auto"`
  and no cost; the raw OpenRouter stream has both, LiteLLM drops them. The
  generation-stats endpoint still returned 404 after 5.5 s. Non-streaming
  responses carry the chosen model and the exact billed `usage.cost`.
- LiteLLM prices `openrouter/openrouter/auto` at $0, so price-table cost is wrong.
- On JARVIS's golden suite, auto at `cost_tier: low` scored 13/15 (0.855) vs the
  fixed default GPT-6 Luna's 15/15 (0.907).

### Decision

Add auto as an **opt-in** mode (`models.auto_router.enabled`, default `false`),
not as the default:

- When enabled, the session model is `openrouter/openrouter/auto` (also reachable
  via `/model auto`, `--model auto`) and JARVIS's heuristic routing is skipped for
  it. Agents with `model:` in `meta.yaml` keep their model. Summarization and the
  golden judge are unaffected.
- Auto calls never stream (`StreamHandler`); everything else streams as before.
- Costs use the provider-reported `usage.cost` whenever present (all non-streaming
  OpenRouter calls), ahead of the price table.
- The models auto picked are shown per turn (`auto → …`) and written to the
  conversation log as `metadata.served_models`.
- Settings: `cost_tier`, `excluded_models`. `allowed_models` is trigger-gated.

### Provider independence

Auto exists only on OpenRouter. Keeping it opt-in, keeping the fixed default and
the heuristic router, and keeping `session_id`/plugin fields inside the per-model
`extra_body` means switching providers still means changing config, not code.

### Alternatives Considered

- **Auto as the default** — rejected on the benchmark result and because model
  choice becomes opaque and changes with the market week to week.
- **Stream anyway and look up model/cost afterwards** via `/api/v1/generation` —
  too slow (404 after 5.5 s).
- **Parse OpenRouter's raw stream instead of LiteLLM's** — bypasses the client
  abstraction for one model; trigger-gated on the non-streaming UX being a problem.

### Consequences

- Auto turns show a spinner instead of streamed text.
- Model-id-keyed behaviour doesn't reach the picked model: no Anthropic
  `cache_control` breakpoints, no per-model `extra_body` (e.g. Qwen reasoning-off).
- One `session_id` per `build_session`; GUI conversations resumed in the same
  server process share it (a routing hint only).
- Non-streaming costs for fixed models now use the billed amount too, which
  changes reported numbers for `models.streaming: false` users (more accurate).

### Related ADRs
- ADR-032 (typed settings) — `AutoRouterSettings` lives in `ModelsSettings`.
- ADR-034 (context hub) — JARVIS rents models; owning the choice logic stays optional.

---

## ADR-037: Things 3 via a Shortcut, Read-Only

**Date**: 2026-09-28
**Status**: Accepted — supersedes the `things.py` SQLite approach that replaced ADR-008 (2026-03-12)

### Context

JARVIS read Things 3 by opening its SQLite database with `things.py`. macOS
protects other apps' data (`~/Library/Group Containers/…ThingsMac`), and Full
Disk Access is granted **per launching app**. JARVIS started from the Claude
app's terminal got `Operation not permitted`; every host that launches JARVIS
(terminals, the GUI server, a future background service) would need its own
grant. The write tools (`complete_task`, `update_task`) read Things' auth token
from the same database and failed the same way. JARVIS may also run in a
container later, where no macOS API is reachable at all.

### Decision

- Read Things through a user-built Shortcut, **`JARVIS Things Export`**, run as
  `shortcuts run … --output-type public.json`. It uses Things' own Shortcuts
  actions ("Find Items"), so it needs no Full Disk Access. It returns
  `{"inbox": [...], "scheduled": [...]}`. JARVIS splits `scheduled` into Today
  (start date on or before today, including overdue) and Upcoming (later), the
  same rule `things.py` applied.
- **Read-only.** The write tools (`create_task`, `complete_task`, `update_task`)
  are removed, as is the `things-py` dependency. `create_task` (URL scheme, no
  token) probably still worked; removing it was the user's choice ("read-only
  for now").
- On failure JARVIS raises `ThingsUnavailableError` with the cause, caches
  nothing, and keeps the previous `tasks.md`, so the model isn't told
  "No tasks found" when the truth is "couldn't read Things".

### Alternatives Considered

- **Full Disk Access per launching app** — zero code, but broad access, has to
  be repeated for every host, and doesn't work in a container.
- **AppleScript (ADR-008 again)** — narrow permission, but slow (~5 s launches)
  and localized list names.
- **A Things MCP server now** — a stdio server is spawned on JARVIS's own host,
  so it gives nothing inside a container. Trigger-gated instead (below).
- **"Open List" / "Get Selected Items" Shortcuts actions** — show a list in the
  UI or return only the current selection; no data for JARVIS.

### Consequences

- Measured 2026-09-28: 1.7 s with Things not running (Shortcuts starts Things in
  the background, and it stays running), 0.5–1.2 s with Things running. Startup
  waits at most 10 s (`TIMEOUT_SECONDS`). The GUI runs the export off the event
  loop.
- The export has no areas, only each task's parent (project or area) title, so
  `tasks.md` groups by parent. Dates arrive as localized text
  (`28.09.2026, 00:00`); unknown formats fail loudly.
- Shortcuts needs a logged-in macOS session (fine for a desktop or an
  auto-login LaunchAgent, not for ssh or a LaunchDaemon).
- **Trigger-gated:** when JARVIS runs on a host other than the Things Mac, add a
  host-side bridge: an MCP server over HTTP, or a scheduled export to a shared
  volume.

### Related ADRs
- ADR-008 (AppleScript, superseded)

---

## ADR-038: Specialist Hand-Back — JARVIS Stays the Only Router

**Date**: 2026-09-29
**Status**: Accepted — extends ADR-020 (delegation) and ADR-026 (handoff context)

### Context

In a CLI `content_reviewer` session the user asked for a cover image and for
Substack/LinkedIn publishing material. The reviewer answered both itself: it
found the image-prompt spec through Cortex and `read_note` (shared tools every
agent gets) and improvised from it, although `substack_image_creator` and
`substack_publisher` own those jobs. This is the ADR-020 failure mode one level
down. A delegated or `/command` session is sticky: every message goes to the
specialist until the user types `/back`, and a specialist had no way to say
"this isn't mine". The context channel for a second agent already existed
(`prior_session`, ADR-026); only the trigger was missing.

### Decision

- Interactive specialist sessions in the CLI get a terminal tool,
  `hand_back_to_jarvis(reason)` (`packages/core/tools/delegate.py`). Its
  description carries the scope rule: hand back requests outside your job,
  don't improvise them from notes or search results.
- When it fires, `_run_agent_session` ends. The main loop hands JARVIS the
  user's message **verbatim** (not a model paraphrase), prefixed with
  `[<agent> handed this back to you: <reason>]`, and JARVIS routes it like any
  other message.
- A request is routed again at most once: if the agent JARVIS picks hands the
  same request back, JARVIS doesn't route it a third time and the user decides.
- JARVIS remains the only agent that routes; specialists know nothing about
  each other.

### Alternatives Considered

- **Scope rule in the prompt only** — no code, stops the improvising, but the
  user still types `/back` and repeats the request. Folded into the tool
  description instead.
- **Peer handoff** (`handoff_to(agent)` per specialist, allowlist in
  `meta.yaml`) — saves one routing turn, but spreads routing knowledge over
  every agent, lets JARVIS lose track of who is active, and invites ping-pong.
  Trigger: hand-back through JARVIS misroutes in practice, or the extra turn is
  noticeably slow.
- **Per-turn intent classifier** (the open CAP "auto-routing" item) — one extra
  model call on every turn to catch what the agent can usually tell itself.
  Trigger: specialists keep missing out-of-scope requests despite the tool.
- **Free agent mesh / A2A protocol** — Scenario C Tier 3, research only.
- **Deterministic workflows** (Scenario C Tier 1) — see Consequences; a
  different problem, kept close.

### Consequences

- Tokens: the tool schema adds about 110 input tokens per call in a specialist
  session. A hand-back costs roughly one extra JARVIS turn per switch; it
  replaces the specialist's improvised answer, which on a `quality`-pinned
  agent is usually the more expensive output.
- Oversight: one agent decides where requests go, and every hand-back is in
  the conversation log with its reason (record-keeping, EU AI Act Art. 12;
  keeps specialist agency narrow, OWASP LLM06 Excessive Agency).
- CLI only. GUI delegation is single-shot, so the next message already goes to
  JARVIS; the deferred GUI "interactive delegation sub-loops" item must include
  hand-back. The AON-02 `TurnRunner` should absorb this logic rather than
  duplicate it.
- A `/command` session doesn't update `last_agent_session`, so an agent
  reached by a hand-back from `/review` gets JARVIS's context summary, not the
  full `prior_session` (pre-existing gap).
- **Deterministic pipelines are the next step for repeatable processes.**
  Content creation has steps that always run in the same order
  (review → cover image → publish/promote) and don't need an agent to decide
  the order. The planned shape is a Scenario C Tier 1 workflow
  ([multi-agent-architecture.md](../engineering/multi-agent-architecture.md#5-scenario-c-agent-communication--workflows)),
  with one addition the Tier 1 sketch lacks: steps that wait for the user
  (the user writes the prose and approves each step). Trigger: the same
  sequence run by hand a third time, or a second deterministic process
  appears. Hand-back stays the fallback for conversations that leave the script.

### Related ADRs
- ADR-020 (Agent Delegation via Tool Calling)
- ADR-022 (Capability Distribution — Orchestrator vs Subagent Tools)
- ADR-026 (Agent-Skill Binding and Delegation Context)

---

## ADR-039: Retire the Developer Agent

**Date**: 2026-09-30
**Status**: Accepted — supersedes ADR-028, amends ADR-034 §1

### Context

The developer agent (`/develop`, milestone DEV-01, ADR-028) was a small coding
harness inside JARVIS: codebase read tools, git tools, scoped file writes, a
pytest runner and a mutation-test runner (16 tools in the `dev_tools` group).
ADR-034 (2026-08-19) already decided that coding harnesses are commodities and
delegated coding to Claude Code, but kept DEV-01 as a "tiny-edit fast path".

What the record shows since then:

- **No use.** None of the 16 dev tools was called in the 41 native JARVIS
  sessions under `data/conversations/` (the other 162 files there are imported
  ChatGPT and Claude conversations); no user message starts with `/develop`; no
  commit in the repo was authored by the agent. The last functional change to
  the agent was on 2026-04-03. The fast path ADR-034 kept was never taken.
- **Reachable without asking for it.** JARVIS could delegate to it from the GUI
  (`apps/gui/server/bridge.py` → `build_delegate_agent`) without anyone typing
  `/develop`. Cortex vault search is a shared tool every agent gets, so
  untrusted text (notes, clipped web content) and pytest execution sat in one
  agent: untrusted input, private data and code execution together.
- **The write scope could be escaped.** `_check_allowed` in
  `project_write_tools.py` compared the raw relative path with `startswith`, so
  `config/../.github/workflows/x.yml` passed a `config/` scope. `config/` in
  scope also allowed editing `config/local.yaml`, which holds MCP server
  commands. `--auto-confirm` (`AutoConfirmationHandler`) approved such writes
  without a human, although `developer-agent-roadmap.md` said that handler had
  been dropped.
- **The mutation runner wrote outside the guard.** `run_mutation_tests`
  rewrote `pyproject.toml` without going through the scope check, and mutmut
  doesn't run usefully on macOS anyway.
- **Open hardening items existed only because of it.** AON-01 "confirmation
  gate on the pytest runner" and the FilesystemGuard-bypass half of the AON-04
  item named the dev tool modules.

PR #79 turned the agent off by default (`developer.enabled: false`) as a first
step.

### Decision

Delete the developer agent and everything that only it used:
`packages/agents/developer/` (including `AutoConfirmationHandler`),
`packages/core/tools/{codebase,git,project_write,test,mutation}_tools.py`,
`scripts/generate_codebase_map.py` and `data/codebase_map.md`, the `dev_tools`
wiring in `session_factory.py`, the `--auto-confirm` CLI flag, the
`DeveloperSettings` model with its `config/default.yaml` block, the GUI
settings section, and JARVIS's developer-only delegation hint.

Coding work on JARVIS happens in Claude Code (local, remote, cloud or
scheduled sessions), which reads the repo's `AGENTS.md`. This reverses the
ADR-034 §1 clause that kept DEV-01 as a tiny-edit fast path and the plan to
turn `/develop` into a dispatcher; the rest of ADR-034 stands.

### Alternatives Considered

- **A. Thin dispatcher to Claude Code** (DEV-02 as rescoped by ADR-034) —
  `/develop` composes context and runs `claude -p`. Nobody has asked for it
  from a JARVIS front end, and Claude Code already runs from the terminal,
  the desktop app, the web and on a schedule. Building it now is speculative.
- **B. Freeze and harden** — fix `_check_allowed` (resolve before comparing),
  drop `config/` from scope, gate pytest behind confirmation, remove
  `--auto-confirm`, take the agent out of GUI delegation. Real work plus
  permanent test and mutation-audit surface for a feature with zero calls.
- **C. Retire (chosen)** — removes the attack surface and the maintenance
  surface at once. Tag `v0.27.0` is the restore point.

### Consequences

- About 2,700 lines of code and tests leave the repo; the agent list, tool
  groups and settings shrink by one entry each.
- Excessive agency is removed rather than guarded: no JARVIS agent can write
  repo files, run git or execute the test suite any more (OWASP LLM06
  Excessive Agency; NIST AI RMF Manage).
- Two roadmap items close by deletion: AON-01 "confirmation gate on the pytest
  runner" and the FilesystemGuard-bypass part of the AON-04 item. The
  quarantined web-digest job in that AON-04 line stays open.
- A leftover `developer:` block in `config/local.yaml` now fails validation at
  startup (`Settings` rejects unknown keys); delete it.
- `DEV` stays allocated as an initiative code (ADR-033: codes are never
  reused). DEV-02/DEV-03 remain in `developer-agent-roadmap.md` as
  trigger-gated ideas, not planned work.
- Golden case `10_delegation` now covers delegation routing with the
  researcher agent.

**Reversal trigger.** Build a thin dispatcher to Claude Code from scratch —
not by restoring DEV-01 — only if either happens:

1. Marco tries at least 3 times in one month to start a coding task from a
   JARVIS-only front end (e.g. Telegram) that Claude Code's remote, cloud or
   scheduled sessions can't serve, or
2. a JARVIS discovery job (DEV-03 idea) yields at least 5 actionable fixes a
   month.

### Related ADRs
- ADR-028 (Developer Agent — superseded by this ADR)
- ADR-034 (Context Hub Positioning — §1 amended by this ADR)
- ADR-033 (Initiative & Milestone Naming — `DEV` stays allocated)

---

## ADR-040: What JARVIS Is For — an Owned Daily Assistant and a Place to Learn

**Date**: 2026-09-30
**Status**: Accepted — amends ADR-034 (scope of "don't build what vendors ship")

### Context

The 2026-09-30 dossier revision (`docs/research/jarvis-deep-research-dossier.html`)
asked what JARVIS itself is still for, now that vendor products ship much of
what the AON roadmap planned:

- Claude merged Cowork into its main app (2026-09-16), with memory, scheduled
  tasks and phone access. Claude Code has Channels (Telegram) and Remote Control.
- OpenAI launched **Dots** (DevDay, 2026-09-29): always-on personal agents with
  their own cloud computer, connectors to more than 4,000 apps, reachable from
  ChatGPT, Slack and Teams. At launch the Pro tier excludes the EEA,
  Switzerland and the UK.
- JARVIS's own use dropped: 15 native sessions in February 2026, 20 in March,
  2 in April, none from May to August, 4 in September. (The other 162 files in
  `data/conversations/` are imported ChatGPT and Claude conversations; the most
  recent imported conversation dates from April 2026.)

ADR-034 read "harnesses are commodities" as a reason not to build what vendors
already provide. Applied to the whole assistant, that reading would shrink
JARVIS to a context export for other tools. The pre-mortem in the dossier
named that as a likely end state.

Marco's answer (2026-09-30): JARVIS exists so he can **try new things and
learn**, **show his skills and experience**, **own** his assistant and **use it
every day**. It should be the **central place for all his conversations**,
imported from the AI tools he uses, and the place where he reaches everything
else (Obsidian, Things 3 and so on). Over time it should **grow into his
personal assistant**; Dots is the kind of end state he finds interesting. He
knows he can't compete with those products, and that isn't the point.

### Decision

1. **Purpose.** JARVIS is Marco's owned, local-first personal assistant and his
   learning and portfolio platform. Its value is measured by learning, by what
   it lets him show and write about, and by daily use, not by whether it beats
   commercial assistants.
2. **Amend ADR-034.** "Harnesses are commodities" stays true for *coding*
   harnesses (ADR-039 retired the developer agent on that basis). It no longer
   rules out building assistant features that vendors also ship (scheduled
   jobs, phone access, always-on agents) when the build teaches something or
   gets JARVIS used daily. P1 still applies: each such feature names its
   trigger, and a learning goal counts as a trigger only when it names what is
   being learned. (Amended 2026-10-30: the write-up condition is gone, see below.)
3. **The conversation archive is core.** The existing importers (ChatGPT,
   Claude conversations, Claude memories and projects — CTX, see
   `docs/engineering/architecture.md`) are part of JARVIS's purpose, not a side
   feature. Extending them means keeping the archive current, adding sources,
   and making it reachable from other tools through Cortex (HUB).
4. **North star.** A Dots-like assistant: always on, able to act across
   Marco's own apps, reachable from the phone. It is built local-first and in
   small steps, each shippable on its own.
5. **Usage is a success measure.** Native JARVIS sessions per week are counted
   and reviewed. Low use steers priorities toward work that brings Marco back
   to JARVIS; it is not a reason to shrink the scope.

### Amendment (2026-10-30) — write-ups don't decide what gets built

§2 made a write-up a condition for a learning goal to count. Write-ups became optional on
2026-10-05 (practice P6), because not every topic is worth a post, so the condition is dropped.
AON-02 is built for two reasons, both named by Marco: daily use, and learning how the work is
done. During the build the assistant explains what is being built, how and why. A write-up on
it is likely but stays his call.

### Alternatives Considered

- **Shrink JARVIS to a context hub** that only exports vault, context and
  conversations to vendor tools. Least maintenance, but it drops the learning,
  ownership and portfolio value this project exists for.
- **Compete with Dots feature by feature.** Not possible for one person and
  not the goal.
- **Owned assistant and learning platform, built in small steps (chosen).**

### Consequences

- The roadmap gets a **Current focus** order: finish AON-01, write the owed
  P6 write-up, then daily-use work first (refresh and extend the conversation
  archive, conversation recall via Cortex), then caching, then AON-02.
- AON-02 items that vendors also ship (Telegram, scheduled jobs) are no longer
  gated only on "a vendor can't do it"; learning and daily use count as
  reasons, with the P1/P6 conditions above.
- `docs/product/vision.md` states this purpose and the north star.
- Non-goals keep "not a coding harness" (ADR-034, ADR-039) and add "not a
  competitor to commercial assistants".

### Related ADRs
- ADR-034 (Context Hub Positioning — amended: the commodity argument applies to coding harnesses, not to the assistant itself)
- ADR-039 (Retire the Developer Agent)
- ADR-029 (Cortex — the reach for the conversation archive)

---

## ADR-041: Where Each Kind of Data Lives

**Date**: 2026-10-02
**Status**: Accepted — all paths fixed 2026-10-02

### Context

ADR-040 made the conversation archive and a growing personal memory part of
JARVIS's purpose. A fresh Claude export (2026-09-30) showed how many places now
hold overlapping data about Marco:

- **Claude's own memory** is now a set of dated files in `/areas`,
  `/projects/<id>`, `/topics` and `/people`, the same structure as the Obsidian
  vault. Claude projects carry their own documents and memory.
- **JARVIS's repo** holds, gitignored under `data/`: the conversation archive
  (234 files, of which 193 imported), the context files (`soul.md`,
  `preferences.md`, `personal_context.md`, `professional_context.md`,
  `current_focus.md`, `reader_persona.md`, generated `tasks.md`), outcomes,
  pattern cards, one brainstorm note, the ChromaDB index, CLI history and the
  GUI token.
- **Cortex** keeps a ChromaDB index of the vault (`cortex/data/`).
- **The vault** holds notes, projects, areas and people. **Things 3** holds tasks.

Problems with the current layout:

1. **The same entity in several places.** One project can exist as a Claude
   project, a Claude memory folder, a vault note, a file under
   `data/context/projects/` and a Things project.
2. **Imports overwrite current facts.** `packages/core/importers/claude_context.py`
   rewrites `personal_context.md` and `professional_context.md` wholesale,
   replaces "top of mind" in `current_focus.md` and deletes `profile.md`, with
   no date comparison. It also expects the old export format and no longer
   matches the 2026-09 export.
3. **Data inside a code repo.** Gitignored files are not in git worktrees, so
   agents working in a worktree (Claude Code's parallel tasks) see no context
   and no conversations. Nothing backs the data up.
4. **No dates or sources on facts**, so there is no way to tell which of two
   statements is current, and context exported to other tools can come back in
   the next import as if it were new (a feedback loop).

### Decision

**1. Four homes, one per kind of data.**

| Data | Home | Written by | Read by |
|---|---|---|---|
| Authored knowledge: notes, projects, areas, people | Obsidian vault | Marco; JARVIS only with approval | JARVIS, Cortex |
| **Memory**: short dated facts about Marco, plus today's context files (soul, preferences, personal and professional context, current focus, reader persona) | **Obsidian vault**, one dedicated folder | JARVIS and importers *propose*, Marco approves | JARVIS, other tools via Cortex/HUB |
| Tasks | Things 3 | Marco | JARVIS (read-only, ADR-037) |
| Machine data: conversation archive (native and imported), raw exports, outcomes, prompt history, pattern-card output | **Data home**: `/Users/marcobraun/Documents/03 Resources/JARVIS/data`, outside every repo, synced by iCloud (Desktop & Documents) and backed up by Backblaze | JARVIS, importers | JARVIS, Cortex |
| Indexes: JARVIS RAG, Cortex ChromaDB | **Local, unsynced, not purged**: `~/Library/Application Support/JARVIS/indexes/` and `~/Library/Application Support/Cortex/indexes/` | Indexers | JARVIS, Cortex |
| Caches: generated `tasks.md`, anything re-created at each start | **Local, purgeable**: `~/Library/Caches/JARVIS/` | JARVIS | JARVIS |
| Machine-local state: CLI history, GUI token (file mode `600`) | **Local, unsynced**: `~/Library/Application Support/JARVIS/` | JARVIS | JARVIS |

Everything else points to the home instead of copying it. A Claude project
maps to its vault note by ID; JARVIS does not keep its own project files.

**2. Data is synced, indexes are local.** Indexes are database files that are
written constantly; a synced copy taken mid-write is corrupt, iCloud resolves
conflicts by keeping two files the database does not know about, and offloaded
placeholders make an index unreadable. Indexes hold nothing that isn't in the
data or the vault, so they are rebuilt instead of backed up (JARVIS re-indexes
`data/conversations` at startup; Cortex via `POST /index/refresh`). A rebuild
re-sends the text to the embedding model (`text-embedding-3-small` via
OpenRouter), so it costs a little time and money.

**3. Facts carry a date and a source.** Every memory fact records when it was
last true (`updated`) and where it came from (`source`: `marco`, `jarvis`,
`claude-export`, …). Facts that expire (current focus, "working on X") also
carry a review-by date.

**4. Imports propose; they never overwrite.**

- **Conversations** are append-only, keyed by the source's ID. A conversation
  continued at the source replaces its earlier copy; nothing else changes.
- **Facts** from an import become proposals with a diff, approved like vault
  writes today (human oversight, EU AI Act Art. 14). An imported fact newer
  than the current one is proposed as an update; an older one is shown as a
  conflict or dropped, never applied. Anything Marco wrote in the vault wins
  over an import.
- **Facts JARVIS exported** (source `jarvis` or `marco`) are recognised when
  they come back in a later import and are not proposed again.
- **Deletions at the source** do not delete from the archive; a fact replaced
  or removed at the source is marked superseded.
- **Raw exports are kept** in the data home as the record of origin, and each
  importer states which export format it reads.

**5. The import hub.** The existing importers (ChatGPT, Claude) become one
import step that writes conversations to the data home and fact proposals to
the memory review. Sources are added one at a time; Claude Code sessions come
next, because Claude Code keeps only about the last 30 days on disk. ChatGPT
is low priority.

**6. Conversations are searchable from other tools.** Cortex indexes the
conversation archive as a source, so Claude Code and other harnesses can
recall them (HUB-02). Marco agreed because these conversations come from
Claude and other harnesses in the first place. Login history and account data
from exports are never imported.

### Alternatives Considered

- **Move the data into the Cortex service.** Rejected: Cortex is a search
  index ("index, don't proxy", HUB source policy) and its store can be rebuilt;
  making it the store of record would mix the two. Cortex reads the data home
  instead.
- **Memory in the data home instead of the vault.** Rejected by Marco: in the
  vault he can see and edit it in Obsidian, next to the notes it points to.
- **Everything in the vault, including conversations.** Thousands of JSON
  files would clutter the vault and Cortex would index them as notes.
- **A private git repo for the data.** Gives history but puts private
  conversations on GitHub.
- **Keep data in the repo.** Invisible to worktrees, no backup.

### Consequences

- Moving is mostly configuration: every path is already a setting
  (`paths.conversations_dir`, `paths.context_dir`, `paths.prompt_history_dir`,
  `outcomes.dir`, `rag.db_path`, `pattern_cards.output_dir`). They are joined
  onto the repo root, so absolute paths work; `~` is not expanded. A few
  scripts and the importers default to `data/…` and need to read the settings
  instead. Context files move into the vault folder; the rest into the data
  home; indexes are rebuilt in their Application Support folders rather than
  moved.
- Indexes go to Application Support, not Caches: macOS may empty
  `~/Library/Caches` when disk space runs low, which would trigger a full,
  paid re-embedding without warning. Backblaze will likely back up the index
  folders (about 0.5 GB, harmless; they can be excluded).
- `tasks.md` is written into `paths.context_dir` today. When the context files
  move into the vault it needs its own path setting pointing to the cache
  folder, so the vault doesn't get a file rewritten at every start.
- The data home is `/Users/marcobraun/Documents/03 Resources/JARVIS/data` (chosen 2026-10-02). It lives in iCloud's Desktop & Documents sync, so the folder must be kept downloaded ("Keep Downloaded", or "Optimize Mac Storage" off) and only one Mac runs JARVIS against it.
- `claude_context.py` must not be run. It is replaced by an importer that reads
  the 2026-09 memory-file format and produces proposals.
- `paths.learned_facts` is a setting with no consumer (`packages/core/settings.py`);
  it is removed or becomes the memory folder setting.
- The one note in `data/brainstorms/` was written by Claude in a session, not by
  Marco; it is project knowledge about JARVIS and moved to the JARVIS project
  folder in the vault (`02 – Projects/Private/JARVIS/Brainstorms/`, tagged
  `assist: [prose]`). Corrected 2026-10-03; an earlier wording called it
  authored knowledge.
- **Two JARVIS folders in the vault, two jobs:** `02 – Projects/Private/JARVIS/`
  holds notes about JARVIS as a project (project memory, brainstorms);
  `07 – Personal System/JARVIS/` holds what JARVIS knows about Marco (soul and
  memory). Project knowledge never goes into the memory folder.
- iCloud "Optimize Mac Storage" must be off for the data home, or importers and
  indexers must detect placeholders.
- Imported conversations contain AI-written text and never feed the voice
  profile (P7).
- Work is tracked as HUB-03 in `roadmap.md`.

### Amendment (2026-10-05) — the archive gets its own folder

The conversation archive and the raw exports are not JARVIS's alone: they
hold Claude, Claude Code and ChatGPT conversations, and Cortex will read them
(HUB-02). They moved out of the data home into a neutral folder,
`/Users/marcobraun/Documents/03 Resources/AI Conversation Archive/`
(`conversations/`, `imports/`), before Cortex became a second reader. The
data home `03 Resources/JARVIS/data` keeps JARVIS's own working data
(outcomes, prompt history, pattern-card output, soul history). Same rules as
above: iCloud-synced, kept downloaded, written only by JARVIS and its
importers. Indexes are unchanged; they store conversation IDs, not paths.

### Related ADRs
- ADR-040 (What JARVIS Is For — the archive and memory are core)
- ADR-034 (Context Hub Positioning) and ADR-029 (Cortex) — Cortex indexes, it does not store
- ADR-037 (Things 3 read-only)

---

## ADR-042: Personal Intelligence over HTTP, Not MCP

**Date**: 2026-10-28
**Status**: Accepted — the residual risk it accepts for `fetch_url` is superseded by [ADR-045](#adr-045-outbound-tools-need-approval-per-call) (2027-01-01)

### Context

Personal Intelligence (`cherubeam/personal-intelligence`) is the suite's
dashboard app. Its first topic is Marco's professional direction: a weekly
**direction map** clusters what he writes, reads and asks into 30 themes, labels
their trends, and has an LLM propose role directions. Its intent says JARVIS
should answer "what's new on my career topic?" from it and report suite
health (its INTENT §3; spec INT-01). Its API is local HTTP on
`127.0.0.1:8200`; every route needs the Bearer token (SEC-02, SEC-04, SEC-05).

The suite rule is **API first; MCP only where HTTP can't serve** (its INTENT
§4). JARVIS consumes Cortex over MCP (ADR-034, HUB-01) because Cortex serves
every harness, not just JARVIS. Personal Intelligence has one consumer and two
read-only routes.

What the answer has to respect (its specs):

- **Size.** The current map is ~145 KB of JSON (about 36k tokens), mostly
  representative-note excerpts. Token cost is a design criterion here.
- **Degraded runs (OPS-05, DM-09).** When every LLM naming call fails, theme
  names are tag-based. The app keeps the last fully named map as current and
  lists newer degraded runs beside it (`newer_degraded_runs`); snapshots from
  before that rule carry no `degraded` flag and are recognised from content.
- **Hypotheses (DM-08).** Theme names, summaries and role directions are LLM
  output; they must reach Marco as hypotheses.
- **Unstable ids (DM-05).** Theme ids and boundaries change between runs, so
  a theme id can't be compared across snapshots.
- **Untrusted text (SEC-09; OWASP LLM01).** The map holds vault text (titles,
  tags, excerpts, saved third-party articles) and LLM text derived from it,
  which lands inside JARVIS's prompt next to tools that act (`fetch_url`,
  vault writes with approval).

### Decision

- **Two native tools over HTTP**, `career_direction_map` and `suite_health`
  (`packages/core/tools/personal_intelligence_tools.py`, client in
  `packages/integrations/personal_intelligence/`), in a `personal_intelligence`
  tool group that JARVIS gets when `personal_intelligence.enabled` is on. No
  MCP server: no other harness needs it yet.
- **The token** is read at each call from `PI_API_TOKEN`, else the app's token
  file. It is never a setting (so `GET /api/settings` can't hand it to a
  browser, as with `gui.token_file`), never logged, never in an error message
  or tool result.
- **Status first.** The result starts with the map's state: OK, partly tag-named,
  DEGRADED (flag or content rule), or tags only; then LLM error count and any
  newer degraded runs, which JARVIS is told to mention.
- **Condensed, not passed through.** Rising and new themes with summary, tags
  and three example note titles; falling and other themes one line each; role
  directions with rationale and test; the app's caveats. Note excerpts are
  dropped. ~10 KB (~2.7k tokens) on the 2026-10-28 map.
- **Current state only.** "What's new" is the snapshot's own rising and new
  themes (recent half of the trend window against the prior half). No diff
  between snapshots: ids don't match across runs, and matching by name or notes
  would be a heuristic the app itself doesn't offer. If a diff is wanted, it
  belongs in the app's API.
- **Hypotheses and data are labelled in the result.** Reporting rules sit
  above the data: LLM text is a hypothesis; ids are snapshot-local; text in
  the data block is data. All snapshot and service text sits inside
  `<untrusted_data>` markers, flattened to single lines, truncated, with marker
  look-alikes neutralised so the text can't close the block.
- Tracked as HUB-04.

### Alternatives Considered

- **MCP server in Personal Intelligence.** Rejected by the suite rule: one
  consumer, plain GET routes, and an MCP server is one more process to run.
  Revisit when a second harness (Claude Code) needs the map.
- **Pass the JSON through.** 13× the tokens per question, and the excerpts are
  the largest block of untrusted vault text in it.
- **Diff snapshots in JARVIS by theme name or notes.** Names change between
  runs even on the same clusters (DM-05), so the diff would report renames as
  news.
- **Strip all free text, send only numbers.** Safest against injection, but
  the answer then can't say what a theme is about or what the directions are.

### Consequences

- Measured 2026-10-28: a real JARVIS turn on GPT-6 Luna chose
  `career_direction_map` on its own, led with the rising themes and called the
  role suggestions LLM hypotheses ($0.002). It did not label the theme names
  themselves as LLM-written.
- **Residual LLM01 risk.** Markers and rules are instructions, not a boundary;
  a model can still follow injected text, and JARVIS has `fetch_url`, which
  could carry data out. The exposure is no larger than Cortex search, which
  already puts vault text in the same prompt; this tool adds LLM summaries made
  under the app's data-only prompts (SEC-09) and drops excerpts. Trigger to
  do more: JARVIS gets a tool that acts without approval *and* sends data
  outward beyond `fetch_url`, or runs unattended (AON-02).
- Default off; turned on per machine in `local.yaml`, like Readwise.
- When the app's contract changes (API-01), these tools follow; the format
  reads every field defensively and treats missing ones as absent.

### Related ADRs
- ADR-034 (Context Hub Positioning) — Cortex is MCP because every harness uses it
- ADR-039 (Retire the Developer Agent) — untrusted text and acting tools in one agent
- ADR-041 (Where Each Kind of Data Lives) — the app follows the same homes

---

## ADR-043: The Morning Briefing Says What Is Due in the Decision Journal

**Date**: 2026-11-18
**Status**: Accepted

### Context

Personal Intelligence builds a **decision journal** from Marco's hypothesis
notes: each open hypothesis has a review date and a test with a start, an end
and a result (its specs DJ-02, DJ-10). The journal is a page he has to visit,
so a date can pass unseen. He decided on 2026-11-17 that the dates should come
to him through the morning briefing (its INTENT §7 question 11; spec INT-02).

What the briefing has to respect:

- **A weekly snapshot.** The journal is rebuilt on Sundays. Its own day counts
  and its "needs attention" list are as of that build, up to a week old.
- **No warning before a date.** The app flags a review date only after it has
  passed (DJ-10). The briefing is where "coming up" is first needed.
- **Untrusted text (SEC-09; OWASP LLM01).** Note titles and the app's problem
  lines quote vault text.
- **Unattended.** The briefing is a fixed pipeline: one model call, no tools
  (AON-02).

### Decision

- **One more source in the fixed pipeline**, read from
  `GET /api/topics/career/decision-journal` with the same client and token
  rules as ADR-042. No new tool, no agent.
- **Code decides what is due, not the model.** `format_journal_due` compares
  the journal's dates with today and writes the day counts: a review date
  within `briefing.journal_days_ahead` days (default 7), today, or passed; a
  test whose end has passed without a result; and the app's "needs attention"
  reasons. A date counts as passed from the day after it, as in the app. The
  app's own "has passed" lines are dropped in favour of today's count, so
  nothing is named twice.
- **Nothing due, nothing said.** The section is left out of the prompt and of
  the briefing. With no journal yet (404) or the app switched off, the same.
  If the app can't be reached, the section says "not available", like every
  other source, because then a date could be missed.
- **Titles, dates and reasons only.** Each line is flattened, truncated and
  fenced as untrusted data. The test's text, the evidence links and related
  notes stay in the app.
- **A missing property export is said.** If the journal came without review
  dates (Cortex older than 0.10.0), one line says dates can't be checked.

### Alternatives Considered

- **Let the model work out what is due from the whole journal.** Date
  arithmetic by a fast model is unreliable, and it would send every
  hypothesis's test text each morning to say, on most days, nothing.
- **Trust the snapshot's "needs attention" list alone.** Up to a week late,
  and it never warns before a date.
- **A warning threshold in the app (DJ-10's "coming up").** The app renders
  for a visit, the briefing for a day; the threshold belongs to the reader
  that runs daily. The app can adopt one later without changing this.
- **A tool for chat (`decision_journal`), the reading part of DJ-09.** Not
  needed for the briefing. The client method and formatter built here are
  what such a tool would start from. Trigger: Marco asks JARVIS about a
  hypothesis in chat and it can't answer.

### Consequences

- From merge on, hypothesis titles and due reasons go to the briefing's model
  on days when something is due. Vault text of this kind (the daily note,
  tasks) already goes there.
- A note changed after the last journal build is reported in its old state
  until the next build; the section's first line carries the build date.
- A passed review date is repeated every morning until the note changes and
  the journal is rebuilt. Wanted: that is the reminder.
- Not confirmed: that Marco reads the briefing most days. The second way is
  a link to the dashboard in his weekly note template.

### Related ADRs
- ADR-042 (Personal Intelligence over HTTP, Not MCP) — client, token and fencing rules

---

## ADR-044: Things MCP Server, Read-Only Through a Tool Allowlist

**Date**: 2027-01-01
**Status**: Accepted — adds to ADR-037, which stays in force

### Context

Things 3.26 (2026-12-22) ships its own MCP servers as a public beta. The local
one (`thingscli mcp`, stdio) reads and writes everything in Things. The cloud
one can only add to-dos. ADR-037's Shortcut exports Inbox, Today and Upcoming,
without areas, so JARVIS can't look anything else up.

JARVIS's MCP client loaded every tool a server offers and ran calls without
asking. For Things that would include permanent deletion and app settings, in an
agent that also reads untrusted web pages.

### Decision

- **`allowed_tools` per MCP server.** Only the named tools are loaded, and the
  connection refuses calls to any other. Unset means all tools, so existing
  servers keep working.
- **Things gets `FindItems` and `GetListContents` only.** JARVIS stays
  read-only, as in ADR-037.
- **Orchestrator only.** The `things` group is not shared with specialists.
- **The Shortcut stays** for the startup task list and the morning briefing
  while the server is in beta.

### Alternatives Considered

- **Rely on the server's read-only/destructive hints.** The MCP spec calls them
  untrusted hints; an explicit list doesn't depend on them.
- **The cloud server.** It can't read, and once connected, devices on older
  Things versions stop syncing.
- **Writes behind a confirmation.** Possible later; nothing needs it yet.

### Consequences

- Any task JARVIS looks up goes to the model provider, not just the three lists.
- The allowlist fails open if the key is missing or misspelled: all tools load.
  The `[MCP]` startup line shows the count per server.
- Things' documentation doesn't list the tool names; they came from a
  third-party project ([cjse/things3-mcp](https://github.com/cjse/things3-mcp)).
  Marco confirmed on 2027-01-01 that exactly these two load and that a lookup
  works. If the beta renames one, JARVIS logs it and doesn't load it.

### Sources
- [Using AI Apps with Things (Beta)](https://culturedcode.com/things/support/articles/8842121/), read 2026-12-28

### Related ADRs
- ADR-037 (Things 3 via a Shortcut, Read-Only)

---

## ADR-045: Outbound Tools Need Approval per Call

**Date**: 2027-01-01
**Status**: Accepted — supersedes the `fetch_url` risk acceptance in ADR-042

### Context

The main agent reads untrusted text (web pages, saved articles), holds private
data (the vault, and past conversations through Cortex) and could send data out
without asking. A poisoned page could make it put private text into a URL and
call `fetch_url`, or `save_to_reader`, which makes Readwise fetch that URL
(suite threat model T4.1, T4.2; OWASP LLM01, LLM06, ASI01, ASI02). The
researcher and the reading assistant had the same mix, because every agent gets
Cortex. ADR-042 accepted this for `fetch_url` while Marco is present.
`fetch_url` also followed redirects to any address, including Cortex on
loopback and the LAN (T8.2).

### Decision

Marco's answer to threat model Q4: keep the tools, confirm each call.

- **Approval per call** for `fetch_url`, `save_to_reader`,
  `tag_readwise_document` and `move_readwise_document`, for every agent. The
  prompt shows the exact arguments: the whole URL, with invisible and control
  characters spelled out (EU AI Act Art. 14, human oversight).
- **The existing `ConfirmationHandler` interface is reused unchanged.** An outbound call
  is a `VaultDiff` of kind `outbound_call` whose lines are the arguments. One
  wrapper, `confirm_outbound()`, covers all tools; the CLI prompt and the GUI
  card stay the same.
- **Fails closed.** No answer in 10 minutes, no connected client, end of input,
  Ctrl-C or an error in the prompt: the call doesn't run.
- **Capability tags and a check.** Every tool says whether it is
  `untrusted_input`, `private_data` or `outbound`. Building an agent with all
  three and an unconfirmed outbound tool fails. A tool without tags counts as
  all three. A snapshot test records each agent's tools.
- **MCP servers** declare `capabilities`; without them each call asks. The
  server named `cortex` counts as reading only, so existing configs keep working.
- **Egress guard** for `fetch_url` (TM-13), copied with its tests from
  personal-intelligence: public addresses only, checked after DNS and on every
  redirect, connected to the checked address. Copied, not imported, because the
  apps share no package.

### What doesn't count as outbound

- **Calls to model providers** (chat, embeddings, card images): covered by the
  data policy in TM-10, not by a prompt per call.
- **`track_recommendation` and card files**: written to JARVIS's own store. A
  tracked item reaches a prompt only after Marco has reviewed it.

### Open

- **`web_search` still runs unconfirmed**, as the one named exception
  (`ACCEPTED_UNCONFIRMED`). Only search engines see the query, so a page can't
  collect it. But `ddgs` 9.11.4 in its default mode always asks
  Wikipedia and Grokipedia, then, until it has enough results, more engines in
  random order (Brave, DuckDuckGo, Google, Mojeek, Yahoo, Yandex). Marco decides
  between accepting this (pinned to one engine) and confirming it.
- **`search_conversations` still reaches every agent** (TM-17). Marco decides
  which agents keep it.

### Alternatives Considered

- **Remove web tools from agents with private data** (TM-12 as written). Needs
  a separate research agent, which doesn't exist for JARVIS yet.
- **An allowlist of domains.** Doesn't fit research, and an allowed site can
  still carry data in its URL.
- **A second confirmation interface for tool calls.** More code in the CLI and
  GUI for the same yes or no.

### Consequences

- Reading three pages means three prompts. If that leads to clicking yes
  unread, the control is worth little (ASI09): then move web reading to an
  isolated research agent instead of loosening the prompt.
- Approval covers the URL shown. The site may redirect to another public
  address, which isn't asked about again.
- Readwise tag and move prompts show the document id, not its title.
- Pages served on the LAN or loopback can't be fetched any more.
- Known limit: the guard's size cap counts decompressed bytes, chunk by chunk.
- The morning briefing is not affected: one model call, no tools.

### Related ADRs
- ADR-039 (Retire the Developer Agent) — untrusted text and acting tools in one agent
- ADR-042 (Personal Intelligence over HTTP, Not MCP) — the acceptance this replaces
- ADR-044 (Things MCP Server, Read-Only Through a Tool Allowlist)
