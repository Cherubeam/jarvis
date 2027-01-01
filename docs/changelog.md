# Changelog

All notable changes to Jarvis will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Security — OpenRouter calls only use zero-data-retention routes (2027-01-01)

- Every OpenRouter request (LLM calls, card and outcome embeddings, images on an
  `openrouter/` model) now demands a route that keeps no data and doesn't train on
  it: `provider: {"zdr": true, "data_collection": "deny"}`. Reasoning settings, the
  Auto Router block and other provider preferences are kept. Suite threat model
  TM-10 (OWASP LLM02 sensitive information disclosure; NIST AI RMF MANAGE 1.3).
- **Behaviour change:** a model without such a route now fails with a 404 instead of
  answering. `qwen/qwen3.5-flash-02-23` is one; only the benchmark script still lists it.
- Not covered: the default pattern-card image model calls Google directly and has no
  such switch. It stays off by default
  ([deployment.md](engineering/deployment.md#zero-data-retention)).
- Tests read the JSON that the pinned LiteLLM really sends. For embeddings and images
  it nests `extra_body` where OpenRouter doesn't look, so those pass `provider` directly.

### Security — Tools that send data out ask first (2027-01-01)

- `fetch_url`, `save_to_reader`, `tag_readwise_document` and
  `move_readwise_document` need your approval on every call, in the CLI and the
  GUI. The prompt shows the whole URL or the exact change; without an answer the
  call doesn't run (human oversight, EU AI Act Art. 14; OWASP LLM01, LLM06,
  ASI01, ASI02). [ADR-045](product/decisions.md#adr-045-outbound-tools-need-approval-per-call)
  replaces the risk ADR-042 accepted.
- **Behaviour change:** MCP servers ask before every call unless their new
  `capabilities` setting says they don't send data out. `cortex` is exempt; for
  `things`, add the line from the [setup](engineering/deployment.md#example-things-3-read-only).
- `fetch_url` reaches public addresses only, also after a redirect: no loopback,
  LAN, tailnet or link-local (suite threat model TM-13). The guard and its tests
  are copied from personal-intelligence.
- Every tool is tagged with what it can do. An agent that could read untrusted
  text and private data and send data out unasked isn't built (TM-12); a snapshot
  test lists each agent's tools. `web_search` is the one exception, pending a
  decision.
- The GUI approval card wraps long lines, so a long URL can't run off screen.

### Added — Tool allowlist for MCP servers, and Things lookups (2027-01-01)

- `mcp.servers.<name>.allowed_tools` limits which of a server's tools JARVIS
  loads and may call. Unset keeps the old behaviour (all tools). A listed
  name the server doesn't offer is logged as a warning.
- The orchestrator picks up the tool group `things`, so Things 3.26's own MCP
  server can be added read-only
  ([setup](engineering/deployment.md#example-things-3-read-only),
  [ADR-044](product/decisions.md#adr-044-things-mcp-server-read-only-through-a-tool-allowlist)).
  The Shortcut still provides the startup task list.
- The `[MCP]` startup line shows the tool count per server and names a server
  that failed to connect, instead of one total.

### Changed — The GUI gets the "Journal" look (2026-11-21)

- A restyle of the existing views; no view, route or behaviour was added or
  removed. Neutral greys with one accent replace the slate and cyan palette.
  The assistant's answers are set in a serif, what you typed and all metadata
  in mono. Cards, coloured left borders, stat tiles and pills are gone.
- A line of text links at the top replaces the icon rail (`TopNav.tsx`).
- Chat rows have a gutter (the time of your turn, a specialist's name), a
  reading column of at most 640px and a margin that carries tokens, cost and
  timing. The per-answer stats are now stacked in that margin instead of the
  bracketed one-line format; the CLI keeps that format.
- Tool calls are one muted line that unfolds; a vault-write approval is set
  off by rules instead of a box, with its diff inline.
- Tweaks: the accent choices are `blue` (default), `steel`, `teal`, `amber`,
  `rose`; "answers: serif | mono" replaces the mono/sans switch. Stored
  tweaks from before are ignored (new storage key).
- Per-agent pastel hues are dropped; every agent uses the accent.
- Home, History, Settings and Outcomes follow the same rows: the History
  list shows each conversation's date in the gutter and its agent, message
  count and cost in the margin; the detail pane's stat tiles are a short
  list; filters are text links. Settings shows a field's description under
  its label instead of in a "?" tooltip.
- The Agents overview is a directory instead of a card grid: per category a
  heading, then one entry per agent with its description, command, tool
  count and last use. Only the agent's name is the link. Agent Detail keeps
  its tabs and editors without card chrome; in the Versions and Includes
  lists only a missing file or an error is red.
- Keyboard focus is visible again on buttons: the focus ring is forced, since
  an inline `all: unset` on most buttons had removed it.
- No font files are bundled: the serif stack uses faces that ship with macOS
  and iOS. Tokens and rules: [design/tokens.md](design/tokens.md),
  [engineering/gui.md](engineering/gui.md#visual-identity-rules).
- `.claude/launch.json` gains `jarvis-gui-preview` (port 8125) for looking at
  a change while another instance holds 8123.

### Added — The morning briefing says what is due in the decision journal (2026-11-18)

- The briefing reads Personal Intelligence's decision journal and names what
  is due: a review date within `briefing.journal_days_ahead` days (default 7)
  or passed, a test past its end without a result, and the app's "needs
  attention" reasons. Code compares the dates with today; the model only
  words the lines. With nothing due, the briefing has no such section.
  personal-intelligence INT-02, [ADR-043](product/decisions.md#adr-043-the-morning-briefing-says-what-is-due-in-the-decision-journal).
- Titles, dates and reasons only, fenced as untrusted data (OWASP LLM01); the
  briefing stays one model call with no tools.
- `PersonalIntelligenceClient.decision_journal()`; `journal_days_ahead` in the
  Briefing settings section of the GUI.

### Changed — Agent instructions live in `AGENTS.md` only (2026-11-16)

- `.claude/CLAUDE.md` removed. Claude Code reads `AGENTS.md` itself since
  v2.1.277, and a `CLAUDE.md` in the repo makes it skip `AGENTS.md`. The
  pointer's branch rule is already in `AGENTS.md`. Its plan-review rule, which
  only Claude Code can follow, moved unchanged to `.claude/rules/plan-review.md`.
  Cross-project practice P9.

### Changed — Conversation recall needs an opt-in flag (TM-17, 2026-11-08)

- Since Cortex v0.9.0, `search_conversations` is offered only to MCP clients that
  start `cortex-mcp` with `CORTEX_MCP_CONVERSATIONS=1` (suite threat model TM-17,
  OWASP LLM02, ASI03). JARVIS keeps recall by setting it in `env` on its `cortex`
  server entry in `local.yaml` (set 2026-11-08); the deployment guide shows how.
  Claude Code, registered at user scope without the flag, no longer sees the
  conversation archive. Every JARVIS agent still gets it through `shared: true`;
  narrowing that stays open with TM-12.

## [0.37.1] - 2026-10-31

No code changes: docs for Cortex's `read_context` (Cortex v0.8.0), and stale docs corrected.

### Fixed — Stale docs (2026-10-31)

- Roadmap status of AON-02 and HUB-02, the Cortex tool lists, the scripts tree,
  and the README feature list now match what shipped.

### Changed — Specialists can read context files through Cortex (HUB-02, 2026-10-31)

- Cortex's new opt-in `read_context` tool arrives through the shared MCP server.
  Only the main agent has context files in its prompt, so this gives specialists
  access for the first time. No JARVIS code changed.

## [0.37.0] - 2026-10-31

### Added — Morning briefing runs on its own at 07:30 (AON-02, 2026-10-30)

- `scripts/launchd/install.sh` installs a LaunchAgent that runs the job daily.
  A run missed during sleep starts on wake. Paths are resolved at install
  time, so nothing machine-specific is committed.
- First launchd run: all sources available, task list exported fresh, $0.0016.
  First run started by the clock (2026-10-31, 07:30): exit 0, nothing missing,
  $0.0014.

### Added — Morning briefing on the GUI home screen (AON-02, 2026-10-30)

- The home screen shows the newest briefing above the tasks: when it was
  written, what it cost, and which sources were missing. If the job didn't run,
  it keeps the last one and says which day it is from.
- New Briefing section in GUI settings. `briefing.*` applies without a restart.

### Changed — The briefing reviews yesterday's daily note (2026-10-30)

- At 07:30 today's note rarely exists, so the job now reads yesterday's and
  opens with a short Yesterday section. With no note, the section is left out
  silently instead of saying "not available".
- Reading items are now markdown links, so they are clickable in the GUI.

### Fixed — Model text can no longer run code in the GUI (2026-10-30)

- The chat and briefing markdown renderer built links without checking them:
  a `javascript:` URL or a quote in a link quoted from an untrusted source
  could run in the page (OWASP LLM05 improper output handling). Only `http(s)`
  links are clickable now, quotes are escaped, and links open in a new tab.

### Fixed — Things export no longer hangs (2026-10-30)

- `shortcuts run` reads input from stdin and hung when it inherited an open
  pipe, so the export hit its 10 s timeout and JARVIS kept an old task list
  (seen at GUI start and in the briefing job). stdin is now closed: three runs
  that timed out at 20 s became 1.2-1.4 s.

### Added — Morning briefing job, started by hand (AON-02, 2026-10-30)

- `jarvis run-job morning-briefing` gathers Things tasks, the latest daily
  note, recommendations due for review, the career direction map and the
  newest Reader items, then writes a short briefing to `briefing.dir`.
- A fixed pipeline, not an agent: one model call with no tools, so
  instructions planted in a reading item have nothing to act on (OWASP LLM01).
  Source text is fenced as untrusted data, and LLM-written career themes are
  called hypotheses (human oversight, EU AI Act Art. 14).
- A source that fails costs only its section, which says "not available".
  Nothing can be asked in a job, so over `budget.monthly_usd` it makes no
  model call. Spend goes to the cost ledger as `purpose: job` (record-keeping,
  Art. 12).
- First live run on GPT-6 Luna: $0.0020 billed, ~7,100 prompt tokens. Task
  dates, career shares and the role direction matched their sources.
- The shared turn runner isn't needed for this job; the roadmap now says so.

### Changed — Why AON-02 gets built (2026-10-30)

- ADR-040 amended: a learning goal no longer needs a write-up to count as a
  reason, in line with write-ups being optional (P6). AON-02 is built for daily
  use and for learning, with each step explained as it's built.

## [0.36.0] - 2026-10-30

### Changed — AON-01 closed (2026-10-30)

- Roadmap: AON-01 (Harden) is complete. Three items stay open on purpose: the
  OpenRouter data policy (deferred), the deterministic stop condition (waits
  for the first unattended job) and a GUI budget card (backlog).

### Changed — Cortex requires a token (2026-10-28)

- Cortex's HTTP API now authenticates every request (suite threat model
  TM-01). The `cortex-mcp` server JARVIS starts reads the token itself, so
  JARVIS needs no code or config change. The deployment guide says where the
  token lives and why it stays out of `mcp.servers.cortex.env`.

### Added — Personal Intelligence over HTTP (HUB-04, 2026-10-28)

- **`career_direction_map`** answers "what's new on my career topic?" from
  the Personal Intelligence app (`GET /api/topics/career/direction-map`), and
  **`suite_health`** reports its services and weekly refresh
  (`GET /api/services`). Plain HTTP with the app's Bearer token, not MCP
  ([ADR-042](product/decisions.md#adr-042-personal-intelligence-over-http-not-mcp)).
  Off by default: `personal_intelligence.enabled` in `local.yaml`.
- The token is read per call from `PI_API_TOKEN` or the app's token file and
  never logged or returned.
- The map's status comes first: degraded runs (tag-based names, LLM errors)
  are named, and so are newer degraded runs the app kept out of the current map.
  Theme names, summaries and role directions are labelled LLM hypotheses (human
  oversight, EU AI Act Art. 14); theme ids are marked snapshot-local, so
  "what's new" is the snapshot's rising and new themes, not a diff.
- Snapshot text is fenced as untrusted data: flattened, truncated, and unable
  to close its own fence (prompt injection, OWASP LLM01). Note excerpts are
  dropped: ~10 KB (~2.7k tokens) instead of ~145 KB.
- Live check 2026-10-28: a JARVIS turn on GPT-6 Luna chose the tool on its
  own and reported the rising themes with role directions as hypotheses
  ($0.002).

### Fixed — Cortex setup points to its LaunchAgent installer (2026-10-28)

- `docs/engineering/deployment.md` said to start Cortex by hand
  (`uv run cortex`); it now points to `scripts/launchd/install.sh` in the
  Cortex repo.

### Added — Spend limits and a cost ledger (AON-01, 2026-10-10)

- **Per-turn limit** (`budget.max_turn_usd`, default $1.00): both tool loops
  add up the cost of their rounds and stop before the next model call once
  the turn has cost that much. The turn ends with "Stopped: this turn reached
  about $X of the $1.00 per-turn limit"; tool calls made so far are kept.
  Before, only the round cap (`max_iterations`, up to 15) bounded a turn,
  which on Opus with a large context could reach several dollars.
- **Monthly limit** (`budget.monthly_usd`, default $20): one notice per
  session at 80%. Above the limit the CLI asks once per session whether to
  continue, and a refused turn makes no model call (human oversight, EU AI
  Act Art. 14). The GUI shows the notice and continues; a GUI approval card
  for budgets is a backlog item.
- **Ledger:** one JSON line per turn (all its model calls) in
  `budget.ledger_dir/YYYY-MM.jsonl`: time, session, model, tokens, cost,
  billed or estimated (record-keeping, Art. 12). The content evaluator and
  the history summarizer call the model outside the turn, so their spend
  never showed up in a turn's cost; they now write their own lines. A JSONL
  file per month instead of the SQLite table the roadmap named: nothing
  queries it yet.
- Streamed costs are estimates that run about 36% low until OpenRouter's
  record arrives, so both limits count them at 1.5×.
- The GUI settings page has a Budget section.
- Deferred with a trigger: the deterministic stop condition per loop (tests
  pass, score reached) waits for the first unattended loop (AON-02 job).

## [0.35.0] - 2026-10-10

### Changed — Tool descriptions say where paths start (AON-01, 2026-10-09)

- **The problem:** the vault and blog tools mix two path bases. `read_note`,
  `read_blog_post`, `edit_note` and `edit_blog_post` want paths from the vault
  root. `create_note` and `list_notes_in_dir` work inside the agent's target
  folder, and `create_blog_post` inside the blog folder. The descriptions only
  said "relative to the vault root" and never named the folders. In a live
  review session (2026-10-08) the reviewer passed a blog-folder path it had
  from its prompt and got "file not found".
- **The change:** descriptions name the real folders (from config, at factory
  time) and say which tool's output feeds which: `list_blog_posts` returns
  vault-root paths and names the blog's actual subfolders;
  `list_notes_in_dir` says to put `<target>/` in front for `read_note` and
  `edit_note`; `search_notes` says it matches file names, not note contents,
  and that `**/` reaches subfolders. `evaluate_content` takes the text, not a
  path; `suggest_improvements` writes nothing and points to the edit tools.
- **Measured** with a probe that sends the real tool definitions and a request
  to the model, runs only the read-only tools, and records the paths
  (scratch script, not committed: it names private notes). Given a
  blog-folder path, the first read failed in 5 of 5 runs before (GPT-6 Luna
  3/3, Opus 5.5 2/2) and 0 of 5 after. Finding a slip-box note by name took
  Luna 1–4 searches before (7 in 3 runs), 1 per run after. Luna stopped guessing subfolder names
  ("drafts"). Tool schema for the vault read, blog and slip-box tools: 5,881 →
  6,034 characters (+2.6%), sent with every call that has these tools.
- The other tools (web, Readwise, cards, outcomes, delegation) were reviewed
  and left as they are; no failure was observed.

### Changed — OpenRouter data policy deferred (AON-01, 2026-10-09)

- Roadmap: the OpenRouter data-policy check moves to the end of AON-01 as
  deferred (it needs the owner to read the account's policies, and blocks no
  other item). Next are tool descriptions, then the cost ledger.

### Added — Usage measurement in `analyze_costs.py` (AON-01, 2026-10-08)

- Three reports over the conversation archive, native JARVIS sessions only
  (imports are recognised by `metadata.import_source`, older ones by tag):
  `--by sessions` (sessions per ISO week and front end, the ADR-040 usage
  measure), `--by spend` (spend per month, split into billed, estimated and
  legacy turns) and `--by caching` (billed turns per model with cache-read
  share and how many later turns read from the cache, the TOK baseline).
  `--by all` includes them. How to run: `docs/product/metrics.md`.
- Each assistant turn now logs the model that answered (`metadata.model`).
  Before, only the session's model was recorded, so a pinned agent's Opus
  turns looked like the session's GPT-6 Luna (record-keeping, EU AI Act
  Art. 12). Older turns are marked "(session)" in the caching table.
- `--by source` now reads `metadata.import_source` first, so Claude Code
  imports show as `imported/claude_code` instead of `imported/other`.
- First numbers (2026-10-08, after the backfill): 43 native sessions in 11
  active weeks; 5 billed turns, all GPT-6 Luna, 66% of their prompt tokens
  read from cache. No billed Anthropic turn yet, so the caching question for
  Opus stays open (P2: no conclusion from 5 turns).

## [0.34.0] - 2026-10-08

### Fixed — Specialists know whom to hand back to (2026-10-08)

- In a live test a `substack_publisher` session asked for a cover image wrote
  the image prompt itself instead of calling `hand_back_to_jarvis`, so the
  request never reached `substack_image_creator`. The tool's description only
  said "a deliverable another specialist handles" without naming any. It now
  lists every other specialist with its one-line description (the list JARVIS
  already gets for `delegate_to_agent`), and "don't improvise" now covers the
  model's own knowledge, not just notes and search results. With today's 14
  agents the description grows by about 1,100 characters, roughly 270 input
  tokens per specialist call (estimate at ~4 characters per token). Narrow specialist agency, OWASP LLM06.

### Fixed — No 4,096-token caps left for reasoning models (2026-10-08)

- `/daily-summary` (CLI and GUI) capped `max_tokens` at 4,096 to avoid
  credit errors, and the golden suite's judge did the same. Reasoning models
  (Opus 5.5 reasons by default on OpenRouter) spend part of that limit on
  thinking, which emptied an evaluation in #67. `/daily-summary` now uses the
  session's `models.default_max_tokens` (the CLI builds its own handler for
  it, so it passes the setting explicitly); the judge gets 16,000 like the content evaluator and the memory importer. The
  credit fallback still lowers the limit and retries when the balance is short.

### Removed — Uncalled `BaseSkill` (2026-10-08)

- `packages/skills/base.py` (`BaseSkill`, `SkillConfig`) had no caller
  outside its own tests: bound skills are prompt text for their agent, and
  `content-evaluator` runs through its tool. The roadmap item "skills don't
  send `temperature`" was about this dead path and is closed by deletion.
  `import_skill_module` moved to `packages/skills/registry.py`; the content
  evaluator's private copy of it is gone too.

### Changed — One copy of the agent tool assembly in the CLI (AON-01, 2026-10-08)

- `apps/cli/main.py` kept its own copies of `assemble_agent_tools`,
  `instantiate_agent` and `make_agent_vault_tools` from
  `apps/cli/session_factory.py`. They were not fully dead as the roadmap
  said: `main()` shadowed them, but slash commands (`/write` etc.) still
  called them. Both paths now use the `session_factory` functions, and the
  copies are gone (~90 lines). Behaviour is unchanged; delegation passes the
  session's confirmation handler as before. The tests moved to the
  `session_factory` functions, and one now checks that the handler reaches
  the vault write tools.

### Fixed — Memory importer dates undated decisions instead of leaving a placeholder (2026-10-08)

- The Claude memory importer's prompt now tells the model to date an entry
  the facts don't date (e.g. a decision log line) as "≤" plus the fact's date,
  meaning decided on or before it was recorded. Before, the model wrote an
  HTML-comment placeholder (`<!-- TODO(Marco): date -->`), which Obsidian
  rendered as an empty bold date (`****`). A test checks the rule is in the
  prompt; whether the model follows it shows at the next import review.

### Changed — Measurement prep documented (AON-01, 2026-10-08)

- Roadmap: current focus as of 2026-10-08 (v0.33.0 released, HUB-02 recall
  done). Measurement starts by running `scripts/backfill_billed_usage.py`,
  because the swap to billed usage runs at CLI exit and GUI save and leaves
  the last turn of a session estimated; two trigger-gated options for those
  leftovers are recorded under TOK (wait at exit, backfill at startup).
  Native sessions per month extended to October; the front-end field named.
  The caching plan's baseline step notes why it cannot run yet (2 billed
  messages in the archive).

## [0.33.0] - 2026-10-06

### Fixed — MCP servers no longer report a disconnect error on every exit (2026-10-06)

- `/exit` printed "MCP server 'cortex' disconnect error: Attempted to exit
  cancel scope in a different task than it was entered in" (same for `n8n`).
  Each MCP connection was opened in one asyncio task and closed in another,
  and anyio, which the MCP transports use, requires the same task. Each
  connection now lives in one task (`MCPConnection._lifetime`) that opens the
  transport, waits for `disconnect()`, and closes it. A new test checks that
  enter and exit run in the same task; it fails on the old code. Real
  shutdown errors are still logged, and no longer drowned out by this one.
  The remaining "stdin closed…" lines on exit are n8n-mcp's own output.

### Changed — Conversation recall comes from Cortex (HUB-02, 2026-10-06)

- **One conversation index.** JARVIS searches past conversations with
  Cortex's `search_conversations`, which every agent gets through the shared
  `cortex` MCP server as `mcp_cortex__search_conversations`. Removed:
  `packages/core/rag/indexer.py`, `searcher.py`, `embed_limits.py`,
  `packages/core/tools/conversation_recall.py` (`recall_conversations`) and
  their tests. JARVIS no longer embeds conversations at startup; Cortex's file
  watcher re-indexes a conversation seconds after it is saved and drops a
  deleted one, so the GUI delete route no longer touches an index.
- **What recall gained**: the archive's Claude, Claude Code and ChatGPT
  conversations are reachable from Claude Code too; an exchange now keeps all
  assistant text up to the next user message (the old pairing lost answers
  that followed a tool call); results filter by origin. Kept: query, date
  range, result count (≤ 20), newest first on near-equal scores, today's date
  in the tool description.
- **Scope of exposure** is set in Cortex: off unless enabled there, client-work
  projects excluded (`exclude_projects`). Data minimisation for the most
  private data class (OWASP LLM02:2025 Sensitive Information Disclosure; NIST
  AI RMF Manage). Known limit: Claude.ai conversations carry no project, so
  client work held there is indexed.
- **Cost note**: a 5-result call returns ~9,300 chars (~2,300 tokens; measured
  on 8 queries), more than the old 6,000-char cap. Not capped yet.
- The local RAG store (`rag.db_path`) keeps outcomes and deck cards; its old
  `conversations` collection is no longer read or written.

## [0.32.0] - 2026-10-06

### Decided — One conversation index (HUB-02, 2026-10-05)

- Cortex will hold the only index of the conversation archive. JARVIS's own
  RAG index (`packages/core/rag/indexer.py`,
  `~/Library/Application Support/JARVIS/indexes/rag`) is retired once
  Cortex's conversation search covers what `recall_conversations` does today
  (query, date range, result count). Until then both exist. Recorded in the
  roadmap (HUB-02); nothing changed in code yet.

### Changed — The conversation archive has its own folder (2026-10-05)

- Conversations and raw exports moved from the JARVIS data home to
  `03 Resources/AI Conversation Archive/` (`conversations/`, `imports/`):
  they hold Claude, Claude Code and ChatGPT conversations, and Cortex becomes
  a second reader in HUB-02. JARVIS's own working data stays in
  `03 Resources/JARVIS/data`. Moved by rename (358 + 29 files, byte counts
  identical); `paths.conversations_dir` and `paths.imports_dir` updated in
  `config/local.yaml`. ADR-041 amended.

### Changed — Raw exports moved out of the repo (2026-10-05)

- The seven raw exports from 2026-02-07 and 2026-04-09 (ChatGPT, Claude
  conversations, memories, projects; 34 MB, never committed) moved from the
  repo's `imports/` folder to the data home under `paths.imports_dir`, in the
  archive layout `<source>/<export date>/export/` (ADR-041). The README
  examples no longer point at `imports/`; the `.gitignore` entry stays as a
  guard.

### Added — Claude project memories go to their vault notes (HUB-03, 2026-10-05)

- A Claude project maps to its vault note by ID: `claude-project: <uuid>` in
  the note's frontmatter (added to the 7 `_Project Memory.md` notes, `updated`
  left as is because the content didn't change). The memory importer now
  proposes project facts to that note through the same review; JARVIS keeps
  no project copies (ADR-041). `--only memory|projects` reviews one kind.
- The model is told to follow a note's own maintenance rules (sections only
  the owner edits) and returns a `position`: entries for a log ordered newest
  first go to the top of the section, others to the bottom.
- Dry run on the real export: all 7 notes found by ID, 18 proposals, mostly
  dated decision-log entries in the notes' "decision — because" format.

### Fixed — Memory importer's edit prompt (2026-10-05)

- **[e]dit opens the proposed text for editing** instead of an empty line,
  and pasting works: the review uses prompt_toolkit instead of `input()`,
  which left a pasted line glued to the typed text and uneditable (seen in
  the first live review). Pasted line breaks are collapsed, since a bullet is
  one line.
- **The log keeps the model's proposal** next to the edited text; before, the
  edit overwrote it, so `applied_text` was missing for edited entries.
- Edited bullets are marked `assist: prose` too: they start as model wording.

### Fixed — Memory importer said "found 0" when the export folder wasn't readable (2026-10-05)

- `find_memory_file` used `glob`, which returns nothing on a PermissionError,
  so a terminal without macOS access to Downloads got "Expected one file …,
  found 0" for a folder that had the file. It now lists the folder directly
  and names the permission problem and where to grant access.

### Added — Claude memory imports propose instead of overwriting (HUB-03, 2026-10-05)

- **`scripts/import_claude_memory.py`** reads the 2026-09 Claude memory export
  and proposes changes to the memory notes in the vault. A model (the quality
  preset) drafts add/update proposals per note and drops facts the note
  already covers; code checks every proposal (known fact ids, an `old` line
  that exists in the note) and marks facts older than the note's `updated`
  date as conflicts, which are shown and never applied.
- **Every change needs a yes** (`[y]es / [e]dit / [n]o / [q]uit`; edit
  applies your own wording) — human oversight, EU AI Act Art. 14. Applying
  re-reads the note, changes only the lines involved and updates `updated`,
  `source` (`claude-export`) and `assist` (`prose`, unless you typed it, P7).
  Every decision is appended to a JSONL log next to the archived export —
  record-keeping, Art. 12.
- **Raw exports are kept** in the new `paths.imports_dir`, without login
  history and account data (ADR-041). A test caught that the first exclude
  pattern missed the real folder name `light_metadata-000`.
- Dry run on the real export: 17 proposals for three notes and 2 conflicts
  for Current Focus (updated 2026-10-04, after the export's facts).

### Removed

- **`scripts/import_claude_context.py`** and `packages/core/importers/claude_context.py`:
  they overwrote the context files without comparing dates and read an export
  format Claude no longer produces.

## [0.31.0] - 2026-10-05

### Added — Subagent reports in Claude Code imports (HUB-03, 2026-10-05)

- The report a subagent returns is now kept verbatim instead of a size stub:
  as the `Agent`/`Task` tool result, or for a background subagent, as the
  `<result>` of the task notification that delivers it. Other tool results
  and background shell output stay stubs. On the real transcripts: 96 reports,
  0.86 MB; subagent transcripts themselves (54 MB) are still not imported.

### Fixed — Conversations updated after indexing reach recall (2026-10-05)

- **The RAG index re-embeds pairs that were added or changed.** It used to
  skip any conversation ID it had seen, so turns added by a resumed session or
  a later import (Claude, Claude Code) never became searchable. Each pair's
  chunks now carry a hash of its text; on startup only new or changed pairs
  are embedded, and the old chunks of a changed pair are deleted. Pairs
  indexed before this change have no hash and are trusted as they are, so
  there is no one-time re-embed. Checked against a real ChromaDB with fake
  embeddings: an unchanged run embeds nothing, one edited and one appended
  pair embed exactly 2 chunks.

### Added — Claude Code session importer (HUB-03, 2026-10-05)

- **`scripts/import_claude_code.py`** converts Claude Code transcripts
  (`~/.claude/projects/*/*.jsonl`) into the conversation archive, tagged
  `imported`, `claude-code` and `project:<repo>`. One turn is one typed prompt
  plus everything the assistant did until the next one; harness-injected lines
  (meta lines, task notifications, local-command echoes, compaction summaries)
  are skipped, slash commands become `/name args`.
- **What's kept:** prompts, replies, thinking, and each tool call as one line
  (`[Tool: Bash] git status`). Tool results become a size stub, so the archive
  and the RAG index hold what was said, not file dumps (35 MB of tool output
  across the 123 sessions on disk). Token usage goes into turn metadata, not
  `usage`, so imports never count as JARVIS spend. Subagent transcripts are
  counted, not imported.
- **Titles** come from the desktop app's session list, matched by
  `cliSessionId` or, for entries without one, by cwd and start time (the
  entry precedes the transcript by 0.8–1.5 s). All 92 desktop sessions matched
  in a dry run against the real transcripts.
- Re-runs rewrite a session in place when its transcript grew and skip it
  otherwise.

## [0.30.1] - 2026-10-05

### Fixed — GUI vault-write approvals hung, and a second write replayed the first decision (2026-10-04)

- **Approvals and cancels now reach a running turn.** The WebSocket loop
  awaited the turn before reading the next message, while the turn waited for
  the approval: neither could move until the tab closed, and the write then
  counted as rejected. Cancel had the same problem. The turn now runs as its
  own task. Reproduced first with three WebSocket tests that failed before the
  fix (the hang was read from the code and never seen live: vault writes had
  only been approved in the CLI).
- **Every write asks for its own approval.** The handler is created once per
  turn and never reset, so a second vault write in the same turn reused the
  first decision without showing its card. State now resets per approval, a
  decision for an old id is refused, and after the tab closes, the turn ends
  or a cancel, further writes are rejected without asking.
- **An approval nobody answers is rejected after 10 minutes.** Human
  oversight (EU AI Act Art. 14(4)); OWASP LLM06.

## [0.30.0] - 2026-10-04

### Changed — Memory notes carry dates and sources (2026-10-03)

- **The six notes in the vault's JARVIS folder now have frontmatter**:
  `created`, `updated`, `type`, `memory-section`, `summary`, `source`
  (`marco`, `claude-export`, `readwise`, `jarvis`), `review-by` and, where they
  hold AI-written text, `assist: [prose]`. Imports can now tell newer facts from
  older ones (ADR-041). The frontmatter is stripped before the prompt; the
  system prompt stays byte-identical. Schema: `docs/engineering/deployment.md`.
- **Invalid frontmatter logs a warning** naming the file. It stays in the
  prompt rather than being guessed at, which previously happened silently
  (found while adding the frontmatter: an unquoted `summary` containing `: `).
- **Removed `paths.learned_facts`**: no code read it. A leftover key in
  `config/local.yaml` now fails validation at startup; delete it.

### Changed — Context files live in the vault (2026-10-03)

- **JARVIS's soul and memory notes moved to the Obsidian vault**
  (`07 – Personal System/JARVIS/`: `JARVIS Soul.md` and `Memory/*.md`), set in
  `config/local.yaml` with `paths.context_dir` and `paths.context_files`; the
  generated `tasks.md` moved to `~/Library/Caches/JARVIS/` via
  `paths.tasks_file`. JARVIS may write only inside that folder; the rest of
  `07 – Personal System` stays read-only. Verified: the system prompt built from
  the vault is byte-identical to the one built from `data/context/`, and a CLI
  start syncs tasks to the cache folder. The old `data/context/` went to the
  Trash (ADR-041, HUB-03).
- **ADR-041 corrected:** the brainstorm note in `data/brainstorms/` was written
  by Claude, not by Marco. It moved to the JARVIS project folder in the vault,
  and the ADR now separates the two JARVIS vault folders: project notes in
  `02 – Projects/Private/JARVIS/`, memory in `07 – Personal System/JARVIS/`.

### Added — Context files can live in the vault (2026-10-03)

- **Context file names and the tasks path are settings** (HUB-03, ADR-041):
  `paths.context_files` (`soul`, `personal`, `professional`, `preferences`,
  `focus`, `reading`; relative to `paths.context_dir`, subfolders such as
  `Memory/Personal Context.md` work) and `paths.tasks_file` (where the Things
  sync writes and the prompt reads tasks, so the generated file can stay out
  of the vault). Defaults are today's names; without `config/local.yaml`
  changes the prompt is byte-identical. Restart required; editable in the
  GUI's Paths settings.
- **YAML frontmatter is stripped from context files** before they enter the
  system prompt, so `updated`/`source` on memory notes cost no prompt
  tokens; section token counts reflect the stripped text.
- The conversation's context snapshot records the configured files that
  exist (plus `projects/*.md`) instead of every `*.md` in `context_dir`, and
  records files outside the repo by absolute path (previously a crash).
- The Things sync creates the tasks file's folder if it is missing.

## [0.29.0] - 2026-10-03

### Changed — Data moved out of the repo (2026-10-03)

- **Conversations, outcomes, prompt history and pattern cards now live in the
  data home** (`/Users/marcobraun/Documents/03 Resources/JARVIS/data`, iCloud
  and Backblaze), set in `config/local.yaml` (ADR-041, HUB-03). Indexes (JARVIS
  RAG, Cortex ChromaDB and its index state) and machine-local state (CLI
  history, GUI token) live in `~/Library/Application Support/{JARVIS,Cortex}/`.
  Verified: 234 conversations identical after copying, a new CLI session saved
  to the data home, conversation recall indexes without errors, Cortex answers
  searches from the moved index. The old copies went to the Trash, not deleted.
- **Outcome writes work again.** `config/local.yaml` replaced the whole
  `filesystem.access_rules` list, which dropped the default rule for
  `data/outcomes`, so outcome writes were refused; the moved outcomes folder
  has its own read-write rule now.

### Fixed — Conversation search switched itself off on long, dense messages (2026-10-03)

- **Chunks are now measured in tokens, not characters.** The indexer split
  text into 24,000-character windows on the assumption of about 3 characters
  per token. Dense text (code, JSON, German) has more tokens than that, so a
  window could exceed `text-embedding-3-small`'s 8,191-token limit; the
  provider rejected the batch, and JARVIS caught the error and disabled
  conversation recall for the whole session ("[RAG] Startup failed"). Several
  conversations from the 2026-10-01 Claude import triggered it. New
  `packages/core/rag/embed_limits.py` counts with the model's own tokenizer
  (`cl100k_base`, bundled with LiteLLM, works offline): chunks of at most
  8,000 tokens with 800 overlap; search queries are cut to 8,000 tokens.
- Known gap, not fixed here: a conversation updated by a later import is not
  re-indexed, so its new messages are missing from recall.

### Changed — Scripts and the GUI token follow the path settings (2026-10-02)

- **The GUI token file location is a setting**: `gui.token_file` (default
  `data/.gui_token`, joined onto the project root; absolute paths work).
  `JARVIS_GUI_TOKEN` still wins, the file is still created at mode `600`,
  and only the path is in Settings, never the token. Restart required.
- **Scripts and importers default to the configured paths** instead of
  `data/…`: `import_claude.py`, `import_chatgpt.py` and
  `backfill_billed_usage.py` use `paths.conversations_dir`;
  `analyze_costs.py` and `analyze_context.py` use `paths.conversations_dir`
  and `paths.context_dir`. Explicit flags keep their meaning. Prepares the
  move of the data out of the repo (HUB-03,
  [ADR-041](product/decisions.md#adr-041-where-each-kind-of-data-lives)).

### Fixed — Conversation files are written atomically (2026-10-02)

- **A crash or full disk mid-save no longer leaves a half-written
  conversation.** `ConversationLogger.save()`, the ChatGPT and Claude
  importers, `scripts/backfill_billed_usage.py` and the pattern-card renderer
  now write to a temporary file in the same folder and swap it in with
  `os.replace`, using the existing `frontmatter.write_atomic`. This is a
  precondition for the iCloud-synced data home (ADR-041), so iCloud never
  uploads a partial file (record-keeping integrity, EU AI Act Art. 12).
- **New conversation files are readable only by you** (mode `600`), a side
  effect of the temporary-file helper. Existing files keep their mode until
  they're next saved.

### Changed — Where each kind of data lives (2026-10-02)

- **[ADR-041](product/decisions.md#adr-041-where-each-kind-of-data-lives)
  gives every kind of data one home**: authored knowledge and memory in the
  Obsidian vault, tasks in Things 3, the conversation archive and other machine
  data in a data home outside every repo (iCloud-synced, Backblaze-backed),
  indexes and caches local and unsynced, because they can be rebuilt and synced
  database files get corrupted. Facts carry a date and a source; imports
  propose changes for approval instead of overwriting (human oversight, EU AI
  Act Art. 14). Indexes go to `~/Library/Application Support/{JARVIS,Cortex}/indexes/`
  (not Caches, which macOS may empty), caches to `~/Library/Caches/JARVIS/`,
  machine-local state to `~/Library/Application Support/JARVIS/`. The work is
  HUB-03 in `roadmap.md`. The data home is `/Users/marcobraun/Documents/03 Resources/JARVIS/data`.
- **The README no longer tells you to run `import_claude_context.py`**: it
  overwrites context files without comparing dates and reads an outdated
  export format.

### Changed — What JARVIS is for, and the order of work (2026-09-30)

- **[ADR-040](product/decisions.md#adr-040-what-jarvis-is-for--an-owned-daily-assistant-and-a-place-to-learn)
  states JARVIS's purpose**: an owned, local-first daily assistant and a
  platform to learn and show work, the central archive for conversations
  imported from other AI tools, with a Dots-like personal assistant as the
  north star. It amends ADR-034: the commodity argument covers coding
  harnesses, not the assistant itself. `vision.md` gains a "Why Jarvis
  exists" section, daily-use success criteria and a non-goal (not a competitor
  to commercial assistants).
- **`roadmap.md` gets a "Current focus" order**: finish AON-01, the owed
  write-up, then the conversation archive (refresh the existing importers,
  check GUI listing, more sources, recall via Cortex in HUB-02), then caching,
  then AON-02. New AON-01 items: count native sessions, check the OpenRouter
  data policy, a monthly spend report. The confirmation-deadlock item now
  says a timeout alone would reject every GUI approval.

### Changed — Deep-research dossier revised for September (2026-09-30)

- **`docs/research/jarvis-deep-research-dossier.html` now reflects the repo as
  of v0.27.0.** It re-checks the 41 August items against the code (3 done, 5
  partial, 30 open), refreshes the audit, records the developer-agent
  retirement (ADR-039) and ADR-040, evaluates Jev and other decision models as
  runtime classifiers, and replaces the phased roadmap with one scored by
  trigger, attacked by a skeptic and pre-mortemed. A finding recorded there
  but not yet fixed: GUI vault approvals likely hang (read from the code, not
  reproduced; human oversight, EU AI Act Art. 14). Usage is counted from native
  sessions only; a first draft counted imported conversations and overstated
  it. The August version stays in git at v0.27.0; `docs/product/roadmap.md`
  remains the authoritative plan.

## [0.28.0] - 2026-09-30

### Removed — Developer agent retired (2026-09-30)

- **`/develop` and its 16 tools are gone** ([ADR-039](product/decisions.md#adr-039-retire-the-developer-agent),
  superseding ADR-028 and amending ADR-034 §1). Deleted: the developer agent
  and its `AutoConfirmationHandler`, the `dev_tools` group (codebase, git,
  project writes, pytest and mutation runners), `--auto-confirm`, the
  `developer` settings section (CLI config and GUI), and
  `scripts/generate_codebase_map.py` with `data/codebase_map.md`.
- **Why.** No dev tool was called in 41 native JARVIS sessions, no message started
  with `/develop`, and the agent authored no commit; the "tiny-edit fast path"
  ADR-034 kept was never used. Yet JARVIS could delegate to it from the GUI,
  where it held untrusted Cortex text, writes and pytest execution in one
  agent. Its write-scope check could be escaped with `..`
  (`config/../.github/…`), `config/` in scope reached the MCP server commands in
  `config/local.yaml`, `--auto-confirm` approved such writes without a human,
  and the mutation runner rewrote `pyproject.toml` outside the scope check.
  Deleting unused write and exec permissions removes excessive agency instead
  of guarding it (OWASP LLM06 Excessive Agency; NIST AI RMF Manage).
- **Closes by deletion** the AON-01 item "confirmation gate on the pytest
  runner" and the FilesystemGuard-bypass part of the AON-04 item (the
  quarantined web-digest job stays open).
- **If you had a `developer:` block in `config/local.yaml`, delete it**:
  startup rejects unknown settings keys.
- Coding on JARVIS happens in Claude Code. Tag `v0.27.0` is the restore point;
  ADR-039 records when a thin dispatcher would be worth building instead.
- Golden case `10_delegation` now checks delegation to `researcher`.

### Changed — Developer agent off by default (2026-09-30)

- **`developer.enabled` now defaults to `false`**, so the developer tools
  (codebase, git, project writes, pytest and mutation runners) are no longer
  built. The agent had no recorded use in 41 native JARVIS sessions, yet JARVIS
  could delegate to it from the GUI, and its write-scope check can be escaped
  with `..`. Removing unused write and exec permissions is a control against
  excessive agency (OWASP LLM06; NIST AI RMF Manage). The agent, its code and
  the setting itself were then removed (ADR-039, entry above).

## [0.27.0] - 2026-09-30

### Fixed — Logged token counts and costs were estimates for streamed turns (2026-09-29)

- **Streamed usage is now replaced with what OpenRouter billed.** In streaming
  mode (the default), LiteLLM 1.82.1 drops OpenRouter's usage and substitutes a
  local estimate with no cache fields and no cost; JARVIS then priced that
  estimate. Compared with OpenRouter's billing record for the same request, the
  logged cost was about 36% low (2,615 vs 3,931 prompt tokens, $0.0109 vs
  $0.0169). The newest LiteLLM (1.103.0) doesn't fix it (BerriAI/litellm#36168
  is open). Streamed calls now record their generation ids, and the logger swaps
  the estimate for the billed record when it saves. The record appears about
  10-15 s after a turn, so the CLI stats line shows the estimate marked `~`, the
  GUI corrects a turn at its next save, and `scripts/backfill_billed_usage.py`
  fixes turns still estimated at exit. Every logged assistant message says
  `usage_source: billed` or `estimated` (record-keeping, EU AI Act Art. 12;
  NIST AI RMF Measure).
- **Older numbers are lower bounds.** Logs from before this change have no
  generation ids and can't be corrected, including the March 2026 cost report.

### Changed — `edit_blog_post` edits passages, not the whole post (2026-09-29)

- **The model sends only what changes.** `edit_blog_post` took the complete new
  file, so adding two LinkedIn drafts meant retyping a 24,600-character post:
  24,637 characters of tool arguments (about 6,500 output tokens as logged;
  streamed usage is a LiteLLM estimate, so the real figure is likely higher).
  It now takes a list of `old_text` → `new_text` replacements (all-or-nothing;
  each `old_text` must match once). A live run of the same LinkedIn edit sent
  504 characters and 369 output tokens (non-streamed, exact usage).
- **Untouched text stays byte-for-byte.** The full-file rewrite silently turned
  three no-break spaces into normal spaces, which showed up as unexplained
  "changed" lines in the diff. Text outside the replaced passages is no longer
  retyped. Matching tolerates what models don't copy reliably (no-break and
  zero-width characters, typographic quotes), so a retyped `old_text` still
  finds its passage instead of costing a retry turn.
- A stale read is reported before matching, so the agent re-reads instead of
  hunting for a passage that moved.

### Fixed — Old tool-call arguments re-sent on every turn (2026-09-29)

- **Long tool arguments are trimmed like tool results.** `trim_tool_results`
  shortened old tool *results* but left the model's own tool *calls* intact. A
  full-post `edit_blog_post` call (25,110 characters, about 6,300 tokens) went
  out again with every later turn of the session. Older tool calls now have long
  string arguments cut to 200 characters; the JSON stays valid, because
  providers parse it. Replaying the 2026-09-29 substack_publisher session: 25,110
  → 1,085 characters of arguments per turn once the call leaves the recent window.
- **The summarization threshold counts tool arguments.** `_approx_tokens` read
  only message content, so large tool calls never pushed a session toward
  summarization.

### Added — Specialists hand out-of-scope requests back to JARVIS (2026-09-29)

- **`hand_back_to_jarvis`.** A `content_reviewer` session asked for a cover
  image and publishing material answered both itself, improvising from a spec
  it found in the vault, instead of reaching `substack_image_creator` and
  `substack_publisher`. Specialist sessions in the CLI were sticky until `/back`,
  and a specialist had no way to decline. Interactive specialist sessions
  (delegated or `/command`) now get this terminal tool: the session ends and
  JARVIS routes the user's message, word for word with the specialist's reason,
  as its next turn. A request is routed again at most once, so two agents can't
  bounce it. JARVIS stays the only router, and every hand-back is logged with
  its reason (record-keeping, EU AI Act Art. 12; narrow specialist agency,
  OWASP LLM06). CLI only; see ADR-038, which also records deterministic
  pipelines (review → image → publish) as the next step for repeatable processes.

### Fixed — Write confirmation hung on Enter (2026-09-29)

- **"Apply this change?" accepts Enter again.** The CLI asked with plain
  `input()`, which relies on the terminal translating Enter (CR) into a newline.
  A session's terminal was found in a half-raw state without that translation
  (`-icrnl -isig`), so Enter echoed a literal `^M`, the prompt never returned,
  and Ctrl-C did nothing: the diff could be neither applied nor rejected. The
  confirmation now goes through prompt_toolkit like the `You:` prompt, which sets
  the terminal mode itself and reads CR as Enter. What left the terminal in that
  state is still unknown; spinner, MCP servers and the Things export were ruled
  out. Keeps the diff confirmation gate usable (human oversight, EU AI Act Art. 14).

## [0.26.2] - 2026-09-29

### Fixed — `/review` printed twice, empty evaluation unexplained (2026-09-28)

- **Long answers print once.** Rich's `Live.stop()` redraws its content uncropped,
  and a transient Live can only erase the rows still on screen. Any streamed
  answer taller than the terminal left its top part behind, so the start of the
  answer showed twice. The live display is now emptied before it stops.
- **An empty `evaluate_content` result says why.** It returned a fixed
  "No evaluation generated." and dropped the model's `finish_reason`, so running
  out of `max_tokens` looked like a model failure. The message and a log warning
  now name the finish reason.
- **`evaluate_content` gets room to answer.** With the reason visible, a live run
  on a 3,175-word draft showed `finish_reason: length`: Opus 5.5 reasons by
  default on OpenRouter, and its reasoning used up the skill's 4,096-token
  `max_tokens` before any text. Raised to 16,000; the same draft then returned
  the full five-lens evaluation (skill change in the spec repo, not this repo).

### Changed — Smaller Things task context (2026-09-28)

- **Task IDs no longer go into `tasks.md`.** Every task carried its Things ID,
  about 19% of the file (~2.8 KB of 14.7 KB), sent with every request. Nothing
  reads the IDs until Things writes exist (ADR-037, trigger-gated).

### Fixed — `/review` evaluator gaps (2026-09-28)

- **`content_reviewer` runs on `quality` (Opus 5.5).** The `evaluate_content`
  call follows the agent's model, so the five-lens review ran on the session
  model until now.
- **The skill's `max_tokens` reaches the model.** `evaluate_content` read only
  `temperature` from the skill's `SKILL_CONFIG`; `max_tokens` (4096) was ignored.
- **Skill resources go into the evaluator prompt.** `resources/*.md` (the
  content-evaluator's scoring rubric) was never loaded. The skill now asks for
  1-5 rubric scores after the five lenses, and flags German words and German
  word order as errors to fix (skill change in the spec repo, not this repo).
- **`/review` shows all five lenses.** The evaluation went only to the model,
  which rewrote it into its own review format and dropped lenses such as the
  Busy Subscriber Test. The agent now presents every lens, the scores and the
  recommendations, then its own findings labeled as its own.
- **`/review` no longer rewrites the post unasked.** `suggest_improvements` was
  a mandatory workflow step, so the agent previewed a full rewrite (and dropped
  every link) before the user asked for changes. It now runs only on request
  and changes only the passages asked about.

### Fixed — MCP startup line counts connected servers (2026-09-28)

- **`[MCP] … from N server(s)` counted configured servers**, so a server that
  failed to connect (e.g. n8n when `npx` hit a network error) was still
  counted. The line now says `from 1 of 2 servers` when some failed.
  `MCPManager.connected_count` provides the number.

## [0.26.1] - 2026-09-28

Four fixes: the CLI shows the agent's name again, the GUI Settings editor drops the retired Cortex section, `meta.yaml` `temperature:` finally reaches the model, and the golden harness reads its evaluation settings from config.

### Fixed — Golden harness reads its evaluation settings (2026-09-28)

- **Pass marks come from config.** `--quality-threshold` now defaults to
  `evaluation.quality_threshold`, and `evaluation.category_thresholds` applies
  per case category (the evaluator already had the category). An explicit
  `--quality-threshold` still wins and sets one mark for every case. Each
  result stores the mark it was judged against, and the agentic score cap
  re-checks against that mark.
- **`evaluation.results_dir` is used**, by the harness and by
  `scripts/model_benchmark.py` / `scripts/benchmark_report.py`, relative to the
  repo root. Before, all three hard-coded `tests/golden/results`.
- **Model under test falls back to `models.default`**, not a hard-coded
  `anthropic/claude-sonnet-4.5`. The `openrouter/` prefix is handled the same
  way for `DEFAULT_MODEL` and `models.default`; results label the model without
  it.
- **Removed `evaluation.max_cost_per_run` and `evaluation.warn_cost_threshold`**
  (settings, `config/default.yaml`, the GUI Settings form). They were never
  enforced, and the run's cost is summed from LiteLLM price tables, which
  undercount (0 for unpriced models such as `auto`), so a limit on it would
  promise more than it checks. A stale key in `config/local.yaml` is ignored.

### Fixed — meta.yaml `temperature:` now reaches the model (2026-09-28)

- **`temperature:` had no effect.** `agent_from_meta()` stored it on
  `AgentConfig`, but `BaseAgent.run()` never passed it on and `StreamHandler`
  never sent one, so the developer agent's `0.3` was ignored. `run()` now passes
  it to `StreamHandler.stream(temperature=...)`, which forwards it to every
  model call of the turn: the tool loop (streaming and non-streaming), the
  final answer, and the forced answer after the iteration limit.
  `LLMClient.chat_stream()` gained the `temperature` parameter that
  `complete()` and `stream_with_tool_detection()` already had.
- **Only when set.** `AgentConfig.temperature` is now `None` by default
  (was `0.7`, never sent). Agents without `temperature:` in meta.yaml, and
  JARVIS itself, still send no temperature, so the provider default applies as
  before. Agents that set it now get it: developer (0.3), strategyzer and
  tactics_coach (0.7).
- Checked live via OpenRouter: `openai/gpt-6-luna` (default model) and
  `anthropic/claude-opus-5.5` (`quality` preset) both accept `temperature: 0.3`.

### Fixed — Settings editor no longer shows the retired Cortex section (2026-09-28)

- **The GUI Settings editor dropped its "Cortex" tab.** `Settings` has had no
  `cortex` field since HUB-01 retired the HTTP client; Cortex is configured as
  an MCP server under `mcp.servers.cortex` (MCP tab). The tab rendered three
  dead fields (`enabled`, `base_url`, `timeout_seconds`); editing one made the
  save fail with a 422 (`extra_forbidden`), so nothing was ever written to
  `config/local.yaml`. Removed from `sections.ts` and `scalarSections.ts`; the
  committed `dist/` bundle is rebuilt.
- `gui` (`allowed_origins`) stays out of the editor on purpose (restart-only,
  edited in `config/local.yaml`); `docs/engineering/gui.md` now says so in the
  `WEB-08` summary instead of claiming every field is editable.

### Fixed — CLI agent label shows the agent name again (2026-09-28)

- **The CLI label for agent responses printed only `:`.** Rich read
  `[content_reviewer]` as a markup tag and dropped it. `print_agent_prefix`
  now escapes the name, so the label reads `[content_reviewer]:` in the agent
  style.

## [0.26.0] - 2026-09-28

Things via Shortcuts: JARVIS reads Things 3 through a user-built Shortcut instead of its database, so no Full Disk Access is needed and read failures are visible instead of silently empty (ADR-037; read-only, the write tools are removed). Also: the GUI bundle is finally committed and CI now type-checks and rebuilds the frontend, and `main` is protected by a ruleset.

### Docs — AGENTS.md: release steps for the protected `main` (2026-09-28)

- **`main` only accepts PRs** now (ruleset "Protect main": PR plus the checks
  `lint`, `typecheck`, `pytest`, `frontend`; linear history; no force-push).
  AGENTS.md's Branching section says so. Its "How to Release" steps now go
  through a `release/vX.Y.Z` PR, then tag the merge commit and push only the
  tag. The old step `git push origin main --tags` would be rejected.

### Changed — Things 3 read through a Shortcut, read-only (2026-09-28)

- **No more Full Disk Access.** JARVIS read Things by opening its SQLite
  database, which macOS only allows per launching app. Started from the Claude
  app's terminal, startup failed with `unable to open database file` and synced
  an empty task list. JARVIS now runs a user-built Shortcut, `JARVIS Things
  Export`, via `shortcuts run`, using Things' own Shortcuts actions. It returns
  Inbox plus all scheduled tasks; JARVIS splits Today (incl. overdue) from
  Upcoming as `things.py` did. Warm runs take about 1 s. Setup:
  `deployment.md#things-3`. ADR-037.
- **Failures are no longer hidden.** A failed read raises
  `ThingsUnavailableError` with the cause, caches nothing (before, an empty
  result was cached for 5 minutes), and keeps the previous `tasks.md` instead
  of replacing it with "No tasks found".
- **The GUI Home view** runs the export off the event loop.
- **Removed:** the Things write tools (`create_task`, `complete_task`,
  `update_task`) and the `things-py` dependency. Read-only for now; the roadmap
  records how to bring writes back.
- **Grouping:** tasks are grouped by their parent (project or area) title. The
  Shortcuts actions don't expose areas separately.
- The 8 `test_things3_tools.py` tests that failed on macOS (they touched the
  real database) are gone with the module; new tests cover the Shortcut runner
  and the mapping with `subprocess` mocked.

### Fixed — GUI bundle was never committed; CI now checks the frontend (2026-09-28)

- **`apps/gui/web/dist/assets/` is now committed.** The root `.gitignore`
  excluded every `dist/`, so git only tracked `dist/index.html`, which pointed at
  a JS bundle that was never committed: on a fresh clone the GUI couldn't load,
  despite `gui.md` promising it works without Node. Locally, the served bundle
  was April's, so the frontend changes from v0.24.0 and v0.25.0 (link warnings on
  approval cards, the agent's model in the agent panel, the auto-router settings
  fields) weren't visible until a manual rebuild.
- **CI `frontend` job:** `npm ci` + `npm run build` (type-checks with `tsc -b`),
  then fails if the committed `dist/` doesn't match the rebuilt one.

## [0.25.0] - 2026-09-28

Model control: agents can name their own model in `meta.yaml` (writer and substack_publisher run on `quality`), OpenRouter's Auto Router arrives as an opt-in session model with per-turn visibility of the model that answered and its billed cost (ADR-036), the writer tags the prose it writes (`assist: [prose]`), and the documentation now gives every topic one home.

### Changed — Documentation brought up to date (2026-09-27)

- **A staleness sweep across 14 docs.** It removed the retired Cortex HTTP path
  (`search_vault_semantic`, `CortexClient`, `cortex:` config), which five docs
  still described as live. It ticks done roadmap items (heuristic routing, web
  search, Things 3 write tools) and adds the model refresh, per-agent models,
  the Auto Router and the vault oversight fixes to the roadmap. It also fixes
  config examples that used keys that don't exist, stale test counts and judge
  models, broken links, and the model-selection order in `deployment.md` (a
  pinned agent's `model:` beats `--model`).
- **One topic, one home.** Each topic is now described in exactly one doc and
  linked from everywhere else: config values in `config/default.yaml`, model
  how-to in `deployment.md`, agents and tools in `agents.md`, the `meta.yaml`
  schema in `api.md`, the golden suite in its README, status in `roadmap.md`.
  The rule is in AGENTS.md. This removed about 2,000 duplicated lines, 15 of
  which already contradicted each other (RAG default, agent counts,
  cost-limit behaviour, install instructions).
- **Named, not yet fixed:** `meta.yaml` `temperature` is stored but never sent
  to the model, and `evaluation.max_cost_per_run` / `warn_cost_threshold` are
  declared but not enforced. The docs and setting descriptions now say so.

### Added — OpenRouter Auto Router as an opt-in mode (2026-09-27)

- **`models.auto_router`** (`enabled: false` by default, `cost_tier`,
  `excluded_models`): when enabled, the session model is `openrouter/auto` and
  JARVIS's heuristic routing is skipped. Also `/model auto` / `--model auto`.
  Agents with `model:` in `meta.yaml` keep theirs. ADR-036.
- **You see what auto picked.** The stats line shows `auto → <model>` and the
  conversation log stores `metadata.served_models` (record-keeping, EU AI Act
  Art. 12, applied voluntarily). Auto calls don't stream, because LiteLLM drops
  the picked model and its cost from streams.
- **Billed costs.** Non-streaming OpenRouter calls now use the provider-reported
  `usage.cost` ahead of the price table (LiteLLM lists auto at $0). This also
  makes `models.streaming: false` costs exact for fixed models. `TokenUsage`
  merges now go through one `__add__`.
- **`LLMClient.complete()` converts 402s** to the credit-limit errors the
  streaming paths already raised, so the reduced-`max_tokens` retry works on the
  non-streaming path too.
- **Golden harness:** `DEFAULT_MODEL=auto` runs the Auto Router with the
  configured settings. Result at `cost_tier: low`: 13/15, avg 0.855 (GPT-6 Luna:
  15/15, 0.907), so auto stays opt-in. NIST AI RMF Measure.

### Changed — Writer tags the prose it writes (2026-09-25)

- **The writer adds `prose` to a note's `assist` frontmatter list** when it
  writes sentences into it. Structure, brainstorming, edits and research help
  are tagged by hand. Notes that are mostly LLM prose are kept out of
  voice-profile work, so the profile isn't re-derived from the assistant's
  own habits (engineering practice P7).

### Added — Agents can name their own model (2026-09-25)

- **`model:` in `meta.yaml`** (preset name or model id). A delegated or
  slash-command agent used to run on the session model no matter what: the
  router's hard-coded "quality agents" list only applied when that agent was
  the active top-level agent, and `AgentConfig.model` was only a label.
  Now `instantiate_agent()` resolves the agent's model against the loaded
  config, and `BaseAgent.run()` runs the whole turn on it via
  `StreamHandler.using_model()` — tool loop, final answer, pricing — then
  restores the session model. `evaluate_content` follows the running agent's
  model instead of the one fixed at startup.
- **`writer` and `substack_publisher` run on `quality` (Opus 5.5).**
  `content_reviewer` and `developer` stay on the default (GPT-6 Luna), which
  handled a live `/review` well at about 1/40 of the cost.
- **Router:** the hard-coded `_QUALITY_AGENTS` list is gone; agents that name a
  model are not routed. **CLI and GUI** show the agent's model ("Entering writer
  session on claude-opus-5.5 via openrouter", the stats line, the agent panel).
- **Fixed:** an agent's `max_tokens` (e.g. developer's 4,096) stayed on the
  shared stream handler after its turn and capped later JARVIS answers. It is
  now restored, keeping any credit-fallback reduction made during the turn.

## [0.24.0] - 2026-09-25

Model refresh and vault oversight. A provider-side change made the default model (Qwen 3.5 Flash) answer with its own reasoning; the fix grew into a 10-model benchmark with two judges that made GPT-6 Luna the default and Opus 5.5 the `quality` model. Along the way three vault-write oversight gaps were closed: the GUI approval card showed no diff, link changes could hide in long diffs, and an edit could silently revert changes made in Obsidian meanwhile.

### Fixed — Vault edits could revert changes made in Obsidian meanwhile (2026-09-25)

- **Edits refuse to overwrite a note that changed since the agent read it.**
  Vault edit tools take the whole file as new content and compared it with
  the note as it was at write time, not as the agent read it. In a live
  `/review` the draft was saved in Obsidian mid-run, and the suggested diff
  showed the newer text and refreshed link-card URLs as things to undo;
  approving `edit_blog_post` would have reverted them silently. The read tools
  (`read_note`, `read_blog_post`, `read_daily_note`) now record a hash of what
  the agent saw, and `write_note()` (behind `edit_blog_post`, `edit_note` and
  the create tools) and `suggest_improvements` refuse with a "changed on disk
  since you read it — read it again" error when the file differs. `write_note()`
  also re-checks after approval, so edits saved while the prompt is open aren't
  overwritten either. Human oversight (EU AI Act Art. 14(4)(c), applied
  voluntarily: JARVIS isn't a high-risk system): the approver can't correctly
  interpret a revert that looks like the agent's own change. OWASP LLM06
  Excessive Agency: an agent with write access must not overwrite data it
  never saw.

### Changed — Model refresh: GPT-6 Luna default, Opus 5.5 quality (2026-09-25)

- **New default and presets.** A 10-model benchmark (15 golden results each,
  Opus 5.5 judge, Gemini 3.8 Flash as second judge on the conversation tests)
  replaced Qwen 3.5 Flash (11/15, 0.796) with `openai/gpt-6-luna` (15/15, 0.907,
  3 s median, $0.10/$0.50 per 1M) as `default`, `balanced` and `fast`, and
  `anthropic/claude-opus-5.5` (15/15, 0.923) as `quality`. `fast` no longer uses
  `google/gemini-2.5-flash`, which OpenRouter retires on 2026-10-20. Details and
  both judges' tables: `docs/research/models.md`.
- **Tool-limit note on forced answers.** When an agent runs out of tool rounds,
  the final text-only call now tells the model the tools still exist and asks
  for the next step. Before, models saw no tools and told the user they were
  missing. content_reviewer's limit goes from 5 to 10 rounds: GPT-6 Luna needed
  7 to find, read, evaluate and review a real draft.
- **Golden harness.** The judge comes from `evaluation.judge_model` (now Opus
  5.5; the setting was never read before). Multi-turn tests send the earlier
  conversation to the model and the judge and score each turn; before, the
  follow-up went out without history and overwrote the first turn's result.
  Output is capped (the model under test uses `models.default_max_tokens`, the
  judge 4,096), so runs don't fail on a low OpenRouter balance. New
  `required_verbatim` check (exact text, score capped at 0.3 if missing) and
  two synthetic writing cases: `13_review_language_errors` and
  `14_edit_preserves_links`. Evaluation per NIST AI RMF Measure; known limit:
  every model but Qwen 3.5 passes 13 and 14, which don't reproduce long
  full-file rewrites.

### Added — Link-change warnings on vault diffs (2026-09-24)

- **Every vault diff now lists links that changed.** `suggest_improvements`
  and `edit_blog_post` take the whole file as new content, so a model can
  alter text it was only meant to copy. A live `/review` run changed
  `i.ytimg.com` to `i.yimg.com` inside a link card, hidden in a 37-line
  rewrite. `compute_diff()` now compares URLs, `[[wikilinks]]` and markdown
  link targets between the two versions. Any link found in only one of them is
  shown above the diff in the CLI and on the GUI approval card, and
  `suggest_improvements` puts the list in its tool result so the agent can
  explain or undo it. New files are skipped. Human oversight (EU AI Act
  Art. 14(4)(c), applied voluntarily: JARVIS isn't a high-risk system): a
  one-character URL change is easy to miss in a long diff. OWASP LLM05
  Improper Output Handling: model output is checked before it's written.

### Fixed — GUI approval card showed no diff (2026-09-24)

- **Vault-write approvals in the GUI now show the actual diff and path.**
  `WebConfirmationHandler` read `.lines` and `.path`, which `VaultDiff` doesn't
  have, so every approval card rendered the dataclass repr as one context line
  and an empty path. It now maps `VaultDiff.diff_lines` and `file_path`. The
  tests had used a stand-in object with the wrong field names; they now build
  real diffs. Human oversight (EU AI Act Art. 14(4)(c), applied voluntarily:
  JARVIS isn't a high-risk system): an approval gate is only as good as what
  the approver can see.

### Fixed — Default model answered with its own thinking (2026-09-24)

- **Qwen 3.5 Flash no longer returns its "Thinking Process" as the reply.**
  Through OpenRouter, `qwen/qwen3.5-flash-02-23` now puts its reasoning into
  the message content unless reasoning is switched off. Sub-agents, which run on
  the default model, replied with their own planning notes, or with nothing
  once a tool loop ran out. A new `models.extra_body` setting sends per-model
  request fields on every call made with that model, and the default config
  uses it to send `reasoning: {effort: "none"}` for Qwen 3.5 Flash. `LLMClient`
  now builds its request arguments in one place, so the three call paths can no
  longer drift apart. The golden-conversation harness passes the same setting.
- **Routed turns are priced at the routed model's rates.** Heuristic routing
  switched the model but left the default model's pricing on the stream
  handler, so the cost shown for fast/quality turns was wrong.

## [0.23.1] - 2026-09-11

Writer voice fixes: the voice profile left the repository (personal content; a `.example` ships instead), and content review now judges voice against the writer's own profile, not a generic checklist.

### Fixed — Content review judged voice against a generic checklist (2026-09-11)

- **`evaluate_content` now receives the writer's voice profile.** The `/review`
  agent had `voice-profile.md` in its own prompt, but the nested evaluation call
  it makes got only the skill's `SKILL.md`, so the Voice Authenticity lens could
  judge "sounds human", never "sounds like the writer". The CLI now resolves
  `voice-profile` through the existing prompt-include chain and passes it to
  `make_content_evaluator_tool()`, which appends it to the evaluator's system
  prompt. Only a canonical `.md` is passed; a `.md.example` starter is ignored,
  so a fresh clone behaves as before.
- **`anti-patterns.md` no longer sets quotas.** Its Humanizer's Checklist still
  demanded at least one sentence fragment and at most one phrasal verb — rules
  the corrected voice profile (2026-09-06) explicitly rejects — and the writer,
  content reviewer and publisher agents loaded both files side by side. The
  quotas are gone, the file states that the voice profile wins where the two
  disagree, "harness" is flagged only as a verb, and three-beat fragment runs
  join the structural patterns. The matching content-evaluator skill fix landed
  in `agent-capability-specifications` (`e0f247e`).

### Changed — Voice profile untracked; a starter ships instead (2026-09-05)

- **`packages/agents/_shared/prompts/voice-profile.md` is no longer tracked.** It held personal content in a public repository; the real file stays local (gitignored) and `voice-profile.md.example` ships in its place with the structure and the lesson that matters: never re-derive a voice profile from LLM-assisted text. All consuming agents still resolve the local file, and fall back to the example with a startup warning on a fresh clone (#44).

## [0.23.0] - 2026-09-05

GUI authentication (AON-01, finding #1): every GUI route and the WebSocket are gated by a token plus an origin allowlist (ADR-035), two approval-hijack holes in vault-write confirmations are closed, and a mutation sweep of the auth code backs it with tests.

### Security — AON-01: GUI authentication + WebSocket origin allowlist (2026-09-05)

The GUI server shipped with no authentication and an unconditional
`websocket.accept()`. Because browsers do **not** enforce same-origin on
WebSockets, any page you visited could open `ws://127.0.0.1:8123/ws/chat` and
drive the agent — read the vault, write notes, approve its own tool calls. The
attacker never needed network access; your own browser was the deputy. All 26
REST routes were open too, including `PUT /api/settings` (rewrites
`config/local.yaml`) and `/docs` (published the entire route inventory).

- **One ASGI middleware gates everything** — every `/api/*` route, `/ws/chat`,
  and the auto-generated `/docs`, `/redoc`, `/openapi.json`. Raw ASGI rather
  than `BaseHTTPMiddleware` (which cannot see a WebSocket scope) and rather than
  per-route dependencies (the auth-deferral shape). Only `/`, `/auth`,
  `/favicon.ico` and `/assets/*` are exempt, and `/` gates itself.
- **Origin allowlist + token, both required.** Origin stops a browser being used
  against localhost; the token stops another machine once you bind past loopback.
  Extra origins via the new `gui.allowed_origins` setting (restart-only,
  `config/local.yaml` — it has no Settings-UI entry).
- **Two credentials, not one.** Cookies are scoped by host but *not* by port, so
  a signed-in browser sends the GUI cookie to every other `127.0.0.1:<port>`
  listener. The cookie therefore carries a one-way HMAC of the token: `Bearer`
  accepts only the raw token, the cookie only the derived value, so a stolen
  cookie cannot become a durable credential.
- **`GET/POST /auth` + a server-rendered sign-in page.** The launcher prints and
  opens a `Sign in:` URL that 303s to `/` so the token leaves the address bar; a
  logging filter keeps `?token=` out of uvicorn's access log, which records full
  request lines. `GET /sign-out` clears one browser's cookie; to revoke
  everything, delete `data/.gui_token` (mode 0600, gitignored) and restart.
- See [ADR-035](product/decisions.md#adr-035-gui-authentication--derived-value-cookie--origin-allowlist)
  and [gui.md#authentication](engineering/gui.md#authentication).

### Fixed — two approval-hijack holes in the vault-write confirmation (2026-09-05)

`WebConfirmationHandler.resolve()` short-circuited its id check when *either*
operand was `None`:

- A decision carrying **no id** approved whatever was pending — a stale tab or a
  racing reconnect could authorize a vault write it never saw.
- A decision arriving **before anything was pending** pre-armed the event, so the
  next `get_confirmation()` returned `True` without ever emitting
  `approval_pending`: an unprompted, invisible vault write.

**Behaviour change**: `resolve()` now requires an exact id match and returns
`False` otherwise. `discard()` is the only force-release path (all six callers
already used it). The shipped bundle always sends an id, so no frontend change.

### Fixed — the GUI now loads `.env` (2026-09-05)

`apps/gui/main.py` never called `load_dotenv`; only the CLI did. `OPENROUTER_API_KEY`
in `.env` was invisible to the GUI, which only worked if the key was already
exported in the shell. Additive — a shell export still wins.

### Added — tests for the GUI-server mutation blind spot (2026-09-05)

`app.py`, `state.py` and `chat_ws.py` had zero tests and 115 unkilled mutants.
88 new cases, including the only place the assembled app is exercised: exact
middleware ordering (CORS must stay outside auth), the WebSocket gated through
the real factory, all three `WEB_DIST` branches, both lifespan teardown paths
failing independently, and an exact GET-route inventory that guards the
absent-`Origin` allowance.

Measured on Linux CI (`mutation.yml`), against the 2026-08-31 `main` baseline:

| | main | AON-01 |
|---|---|---|
| mutants | 3255 | 3542 |
| killed | 2751 | 3101 |
| **no tests** | **146** | **31** |
| survived | 356 | 405 |
| kill rate | 84.5% | **87.6%** |

`no tests` falls by exactly the 115 attributed to those three files; the
remaining 31 are pre-existing (`session_factory_helpers`, `streaming`). The
survived count rises because those files were previously *unexecuted* rather
than passing — mutmut reported them as `no tests`, not as killed.

A first sweep left 61 survivors in the new code. Reading each mutant's diff,
all but three were equivalent — case-only changes to encoding names and header
lookups (both case-insensitive), Starlette `set_cookie` defaults matching what
we pass explicitly, and `receive`/`scope` arguments the rejection paths never
invoke; **every `GuiAuthMiddleware` survivor fell in that class.** The three
real gaps (an unpinned HMAC domain-separation label, unpinned token entropy, and
an untested `install_access_log_redaction`) are now closed and each verified by
re-applying the mutation.

---

## [0.22.0] - 2026-09-05

The context-hub release: ADR-034 strategic positioning ("harnesses are commodities, the context is the moat"), the `HUB` initiative, `HUB-01` shipped end-to-end (Cortex as MCP server, consumed by Claude Code and JARVIS alike), plus the accumulated GUI fixes and the mutation-testing sweep from April–May.

### Changed — HUB-01 complete: Cortex consumed via MCP; bespoke HTTP path retired (2026-09-05)

- **JARVIS now reaches vault semantic search through the same `cortex-mcp` stdio server Claude Code uses** (one integration surface, per ADR-034). New generic **`shared: true` flag on `mcp.servers` entries** (`MCPServerSettings.shared`): a shared server's tools join every agent's shared toolset instead of forming an opt-in tool group — preserving the old behavior where every agent had vault search automatically. Tools arrive namespaced (`mcp_cortex__search_knowledge`, `mcp_cortex__index_status`); graceful degradation moved into the MCP server (actionable error when the Cortex service is down; agents fall back to `search_notes`). Verified live through JARVIS's own `MCPManager` against the running service.
- **Retired**: `packages/integrations/cortex/` (HTTP client), `packages/core/tools/cortex_search.py` (`search_vault_semantic`), `CortexSettings` + the `cortex:` config section in `default.yaml`, and their tests. Session factory's Cortex startup block replaced by the shared-MCP split.
- `HUB-01` marked ✅ complete in the roadmap — including the detour it earned: its first real use surfaced a Cortex retrieval-quality gap (title-blind embeddings), fixed and verified in `cherubeam/cortex` the same week (eval strict 6/6; hybrid BM25 documented there as the trigger-gated next step).

### Docs — Context-hub positioning: ADR-034, `HUB` initiative, DEV rescope (2026-08-19)

- **Adopted ADR-034 "Context Hub Positioning — Rent Coding Harnesses, Own the Context."** With coding-agent harnesses (Claude Code, Codex, OpenCode, Cowork) now commodities, JARVIS is explicitly positioned as the **personal context, memory, and workflow hub** — harnesses are rented, the context is the moat. Three concrete changes: **(1)** new initiative **`HUB`** in `roadmap.md` (HUB-01 exposes Cortex as a local MCP server per ADR-029's "MCP-ready" clause; HUB-02 adds context files + typed memory), ending copy-paste of context between JARVIS and external tools; **(2)** `developer-agent-roadmap.md` DEV-02/03 rescoped from "build our own autonomous coding harness" to "JARVIS discovers and frames work, delegates execution to Claude Code headless / Agent SDK" — AutoConfirmationHandler, planning phase, and AST-validated Python scope dropped as superseded; **(3)** `vision.md` gains an Agent Harnesses landscape section + an explicit non-goal ("not a general-purpose coding harness"), replacing the stale "not a GUI application" non-goal (the GUI shipped in `WEB`). ADR-033's crosswalk gains the `HUB` row. The 2026-07-04 deep-research dossier artifact was revised in place to match, and a standalone copy is now committed at `docs/research/jarvis-deep-research-dossier.html` (undated filename on purpose — the document carries both its prepared and revised dates). Follow-up (2026-08-20): the `HUB` section gained a **source policy — index, don't proxy**: Cortex ingests sources for cross-source semantic recall, but transactional access (Readwise actions, Miro edits) uses each source's own MCP registered directly in every client, and raw vault filesystem access remains alongside semantic search.

### Docs — AON roadmap amendments from adversarial re-check (2026-07-31)

- **Folded the 2026-07-31 delta review into the `AON` milestones in `docs/product/roadmap.md`.** An adversarial re-check of the 2026-07-04 deep-research report (9-agent workflow: 4 fresh-research scouts + 4 critics + synthesis) confirmed the architecture calls and the AON-01→05 ordering, but corrected the quantitative claims and added ~12 content amendments: per-loop deterministic stop conditions (not dollar-only caps), pinned tool set + prefix ordering in TurnRunner (cache stability), a read-only verifier subagent for scheduled jobs, quarantined staging for auto-extracted facts, Cohen's-kappa judge calibration, both judge-fallback fabrication paths flagged, secrets hygiene + MCP stdio-only policy before always-on, ~240s cache keepalives, rescoped tool-result clearing to wiring the existing `trim_tool_results`, AON-05 rewritten from HA/ESP32 to a local Pipecat/HF pipeline, and the mobile-companion-app backlog item dropped.

### Docs — Initiative & milestone naming scheme (2026-07-05)

- **Adopted the initiative/milestone naming scheme (ADR-033), replacing the overloaded "Phase N" numbering.** Workstreams now use mnemonic initiative codes (`FND`, `EVAL`, `CTX`, `AGENT`, `CAP`, `WEB`, `TOK`, `OPS`, `UX`, `TUNE`, `DEV`) with never-renumbered `CODE-NN` milestones. New initiative **`AON` (Always-On & Loop Engineering)** tracks the roadmap from the 2026-07-04 deep-research review (`AON-01` Harden … `AON-05` Voice). Migration touched **living docs only** — `docs/product/roadmap.md`, `AGENTS.md`, and the new ADR-033. **Historical changelog entries below keep their original "Phase N" labels on purpose** (rewriting shipped history would diverge from git tags/releases); ADR-033's crosswalk maps old → new.

### Internal — GUI mutation-test sweep (2026-04-24 → 2026-05-04)

- **8-pass mutation audit of `apps/gui/server/` + `packages/core/settings.py`. Kill rate 61.0% → 88.45% (+27.4pp); killed 1,843 → 2,750 (+907); survivors 1,175 → 357 (−70%); total unkilled 1,514 → 503 (−67%); mutant pool 3,359 → 3,255 (−104 from `# pragma: no mutate` on equivalent log-string clusters).** Baseline workflow `25217994644` (Linux CI). Eight subsequent workflow runs across passes 1–8 progressively closed the largest survivor pools — first pass hit `bridge.py` (468 → 201) and `history/index.py` (207 → 98); subsequent passes worked through `confirmation.py`, `resume.py`, `routes/settings.py`, `routes/agent_includes.py`, `bridge._run_delegation` / `_run_daily_summary_turn`, and finally `history/index.py` again (98 → 32). 339 "no tests" mutants remain in entry-point modules (`app.py`, `state.py`, `session_factory_helpers.py`, `routes/chat_ws.py`) — deferred as their own scope. Methodology stabilised on: strict event-shape assertions on every queue dict, parametrized rejection for path-traversal guards, direct tests of private `_*` helpers, default-argument lock-ins, exact-boundary tests at thresholds. CI fix landed in pass 1: `mutation.yml` now installs `--extra web` (without it, GUI test collection failed and every mutant reported "not checked"). See [docs/engineering/mutation-testing-report.md](engineering/mutation-testing-report.md) for per-pass workflow IDs, per-helper kill counts, and PR references.

### Tests
- **Fixed pre-existing date-window flake in `test_detail_cost_14d_sums_only_agent_sessions`.** The fixture uses hardcoded conversation dates from 2026-04-19/20; as today drifts they exit the 14-day window in age order. The previous assertion only allowed totals of 0.0 or 0.025; after 2026-05-03 the older 0.005 fell out and the newer 0.02 still counts, yielding 0.02 — failing the test. Widened to allow {0.0, 0.02, 0.025} (the three reachable totals) and made the never-includes-researcher invariant explicit (`!= 0.01`). Was actively blocking the mutation workflow on this branch — mutmut runs `pytest -x` for baseline collection, this single failure stopped the run, every mutant came back "not checked".

### Fixed
- **JARVIS GUI — Home `ResumeCard` now resumes in-place instead of yanking to History.** Closes the inconsistency caught right after v0.21.0 shipped: the chat-sidebar and History detail-pane both fire the WS `resume` protocol, but the Home view's `Continue where you left off` card was still calling `onOpenHistory(resume.id)` and bouncing the user into a different view. `HomeView` now accepts an `onResume(fileId)` prop, wired through App.tsx to the existing `onResumeFromHistory` handler that drives the same `pendingResumeId` plumbing. Empty-state behavior (no prior session) still falls back to starting a fresh chat. Pure frontend wiring change, no backend touch, no new tests. Live-verified in browser: clicking the resume card switches to the chat view with the prior session's totals (`12 msgs · 42.127 tokens`) populated, no console errors.

---

## [0.21.0] - 2026-04-30

GUI Conversation Lifecycle: hard-delete + resume from both the chat sidebar and the History detail pane.

### Added
- **JARVIS GUI — History detail-pane `resume →` button now actually resumes.** Reuses the WS resume protocol that the chat sidebar already uses; clicking the button (or "open full transcript →" at the bottom of the preview) switches to the chat view and replays the conversation in-place. Same continue-into-the-same-file semantics as the sidebar path.
  - New `pendingResumeId: string | null` state in `apps/gui/web/src/App.tsx`, mirroring the existing `pendingSeed` race-guard pattern. ConvDetailPane's button → App sets `pendingResumeId` + switches view → ChatView consumes it after `wsReady` and emits `{type: 'resume', file_id}`. No composer-draft warn (the user wasn't typing in chat).
  - Removed the stale `title="Resume is deferred — currently returns to chat"` tooltip and 0.7-opacity styling from the detail-pane resume button.
  - No new server work; the underlying resume infrastructure landed in the prior release.
  - Live-verified in browser: History → click row → click `resume →` → chat-view active session swaps, replay text renders, no console errors. **2215 tests still pass.**

- **JARVIS GUI — Resume a past conversation from the chat-view sidebar.** Clicking a conversation row in the chat sidebar no longer yanks you to the History view (which was the confusing prior behavior). Instead, the past conversation loads into the live chat stream and the next message you send appends to the *same* JSON file rather than starting a new one.
  - Wire protocol: new client message `{"type": "resume", "file_id": "<stem>"}` handled in `apps/gui/server/routes/chat_ws.py`. Refused with an `error` event when a turn is in flight (the running save would clobber the rebound logger's history).
  - New module `apps/gui/server/resume.py` — `load_and_replay()` reads the JSON via `ConversationLogger.load()`, mutates the active `ConversationLogger` in place via the new `rehydrate(messages, session_start, conversation_id, metrics)` method (so `get_messages_for_api()` sees prior context and `save()` writes back to the original file), then emits a fresh `session_start` + per-message replay events (`user` / `text` / `tool_call`) so the chat view paints the prior turns. Tool calls are paired with their following `tool_call_id` results by metadata. `elapsed_ms` is `0` for replayed cards (not stored in the JSON).
  - `ConversationLogger.rehydrate()` in `packages/core/memory.py` — bumps `_message_counter` past the highest existing `msg_NNN` suffix so newly added turns don't collide with rehydrated ids.
  - Frontend: `Sidebar` accepts a `disabled` prop; rows render at 50 % opacity with `cursor: not-allowed` while a turn streams. `Composer` exposes `onValueChange` so `ChatView` can read the unsent draft and prompt before discarding it on resume. `ChatView` listens for a `session_start` whose `file_id` differs from the prior session and clears the local event buffer + thinking + totals before the replay events arrive.
  - Removed the `onOpenHistory` wiring on `ChatView` — the chat sidebar's row click is now a chat-internal action; the History view (with all its filters) remains the place to dig deeper.
  - **15 new tests** — 4 in `tests/unit/test_memory.py::TestRehydrate` (replaces messages + repoints save, empty-messages resets counter, preserves id/metrics when omitted, ignores malformed ids); 11 in `tests/unit/gui/test_resume.py` covering `_build_replay_events` (user/assistant pair, tool-call paired, both-text-and-tool, orphan tool call, unparseable args, empty user dropped, summary truncated to 240 chars), `_parse_session_start` (iso wins, file_id fallback, invalid iso falls back, unparseable raises), and `load_and_replay` (happy path swaps logger + writes back to original file, missing file → `ResumeError`, invalid file_id rejected, marks index dirty). **2208 tests total, all pass.** Live-verified in browser: resume swaps the active session, replay text renders, draft warning fires when composer has unsent text.

- **JARVIS GUI — Hard-delete a conversation from the History detail pane.** Test conversations and accidental sessions can now be removed without dropping into the filesystem. A red `delete` button next to `resume` / `export` runs a confirm dialog and `DELETE /api/conversations/{id}`; on success the row drops from the History list, the global refresh token bumps so Sidebar / Home / Agent-detail re-fetch, and the selection clears. The button surfaces network-level errors inline.
  - Backend: new `DELETE /api/conversations/{conv_id}` route in `apps/gui/server/routes/conversations.py`. Returns 204 on success, 404 when the id isn't indexed, and 409 when the id matches the currently-active session's `file_id` — the running `ConversationLogger` would silently re-create the file on the next save, so refusing the delete is the safer default.
  - `ConversationIndex.delete(conv_id)` in `apps/gui/server/history/index.py` resolves the id to its on-disk path, `unlink()`s the file, evicts the cache entry, and clears any stale `_dirty` flag. ChromaDB cleanup is the route's responsibility (RAG isn't always wired into the GUI process).
  - `ConversationIndexer.delete_conversation(conv_id)` in `packages/core/rag/indexer.py` removes every chunk whose `conv_id` metadata matches, so semantic recall stops surfacing the deleted content. The route gates this on `settings.rag.enabled` and on the ChromaDB directory existing — instantiating the indexer ad-hoc avoids holding a connection for the lifetime of the GUI process. Failures here are logged and swallowed: a stuck embedding DB shouldn't block the user-visible file deletion.
  - **9 new tests** — 3 in `tests/unit/gui/test_history_index.py` (file unlink + cache eviction, missing-id no-op, dirty-flag clear), 3 in `tests/unit/gui/test_conversations_route.py` (204 path, 404 path, 409 active-conv guard with a stub `gui_session`), and 4 in `tests/unit/test_rag_indexer.py::TestDeleteConversation` (empty conv_id no-op, multi-chunk delete by metadata filter, no-match returns 0, ChromaDB exception swallowed). **2193 tests total, all pass.**

---

## [0.20.0] - 2026-04-27

GUI Configuration: typed `pydantic-settings` configuration end-to-end, the in-GUI Settings editor, field-level hot-apply gating, and the prompt-include editor.

### Added
- **JARVIS GUI — Prompt-include editor (Phase 6 follow-up).** Closes the gap from Phase 6: today the GUI lets you edit `prompts/system.md` for any data-driven agent, but the `{placeholder}` tokens it references — `{voice_profile}`, `{anti_patterns}` — were opaque. Now there's a new `Includes` tab on the agent detail view that lists every declared `prompt_include`, lets you edit shared and local files in place, and snapshots every save.
  - Backend: new `apps/gui/server/routes/agent_includes.py` with six routes under `/api/agents/{id}/includes*`. List/detail return resolution status (`local` / `shared` / `local_example` / `shared_example` / `missing`), file size, last-modified time, and an `affects_agents` array for shared resolves (computed by re-running `resolve_include` for every other agent that names the same filename — an agent with its own local override is correctly excluded). PUT writes in place for `local` / `shared` and 409s for `example` / `missing`. POST `/promote` forks an example or missing include into a new `<agent_dir>/prompts/<filename>.md` (seeded from the `.md.example` content or empty); 409 if a local override already exists.
  - Snapshots reuse `apps/gui/server/agents/prompt_history.py` unchanged. Per-`(agent_id, placeholder)` history is keyed as `f"{agent_id}/_includes/{placeholder}"`, which `Path` composition resolves to `<history_root>/<agent_id>/_includes/<placeholder>/`. The `_rebuild_index_from_disk` filename-regex filter silently skips the new subdirectory when scanning system.md snapshots — no collision. Per-agent `asyncio.Lock` from `app.state.prompt_write_locks` (Phase 6 infra) is reused, keyed on the same slash-encoded string so PUT and POST `/promote` serialise.
  - Restore writes to the *currently-resolved* file, not the path at snapshot time. Pinned by `test_restore_after_promote_writes_to_local_path`: promote → save → restore goes to the local file even though the first snapshot was taken when the include resolved to a starter template.
  - Frontend: new `AgentIncludesPanel.tsx` with 2-pane layout (left list, right editor + last-5 snapshots strip). Hidden when `prompt_includes_count === 0` so JARVIS and simple agents like `simplifier` don't see an empty tab. Shared writes show an `affects: agent_a, agent_b` warning bar **and** require an explicit modal confirm before PUT — single-click on a shared file would mutate up to 4 agents at once, so the dialog is the friction. Snapshot strip carries a disambiguation label for shared includes (`edits made through this agent · other agents may have edited this shared file independently`) since per-`(agent, placeholder)` history can't see edits made through a sibling agent's panel.
  - **29 new tests** in `tests/unit/gui/test_agent_includes_routes.py` covering list resolution (local/shared/example/missing/excluded-by-local-override), GET/PUT/POST happy paths, all 409/413/404 error paths, snapshot isolation from system.md history, restore-after-promote target tracking, and lock-key consistency between PUT and POST. **2174 tests pass total.**

- **JARVIS GUI — field-level hot-apply gating (follow-up to PR-8b).** Closes PR-8b's deliberate punt that returned `restart_required: true` unconditionally. Saves now report which specific fields took effect live and which still need a JARVIS restart.
  - New `packages.core.settings.classify_changes(current, new)` — pure function that diffs two `Settings.model_dump()` shapes and splits changed leaf paths into `hot_applied_fields` (re-read per turn off `session.components.settings`) and `restart_required_fields` (captured in tool / client / subprocess closures at `build_session()` time).
  - New `packages.core.settings.HOT_APPLY_PATHS` — curated frozenset of dotted prefixes that are truly hot. Currently `summarization.*` (read every turn in `apps/gui/server/bridge.py`) and `paths.prompt_history_dir` (read in every `/api/agents/*/prompt*` call). `outcomes.*` is deliberately NOT hot: toggling `outcomes.enabled` true mid-session doesn't register the `track_recommendation` tool (that happens at startup), so the user-visible change needs a restart even though the `/api/outcomes` view already reads the flag per request. Additions to the set require a comment trail verifying the field isn't captured into a closure.
  - `PUT /api/settings` now rebinds `session.components.settings` to the validated new instance after a successful write (preserving the runtime-injected `jarvis_dir`). Without the rebind, even fields in `HOT_APPLY_PATHS` would still need a restart — the rebind is what makes "hot-apply" real. Response body now includes `hot_applied_fields: list[str]` and `restart_required_fields: list[str]` in addition to the existing `restart_required: bool`.
  - Frontend: `SettingsShell.SettingsFooter` replaces the static "restart JARVIS for changes to take effect" message with a branch on the new buckets. Four outcomes: no changes → `"saved to config/local.yaml · no changes"`; hot-only → `"saved · N change(s) applied live"`; cold-only → `"saved · restart JARVIS for N change(s) to take effect"`; mixed → `"saved · M applied live · restart for N more change(s)"`. Verified live in browser for all three non-trivial variants.
  - **16 new tests** — 12 unit tests in `tests/unit/test_settings.py::TestClassifyChanges` pinning the `HOT_APPLY_PATHS` set + each bucketing edge case (hot-only, cold-only, mixed, outcomes-is-cold, prompt_history_dir-is-hot-but-siblings-are-not, list-diff-is-single-leaf, sorted output, dynamic MCP server add), plus 4 new integration tests in `tests/unit/gui/test_settings_routes.py` (rebind preserves `jarvis_dir`, hot-only save returns `restart_required: false`, mixed change reports both buckets, noop save reports empty buckets). Replaces the previous `test_put_does_not_rebind_components_settings` which pinned the old always-restart behavior. **2145 tests total, all pass.**

- **JARVIS GUI — Phase 8 PR-8b (Settings view)** — replaces the `SettingsView` stub with a working editor for every field in `packages.core.settings.Settings`. All 16 top-level sections are editable; saves land as a diff-against-defaults overlay in `config/local.yaml`.
  - Backend: three new routes in `apps/gui/server/routes/settings.py`.
    - `GET /api/settings` returns `settings`, `defaults`, `overrides`, and a `local_yaml_has_managed_header` sentinel used by the frontend's overwrite dialog.
    - `GET /api/settings/schema` returns a **fully-dereferenced** JSON schema (no `$ref` / `$defs`) so the frontend can read field descriptions, Literal enum choices, and numeric bounds without a schema resolver.
    - `PUT /api/settings` validates via `Settings.model_validate`, computes `diff_from_defaults`, and atomic-writes `config/local.yaml` with a `# Managed by JARVIS Settings` header.
  - **Managed-header guard (data-loss prevention):** first PUT over a hand-crafted `local.yaml` (no `# Managed by JARVIS Settings` header) returns `409 Conflict`. The GUI shows an overwrite dialog; only on user confirmation does `accept_overwrite: true` re-submit. Protects plain-text credentials at `mcp.servers.*.env` etc.
  - **Validation error normalisation:** `_normalize_validation_errors` walks pydantic's errors alongside the dereferenced schema and attaches `card_loc` + `kind ∈ {"field", "model_validator"}` to each entry. The frontend maps field errors to inline red text under the offending input, and model-validator errors (e.g. `MCPServerSettings` missing `command` on stdio) to a red banner at the enclosing card header.
  - New `packages.core.settings.diff_from_defaults()`: pure helper that produces the minimal dict which, deep-merged onto `Settings()` defaults, reproduces the given `Settings`. Lists replace wholesale (matches `deep_merge` semantics); dict-keyed sections like `mcp.servers` preserve user entries wholesale; resetting a field to its default drops it from the diff.
  - New `packages.core.settings.dereferenced_schema()`: inlines every `$ref` in `Settings.model_json_schema()` by recursive walk.
  - Frontend: new `SettingsView` with a **2-pane left-nav + right-panel layout** (not a 16-wide tab bar — flat tabs at this scale are a known UX anti-pattern). 16 section panels: 12 reusable `ScalarPanel` renders driven by `scalarSections.ts` field-lists, plus four custom panels — `ObsidianPanel` (nested `daily_notes` + `writing` with pattern/slip_box sub-sections), `PatternCardsPanel` (nested `image_generation`), `McpServersPanel` (dict[str, MCPServerSettings] with transport-switched field sets + inline rename + DictField editor for env/headers + "add server" form), and `FilesystemPanel` (access-rules table with `deny / read / write / read-write` dropdown). Generic `SettingField` handles bool toggles, segmented enum controls, int/float spinboxes, string textboxes, and one-per-line list-of-strings textareas. Every field carries a `(?)` tooltip whose body is the pydantic `Field(description=...)` text — no separate docstrings needed.
  - Paths tab shows a red-outlined warning banner about editing paths while JARVIS is running (can leave data inconsistent).
  - Left-rail dots: cyan on sections with active overrides, red on sections with validation errors.
  - **32 new tests** (19 route + 11 diff + 2 existing refactor) across `tests/unit/gui/test_settings_routes.py` and `tests/unit/test_settings_diff.py`, pinning: credential preservation round-trip (seeds `local.yaml` with a real `N8N_API_KEY` shape and verifies byte-identical survival after an unrelated PUT), managed-header guard (409 on unmanaged + accept_overwrite bypass), field vs model_validator error shapes, `mcp.servers` dict-keyed dynamic diff semantics, list-wholesale-replace, atomic-write on disk failure, concurrent-write serialisation via lazy `asyncio.Lock`, GET/PUT round-trip stability, and `$ref`-free schema endpoint. **2162 tests total, all pass.**
  - Verified live in browser: 16 sections render with correct current values, customized-dots on exactly the 7 sections with overrides, MCP panel shows the real n8n server with env credentials, dirty-tracking and discard work end-to-end, zero console errors.
- **Rail-icon polish**: swapped the `Agents` icon (tool → users) and the `Settings` icon (note → sliders) for clarity.

### Changed
- **JARVIS Phase 8 PR-8a — pydantic-settings migration**. Replaces `apps.cli.main.load_config() -> dict[str, Any]` with `packages.core.settings.load_config() -> Settings`, a typed `pydantic-settings` model covering all 16 top-level YAML sections. Migration done in 21 rollback-safe commits, each green under `pytest`/`mypy`/`ruff`. See ADR-032.
  - **New module:** `packages/core/settings.py` — every YAML field carries `Field(description=...)` so the schema doubles as documentation for the upcoming Settings GUI (PR-8b). `read_yaml_layers` + `deep_merge` lift the loader out of `apps/cli/main.py` and into a portable helper.
  - **Consolidated hand-rolled configs:** `MCPServerConfig` + `parse_mcp_config` deleted (now `MCPServerSettings` + `Settings.mcp.servers`). `ImageGenerationConfig` deleted (now `PatternCardImageGenerationSettings` directly consumed by `card_renderer` and `card_generator_tools`). `FilesystemGuard` and `VaultConfig` retained as runtime wrappers that compose typed settings with behavior.
  - **63 call sites migrated** across 17 files from `config.get("section", {}).get("field", default)` to `settings.section.field`. Function signatures throughout the codebase now accept narrowly-typed slices (`Things3Settings`, `ReadwiseSettings`, `ModelsSettings`, etc.) where appropriate.
  - **Behavior change:** every config section is now always present with typed defaults, even when absent from `default.yaml` / `local.yaml`. Callers no longer need defensive `dict.get(..., {})`.
  - **Tests:** `tests/unit/test_settings.py` adds 62 unit tests covering each section (defaults, overrides, validation errors, deep-merge, end-to-end real-YAML validation). Existing test suites updated to construct `*Settings` objects instead of dict fixtures. Net: +18 tests vs. previous baseline.

### Removed
- **Dead code:** `packages/core/app.py` (139 LOC, zero importers, latent shallow-merge bug) and `packages/integrations/mcp/config.py`. Both were superseded by the typed Settings module.

---

## [0.19.0] - 2026-04-24

GUI Productivity: agents overview, in-GUI prompt editing with snapshot history, and outcome scoring + daily-summary handlers.

### Added
- **JARVIS GUI — Phase 7 (`/daily-summary` + `/outcomes` GUI support)** — completes the slash-command surface inside the GUI by lifting the previously CLI-only commands into reusable shared helpers and wiring them through the WebSocket bridge.
  - New `packages/core/daily_summary.py` (`build_daily_summary_request` + `parse_daily_summary_command` + `DailySummaryRequest` / `DailySummaryFailure`) — a pure helper that decouples the request-building logic from CLI display.
  - Promoted `apps/cli/review.py`'s underscore-private helpers (`_PendingItem`, `_load_pending_due`, `_apply_review`) to public symbols + added `pending_item_to_wire` so the GUI can reuse the same review semantics as the CLI.
  - Backend: new `apps/gui/server/routes/outcomes.py` with `GET /api/outcomes/pending` (returns `[]` when `outcomes.enabled: false` — matches Phase 6's read-endpoint precedent) and `POST /api/outcomes/{file_id}/review` (403 when disabled).
  - Bridge: `run_turn` now forks on `/daily-summary` to a new `_run_daily_summary_turn` that streams via the existing `WebStreamHandler` pipeline. The critical bridge fix: `_daily_summary_turn_sync` scopes `max_tokens=4096` and `on_chunk=None` for the duration of the call so chunks reach `on_event` instead of leaking out of the GUI's event pipeline. Vault writes flow through the bound `WebConfirmationHandler`, reusing the existing `approval_pending` / `approval_resolved` UI. The bare command (`/daily-summary`) is logged to `ConversationLogger`, not the assembled payload — matches CLI semantics so History rows look the same in both surfaces.
  - Frontend: new `OutcomesView.tsx` with inline `OutcomeCard` (verdict segmented control + 1–5 quality buttons + note textarea; on save, the row is removed from local state rather than refetching — matches the Phase 6 pattern). LeftRail entry between Agents and History using the existing `check` icon.
  - **43 new tests** (22 refactor/helpers + 13 outcomes routes + 8 bridge `/daily-summary`). **2066 tests total.**

- **JARVIS GUI — Phase 6 (Agent Prompt Editor)** — activates the greyed tab row shipped as a placeholder in Phase 5 (`Overview · Prompt · Versions · Stats · Context`). Edit any data-driven agent's `prompts/system.md`, see every past revision, and preview the placeholder-expanded prompt as the LLM sees it — all from inside the GUI.
  - Backend: seven new endpoints under `/api/agents/{id}/prompt*` (get / put / list-snapshots / get-snapshot / restore / stats / resolved). Snapshots live at `<jarvis_dir>/data/prompt-history/<agent_id>/` with microsecond-resolution filenames (`%Y%m%dT%H%M%S_%fZ.md`) + an `index.json` sidecar. Path configurable via `paths.prompt_history_dir` in `config/default.yaml`, matching the `context_dir` / `conversations_dir` precedent. Per-agent `asyncio.Lock` serialises PUT/restore so the read-snapshot-write sequence can't interleave. Atomic file writes via `frontmatter.write_atomic()`.
  - Save flow: first-ever save also records a `pre_first_save` snapshot (idempotent — only ever one exists per agent) so the original prompt is never lost. Every subsequent save snapshots the prior on-disk state with `kind: "save"`. Restores snapshot the current state as `kind: "pre_restore"` before overwriting, making every action reversible.
  - JARVIS is read-only (writes return 403). Its Prompt / Stats / Context endpoints return the *already-assembled* `system_prompt` from the running session's `active_agent` — no re-reading from disk, since JARVIS's prompt is composed dynamically from `data/context/` via `build_system_prompt()`.
  - Snapshot recovery: `list_snapshots()` reads `index.json` first, but falls back to a directory glob when the index is missing or corrupt. Snapshot `.md` files are the source of truth; the index is a derived cache that can always be rebuilt.
  - Extracts `resolve_system_prompt(agent_dir, prompt_includes, ...)` as a pure helper in `packages/agents/base.py` so the Context tab can render the `{placeholder}`-expanded text without instantiating a full `DataDrivenAgent`. `agent_from_meta()` now delegates to it.
  - Frontend: `AgentDetailView` gains local `activeTab` state + a clickable tab row. Overview content extracted into `AgentOverviewPanel.tsx` (pure lift, no UX change). Four new panels under `components/agents/`:
    - `AgentPromptPanel` — monospace textarea with dirty tracking, Save (disabled until dirty) + Revert (state-based, no network). Border changes to the agent hue while dirty; "saved ✓" confirmation for 1.5 s after a successful PUT. JARVIS renders a read-only explanation + scrollable preview instead of an editor.
    - `AgentVersionsPanel` — snapshot list (newest first) with preview pane + restore button. `kind` tags colour-coded (`save` = hue, `pre_first_save` = dim, `pre_restore` = error) so destructive restores stand out. Confirm-before-restore prompt.
    - `AgentStatsPanel` — char/line counts, byte-based token estimate (matches `context_builder._approx_tokens` heuristic), last-modified, snapshot count, plus a `prompt_includes` table that flags `.md.example` fallbacks and missing includes in the error colour.
    - `AgentContextPanel` — resolved prompt in a scrollable `<pre>` with copy-to-clipboard. For JARVIS this is the live assembled prompt; for everyone else it's the `{placeholder}`-expanded text.
  - Save and Restore bump a local `promptRefreshToken` scoped to the three prompt-aware panels only — the outer `/api/agents/{id}` fetch doesn't refire, so the active tab stays put across a save.
  - `data/prompt-history/` added to `.gitignore` (snapshots are user-local).
  - **54 new unit tests**: `test_resolve_system_prompt.py` (8), `test_prompt_history.py` (14), `test_prompt_stats.py` (9), `test_agents_prompt_routes.py` (23). **105 GUI tests total; 2031 pass overall** (was 1977 after Phase 5).

- **JARVIS GUI — Phase 5 (Agents Overview + Agent Detail)** — fills the previously stubbed Agents slot in the left rail. Grid of all registered agents grouped by category (Writing / Knowledge / Planning / Analysis / Generation / Engineering), JARVIS featured as orchestrator above. Each card shows speaker-labeled title, mono command, description, tool count, and relative-last-used (`today` / `3d ago` / `unused`). Clicking a card opens the Overview tab of Agent Detail.
  - Backend: new `apps/gui/server/agents/` package (`detail.py` with `cost_14d_rollup` and `recent_sessions_for_agent`, mirroring the `home/cost_week.py` layout) + `apps/gui/server/routes/agents.py` that holds both the list endpoint (moved from `routes/api.py`) and the new detail endpoint. `GET /api/agents/{id}` re-parses `meta.yaml` with `yaml.safe_load` to surface `temperature / max_tokens / max_iterations / prompt_includes` (these fields live on `AgentConfig`, not on the registry's `AgentMeta`). JARVIS is a first-class special case — the registry excludes it via `_SKIP_DIRS`, so the route handles it before the registry lookup and returns `prompt_path: null` (JARVIS's prompt is assembled dynamically from `~/.jarvis/context/` via `build_system_prompt()`). Defensive 404 on `/` or `..` in the path (traversal hygiene). `await idx.refresh()` at the top matches the `home.py:82` pattern.
  - Frontend: two new views (`AgentsView.tsx`, `AgentDetailView.tsx`) + three new components under `components/agents/` (`AgentCard`, `CategorySection`, `Cost14dSparkline`) + two lib helpers (`agentCategories.ts` with `groupByCategory` + `Other` fallback for unknown ids, `agentsRelativeDate.ts`). `last_used` per agent is derived client-side from a single `/api/conversations?limit=500` fetch — no backend list-endpoint change needed. Agent Detail renders a placeholder tab row (`[Overview]` active · `Prompt · Versions · Stats · Context` greyed) to preview the Prompt Editor phase. "start session →" button reuses the existing `onStartChat(cmd)` wiring and submits the agent's command immediately after the WS is ready (same seed path Home's Quick Start uses).
  - Window: **14-day** cost sparkline (not 30) — reads closer to `CostCard`'s 7-day feel and avoids all-zero bars for infrequently-used agents. Agent hue replaces the global `theme.cost` so each agent's card signals "this agent's spend", not overall cost.
  - `ViewKey` union gains `'agent'` (singular). It's a sub-view of `'agents'` — not persisted, and LeftRail receives `view === 'agent' ? 'agents' : view` so the Agents button stays highlighted on the detail page. Refreshing on detail lands on Agents.
  - **23 new unit tests**: `test_agents_detail.py` (13), `test_agents_route.py` (10). **82 GUI tests, 1977 overall pass.** No frontend tests (continuing the Phase 4 precedent).

### Fixed
- **CI scope:** `.github/workflows/test.yml` `push` trigger scoped to `main` only so feature-branch pushes stop double-running.
- **Coverage**: untrack `.coverage` (already in `.gitignore`).

---

## [0.18.0] - 2026-04-22

Dev-tooling hardening: ruff lint+format gate and mypy ratcheted to `strict=true` across four incremental PRs.

### Added
- **Ruff lint + format gate.** New `[tool.ruff]` config in `pyproject.toml` (rules `E, W, F, I, B, UP, N, SIM, RUF`; line-length 120; `target-version = py313`). CI step in `.github/workflows/test.yml` runs `ruff check` + `ruff format --check` on every push/PR; pre-commit hook runs the same command on every commit. `dev` extra in `pyproject.toml` for one-time setup. AGENTS.md documents the workflow.
- **Mypy typecheck gate, ratcheted incrementally.** Four PRs landing one constraint each so the surface broke only locally:
  1. **Add mypy with non-strict config** (PR #7) + fix all surfaced errors. CI typecheck job + pre-commit hook gating every commit. `platform=linux` pinned in mypy config for consistent `sys.platform` narrowing across CI and local.
  2. **`disallow_untyped_defs` + `disallow_incomplete_defs` + `disallow_untyped_calls`** (PR #8).
  3. **`disallow_any_generics`** (PR #9).
  4. **`strict=true`** (PR #10).
- The full suite (`packages apps scripts jarvis_cli.py jarvis_gui.py`) now type-checks under strict mode in both CI and pre-commit.

---

## [0.17.0] - 2026-04-21

JARVIS GUI Foundation: a graphical peer to the CLI. Phases 1–4 ship Chat, Conversations browser, Dashboard/Home, and the Sidebar Timeline mode toggle.

### Added
- **JARVIS GUI — Phase 1 (Chat shell)** — local desktop GUI peer to the CLI. Launch with `uv run jarvis-gui` (binds `127.0.0.1:8123`, auto-opens the browser; `--no-browser` to skip). Uses the same agents, tools, vault, conversation JSON, and approval flow as the CLI.
  - **Architecture**: FastAPI + WebSocket backend under `apps/gui/server/`; React 18 + Vite + TypeScript frontend under `apps/gui/web/` (bundle committed under `dist/` so fresh clones don't need Node).
  - **`apps/cli/session_factory.build_session()`**: the pre-loop wiring from `apps/cli/main.py` (config, agents, tool groups, logger, stream handler) lifted into a reusable factory parameterized on `ConfirmationHandler`. CLI now calls it with `CLIConfirmationHandler()`; GUI calls it with a `WebConfirmationHandler` bound per turn. No CLI behavior changes.
  - **WebStreamHandler** subscribes to `StreamHandler.on_event` (typed `Event` bus) and maps each event to a WS protocol dict over a bounded `janus.Queue`. Tool-call `Started`/`Result` pairs are collapsed into one wire event with `elapsed_ms`.
  - **WebConfirmationHandler** mirrors the two-method `ConfirmationHandler` ABC (`present_diff` buffers, `get_confirmation` blocks the worker thread on a `threading.Event`); resolved asynchronously by the client's `approval_decision` message. `discard()` releases blocked workers on disconnect / takeover.
  - **Bridge** orchestrates one turn end-to-end — builds history with `trim_tool_results` + `summarize_history`, runs `agent.run()` in `asyncio.to_thread`, emits chunk / tool_call / delegation / text / totals events, persists to `ConversationLogger`, saves the conversation file every turn.
  - **Visual fidelity**: ports JARVIS GUI.html v6 tokens verbatim (dark-first near-black surfaces, cyan default accent, mono-forward typography, 96px speaker-label gutter, CLI-transcript rows with colored left border). Acronym-aware `speakerLabel()` (OKR, MCP, RAG, LLM...). Stats line format exact (`[N tokens | $cost | TTFT: Nms | Total: Nms]`). Cost color brightens above $0.05 in the status bar.
  - **Chat-view features**: streaming text with chunk-level updates, tool-call cards (card/inline/dim variants), delegation notices, vault-write approval with diff + approve/reject, RAG recall cards, thinking indicator, Cmd+K/` `/` command palette over all 16 agents, live-mutating Tweaks panel (7 axes including accent-hue swap).
  - **Cut from Phase 1** (deferred to later phases): sidebar timeline mode; Dashboard / Agents / Conversations / Settings / Prompt-editor views (stubbed via the left rail); interactive delegation sub-loops; `/daily-summary` and `/outcomes` slash commands (CLI-only at this point — GUI emits a "use the CLI" system event).
  - **Tests**: 12 new unit tests for `WebStreamHandler`, `WebConfirmationHandler`, and the WS protocol; all 1844 pre-existing tests still pass.

- **JARVIS GUI — Phase 2 (Conversations browser)** — replaces the Phase-1 placeholder sidebar with live data AND ships the full two-pane History view reachable from the left-rail's History slot. Covers design v4.
  - Backend: new `apps/gui/server/history/` package (`summary.py` dataclasses, `derive.py` pure extraction helpers, `index.py` mtime-keyed in-memory index). `ConversationIndex.refresh()` runs in `asyncio.to_thread`, is incremental (only changed/new/dirty files re-parsed), calls `migrate_conversation()` on every read so pre-1.0.0 files don't crash, and tolerates corrupt JSON (non-atomic-write race) at DEBUG level.
  - Routes: `GET /api/conversations?q=&agent=&tool=&date=&sort=&limit=&offset=`, `GET /api/conversations/facets` (unique agents + tools for filter chips), `GET /api/conversations/{id}` (full detail + preview). Sort and date validated (400 on bad input).
  - Derivation: title from first user message; `handoffs` counted from `tool_calls[].function.name == "delegate_to_agent"`; `tools` union across assistant messages excluding the handoff; `agents_seen` reads top-level `msg["agent"]` (tolerates legacy files where this field is absent).
  - Frontend: new `apps/gui/web/src/views/HistoryView.tsx` + three ported components in `components/history/` (ConvFilters, ConvList, ConvDetailPane). Agent hues lifted into `lib/agentHues.ts` for reuse (writer=green, researcher=amber, etc., oklch-based so they read correctly on both themes); `lib/dateBucket.ts` groups rows into Today / Yesterday / This week / Last week / Earlier with sticky headers.
  - Sidebar: replaced the hard-coded fixtures with a live fetch of `/api/conversations?limit=20&sort=recent`. Click-through routes to History view via App-lifted `selectedHistoryId` state. On every `turn_finished` WS event, a shared `historyRefreshToken` is bumped so Sidebar + HistoryView invalidate and re-fetch — no stale sidebar after a turn.
  - Bridge: calls `ConversationIndex.mark_dirty(file_id)` on turn_finished so the next `/api/conversations` refresh re-parses the active conversation even if mtime is unchanged.
  - **Tests:** 29 new unit tests (41 GUI total): `test_history_derive.py` (14), `test_history_index.py` (8), `test_conversations_route.py` (7). Full suite: **1917 pass, 31 skipped** (up from 1888 after Phase 1).

- **JARVIS GUI — Phase 3 (Dashboard / Home)** — first screen in the design narrative, reachable from the left-rail's Home slot (previously stubbed). Covers design v1 Home.
  - Backend: new `apps/gui/server/home/` package (`cost_week.py` 7-day rollup, `task_links.py` heuristic task↔conversation linking) + `apps/gui/server/routes/home.py` composite endpoint `GET /api/home` that returns greeting, today's date, Things 3 tasks (with priority derived from list key — `today` → high, `upcoming` → medium, `inbox` → low), cost-week with 7 zero-filled days, most-recent conversation as `resume`, next 4 as `recent`, and the quick-start button list.
  - Live Things 3 read via `fetch_tasks()` (no file I/O; 5-minute TTL cache). Imported at module level so tests can patch the symbol without triggering the macOS-only `things` import (which is lazy inside `fetch_tasks` body).
  - Frontend: new `apps/gui/web/src/views/HomeView.tsx` + six components in `components/home/` (GreetingHeader, TasksPanel, CostCard with inline-SVG sparkline, ResumeCard, RecentCards, QuickStart). Reuses Phase-2 agent hues + speakerLabel + the existing `historyRefreshToken` from App (no second refresh token — Chat's `turn_finished` keeps Home fresh automatically).
  - Client-side active-session exclusion: if `resume.id === session.file_id`, the frontend promotes `recent[0]` into the resume slot. Server stays stateless about `file_id`.
  - Quick Start flow: `pendingSeed` lifted to App state. Home's `/write` / `/research` / `/navigator` / `/daily-summary` buttons set the seed and route to Chat. ChatView's new `wsReady` gate (set on `session_start`) submits the seed only after the WS is open, eliminating the mount-before-WS-open race. Palette's own local seed path unchanged.
  - **18 new unit tests**: `test_home_cost_week.py` (6), `test_home_task_links.py` (6), `test_home_route.py` (6). **59 GUI tests, 1935 overall pass.**

- **JARVIS GUI — Phase 4 (Sidebar Timeline mode)** — togglable timeline variant of the Chat sidebar, ported from design prototype v3. Pure frontend change — reuses `/api/conversations?limit=20&sort=recent`.
  - New `sidebarMode: 'list' | 'timeline'` tweak in `TweaksPanel` (default `list`). Backward-compatible — `loadTweaks` spread over `DEFAULT_TWEAKS` backfills the new key on existing stores.
  - Timeline layout: 40px day-axis column (weekday + day-number + day-cost sum, rendered only on the first row of each calendar day) + continuous card rail; cards scale in height (48–80px) with a log-bucketed token formula so long conversations don't dominate and heights stay stable across refreshes.
  - Agent-hue visual: 2px left-border on all cards (hue per dominant agent via `hueFor`), bumped to 3px + full-card hue border + `surface2` background when the row is the active session — three differentiation cues, not one.
  - New `parseLocalDate()` in `apps/gui/web/src/lib/dateBucket.ts` — parses `"YYYY-MM-DD"` as a local-timezone `Date` so weekday labels don't shift in negative-offset zones.
  - **No backend changes, no new tests** — all 59 GUI tests still pass. Manual browser verification across list↔timeline toggle, light/dark theme, multi-conv-same-day grouping, and day-cost aggregation.

### Changed
- **PR-merge policy documented:** `gh pr merge <N> --rebase --delete-branch` is the sanctioned merge command. The repo disables `mergeCommitAllowed` server-side; `--rebase` (or `--squash` for noisy branches) is required.

### Fixed
- **GUI bundle path:** serve built bundle at `/assets`, not `/static`, matching Vite's default output.
- **Turn totals**: compute from `logger.metrics`, not `current_conversation`, so the status bar reflects the true cost the LLM client just measured.
- **`last_usage` plumbing:** stop pre-zeroing `ttft` / `total` in `last_usage` so the bridge's `setdefault` actually fills them in. Streaming test updated to match.
- **Phase-1 file path bugfix:** `apps/gui/server/state.py`'s `session_meta()` advertised `conversation_path` as `conv_YYYYMMDD_HHMMSS_hex.json`, but `ConversationLogger.save()` writes `YYYY-MM-DD_HH-MM-SS.json`. Fix: derive the path from `logger.session_start`; add a new `file_id` field matching the filename stem so the Sidebar can highlight the active row in the `/api/conversations` response.

---

## [0.16.0] - 2026-04-19

Outcome tracking (Phase 5K) closes the loop on advice JARVIS gives, plus the `prompt_includes` resolver lands with `.md.example` fallback.

### Added
- **Outcome tracking (Phase 5K)** — closed loop on advice JARVIS gives. Adds `track_recommendation` shared tool that captures actionable recommendations as markdown files under `data/outcomes/` with YAML frontmatter (what, why, revisit_at, success_looks_like, conversation_id). Every captured item links back to the originating conversation.
- **`/outcomes` CLI command** — interactive scoring of pending outcomes past their revisit date. Prompts for outcome (happened/didnt/partial), quality (1–5), and a retrospective note. Atomic writes so interrupted sessions don't corrupt files; Ctrl-C mid-flow preserves earlier files.
- **`recall_outcomes` shared tool** — semantic search over reviewed outcomes via a new `OutcomeIndexer` and `OutcomeSearcher` (ChromaDB collection `outcomes`). Only reviewed items are indexed — pending advice has no feedback signal.
- **`packages/core/frontmatter.py`** — YAML frontmatter utilities: `parse`, `dump` (preserves key order), and `write_atomic` (tmp-file + `os.replace`). `parse_frontmatter` in `context_builder.py` becomes a thin re-export for backward compatibility.
- **`packages/core/date_utils.py`** — `parse_relative_date()` accepting `"N day(s)"`, `"N week(s)"`, `"N month(s)"` (30-day), `"N year(s)"` (365-day), `"tomorrow"`, `"next week"`, `"next month"`, and ISO dates.
- **`outcomes:` config section** in `config/default.yaml` (`enabled: true` default, `dir: data/outcomes`). Ships a default `filesystem.access_rules` entry so the tool works out-of-the-box; breaks the empty-default convention deliberately for a framework-level feature.
- **JARVIS orchestrator directive** — when `track_recommendation` is wired up, the system prompt gains an "Outcome Tracking" section teaching JARVIS to call the tool only for actionable advice with a timeframe (not opinions, hypotheticals, or lookups).
- **`prompt_includes` resolver with `.md.example` fallback** — agent prompts can declare `prompt_includes:` in `meta.yaml`, and missing files resolve via a 5-level lookup chain (agent-local → shared → agent-local example → shared example → empty placeholder + warning). Ships `voice-profile.md.example` under `packages/agents/writer/prompts/` as a starter template; CLI startup validates includes and warns when an example is used or a file is missing (`_warn_on_prompt_include_issues`).
- **CI: pytest workflow** runs on every push and pull_request (`.github/workflows/test.yml`). First CI workflow on the repo.

### Changed
- **Local-config loader: deep-merge.** `apps/cli/main.load_config()` now deep-merges `config/local.yaml` over `config/default.yaml` instead of shallow-merging — so a partial section override no longer wipes its sibling keys. Side-effects: sync `CLIENT_VERSION`, drop a legacy fallback path that's been dead for several releases.
- **`docs/changelog.md` testing report:** test count refreshed from 1094 → ~1790 with explanation of the skip source.
- **`docs/product/roadmap.md`**: added 5J (Readwise / Reading Assistant), explicitly noting it shipped in 0.15.0.
- **`docs/engineering/agents.md` / `api.md`:** capability matrix rewritten to match the current agent roster; stale signatures for `build_system_prompt`, `agent_from_meta`, and `DataDrivenAgent` corrected.

### Fixed
- **`.gitignore` cleanups:** removed duplicate `imports/` entry and corrected the stale `voice-profile.md` path so the personal-override copy stays gitignored.
- **`[tool.pytest]`** removed from `pyproject.toml` — the section was being ignored by pytest anyway, so it was just noise.

### Test coverage
- **95 new unit tests** across 6 files: `test_date_utils.py` (21), `test_frontmatter.py` (13), `test_outcome_tools.py` (18), `test_review_command.py` (18), `test_outcome_indexer.py` (19), `test_jarvis_agent.py` (+4).

---

## [0.15.0] - 2026-04-13

### Added
- **Readwise integration** — CLI-based access to Readwise Reader library and highlights via 6 new tools: `search_reading_list`, `search_highlights`, `get_document_details`, `save_to_reader`, `tag_readwise_document`, `move_readwise_document`. Uses the `@readwise/cli` npm package as a subprocess wrapper with JSON parsing, rate limit handling, and graceful degradation when CLI is not installed.
- **Reading assistant agent** (`/reading`) — Readwise-powered agent for library search, inbox triage, reading recaps, highlight synthesis, and document management.
- **Reader persona support** — Context builder now loads `data/context/reader_persona.md` into all agents' system prompts, making every agent reading-aware. Generate via Readwise's `build-persona` skill or manually.
- **`readwise:` config section** in `config/default.yaml` with `enabled` and `cache_ttl_seconds` settings.

### Changed
- **Mutation testing — never-targeted tools**: Strengthened `test_test_tools.py` (9 new tests), `test_mutation_tools.py` (19 new tests), and `test_card_indexer.py` (3 new/strengthened tests) with schema validation, exact error messages, stderr handling, truncation boundaries, status filter edge cases, and command construction verification.

---

## [0.14.1] - 2026-04-13

### Changed
- **Mutation testing: kill rate 62.3% → 74.6%** — 218 new tests across 14 branches, +1,172 mutants killed. Four phases targeting tool factories, core modules (history, memory), importers (chatgpt, claude, claude_context), and remaining tool factories (things3, project_write, git). Test count: 1,519 → 1,719.
- **Pragma sweep**: 64 `# pragma: no mutate` annotations added to LLM-facing description strings and pure-literal logger calls across 8 files. Suppresses equivalent mutants that don't affect code behavior.
- **Mutation testing report updated** with per-phase progress table, per-module kill breakdown, and current remaining survivors.

### Test improvements by module
- **vault_read/write_tools** (13 tests): schema validation, path traversal, default args, output format
- **cortex_search, conversation_recall, web_fetch** (7 tests): schema, clamping, truncation markers
- **codebase_tools** (17 tests): schema for all 4 tools, exact errors, binary file, dotfile hiding
- **blog_tools** (5 tests): exact error messages, property-set schemas
- **delegate, suggest_improvements, content_evaluator** (7 tests): schema, temperature override, model passthrough
- **stream_handler** (8 tests): UsageReport fields, TokenUsage accumulation, tool message keys
- **history** (25 tests): `_approx_tokens`, `_format_messages_for_summary`, trim boundary, constants
- **memory** (27 tests): agent tagging, latency boundaries, migration defaults, utilization keywords
- **chatgpt importer** (27 tests): all content_type branches, multimodal edges, null fields
- **claude importer** (15 tests): metadata keys, tool_result handling, update_conversation sync
- **claude_context importer** (24 tests): starter detection, sanitize, slugify, memory formats
- **things3_tools** (16 tests): cross-platform schema validation, parameter forwarding, cache TTL
- **project_write_tools** (14 tests): schema, exact errors, default extensions
- **git_tools** (17 tests): schema for all 6 tools, exact outputs, log cap

---

## [0.14.0] - 2026-04-12

### Added
- **Linux CI mutation testing workflow**: New GitHub Actions workflow at `.github/workflows/mutation.yml` runs mutmut on Ubuntu (where `os.fork()` is safe) via manual dispatch or a weekly Monday 06:00 UTC cron. Uploads `mutmut-results.txt`, `mutmut-summary.txt`, and `mutmut-run.log` as artifacts (90-day retention). First workflow in the repo. Free on public repos; no secrets required. This is now the only working environment for mutation testing on jarvis.
- **2026-04-11 Linux CI mutation baseline**: First full Linux sweep produced `5,696 killed / 3,477 survived / 749 no tests / 7 timeout` across 9,929 mutants — a 62.0% kill rate on testable mutants, ~5 points above the April macOS baseline. All 44 modules in `packages/core/` now covered, including the 10 previously-segfaulted on macOS. Results documented in `docs/engineering/mutation-testing-report.md`.

### Changed
- **Mutation testing report**: Documented the 2026-04-11 macOS regression — every mutant now segfaults (9,180/9,929) including modules that previously scored 76–86%. Local mutmut on macOS is effectively unusable; Linux CI is the path forward. Historical 2026-04-03 numbers preserved in the report as the last-known-good baseline.

### Fixed
- **Mutmut-blocking env-clear tests**: `test_card_renderer.py::TestEnsureHomebrewLibPath` and `test_model_resolver.py::test_empty_when_no_keys_set` used `patch.dict(os.environ, {}, clear=True)`, which wiped mutmut's `MUTANT_UNDER_TEST` env var and caused the trampoline to `KeyError` at baseline time — blocking every mutation run before it started. Scoped the env clear to just the variables each test cares about.
- **CI test-harness blockers**: Four separate issues prevented mutmut from running on Linux, all fixed:
  - `test_base_skill.py::TestBaseSkillFromSkillMd` and `test_skill_registry.py::TestDiscoverSkills` read gitignored user-local skill files — split into dedicated classes gated on file presence.
  - `test_things3_tools.py` triggered `import things` via mocked `sys.platform=darwin`, but `things-py` hits the Things 3 SQLite database on import. Skipped the affected classes on non-Darwin.
  - `mutmut html` step in the CI workflow referenced a non-existent subcommand; removed.

---

## [0.13.0] - 2026-04-12

### Added
- **Agentic golden tests**: 4 new golden tests validating tool calling (09), agent delegation (10), multi-step tool chaining (11), and tool termination (12). Tests use mock tools with canned responses and a hybrid evaluation: programmatic checks for tool call correctness + LLM judge for response quality.
- **Rich geometric monoline image prompts**: Per-pattern visual prompts with category-specific geometric patterns for the pattern card generator.
- **Show routed model in usage stats**: When model routing changes the model (e.g. quality preset), the actual model used is now shown in the usage report alongside the requested model.
- **Chat name prefix → tag parsing**: Chat importer now parses name prefixes (e.g. `[topic]`) into tags and stores Claude-generated conversation summaries.

### Changed
- **Default model switched to Qwen 3.5 Flash**: Benchmarked 7 models across 12 golden tests (8 conversation + 4 new agentic tool-use tests). Qwen 3.5 Flash scored 0.925 with 100% pass rate — higher than Claude Sonnet 4.6 (0.918, 92%) at 66x lower cost ($0.0001 vs $0.0066 per request). Quality preset remains Claude Opus 4.6 for complex tasks.

### Fixed
- **Golden test cost tracking**: Cost was always reported as $0.00 because `calculate_cost_from_litellm()` silently returned 0 for streaming responses. Now uses `get_model_pricing()` + `pricing.calculate_cost()` — the same approach as the production `StreamHandler`.
- **WeasyPrint rendering pipeline**: Replaced removed `write_png()` with PDF→PyMuPDF pipeline; fixed Homebrew library discovery on macOS so WeasyPrint finds GLib/Pango/Cairo via `DYLD_FALLBACK_LIBRARY_PATH`.
- **Card rendering polish**: Fixed card image paths, markdown rendering, text truncation limits, and footer centering in the pattern card generator.
- **Spinner glitches**: Used transient `Live` displays to prevent stale spinner frames; restart Thinking spinner after tool calls complete; remove spinner between consecutive tool calls.
- **Suppress LiteLLM debug output**: Prevented LiteLLM internal debug messages from leaking to stdout during normal operation.
- **Enum argument handling**: Use explicit `exact_match_args` for enum args in delegation test assertions, preventing false positives from fuzzy matching.
- **Dry-run importer fix**: Dry-run mode now correctly detects already-imported conversations instead of silently skipping them.

### Docs
- MCP server setup guide added to README.
- Model comparison table updated with April 2026 pricing and benchmark candidates.

---

## [0.12.0] - 2026-04-05

### Added
- **MCP Client Integration**: JARVIS can now connect to external MCP (Model Context Protocol) servers as a client. MCP server tools are bridged into the existing ToolDefinition system and appear as regular tool groups that agents can reference in `meta.yaml`. Supports stdio, SSE, and streamable HTTP transports. Adding/removing MCP servers is a config-only change (`mcp.servers` in `config/local.yaml`). Graceful degradation: unreachable servers are skipped at startup. Async/sync bridge via background event loop thread. 44 unit tests across config parsing, tool bridging, and client lifecycle.
- **Things 3 Write Tools**: Three new tools (`create_task`, `complete_task`, `update_task`) for managing Things 3 tasks via URL scheme. Available to the JARVIS orchestrator and delegate agents via `things3_tools` tool group. Task UUIDs now included in synced task context for referencing. Operations are best-effort (fire-and-forget URL scheme). Gated on `things3.enabled` config and macOS platform. 24 unit tests.
- **Mutation Testing**: Integrated mutmut for mutation testing to identify weak, redundant, or missing tests. Two developer agent tools (`run_mutation_tests`, `show_mutation_results`) wrap mutmut CLI for LLM-assisted analysis. Also usable directly via `uv run mutmut run --paths-to-mutate <module>`. Configured in `[tool.mutmut]` in pyproject.toml with fast-fail runner (`-x --tb=no -q`). 19 unit tests.
- **Pattern Card Generator** (`/pattern-cards`): New agent that generates visual "playing cards" from Obsidian pattern notes for workshop facilitation. Parses pattern frontmatter and markdown sections, renders cards as HTML/CSS + PNG via WeasyPrint. Cards show pattern name, category, intent, problem/solution summary, and related patterns with category-based color coding. Two-track image support: Track A generates image prompts for manual use in Gemini/DALL-E (`generate_image_prompts` tool); Track B auto-generates images via litellm API (opt-in, `pattern_cards.image_generation.enabled: true`). Output: `data/pattern-cards/cards/`. Config: `pattern_cards` section in `default.yaml`. Dependencies: `weasyprint`, `jinja2`. 56 unit tests.

### Fixed
- **LiteLLM Security Pin**: Pinned `litellm>=1.82,<1.82.7` to block supply-chain-compromised versions 1.82.7-1.82.8 (TeamPCP attack, March 24 2026).
- **Tool Result Trimming in Main Loop**: Extended `trim_tool_results()` to the main JARVIS conversation loop (previously only applied to delegate sessions). Reduces cumulative tool-related input tokens by ~88% in long sessions, addressing the primary cost driver for token accumulation.

### Added
- **History Summarization** (opt-in): Compresses old conversation turns using the fast model (Gemini Flash) when history exceeds a token threshold (~40K). Implements a summarize-once pattern with `[JARVIS_SUMMARY]` marker to avoid re-summarizing every turn. Enable via `summarization.enabled: true` in config.
- **Non-Streaming Mode** (opt-in): New `/stream` command toggles between streaming and non-streaming response modes. Non-streaming mode enables prompt caching via OpenRouter, which is blocked in streaming mode due to an upstream LiteLLM format inconsistency. Configure default via `models.streaming` in config. Includes `_run_agentic_loop_nonstreaming()`, `_complete_simple()`, and spinner-based display.
- **Cortex Semantic Search**: New `search_vault_semantic` tool queries the Obsidian vault by meaning (not just keywords) via the Cortex API. Gracefully degrades to a fallback message when Cortex is unreachable. Available as a shared tool to all agents when `cortex.enabled` is set in config.
- **Daily Summary Date Argument**: `/daily-summary` now accepts an optional `YYYY-MM-DD` date argument to generate summaries for past dates (e.g., `/daily-summary 2026-03-18`). Defaults to today when no date is provided.
- **Strategyzer Agent** (`/strategize`): Strategy consulting agent for competitive analysis, growth loops, pricing, unit economics, and market positioning. Binds `strategy-tactics` (deck-skill with card search) and `pm-strategist` (simple skill) for evidence-driven strategic advice.
- **Prompt Caching (Provider-Aware)**: Automatic prompt caching for Anthropic models — injects `cache_control` breakpoints into system messages when the model string contains `anthropic`. Cache token metrics (`cache_read_tokens`, `cache_write_tokens`) are extracted from all providers generically and flowed through `TokenUsage`, `StreamResult`, `UsageReport` events, and conversation logs. Cost calculation is cache-aware: uses provider-specific rates from LiteLLM cost map when available, defaults to Anthropic rates (0.1x read, 1.25x write). Non-Anthropic models are unaffected. Expected 80-90% cost reduction on the ~8K system prompt portion for multi-turn Anthropic sessions.
- **Phase 6A: Event Decoupling** — Foundation for multi-agent and Web UI scenarios.
  - Typed event dataclasses (`TextChunk`, `ToolCallStarted`, `ToolResult`, `UsageReport`, `AgentStarted`, `AgentFinished`, `DelegationRequested`) in `packages/core/events.py`.
  - `StreamHandler` emits events via `on_event` callback (backward compatible — existing `on_chunk`/`on_tool_call` unchanged).
  - Shared bootstrap extracted to `packages/core/app.py` (`load_config`, `init_llm_client`, `init_stream_handler`, `discover_all_agents_and_skills`, `instantiate_agent`).
  - Comprehensive architecture doc: `docs/engineering/multi-agent-architecture.md` covering Phase 6A status and Scenarios A/B/C design.

### Changed
- **Hybrid Context: Project Knowledge via Obsidian**: Removed static project file loading from `context_builder.py`. Project knowledge now lives exclusively in Obsidian (`02 – Projects/`) and is retrieved on demand via `search_vault_semantic` and `read_note` tools. Reduces system prompt size and eliminates dual-maintenance of project docs. `current_focus.md` slimmed to a lightweight pointer with project names only.
- **CortexClient `refresh_index()`**: New method to trigger incremental re-indexing via `POST /index/refresh`, enabling JARVIS to request a reindex after bulk vault writes.
- **Cortex Roadmap Transfer**: Phases 2–5 (Readwise, Zotero, MCP, Inbox Processor) moved to the `cherubeam/cortex` repository's own roadmap. JARVIS roadmap 5H now references the external roadmap.
- **Web Tools Refactor**: Extracted `WEB_SEARCH_TOOL` and `FETCH_URL_TOOL` from hardcoded JARVIS init into a `web_tools` tool group. Researcher agent now has independent web search capability via `tools: [web_tools]` in meta.yaml.
- **Simplifier Agent Redesign**: Rewrote the simplifier from a 5-rule placeholder into a technique-aware clarity specialist. New system prompt includes 12 simplification techniques with selection criteria, 4 adaptive output modes (Quick Explain, Deep Dive, Compare/Contrast, Misconception Correction), audience assessment protocol, domain-specific heuristics, quality self-check, and multi-turn refinement guidance. Added `max_iterations: 5` for follow-up conversations.
- **Streaming Always Markdown**: All streaming responses now render as Markdown in the CLI, removing the conditional `_has_markdown()` detection. Simpler and more consistent rendering.
- **Delegation Message Framing**: When JARVIS delegates to a specialist agent, the task is now framed as a goal with explicit instructions to confirm, ask scoping questions, and propose a plan before acting.

### Fixed
- **DuckDuckGo Package Rename**: Migrated from deprecated `duckduckgo-search` to `ddgs` package (v9.x). Updated import, removed context manager pattern (no longer needed in v9), and simplified API call.
- **Tool Retry Loop Prevention**: Enhanced tool error messages with fallback guidance ("do not retry — try a different approach") so the LLM stops retrying a failing tool and uses alternative tools or existing knowledge instead. Applied to both web_search-specific and generic executor-level error handling.
- **Obsidian Note Creator Vault Writing**: Added missing `slip_box` config section and filesystem access rule for `05 – Slip-Box`. Updated system prompt to use `write_note` tool when available instead of outputting code blocks.
- **Delegate Session Token Bloat**: Added tool result trimming for delegate agent sessions (`packages/core/history.py`). Old tool results are truncated to 200 chars while recent messages stay intact, preventing history from ballooning to 30K+ tokens in multi-turn sessions. First implementation step of the token economics history management priority.
- **Prompt Caching Investigation**: Diagnosed why prompt caching shows zero cache hits despite correct implementation. Root cause: LiteLLM formats messages differently for streaming vs non-streaming via OpenRouter (different prompt token counts = different cache keys). Non-streaming caching works; streaming (used by JARVIS) does not. Added diagnostic script (`scripts/test_prompt_caching.py`) and updated research docs. Blocked on upstream LiteLLM fix.
- **Raw Markdown in Pattern Expert Output**: Pattern language expert now outputs regular markdown in conversation instead of wrapping drafts in fenced code blocks, so Rich renders styled headings, tables, and bold text in the terminal.
- **Cost Tracking in Terminal Tool Path**: When `pricing` was `None`, the delegation (terminal tool) path silently reported `cost_usd = 0.0` instead of falling back to LiteLLM cost calculation. Also added missing `UsageReport` event emission so delegation costs appear in session summaries. Extracted `_calculate_cost()` helper to centralize pricing→fallback logic across all three streaming paths.
- **JARVIS Iteration Limit**: JARVIS exhausted the default 5-iteration limit calling vault tools before it could delegate to specialist agents. `BaseAgent.run()` now passes `max_iterations` from config (removing duplicated logic in `DataDrivenAgent`), JARVIS is set to 15, and the delegation directive more strongly instructs first-turn delegation.
- **Credit Error Crash**: 402 errors from OpenRouter now handled gracefully — max_tokens is automatically reduced to what the user can afford, with a warning message. If credits are too low for a useful response (< 256 tokens), a clear error with a link to add credits is shown.
- **Prompt Token Limit Error**: 402 errors from OpenRouter when the prompt itself exceeds the API key's monthly token limit are now caught and shown as a clear error with a link to create a key with a higher limit, instead of crashing with an unhandled `APIError`.
- **Agent Credit Error**: All agents crashed with a 402 error when OpenRouter credits were below the model's default max_tokens (65536). Added configurable `default_max_tokens` (16384) applied globally unless an agent specifies its own.
- **Pattern Agent**: Vault write tools (create_note, edit_note, list_notes_in_dir) now enabled via missing `obsidian.writing.patterns` config; system prompt deduplicated using `{skills}` placeholder; concrete output format added for vault notes; agentic loop enabled with `max_iterations: 10`.
- **Pattern Agent Delegation**: Pattern agent no longer skips discussion when delegated from JARVIS — added session start protocol requiring scoping questions before generating patterns.
- **Apply Prompt Blocked by Spinner**: Tool execution (e.g. `create_note` confirmation prompt) was unusable because `rich.Live` spinner overwrote the input area. Added `on_before_tool_exec` / `on_after_tool_exec` callbacks to `StreamHandler` that pause/resume the Live display during tool execution.

### Added
- **Token Economics Research**: Analysis document (`docs/research/token-economics.md`) covering system prompt costs, five optimization approaches with tradeoff matrix, and a recommended layered strategy.
- **Token Economics Instrumentation**: Lightweight measurement of context usage patterns — per-section token breakdown in session summaries, history growth tracking per turn, context utilization heuristic (which sections are referenced in responses). All data saved to conversation JSON for cross-session analysis. No behavior changes — observation only.
- **Token Economics Cost Status**: Analysis document (`docs/research/token-economics-cost-status.md`) with actual cost data from 28 sessions ($10.94 total), cost driver analysis, savings opportunities ranked by impact, and cost tracking discrepancy investigation.

---

## [0.11.0] - 2026-03-16

### Changed
- **Year-Based Conversation Storage**: Conversations are now organized into `data/conversations/YYYY/` subdirectories instead of a flat directory. Includes a migration script (`scripts/migrate_conversations_to_years.py`) to move existing files. All importers, the indexer, and `ConversationLogger` updated accordingly.

### Fixed
- **Daily Summary Spinner**: Activity spinner now shows for `/daily-summary`, matching the main chat loop behavior instead of the static "Generating daily summary..." message.
- **Daily Summary Credit Error**: `/daily-summary` crashed with a 402 error when OpenRouter credits were lower than the model's default max_tokens (65536). Now explicitly caps max_tokens at 4096, which is appropriate for short structured summaries.

### Added
- **UI Design Foundations**: Four framework-agnostic design documents in `docs/design/` — [design principles](design/principles.md), [voice & tone guide](design/voice-and-tone.md), [design tokens](design/tokens.md), and [component inventory](design/components.md). Establishes visual language, UI copy standards, and component vocabulary ahead of Phase 6.
- **Activity Spinner**: Animated "Thinking…" spinner displays immediately after pressing Enter, filling the gap before the first LLM token arrives. Spinner is automatically replaced by streaming text — no changes needed to callers.
- **Substack Prepare-to-Publish Skill**: New 7-step interactive pre-publication workflow for the writing agent. Generates Substack tags, SEO descriptions, article summaries, LinkedIn post drafts, and Substack note drafts with promotional timelines. Persists chosen promotional content to Obsidian vault callout blocks.
- **Agent Split — Writer → 4 Specialists**: Split the monolithic `writing` agent into `writer` (drafting/editing), `content_reviewer` (structured evaluation), `substack_publisher` (pre-pub workflow), and `substack_image_creator` (header image prompts). Each agent gets only the tools it needs — `evaluate_content` is no longer available during publishing workflows.
- **Shared Prompt Includes**: New `packages/agents/_shared/prompts/` directory for prompt files shared across agents (voice-profile, anti-patterns). Resolver falls back to shared dir when include not found in agent-local `prompts/`.

### Changed
- **Naming Conventions Normalized**: Agent directories use actor nouns (`writer`, `researcher`, `simplifier`, `tactics_coach`). All `meta.yaml` `name:` fields use `snake_case`. Renamed `vault_tools.py` → `vault_read_tools.py` and `make_vault_tools()` → `make_vault_read_tools()` to match `vault_write_tools.py`.
- **Agent Renames**: `writing` → `writer`, `research` → `researcher`, `clarity` → `simplifier`, `tactics` → `tactics_coach`. Kebab-case `name:` fields normalized to snake_case: `obsidian-note-creator` → `obsidian_note_creator`, `okr-architect` → `okr_architect`, `pattern-language-expert` → `pattern_language_expert`.

### Changed
- **All Delegate Agents Data-Driven**: Migrated WritingAgent, TacticsAgent, and DeveloperAgent from Python classes to `meta.yaml` + `prompts/system.md`. All 9 delegate agents are now data-driven. Removed `agent_class` from `AgentMeta` and the Python-class discovery/instantiation path.
- **Per-Agent Tool Declarations**: Replaced flat `agent_only_tools` list with named `tool_groups` registry. Each agent declares which tool groups it needs via `tools:` in `meta.yaml` (e.g. writing gets `blog_tools`, `content_evaluator`, `suggest_improvements`; developer gets `dev_tools`; tactics gets `card_search`). Agents no longer receive tools they don't need.
- **Prompt Includes**: New `prompt_includes:` field in `meta.yaml` replaces `{placeholder}` tokens in system prompts with content from included files. Used by the writing agent for `voice-profile` and `anti-patterns`.
- **Max Iterations**: New `max_iterations:` field in `meta.yaml` passed through to `StreamHandler.stream()`. Used by developer agent (20 iterations for multi-step workflows).

### Fixed
- **max_tokens Regression**: Changed `AgentConfig.max_tokens` default from `4096` to `None`. The recent max_tokens wiring was sending 4096 to LiteLLM for all agents, capping responses that were previously unlimited. Now only agents with explicit `max_tokens` in `meta.yaml` have it enforced.
- **Stale Documentation**: Updated architecture.md (agent list 9→12, file tree), api.md (example agent name), roadmap.md (Phase 4 agent names), and AGENTS.md (max_tokens comment) to reflect current agent names and conventions.
- **Substack Publisher Improvements**: Reduced redundant tool calls in prepare-to-publish workflow (Step 1 now uses `list_blog_posts` + `read_blog_post` instead of multiple `search_notes`). Added explicit guidance to preserve article body verbatim when using `edit_blog_post`. Improved confirmation prompt UX from ambiguous `[y/N]` to clear `(y/yes to confirm):`. Wired `max_tokens` from `AgentConfig` through to LiteLLM calls (substack_publisher set to 16384) to prevent runaway token usage and 402 errors.
- **Normalize Exit Commands**: Removed plain `exit`/`quit` from the main loop (now slash-only: `/exit`, `/quit`). Added `/quit` to delegate sessions alongside `/exit` and `/back`. Updated hint messages to reflect the consistent commands.
- **Tool Context Loss in Delegate Sessions**: Tool call messages and results were discarded from delegate agent `session_history`, causing agents to lose context of what they read and re-call the same tools. Now persists `result.tool_messages` to both session history and logger, mirroring the JARVIS main loop fix.
- **TTFT Always 0ms**: Removed duplicate `start_request()` calls in `_stream_from_response()` and `_stream_simple()` that reset the metrics timer right before streaming, causing TTFT to measure only microseconds instead of actual user-perceived latency.
- **`/exit` Command Not Recognized**: Added `/exit` and `/quit` as recognized slash commands in the main CLI loop, so they work consistently with the non-slash `exit`/`quit` variants.
- **Dynamic Delegation Directive**: Replaced hardcoded 3-agent delegation directive in JARVIS with `_build_delegation_directive()` that dynamically lists all discovered agents. Developer, clarity, research, navigator, OKR architect, and pattern language expert now appear in JARVIS's delegation guidance.
- **Things 3 Tag Preservation**: Added instruction in `tasks.md` header telling JARVIS to always include all tags in brackets when presenting tasks, preventing tag paraphrasing.

### Added
- **Agent Attribution in Conversations**: Assistant messages now include an optional `"agent"` field identifying the originating agent (e.g. `"JARVIS"`, `"writing"`, `"developer"`). Existing conversations without the field are unaffected.
- **Developer Agent Roadmap**: `docs/product/developer-agent-roadmap.md` documenting Phase 1 (complete), Phase 2 (autonomous operation), and Phase 3 (continuous self-improvement) plans. Cross-references ADR-028.

### Changed
- **Daily Summary Prompt**: Moved `daily_note_entry.md` and `general_writing.md` from `data/prompts/obsidian/` into `packages/agents/jarvis/prompts/`, using `BaseAgent.load_prompt()` like all other agents. Removed legacy `prompts.py` module, `obsidian.prompts_dir` config key, and `data/prompts/obsidian/` directory.
- **Things 3 SQLite Migration**: Replaced AppleScript integration with `things.py` (direct SQLite reads). Added `area` field to `Task` dataclass. Markdown output now grouped by area > project > tasks. Removed `detect_things3_language`, `fetch_tasks_applescript_direct`, `MCPThings3Client`, `parse_task_response`. Removed `asyncio` dependency from task sync. Removed `projects_to_include` config key.
- **Data-Driven Agents**: All 9 delegate agents use `meta.yaml` + `prompts/system.md`. `DataDrivenAgent` supports `prompt_includes`, `max_iterations`, and per-agent `tool_groups`.
- **Agent Registry**: Discovery via `meta.yaml` only. `AgentMeta` dataclass with `tool_groups`, `skills`, `vault_writing` fields.
- **Agent Instantiation**: `_instantiate_agent()` and `_assemble_agent_tools()` in CLI build agents from `shared_tools` + declared tool groups.

### Removed
- **Standalone Skill Invocation**: `--skill` CLI flag, `/skills` listing command, and skill slash-command routing removed. Skills remain as passive knowledge packs for card indexing and tool wrapping.
- **Boilerplate Agent Code**: 12 files deleted (6 × `__init__.py` + `agent.py`) from data-driven agent directories.
- **Per-Agent Test Files**: `test_promoted_agents.py`, `test_navigator.py`, `test_pattern_language_expert.py` replaced by parameterized `test_data_driven_agents.py`.

### Added
- **Agent-Skill Binding**: Agents can declare `skills:` in `meta.yaml` to automatically inject skill knowledge into their system prompt. Simple skills append SKILL.md content; deck-skills add card search tool and prompt hints. `resolve_skills()` in `packages/skills/resolver.py` handles resolution.
- **Agent-to-Agent Handoff**: Full conversation history flows between agents through JARVIS. When JARVIS delegates to Agent B after Agent A's session, Agent B receives Agent A's complete conversation. `DelegationState.context` carries JARVIS's pre-delegation summary; `prior_session` carries the full prior agent conversation.
- **Delegation Context**: `delegate_to_agent` tool now accepts an optional `context` parameter for JARVIS to summarize relevant background before delegating.
- **Parameterized Agent Tests**: `test_data_driven_agents.py` covers all 6 data-driven agents with 24 parametrized tests (meta.yaml validation, instantiation, streaming, registry discovery).
- **CLI Instantiation Tests**: 5 new tests in `test_cli_agents.py` for the `_instantiate_agent()` helper.
- **Per-Agent Vault Write Tool Routing**: Agents declare `vault_writing: <config_key>` in `meta.yaml` to receive scoped vault write tools. `_make_agent_vault_tools()` reads `obsidian.writing.<key>` config and calls `make_vault_write_tools()` per agent. `pattern-language-expert` → `patterns`, `obsidian-note-creator` → `slip_box`. Global patterns vault write tools removed from `agent_only_tools`. New `slip_box` config section in `default.yaml`. 9 new tests.
- **Developer Agent** (`/develop`): Self-improvement agent with codebase awareness, git sandbox, and scoped write access. 14 tools across four modules: codebase read tools (`read_source_file`, `search_code`, `list_directory`, `read_architecture_map`), git operations (`git_status`, `git_diff`, `git_branch`, `git_add`, `git_commit`, `git_log`), guarded file writes (`write_file`, `edit_file`, `create_directory`), and a test runner (`run_tests`). Phase 1 write scope limited to data-driven files (`.md`, `.yaml`, `.yml`).
- **Codebase Map Generator**: `scripts/generate_codebase_map.py` produces `data/codebase_map.md` — a compact project summary used by the developer agent for codebase orientation.
- **Extended Agentic Loop**: `StreamHandler.stream()` now accepts a `max_iterations` parameter (default unchanged at 5). Developer agent uses `max_iterations=20` to support multi-step edit-test-fix cycles.
- Tests: 1025 pass, 11 skip

---

## [0.10.0] - 2026-03-12

### Added
- **Vault Write Tools**: Generic `make_vault_write_tools()` factory creates `create_note`, `edit_note`, and `list_notes_in_dir` tools scoped to any vault directory. Follows the blog_tools closure pattern. Pattern Language Expert agent now receives these tools for persisting patterns directly to the Obsidian vault.
  - Configurable target directory and template path via `obsidian.writing.patterns` in config
  - Diff-based confirmation with reasoning before any write
  - Descriptive file names with spaces (user convention)
  - 17 new tests for vault write tools, 3 for pattern agent; total: 916 pass, 11 skip
- **Pattern Language Expert `extra_tools`**: Agent now accepts `extra_tools` parameter (like WritingAgent). System prompt updated with vault tools section and graceful degradation to conversation-only mode.

### Fixed
- **Delegation Tool Passing**: Delegated agents now receive both vault read (Tier 1) and vault write (Tier 2) tools. Previously `all_delegate_tools = agent_only_tools` missed `extra_tools`.

### Added
- **Obsidian Note Creator Agent** (`/obsidian-note-creator`): Promoted from skill to agent for multi-turn evergreen note extraction sessions
  - Create-review-refine cycle for iterative note development
  - Session awareness: tracks created notes, suggests connections and refinements
  - Full Obsidian-compatible output with YAML frontmatter, wiki-links, and Note Maps
  - 3 new tests; total: 896 pass, 11 skip

### Removed
- Skill symlink for `obsidian-note-creator` from `packages/skills/` (replaced by agent)

### Added
- **Claude Importer Incremental Sync**: Re-importing a Claude export now updates existing conversations with new messages (appended), title changes, and session timestamps. Additive-only — JARVIS never removes messages even if deleted in Claude. New `Updated: N` count in import summary output.
- **Runtime Model Switching** (ADR-023): `--model` CLI flag and `/model` slash command for switching models at startup or mid-session. Named presets (`fast`, `quality`, `balanced`) configurable in `config/default.yaml`. Multi-provider support — API keys collected from env vars, provider inferred from model ID prefix.
- **Vault Read Tools**: Three new read-only tools (`read_note`, `search_notes`, `read_daily_note`) give JARVIS direct access to the Obsidian vault for information retrieval. 50KB content cap, 100-entry search cap. Inherits FilesystemGuard access control.
- **Vault Search Sorting**: `search_notes` tool now supports `sort_by` (`"name"` or `"modified"`) and `limit` (1–100) parameters. `sort_by="modified"` returns most-recent-first with timestamps (`YYYY-MM-DD HH:MM  path`).
- **Capability Ownership Framework** (ADR-022): Four-criteria decision framework for placing capabilities on JARVIS vs subagents. Core principle: JARVIS owns general-purpose reads; subagents own creative transformation.

### Changed
- **LLMClient signature** (breaking): `LLMClient(api_key, default_model, provider)` → `LLMClient(api_keys, default_model)`. Provider inferred from model ID prefix. All callers updated.
- **Config structure** (breaking): `openrouter:` section replaced by `models:` with `default` and `presets` map. Model IDs now use full LiteLLM-routable format with provider prefix.
- **Pricing source**: Replaced OpenRouter HTTP pricing call (`fetch_all_pricing()`) with `litellm.get_model_cost_map()`. Works offline, covers all providers. Removed `requests` dependency from pricing module.
- **search_tactics moved to agent-only**: `card_search_tool` now in `agent_only_tools` (TacticsAgent) instead of `extra_tools` (JARVIS). Per ADR-022, its downstream intent is creative synthesis.
- **Delegation directive updated**: JARVIS system prompt now mentions vault read tools and tactics delegation.

### Added
- **Filesystem Access Control**: `FilesystemGuard` with per-path read/write/deny rules replaces flat `allowed_dirs`. Most-specific-path-wins resolution enables whole-vault read access with selective write permissions. Breaking change: `allowed_dirs` removed from `VaultConfig`.
- **Suggest Improvements Tool**: New `suggest_improvements` tool shows proposed changes as a colored preview diff without writing to disk. Available to any delegated agent. The writing agent's review workflow now runs evaluate → suggest → discuss → apply.

### Fixed
- **Pricing Unavailable for claude-sonnet-4.6**: Upgraded LiteLLM from 1.80.16 to 1.82+ which includes claude-sonnet-4.6 in its cost map. Also added bare model name as a third lookup candidate in `get_model_pricing()` for extra resilience against missing entries.
- **Recall Tool Delegation Leak**: `extra_tools` (like `recall_conversations`) no longer leak to delegated agents. Introduced `agent_only_tools` list to separate orchestration tools from specialist tools.

### Docs
- **Tool Scoping for Delegation**: Documented the `extra_tools` vs `agent_only_tools` distinction in architecture.md and ADR-020. Fixed startup flow diagram (blog tools → `agent_only_tools`).

### Added
- **Content-Evaluator Tool**: The content-evaluator skill is now available as a callable tool (`evaluate_content`) for agents. When asked to review content, the writing agent uses the structured 5-lens framework directly instead of improvising.
- **Agent Delegation**: JARVIS can now delegate tasks to specialized agents via a `delegate_to_agent` tool. When a user asks JARVIS to review content, it hands off to the writing agent, which enters a multi-turn session with the initial task pre-loaded.
- **LLMClient Temperature Support**: `LLMClient.complete()` now accepts an optional `temperature` parameter, enabling tools like the content evaluator to use skill-specific temperature settings.

### Fixed
- **Streaming Output Duplication**: Long responses no longer duplicate in the terminal. Changed `Rich.Live` overflow from `visible` to `crop` — only the last screenful shows during streaming, then `finish_live_stream` renders the full markdown.
- **Tool Call History Loss**: Tool call context (assistant `tool_calls` + tool results) is now persisted in conversation history via `StreamResult.tool_messages` and `ConversationLogger.add_tool_messages()`. Follow-up questions no longer cause redundant tool re-invocation.

### Added
- **Writing Agent File Access**: `/write` agent can now read, create, and edit Obsidian blog posts
  - Four new tools: `list_blog_posts`, `read_blog_post`, `create_blog_post`, `edit_blog_post`
  - Diff-based confirmation with reasoning before any write
  - Template support for new blog posts
  - Write-guarded template directory (read-only)
  - `write_note()` added to `writer.py` for full-file replacement with diff confirmation
  - 27 new tests

### Changed
- **Writing Agent Voice Profile**: Enhanced `/write` agent with Marco's authentic voice DNA and AI anti-pattern detection
  - `voice-profile.md`: Core persona, tone, sentence rhythm (burstiness mandate), vocabulary, opening/closing patterns, vulnerability markers, structural preferences
  - `anti-patterns.md`: Banned vocabulary, banned structural/style patterns, Humanizer's Checklist for self-verification
  - System prompt rewritten as composable template loading voice profile and anti-patterns at init
  - Agent description updated: "Refined prose, editing, and rewriting" -> "Write and edit in Marco's authentic voice"

### Added
- **Navigator Agent** (`/navigator`): Personal alignment and structured review agent for weekly reviews and life-direction coaching
  - Structured review cycles: reflection, alignment check, priority setting
  - Session awareness: tracks topics reviewed and commitments made
  - Multi-turn coaching for values-based decision making
- **Pattern Language Expert Agent** (`/pattern-language-expert`): Promoted from skill to agent for multi-turn pattern coaching sessions
  - Draft-review-refine cycle for iterative pattern development
  - Session awareness: tracks patterns discussed and maps relationships across the session
  - Full pattern anatomy reference (essential/valuable/optional elements)
- **OKR Architect Agent** (`/okr-architect`): Promoted from skill to agent for multi-turn OKR facilitation
  - Structured facilitation cycle: objectives, key results, alignment check, refinement
  - Session awareness: tracks drafted/pending/rejected OKRs
  - Challenges weak formulations and checks cross-OKR alignment
- 13 new tests; total: 749 pass, 11 skip

### Removed
- Skill symlinks for `pattern-language-expert` and `okr-architect` from `packages/skills/` (replaced by agents)

### Added
- **SOUL.md** (`data/context/soul.md`): Consolidated Jarvis identity file — single source of truth for personality, communication style, values, guardrails, and persistent directives
  - `context_builder.py` loads `soul.md` from `context_dir` as the prompt prefix (replaces `system_prompt_prefix` config key)
  - New sections: Values & Principles, Guardrails, Persistent Directives
  - Behavioral rules moved from `preferences.md` to `soul.md` (preferences.md retains user-facing preferences only)

### Removed
- `system_prompt_prefix` from `config/default.yaml` and all callers — soul.md is now the identity source
- `prefix` parameter from `build_system_prompt()` and `JarvisAgent.__init__()`

---

## [0.9.0] - 2026-03-05

### Added
- **Skills vs Agents Guide** (`docs/engineering/skills-vs-agents.md`): Standalone document explaining the skill/agent distinction, promotion criteria, migration path, and assessment of expert personas
- **Pip Decks Integration (Phase 5E)**: Deck-skills + RAG + TacticsAgent
  - `packages/core/rag/card_indexer.py`: `CardIndexer` and `CardSearcher` for indexing deck-skill card content into ChromaDB (`"pip_deck_cards"` collection)
  - `packages/core/tools/card_search.py`: `make_card_search_tool()` factory — `search_tactics` tool for cross-deck semantic card search
  - `packages/agents/tactics/`: TacticsAgent (`/tactics`, `--agent tactics`) — cross-deck Pip Decks coaching orchestrator with multi-turn session support
  - Deck-skill pattern: `SKILL.md` + `skill.py` + `deck.yaml` + `resources/cards/*.md` per deck
  - Auto-discovery of deck-skills via `deck.yaml` presence in skill directories
  - `config/default.yaml`: new `rag.index_cards` option (default: true)
  - `apps/cli/main.py`: card indexing startup wiring, `extra_tools` passthrough for agents
  - ADR-018: Pip Decks Integration architecture decision
  - 25 new tests (19 card indexer/searcher/tool + 6 TacticsAgent); total: 725 pass, 11 skip
- **Agent Sessions**: Multi-turn agent sessions with `/exit` command
  - `_run_agent_session()` in `apps/cli/main.py` for multi-turn agent loop
  - `/tactics` (no args) enters coaching session instead of showing usage
  - 8 new tests (extra_tools forwarding, session lifecycle, multi-turn)

### Fixed
- **/tactics extra_tools not forwarded**: `_handle_agent_command` now inspects agent's `run()` signature and forwards `extra_tools` when supported — fixes `/tactics` single-turn mode missing `search_tactics` tool

---

## [0.8.0] - 2026-03-02

### Added
- **Skills Framework (Phase 5A)**: Vendor-portable, SKILL.md-driven task specifications
  - `packages/skills/base.py`: `BaseSkill` class with two modes — SKILL.md only (zero Python) and SKILL.md + `skill.py` (custom execution config)
  - `packages/skills/registry.py`: Filesystem-based discovery scanning for `SKILL.md` files (not Python imports)
  - SKILL.md format matches Claude's native spec: `name` + `description` frontmatter, markdown body as prompt
  - Two example skills: Nano Banana Pro (Mode 1, SKILL.md only) and Content Evaluator (Mode 2, with `skill.py` + rubric resource)
  - Slash-command routing: `/nano-banana-pro`, `/content-evaluator`, `/skills` listing
  - `--skill <name>` standalone mode (mirrors `--agent <name>`)
  - ADR-017 documenting the vendor-portable design decision
  - 30 new unit tests; total: 698 pass, 11 skip

---

## [0.7.0] - 2026-02-28

### Added
- **Enhanced CLI Terminal UX**: Colored output, markdown rendering, and robust input handling
  - `apps/cli/display.py`: New display module centralizing all terminal formatting with `rich`
  - Colored startup banner, assistant/agent prefixes, dim stats, styled errors and system messages
  - Post-stream markdown rendering: fenced code blocks, headings, bold, lists render properly after streaming completes; plain-text responses left as-is
  - `prompt_toolkit` replaces `input()` for paste support (no more ~4096 byte truncation) and input history (up-arrow recall)
  - `StreamHandler.on_tool_call` callback decouples `packages/core/` from CLI display concerns
  - `config/default.yaml`: new `cli:` section (`colors`, `history_file`)
  - Blank line separator between token stats and next prompt (fixes cramped output)
  - 26 new unit tests in `test_display.py`; 2 new `on_tool_call` tests in `test_stream_handler.py`
- **Conversation Recall (RAG)**: Semantic search over past conversations via ChromaDB + LiteLLM embeddings
  - `packages/core/rag/indexer.py`: `ConversationIndexer` — startup scan of `data/conversations/*.json`, incremental embedding + upsert to ChromaDB
  - `packages/core/rag/searcher.py`: `ConversationSearcher` + `SearchResult` dataclass — cosine similarity search with optional date filters
  - `packages/core/tools/conversation_recall.py`: `make_conversation_recall_tool()` factory — produces a `recall_conversations` ToolDefinition backed by the searcher
  - `JarvisAgent.__init__()`: new `extra_tools` parameter for injecting additional tools at construction
  - `apps/cli/main.py`: RAG initialization block — indexes new conversations at startup, wires `recall_tool` into `JarvisAgent`
  - `config/default.yaml`: new `rag:` section (`enabled`, `db_path`, `embedding_model`)
  - `pyproject.toml`: new optional `[rag]` dependency group with `chromadb>=0.6.0`
  - 27 new unit tests across `test_rag_indexer.py`, `test_rag_searcher.py`, `test_conversation_recall.py`
  - Opt-in: set `rag.enabled: true` in `config/local.yaml` and `uv add chromadb`; disabled by default
- **Tool Calling Infrastructure + Web Fetch**: LLM can now invoke tools via function calling
  - `packages/core/tools/base.py`: `ToolDefinition` dataclass and `ToolRegistry` class
  - `packages/core/tools/executor.py`: `execute_tool_calls()` — runs tool calls, returns formatted result messages
  - `packages/core/tools/web_fetch.py`: `fetch_url` tool using `httpx` + `trafilatura` for clean article extraction
    - 10s timeout, `follow_redirects=True`, 50KB content cap with truncation notice
    - All errors (timeout, HTTP, network) returned as strings so LLM can reason about them
  - `LLMClient.complete()`: non-streaming completion for agentic loop intermediate calls
  - `StreamHandler.stream(tool_registry=...)`: agentic loop (max 5 iterations) — non-streaming tool calls then streaming final answer
  - `JarvisAgent` now wires `FETCH_URL_TOOL` into its `AgentConfig.tools` list
  - Backward compatible: no tool registry → existing code path unchanged
  - 26 new unit tests across `test_tools_base.py`, `test_tools_executor.py`, `test_web_fetch.py`, plus additions to `test_stream_handler.py`
  - Dependencies added: `httpx`, `trafilatura`

### Fixed
- **RAG recall poor for broad queries**: Per-conversation deduplication prevents one verbose conversation from monopolizing all result slots. Searcher over-fetches 3x when deduplicating. New `n_results` tool parameter (default 10, max 20) lets the LLM request more results for broad queries like weekly summaries.
- **RAG date filtering broken**: ChromaDB's `$gte`/`$lte` operators only support numeric types, so string-based `session_date` filters silently threw `ValueError`. Added integer `session_date_int` (YYYYMMDD) metadata field with automatic migration of existing records. Tool description now includes today's date and instructs the LLM to set `date_from`/`date_to` for temporal queries. Results with similar relevance scores now prefer newer conversations (recency tiebreaker).
- **RAG startup failure with OpenRouter**: Explicitly pass `encoding_format="float"` in `_embed_batch()` (`indexer.py`) and `search()` (`searcher.py`) to satisfy OpenRouter's strict Zod schema validation, which rejects requests missing or sending an unexpected `encoding_format` value.
- **Agentic loop double-counting bug** (`StreamHandler._run_agentic_loop()`):
  - Usage accumulation now only happens for `"tool_calls"` responses; `"stop"` responses are covered by `chat_stream()` and were previously double-counted
  - Eliminated a redundant `complete()` call (the "stop check") that was immediately discarded when `chat_stream()` regenerated the same answer — saves one billable API call per tool-use turn
  - Corrected flow: `complete() → tool_calls → execute → break → chat_stream()` (2 calls instead of 3)

### Changed
- **`AgentConfig.tools`**: Type changed from `list[str]` → `list[ToolDefinition]`; `BaseAgent.__init__` builds `ToolRegistry` from config tools; `to_dict()` serializes as tool names
- **`StreamHandler.stream()`**: Accepts optional `tool_registry` parameter (default `None` — fully backward compatible)
- **`BaseAgent.run()`**: Passes `tool_registry` to `stream_handler.stream()` when tools are registered

---

## [0.6.0] - 2026-02-13

### Added
- **Agent Framework**: Wired agent layer into CLI with slash-command routing and standalone mode
  - `StreamHandler` class extracted from `main.py` into `packages/core/stream_handler.py`
  - `BaseAgent.run()` method — primary entry point for agent execution with streaming
  - `BaseAgent.load_prompt()` classmethod — loads prompts from agent's `prompts/` directory
  - Agent registry (`packages/agents/registry.py`) with filesystem-based auto-discovery
  - Three specialized agents: Writing (`/write`), Research (`/research`), Clarity (`/clarity`)
  - `--agent <name>` CLI flag for standalone agent mode (e.g. `uv run jarvis --agent writing`)
  - Slash-command routing in CLI via agent registry lookup
  - 44 new tests for StreamHandler, registry, BaseAgent, agents, and CLI routing
  - Convention: drop a folder in `packages/agents/` with `agent.py` + `prompts/system.md` and it works
- **Nested Daily Note Paths**: `daily_note_path_format` replaces `daily_notes_dir` + `daily_note_format`
  - Single `strftime`-based path format supports date-derived subdirectories (e.g., `Journals/%Y/%Y-%m/%Y-%m-%d`)
  - Config key: `obsidian.daily_notes.path_format` (default: `"Daily Notes/%Y-%m-%d"`)
- **Obsidian Vault Integration**: Read from and write to Obsidian vaults, starting with daily notes
  - Five-module architecture: `vault.py`, `callout.py`, `diff.py`, `writer.py`, `prompts.py`
  - `VaultConfig` with path validation and symlink/traversal protection
  - `> [!JARVIS]` callout block parser and content builder (pure string ops, no I/O)
  - UI-agnostic diff computation with CLI (colored) and API (JSON) formatters
  - `ConfirmationHandler` ABC for GUI-ready write confirmation (CLI implementation included)
  - `/daily-summary` CLI command: generates end-of-day summary via LLM, appends to daily note callout
  - Prompt files in `data/prompts/obsidian/` loaded on demand (not in system prompt)
  - 83 new tests (73 unit + 10 integration) covering all modules and security boundaries
  - Configuration in `config/default.yaml` (disabled by default, user enables in `local.yaml`)

### Changed
- **JARVIS Persona Prompt**: Replaced generic `system_prompt_prefix` with movie-inspired JARVIS voice
  - Traits: loyal, sharp, composed — dry wit and understated precision
  - Guardrails against sycophantic responses ("never obsequious")
  - Context presented as innate knowledge, not file reads
  - Encourages honest pushback ("When you disagree, say that too")
  - No explicit "sir" or "British butler" stereotypes — modern and tech-literate tone
  - ~85-90 tokens (up from ~60), negligible cost impact

### Fixed
- **`/daily-summary` session tracking**: Command now logs the exchange via `logger.add_message()` so `save()` writes the conversation file and prints the session summary on exit
- **`/daily-summary` content duplication**: Existing JARVIS callout entries are stripped from the note content sent to the LLM and passed separately with a "DO NOT repeat" instruction, preventing duplicated bullets on re-runs

---

## [0.5.0] - 2026-02-08

### Added
- **Selective Context Loading via Frontmatter**: Project files support YAML frontmatter for tiered loading
  - `active: true/false` controls whether full content is loaded into system prompt
  - `topics` list for future topic-based auto-activation
  - `summary` one-liner used in the project index
  - Files without frontmatter default to `active: true` (backwards compatible)
  - New `parse_frontmatter()` utility in `context_builder.py`
  - Project index section lists all projects (active + inactive) so LLM knows they exist
  - Inactive projects appear only as summary lines (~100 tokens vs ~1-4K tokens each)
  - CLI context snapshot now tracks `active` status and `frontmatter` per project file
  - 19 new unit tests for frontmatter parsing, filtering, and project index
- **Context Utilization Analyzer**: `scripts/analyze_context.py` measures how context files are referenced in assistant responses
  - Keyword-based matching against loaded context content
  - Per-file utilization stats, context overhead estimates
  - Markdown report output (stdout or `--output FILE`)
  - 31 unit tests for context analyzer functions
- **Cost-by-Type Analysis**: `scripts/analyze_costs.py` classifies and aggregates conversation costs
  - Groups by source (native/imported), model, or message length
  - Supports `--by source`, `--by model`, `--by length`, `--by all`
  - Markdown table output with cost, token, and latency breakdowns
  - 32 unit tests for cost analysis functions
- **Default Model Recommendation**: Formal decision matrix in `docs/research/models.md`
  - Based on golden test benchmarks across 7 models
  - Claude Sonnet 4.5 selected as default (highest score 0.919, 100% pass rate)
  - Config comments in `config/default.yaml` explaining rationale
- **Claude Context Import**: Import Claude memories + projects into Jarvis context system
  - Import module at `packages/core/importers/claude_context.py`
  - CLI script at `scripts/import_claude_context.py` with `--memories`, `--projects`, `--dry-run` flags
  - Splits `profile.md` into `personal_context.md` and `professional_context.md`
  - Parses Claude `conversations_memory` bold-header sections (Work, Personal, Top of mind, Brief history)
  - Imports project memories and prompt templates to `data/context/projects/<slug>.md`
  - Saves project docs to `data/context/projects/docs/<slug>/` (not loaded into prompt)
  - Updates `current_focus.md` top-of-mind section from Claude memories
  - Skips starter/template projects automatically
  - Context builder updated to load split profile files + project context
  - CLI context snapshot includes project files
- **Claude Conversation Import**: Bulk import of Claude conversation exports into Jarvis schema v1.0.0
  - Conversion module at `packages/core/importers/claude.py`
  - CLI script at `scripts/import_claude.py` with `--dry-run`, `--date-from/to` filters
  - Handles all Claude content block types: text, thinking, tool_use, tool_result, token_budget
  - Converts attachments (human messages) and generated files (assistant messages)
  - Deterministic conversation IDs from Claude UUIDs (enables idempotent re-imports)
  - Tags: `["imported", "claude"]`
- **Shared Importer Utilities**: Extracted common code to `packages/core/importers/common.py`
  - `ImportSummary` dataclass shared across all importers
  - `make_conv_id()` and `make_filename()` utility functions
  - ChatGPT importer refactored to use shared utilities (no behavior changes)
- **ChatGPT Conversation Import**: Bulk import of ChatGPT conversation exports into Jarvis schema v1.0.0
  - Reusable conversion module at `packages/core/importers/chatgpt.py`
  - CLI script at `scripts/import_chatgpt.py` with `--dry-run`, `--date-from/to`, `--model`, `--include-archived` filters
  - Handles all ChatGPT content types: text, multimodal, code, thoughts, browsing, quotes, execution output, system errors
  - Linearizes ChatGPT's tree-structured message mapping into sequential messages
  - Deterministic conversation IDs from ChatGPT UUIDs (enables idempotent re-imports)
  - Tags: `["imported", "chatgpt"]` (+ `"archived"` if applicable)
  - Filename collision handling for same-second timestamps
  - 54 unit tests with fixture and integration round-trip test
- **Future-Proof Conversation Schema (v1.0.0)**: Complete redesign of conversation JSON format
  - Schema versioning (`schema_version: "1.0.0"`) for safe evolution
  - Conversation identity (`id`, `title`, `topic`, `tags`) for classification and referencing
  - Model configuration tracking (`model.id`, `model.provider`, `model.parameters`)
  - Agent/persona tracking (`agent.name`, `agent.system_prompt_hash`)
  - Context snapshot (`context.files_loaded` with hashes, `context.system_prompt_prefix`)
  - Environment info (`client`, `platform`, `python_version`)
  - Typed content blocks (`content` as array of `{type, ...}` objects) — supports text, tool_use, tool_result, thinking, images, audio, code without schema changes
  - Message identity (`id`, `parent_id`, `status`, `error`, `stop_reason`)
  - Extended usage tracking (`cache_read_tokens`, `cache_write_tokens`, `thinking_tokens`)
  - `metadata: {}` escape hatches at every level (conversation, metrics, messages, usage)
  - Session-level `feedback` (nullable, with `overall_rating`, `helpful`, `notes`)
  - Read-time migration (`migrate_conversation()`) for backward compatibility with all old formats
  - `ConversationLogger.load()` static method for migration-aware file reading
  - New methods: `set_title()`, `set_topic()`, `add_tag()`, `set_feedback()`
  - New utility functions: `generate_conversation_id()`, `hash_content()`
  - 52 unit tests for memory module (expanded from 15)
  - 2 new integration tests for schema verification

### Fixed
- **8 Stale Unit Tests**: Aligned test mocks with current MCP SDK and AppleScript direct architecture across `test_benchmark_costs.py`, `test_cli.py`, `test_task_sync.py`

### Changed
- **Test Suite**: Expanded from 246 to 512 tests (482 unit + 32 integration + 10 golden)
- **Context Builder**: Now loads `personal_context.md` + `professional_context.md` instead of `profile.md`
  - Section order: Personal -> Professional -> Preferences -> Current Focus -> Tasks -> Project Index -> Active Projects
  - Loads `projects/*.md` files alphabetically with frontmatter-based filtering
  - Project index lists all projects; only `active: true` projects get full context
- **CLI Context Snapshot**: Now includes `projects/*.md` in context file tracking with `active` and `frontmatter` metadata

### Documentation
- Added branching guideline to AGENTS.md (`git switch -c <type>/<description>`)
- Updated test counts in `docs/engineering/testing.md` (246 → 428)

---

## [0.4.0] - 2026-01-23

### Added
- **Benchmark Report Generator**: `scripts/benchmark_report.py` creates comparison tables in `docs/research/models.md`
- **Model Benchmark Results**: Golden test benchmarks for Sonnet 4.5, Opus 4.5, GPT-5.2, GPT-5.2-Codex, GPT-OSS-120B, Gemini 3 Flash/Pro (preview)
- **Benchmark Runner Resilience**: Continue model runs even when individual evaluations fail
- **TTFT (Time to First Token) Tracking**: Integrated latency metrics into CLI and conversation logs
  - CLI now displays TTFT and total latency after each response
  - Session summary includes average TTFT and latency across all requests
  - Conversation JSON logs include latency metrics per message
  - Extended `SessionMetrics` with `average_ttft_ms` and `average_latency_ms` properties
  - New unit test for latency tracking
- **Scalable Monorepo Structure**: Major folder restructure for multi-agent and web interface support
  - New `apps/` directory for deployable applications (CLI, web)
  - New `packages/` directory for shared libraries (core, agents, integrations, telemetry)
  - New `data/` directory for user data (context, conversations)
  - New `config/` directory for configuration files
- **BaseAgent Foundation**: `packages/agents/base.py` with abstract base class for agents
- **JarvisAgent**: Initial orchestrator agent in `packages/agents/jarvis/agent.py`
- **MetricsTracker**: `packages/telemetry/metrics.py` for TTFT and response metrics tracking
- **Web Interface Structure**: `apps/web/` prepared for FastAPI backend + React frontend
- **Web Dependencies**: Added FastAPI, uvicorn, sse-starlette to pyproject.toml
- **Benchmark Cost Estimator**: Estimate golden test run costs per model using OpenRouter pricing
- **LLM-as-Judge Evaluation System** - Complete automated quality assessment
  - Core evaluation engine with `JudgeEvaluator` class (~400 lines)
  - Category-specific judge prompts for 4 test types (~200 lines)
  - Result storage with JSON + markdown report generation (~500 lines)
  - 33 additional unit tests (16 evaluator + 17 storage)
  - Pytest plugin with `--evaluate` flag for on-demand evaluation
  - Historical tracking with trend analysis in `tests/golden/results/`
  - Cost management with configurable budget limits ($1.00 max, $0.50 warn)
  - Expected cost: ~$0.41 per full run (8 tests)
  - Uses Claude Opus 4.5 as judge for highest quality evaluations
  - Structured JSON output + markdown reports with recommendations
  - See [tests/golden/README.md](../tests/golden/README.md) for complete usage guide
- **Things 3 Integration (Phase A)**: Context awareness from Things 3 task manager
- **Automatic Language Detection**: Supports German, French, Spanish, Italian, English Things 3 installations
- **Task Sync Module**: `task_sync.py` (~520 lines) with AppleScript integration
- **Context File**: Auto-generated `tasks.md` included in system prompt
- **Task Caching**: 5-minute TTL cache to optimize performance
- **43 Additional Tests**: 33 unit tests + 8 integration tests + 2 golden tests for task sync
- **MCP Architecture**: Preserved MCPThings3Client class for Phase B (interactive features)

### Changed
- **Project Structure**: Migrated from `personal-context/` to monorepo structure
  - `personal-context/src/*.py` → `packages/core/`
  - `personal-context/src/cli.py` → `apps/cli/main.py`
  - `personal-context/src/task_sync.py` → `packages/integrations/things3/`
  - `personal-context/context/` → `data/context/`
  - `personal-context/memory/` → `data/conversations/`
  - `config.yaml` → `config/default.yaml`
- **Import Paths**: All imports now use package paths (e.g., `packages.core.llm_client`)
- **pyproject.toml**: Updated with new package structure and entry points
- **Tests**: Updated with backward-compatible imports (try/except pattern)
- **Test Suite**: Expanded from 73 to 149 tests total (103 unit + 20 integration + 26 golden/evaluation)
- **Context Builder**: Now loads `tasks.md` as 4th context file
- **CLI Startup**: Added task sync before building system prompt
- **Golden Tests Imports**: Updated golden test runner to use package import paths
- Updated `config.yaml` with evaluation settings (judge model, thresholds, cost limits)
- Modified `conftest.py` to add evaluation fixtures and `--evaluate` flag support
- Modified `test_golden_conversations.py` to implement evaluation execution

### Fixed
- **Token Usage Tracking**: Fixed streaming responses not reporting token counts
  - Added `stream_options={"include_usage": True}` to LiteLLM completion calls
  - Modified usage extraction to read from streaming chunks instead of response iterator
  - Suppressed harmless Pydantic serialization warnings in fallback cost calculation
  - Token counts and costs now display correctly after each response

### Technical Details
- Direct AppleScript communication for Phase A (read-only)
- Auto-detects localized Things 3 list names (e.g., "Eingang" vs "Inbox")
- Graceful degradation if Things 3 not running
- File-based cache at `~/.cache/jarvis/tasks_cache.json`
- Custom delimiter (|||) for task titles containing commas

### Documentation
- Added ADR-008 to `docs/product/decisions.md`
- Added ADR-009: Scalable Monorepo Structure to `docs/product/decisions.md`
- Updated `docs/engineering/architecture.md` with new architecture diagram and task_sync module
- Updated `docs/engineering/deployment.md` with new paths and commands
- Updated `docs/product/roadmap.md` with Phase 3 web interface scope and Phase A completion
- Updated `AGENTS.md` with new folder structure, import patterns, and test counts

---

## [0.3.0] - 2026-01-15

### Added
- **Comprehensive Testing Framework**: Complete test infrastructure with pytest
- **73 Automated Tests**: 53 unit tests + 12 integration tests + 8 golden test scenarios
- **97.5% Code Coverage**: High coverage on all core modules
- **Test Documentation**: Complete testing guides and plans
- **CI/CD Ready**: Infrastructure prepared for GitHub Actions integration

### Testing Infrastructure
- **Unit Tests**:
  - `context_builder.py`: 10 tests, 100% coverage
  - `memory.py`: 15 tests, 97% coverage
  - `pricing.py`: 12 tests, 98% coverage
  - `llm_client.py`: 11 tests, 95% coverage
  - `cli.py`: 5 tests (complex I/O, intentionally skipped)

- **Integration Tests**: 12 tests covering full conversation flows, context integration, and pricing

- **Golden Test Conversations**: 8 YAML test cases covering:
  - Basic Q&A without context
  - Profile information recall
  - Multi-turn technical reasoning
  - Tone matching from preferences
  - Technical deep-dives
  - Current focus awareness
  - Ambiguous query handling
  - Multiple preference adherence

### Test Tools
- pytest 8.0+ with Python 3.13 support
- pytest-cov for coverage reporting
- pytest-mock for mocking
- pytest-xdist for parallel execution
- respx for HTTP mocking
- freezegun for time mocking

### Documentation
- `tests/TESTING_PLAN.md`: Comprehensive 30-file testing plan
- `tests/TEST_RESULTS.md`: Detailed test results and coverage report
- `tests/README.md`: Quick reference guide for running tests
- Updated `docs/engineering/testing.md` with current state
- Updated `docs/product/roadmap.md` (Phase 1: 100% complete)

### Performance
- All unit tests execute in < 1 second
- Full test suite runs in < 2 seconds
- 62/73 tests passing (85% pass rate)
- 11 tests intentionally skipped (manual golden tests + complex CLI)

### Technical Details
- Test fixtures for context files, configurations, and mock responses
- Shared pytest fixtures in `conftest.py`
- HTML coverage reports generated
- Parallel test execution support
- Ready for continuous integration

---

## [0.2.0] - 2026-01-14 (Documentation Release)

### Documentation
- Restructured documentation into organized `/docs` directory
- Created product docs: vision, roadmap, metrics, decisions (ADRs)
- Created engineering docs: architecture, API reference, testing strategy, deployment guide
- Created research docs: AI engineering framework, model comparison, prompt engineering
- Archived original DEVELOPMENT.md for reference

---

## [0.2.1] - 2026-01-14 (LiteLLM Integration)

### Added
- **LiteLLM Integration**: Migrated from raw HTTP to LiteLLM for better provider flexibility
- **Fallback Cost Calculation**: Added LiteLLM-based cost calculation as fallback when OpenRouter pricing unavailable
- **Raw Response Access**: `StreamingResponse` now exposes raw LiteLLM response for advanced use cases
- **Provider Flexibility**: Easy switching between OpenRouter, Anthropic, and OpenAI

### Changed
- **llm_client.py**: Refactored to use LiteLLM instead of manual HTTP requests (112 → 117 lines)
- **pricing.py**: Added `calculate_cost_from_litellm()` function for fallback pricing
- **cli.py**: Updated to use fallback cost calculation when primary pricing fails
- **StreamingResponse**: Now returns tuple of `(TokenUsage, raw_response)` instead of just `TokenUsage`

### Technical Details
- LiteLLM handles SSE parsing, retries, and provider-specific formatting
- Function calling support now available (ready for Phase 5)
- Provider switching requires only config change
- Maintained backward compatibility with existing conversation logs

### Dependencies
- Added: `litellm` (~10MB, includes OpenAI SDK)
- Added transitive dependencies: `aiohttp`, `httpx`, `pydantic`, etc.

---

## [0.1.0] - 2026-01-07

### Added
- **Token Usage Tracking**: Per-request and session-level token counting
- **Cost Calculation**: Real-time cost tracking using OpenRouter pricing API
- **Session Metrics**: Total tokens, cost, and request count saved to conversation JSON
- **Model Comparison Documentation**: Detailed pricing and recommendations for different models

### Changed
- **memory.py**: Enhanced `ConversationLogger` to track token usage and costs
- **pricing.py**: New module for fetching and calculating LLM costs
- **cli.py**: Display token usage and cost after each response
- **Conversation logs**: Now include per-message token counts and session totals

### Documentation
- Added model comparison table with pricing
- Added cost examples for typical usage patterns
- Documented cost optimization strategies

---

## [0.0.1] - 2026-01-05

### Added
- **Initial Release**: Basic personal AI assistant functionality
- **CLI Interface**: Command-line chat interface with streaming responses
- **Context System**: Load user context from markdown files (profile, preferences, current_focus)
- **Conversation Logging**: Save conversations to timestamped JSON files
- **Provider Integration**: OpenRouter API integration for multi-model access
- **Configuration**: YAML-based config with environment variables for API keys

### Core Modules
- `cli.py`: Main entry point and chat loop
- `context_builder.py`: Assemble system prompts from context files
- `llm_client.py`: HTTP client for OpenRouter API with streaming
- `memory.py`: Conversation logging and history management

### Architecture Decisions
- Local-first: All data on user's machine
- Markdown for context: Human-readable, version-controllable
- JSON for conversations: Structured but readable
- No database: Filesystem sufficient at personal scale

### Documentation
- Initial README with project overview
- DEVELOPMENT.md with AI engineering framework
- Basic setup and usage instructions

---

## Release Notes Format

### Version Numbering

Following [Semantic Versioning](https://semver.org/):
- **Major** (X.0.0): Breaking changes
- **Minor** (0.X.0): New features, backward compatible
- **Patch** (0.0.X): Bug fixes, backward compatible

### Categories

Changes are grouped by type:
- **Added**: New features
- **Changed**: Changes to existing functionality
- **Deprecated**: Soon-to-be-removed features
- **Removed**: Removed features
- **Fixed**: Bug fixes
- **Security**: Security fixes
- **Documentation**: Documentation changes

---

## Upcoming Changes (Roadmap)

See [roadmap.md](product/roadmap.md) for detailed plans.

### Completed Phases
- ✅ Phase 1: Foundation & Metrics
- ✅ Phase 2: Evaluation & Quality Metrics
- ✅ Phase 3: Context & Integrations
- ✅ Phase 4: Agent Framework

### Phase 5: Agent Capabilities (In Progress)
- ✅ Function calling & tool support, web fetch tool, RAG
- ✅ Skills / Capabilities (5A) — mini-agents with prompt + tool config
- ✅ Pip Decks Integration (5E) — deck-skills + RAG + TacticsAgent + agent sessions
- ✅ Things 3 SQLite migration — replaced AppleScript with `things.py` direct reads
- ✅ Developer Agent (5G) — codebase tools, git, guarded writes, test runner
- Agent orchestration (5B), extended tools (5C), model routing (5D)

### Phase 6: Web Interface
- Event decoupling (6A), API layer (6B), frontend (6C)

### Future Phases
- Phase 7: Context Window Management & Search
- Phase 8: System Monitoring & Optimization
- Phase 9: UX Enhancements
- Phase 10: Fine-tuning (optional)

---

## Migration Guides

### 0.3.0 → 0.4.0 (Monorepo Restructure)

**Breaking Changes**: Import paths changed

**Migration Steps**:
1. Update imports from old paths to new package paths:
   ```python
   # Old
   from llm_client import LLMClient
   from context_builder import build_system_prompt

   # New
   from packages.core.llm_client import LLMClient
   from packages.core.context_builder import build_system_prompt
   ```

2. Update configuration paths:
   - Context files: `personal-context/context/` → `data/context/`
   - Conversations: `personal-context/memory/conversations/` → `data/conversations/`
   - Config: `config.yaml` → `config/default.yaml`

3. Run CLI with new path:
   ```bash
   uv run python -m apps.cli.main
   # Or
   uv run jarvis
   ```

**Data Compatibility**: Copy your data files to new locations:
```bash
cp -r personal-context/context/* data/context/
cp -r personal-context/memory/conversations/* data/conversations/
```

---

### 0.2.1 → 0.3.0 (Testing Framework)

**Breaking Changes**: None

**New Dependencies**:
```bash
uv sync --extra test
```

**Running Tests**:
```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=packages --cov=apps --cov-report=html

# View coverage report
open htmlcov/index.html
```

**Documentation**: See `tests/README.md` for complete testing guide

---

### 0.1.0 → 0.2.1 (LiteLLM Migration)

**Breaking Changes**: None

**New Dependencies**:
```bash
uv add litellm
```

**Configuration Changes**: None required, but you can now switch providers easily:
```python
# In apps/cli/main.py
client = LLMClient(
    api_key=your_key,
    default_model="model-id",
    provider="openrouter"  # or "anthropic", "openai"
)
```

**Data Compatibility**: All existing conversation logs remain compatible.

---

### 0.0.1 → 0.1.0 (Token Tracking)

**Breaking Changes**: None

**New Features**: Automatic token and cost tracking

**Configuration Changes**: None required

**Data Format**: Conversation JSON now includes token metadata (backward compatible)

---

## Contributors

- **Marco Braun** (@Cherubeam) - Creator and maintainer

---

*Last updated: 2026-09-28*
