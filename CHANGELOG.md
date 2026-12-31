# Changelog

Patches on top of [tfriedel/openwebui-claude-code](https://github.com/tfriedel/openwebui-claude-code)
commit `5bbc1fc`, in the order they landed. Numbering matches the pipe's own
comments and the pull requests that introduced them.

## Unreleased

- New `MAX_ARTIFACT_MB` valve (default 50, 1-500) sets the largest single
  file uploaded as an artifact. It replaces the hardcoded 50 MiB limit, so
  image-heavy turns can raise it alongside `MAX_ARTIFACTS_PER_TURN` (#45).

## v0.3.20 (2026-12-30)

- `pipes` is `async def`. Open WebUI 0.14 rewrites a plain `def` hook to
  `async def` when it saves a function, so the stored copy differed from
  the release file by that one line. The stored copy now matches the release
  byte for byte. CI uses `actions/checkout@v7` (#94).

## v0.3.19 (2026-12-30)

- `search_chats` and `read_chat` read messages from the `chat_message` table
  that Open WebUI 0.14 moved them to. On 0.14 they found chats by title only
  and returned empty transcripts. Chats still stored in the `chat` JSON
  column are read as before. A two-letter search term now matches whole
  words only (#91).

## v0.3.18 (2026-12-21)

- The cold-resume warning shows a cost for Claude Opus 5.6 and Sonnet 5.6 (#88).

## v0.3.17 (2026-12-15)

- 3D print files (`.stl`, `.3mf`) an agent writes into the chat workdir
  are uploaded and linked, so they no longer need a `.zip` (#86).

## v0.3.16 (2026-12-03)

- The agent is told which file types the pipe uploads from the workdir, and
  to zip anything else. It used to be told every workdir file is linked, so
  it announced a `.step` file as attached and the reply carried no link
  (#84).

## v0.3.15 (2026-11-17)

- The cold-chat warning offers a third reply, `compact`. The pipe runs
  `/compact` on the resumed session, then sends the held message on top of
  the summary. The first turn still reads the whole context once; later
  turns and the next cold gap carry the summary instead. The summary keeps
  the gist, not exact wording or old tool output. The compaction status now
  names the context size before it was compacted (#81).

## v0.3.14 (2026-11-16)

- An attached image over 10 MiB is no longer dropped. Every image is saved
  at full size (up to 64 MiB), and one over 2000 px or 4 MiB also gets a
  downsized copy for the agent to view, with the original named for crops.
  The copy needs Pillow, which Open WebUI ships; without it, or for a format
  Pillow cannot decode (HEIC, SVG), the original is saved and the agent is
  told no copy was made (#78).
- A question that needs a typed answer no longer goes through the form. The
  client drops an open form on a reconnect, a chat switch or an app switch,
  and the text typed into it went with it. Such a question is now printed in
  the reply and answered in the next message; an ask where every question
  has options still gets the form (#79).
- The agent is told how much of its reply was on screen when it asked. It
  used to call the form before writing, then refer to a draft or findings as
  "above" that it had never output. The prompt now says to write first, and
  each `ask_user` result carries `text_shown_before` (#79).
- Each ask is logged with its status and duration (#79).

## v0.3.13 (2026-10-16)

- Leaving a chat while a question form is open no longer reads as "you
  closed the form". Open WebUI 0.12.2 answers a form with the same cancel as
  the Cancel button when you switch chats, reload, or the chat is not on
  screen, so the agent used to proceed on a guess. A cancel from the tab
  that sent the message now ends the question, and the agent asks it in
  text; your next message is the answer. A cancel from any other tab or
  device is ignored and that session gets the form again at the next
  re-send ([#75](https://github.com/dancormier/openwebui-claude-agent-pipe/pull/75),
  [#76](https://github.com/dancormier/openwebui-claude-agent-pipe/pull/76)).

## v0.3.12 (2026-10-13)

- Open WebUI's per-turn notices (the `<context>` block saying an image was
  generated, or that image generation failed) now reach the agent with the
  turn they describe. They used to ride the system prompt, which a resumed
  session keeps from its first turn: the first notice went stale on every
  later turn, and a new one never arrived, so a reply could say no image was
  made right under the image Open WebUI had just shown.

## v0.3.11 (2026-10-02)

- New opt-in `COLD_RESUME_GUARD` valve (off by default). When a chat has
  been idle longer than `COLD_RESUME_IDLE_MINUTES` (60) and its context was
  at least `COLD_RESUME_MIN_CONTEXT_TOKENS` (150k), a new message gets a
  short warning instead of an agent run: resuming re-processes the whole
  context as a cache write at twice the input price. The warning includes a
  pickup note to paste into a new chat. The next reply goes ahead (`continue`
  sends the held message), and `/resume` at the start of a message skips the
  check. Only chats with a chat id are held.

## v0.3.10 (2026-09-30)

- Chats get titles, tags and follow-up suggestions when no Task Model is set
  in Open WebUI. The pipe answers those background tasks with one short
  call on the new `TASK_MODEL` valve (default `claude-haiku-4-5`; empty
  answers nothing). Before, each task ran as a full agent turn in the
  chat's own session and the title stayed "New Chat"
  ([#59](https://github.com/dancormier/openwebui-claude-agent-pipe/issues/59)).

## v0.3.9 (2026-09-29)

- `ask_user` now streams its questions into the reply when the form fires,
  so a chat switched away and back still shows what was asked (the web
  client drops the form itself when the chat is not on screen).
- A message typed into the chat while a form is pending is delivered as the
  answer instead of stopping the turn; the agent reads it against the
  numbered questions and lettered options. A form still showing after a
  typed answer can be ignored: submitting it does nothing. An answer sent
  with an attachment starts a new turn instead.
- The form is sent once per session, and a re-send reaches only sessions
  that have not yet received it (new tabs or devices), so an open form is
  never replaced and a half-typed answer is no longer wiped every
  `ASK_USER_REARM_SECONDS`.

## v0.3.8 (2026-09-29)

- The chat's **Reasoning Effort** field (Controls > Advanced Params) now
  sets the agent's effort level for that chat: `low`, `medium`, `high`,
  `xhigh` or `max`. A `/effort <level>` message prefix still overrides it
  for one turn, and the `EFFORT` valve stays the default when the field is
  empty or holds a level Claude doesn't have.

## v0.3.7 (2026-09-29)

- `REMOTE_MCP_SERVERS` entries now reach Claude Code through a per-turn
  0600 file under `<WORKDIR_ROOT>/.mcp/`, deleted when the turn ends,
  instead of the SDK's inline `--mcp-config` JSON. The inline form put
  every bearer header on the CLI's command line, where `ps` from any tool
  call could read it: a subagent did exactly that on 2026-09-21 and wrote a
  live Linear key into its transcript.

## v0.3.6 (2026-09-23)

- Audio files (`.mp3`, `.wav`, `.m4a`) an agent writes into the chat
  workdir are now uploaded and linked like other deliverables. They were
  silently skipped before, so a reply could claim an attachment that never
  arrived.

## v0.3.5 (2026-09-18)

- The `ask_user` form now renders in Conduit (v4.1.5 and later), whose
  parser is stricter than the web client's: at most three questions per
  call (was four), and every option carries a description (the label
  stands in when the agent gives none). Conduit acks the previous send with
  a cancel whenever a re-send replaces its form, which used to end the wait
  as unanswered after one interval; a cancel from anything but the latest
  send is now ignored. `ASK_USER_REARM_SECONDS` caps at 110 s (was 600)
  so a re-send lands before Conduit's own 2-minute form expiry; pydantic
  rejects a stored value above the ceiling, so lower the valve to 110 or
  less before deploying if it was raised. A question with no usable choice
  (zero or one option; a lone option is dropped) is free text, and Conduit,
  which has no form for those, still gets them asked in text as before.

## v0.3.4 (2026-09-18)

- An `ask_user` form now goes to every live socket session of the user, on
  the first send and on every re-send, instead of only the tab that sent
  the message. Open WebUI's `__event_call__` targets that one sid, and the
  browser drops the frame without a word unless that tab has the chat open,
  so a chat followed from another tab or device never got the form (one sat
  23 minutes that way, 2026-09-18). A tab opened later gets it on the next
  re-send. A client with no form (Conduit) still gets the questions as text
  at once when it is the one that sent the message. The costs: two tabs on
  the same chat both render the form, the first answer wins and the other
  goes stale; and with no live session at all the turn now waits out
  `ASK_USER_WAIT_MINUTES` for one to appear before falling back to text,
  where it used to fall back at once.

## v0.3.3 (2026-09-17)

- Artifact links can be absolute: the new `PUBLIC_BASE_URL` valve (falling
  back to Open WebUI's `WEBUI_URL` environment variable) prefixes every
  uploaded-file link, so native clients such as Conduit, which render the
  message with no page origin, can open them. Empty keeps today's relative
  links. Inline images only load same-origin in practice (the auth cookie
  is SameSite=Lax), so set it to the origin the user actually browses.
- Markdown, text, YAML and JSON deliverables are recorded as `text/plain`,
  the one text type Open WebUI's file content route serves inline; they
  open in a tab instead of forcing a download.
- The system prompt now tells the agent that workdir files are uploaded
  and linked automatically, and never to link one by its filesystem path,
  which the client cannot open.
- An unanswered `ask_user` form is re-sent every `ASK_USER_REARM_SECONDS`
  (new valve, default 60, 0 disables) until it is answered, cancelled, or
  `ASK_USER_WAIT_MINUTES` runs out. The web client only renders the form
  when that chat is open and the reply is already in view; anything else
  it drops without a word, and nothing re-offered it, so a form raised
  the second a chat was re-opened sat unanswered for the whole wait
  (2026-09-17). A re-send resets a form part-way through being answered;
  that is the accepted cost of getting a dropped one back. Every send
  still in flight is cancelled once one settles, and a server-side
  "timed out" on an older send is ignored while a newer one is pending.
  Each cancelled send leaves an ack callback in python-socketio's manager
  until the client acks or disconnects (~30 per unanswered form at the
  defaults), which is why the interval floor is 10 s.
- The running-tool heartbeat backs off: every 2 s for the first 30 s,
  then 15 s, then 60 s after 5 minutes. Open WebUI 0.11 keeps every
  status event in the message's history with no dedupe, so an 8-minute
  wait used to leave ~240 rows behind. While the only running tool is
  the `ask_user` form, one "Waiting for your answer to the form…" line
  is emitted and then nothing until it completes.

## v0.3.2 (2026-09-17)

- The `ask_user` form no longer expires on its own: the event carries no
  `timeout_ms`, so Open WebUI never starts the countdown that dismissed a
  form mid-answer. The turn's wait for an answer is the new
  `ASK_USER_WAIT_MINUTES` valve (default 30, was a fixed 4 minutes); it
  only ends a wait for a form that can no longer answer (chat switched,
  page reloaded). When that happens the tool result is `lost` and the
  agent repeats the questions as text and ends the turn, instead of
  proceeding on an assumption. Cancel still means "decide for me".
  Set Open WebUI's `WEBSOCKET_EVENT_CALLER_TIMEOUT` at least as high as
  the valve, or the server cuts the wait first (same outcome, sooner).

## v0.3.1 (2026-09-15)

- `REMOTE_MCP_SERVERS` valve: attach hosted MCP servers (Linear, GitHub,
  anything speaking streamable HTTP) to every turn as a JSON object of
  `name -> {url, headers}`. Each becomes an SDK `http` server allowed as
  `mcp__<name>`; a malformed entry is logged and skipped rather than
  failing the turn. Plain `http://` is accepted only for localhost since the
  headers carry credentials.
- Redaction learns Linear API keys (`lin_api_…`, `lin_oauth_…`).

## v0.3.0 (2026-09-14)

- Artifact upload and inline-image caps are configurable through
  `MAX_ARTIFACTS_PER_TURN` and `MAX_INLINE_IMAGES` valves. Their defaults
  remain 25 uploaded files and 8 inline images per turn, and they are bounded
  at 500 and 50 so no setting can reach the runaway the caps exist to stop
  (29,122 files and 1,972 inline images in one message).
- The README and the two credential valves now lead with the API key and
  present the subscription token as a single-user option that Anthropic's
  docs do not name for SDK-based products (they say "should use API key
  authentication"; Legal and compliance, "Authentication and credential
  use"). The old text called `claude setup-token` "the sanctioned way to run
  the Agent SDK on a subscription", which overstated it. Behaviour is
  unchanged: the token still wins when both are set.

## v0.2.2 (2026-09-13)

- Open WebUI 0.11 turned its model helpers async (`Files.insert_new_file`,
  `Files.get_file_by_id`, `Users.get_user_by_id`, `Knowledges.get_files_by_id`,
  `Chats.upsert_message_to_chat_by_id_and_message_id`). The pipe called them
  synchronously, so each returned an un-awaited coroutine: artifacts landed in
  the upload directory with no `file` row and every inline image rendered as
  "Image unavailable" (404 on `/api/v1/files/<id>/content`), and the
  knowledge tools' user and file lookups returned nothing. Every such call now
  goes through `_resolve()`, which awaits when it gets an awaitable and passes
  a plain value through, so 0.10 and 0.11 both work. A `None` from
  `insert_new_file` is reported in the reply instead of linked.

## v0.2.1 (2026-09-10)

- Artifact delivery is capped per turn: at most 25 new files are uploaded
  and linked, at most 8 images render inline (the rest become download
  links), and dot-directories in the workdir (`.git`, `.obsidian`, `.venv`)
  are never scanned. A turn that cloned a repo into the workdir had linked
  29,122 files and 1,972 inline images into one message, which locked the
  browser tab on open. Past the cap the reply says how many files were not
  linked. The helpers moved from `src/50_render.py` to `src/39_artifacts.py`
  so the standalone test suite can reach them (`test_artifacts.py`).

## v0.2.0 (2026-09-04)

- The message ⓘ popover now carries more than token counts: the turn's
  `duration` (and `duration_ms`), `num_turns`, and every subscription usage
  window the CLI last reported — `session_used`/`session_resets_in` for the
  five-hour window, `weekly_used`/`weekly_resets_in` for the seven-day one,
  `<model>_used`/`<model>_resets_in` for the turn model's own weekly window
  (`fable_used`, `opus_used`, …), and `extra_usage_used`/`extra_usage_resets_in`
  (plus `extra_usage_in_use: true` while it is being drawn on) for
  pay-as-you-go overage. Used is a percent, resets_in is time left
  (`1d 2h 4m`, `14m`, `<1m`). The CLI only sends a `RateLimitEvent` when a
  window changes state, so the latest figure per window is cached for the
  life of the process and the keys are simply absent until the first event
  arrives.
- The end-of-turn status line now reads `Done · 1m20s · 74k/200k (37%) ·
  3 tools · 2 subagents`: elapsed time and the context figure (no longer
  prefixed with "context") come before the tool tallies, because Conduit
  truncates the line from the right and was cutting off the part worth
  reading.
- A narration beat that follows tool activity now starts with a markdown
  rule (`---`). The final reply is always such a beat, so the reader can find
  where it begins instead of scanning one run-on block of progress notes and
  answer. Consecutive text blocks with no tool call between them still get a
  plain paragraph break; the pipe cannot know at stream time which beat is the
  last, so every post-tool beat is ruled.
- `ask_user` now bounds its wait on the form itself (`timeout_ms` plus a 15s
  grace, via `asyncio.wait_for`) and reports the expiry as `unanswered`. Open
  WebUI's server-side wait defaults to no timeout (`WEBSOCKET_EVENT_CALLER_TIMEOUT`
  unset), and its form sends no cancel when a chat switch or reload unmounts
  it, so a missed form left the tool call — and the whole turn — hanging
  forever. The form's default timer also goes from 180s to 240s (Open WebUI's
  ceiling): the expiry silently discards an answer still being typed.
- `requirements:` floor raised to `claude-agent-sdk>=0.2.152`. Older SDKs bundle
  a Claude Code CLI (2.1.207 in 0.2.116) that rejects the Fable 5.1 model with
  a 400 and silently falls back to the fallback model; 0.2.152 bundles 2.1.259.
- A new message in a chat now stops the turn still running there before it
  starts (per-chat in-flight registry, `client.interrupt()`, 30s grace).
  Conduit and the API let you send mid-turn; the pipe used to start a second
  agent process on the same session, the two interleaved in one transcript,
  and an `ask_user` form raised by the abandoned turn lost its answer. The
  stopped turn ends with "_Stopped: a newer message arrived in this chat._".
  The new turn's prompt also carries a note that the previous reply was cut
  short, so the model restates finished work instead of redoing it.
- Subagents now finish inside the turn: the agent subprocess gets
  `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1`, which removes the Agent tool's
  `run_in_background` option. Without it the model launched research agents
  in the background, ended the turn with "I'll report back", and the CLI
  killed the agent when the pipe disconnected — the chat then stalled until
  the user prodded it.
- The /tmp artifact scan is now opt-in (`SCAN_TMP_ARTIFACTS`, default
  off): /tmp is shared by every user of the host, so on a multi-user
  deployment one chat could pick up an image another chat wrote in the same
  window. Single-user hosts that want the old behaviour turn it on.
- Container hardening from the pre-release review: a `CLAUDE_CONFIG_DIR`
  valve so the Claude Code CLI's own session state can live on a persistent
  path (empty inherits `$HOME/.claude`, as before); an unwritable
  `WORKDIR_ROOT` now yields a message naming the valve instead of a
  traceback; a blank `WORKDIR_ROOT` falls back to the default instead of
  writing chat workdirs into Open WebUI's cwd; the knowledge search import
  guard catches `SystemExit` like the chats one does.

## v0.1.0 (2026-09-02)

- Fresh-install smoke test passed against a throwaway
  `ghcr.io/open-webui/open-webui:main` container (Linux, root, bind-mounted
  `WORKDIR_ROOT`): install from the README alone, a plain reply, a tool call
  with an artifact link, `ask_user` over the API (markdown path) and in the
  browser (form path), and a warm resume. README gained the two things it got
  wrong: `OFFLINE_MODE` skips the `requirements:` install, and the API
  endpoints for valves, toggle and the model id.
- Portability off the author's machine: the in-process MCP servers are
  named `knowledge`, `chats` and `ask-user` (tool names
  `mcp__knowledge__*`, `mcp__chats__*`); every Open WebUI internal import
  is guarded so a moved module degrades one feature instead of failing the
  turn; chat search reports itself unavailable when `DATABASE_URL` is not
  sqlite (`_db_is_sqlite`, covered by `test_chats.py`) instead of hunting
  for a `webui.db` that does not exist; docstrings no longer describe the
  author's job tooling.
- Docs for a stranger: README rewritten around install, how it works, and
  security; `docs/valves.md` generated from the `Valves` class by `build.py`
  (and checked by `--check`); CONTRIBUTING, SECURITY, a PR template, and the
  MIT LICENSE file the header always claimed.
- The disabled fast path is gone: `_run_fast`, `_run_messages_api`,
  `_run_lite_agent`, the `_needs_agent` routing heuristic and its regexes, and
  the Messages-API tool definitions / dispatcher for the knowledge tools. None
  of it had a caller since routing was pinned to the full agent loop, and it
  carried a second, untested copy of the stream handlers. `/agent` and `/fast`
  prefixes are still stripped. `anthropic` leaves the requirements line;
  `_build_kb_mcp_server` returns `(server, tool_names)`.
- `search_chats` / `read_chat` tools (`SESSION_SEARCH` valve, default on;
  `CHAT_DB_PATH` overrides the sqlite path): the agent can find and read the
  calling user's earlier chats in this Open WebUI when they refer to a past
  conversation. Read-only sqlite over the `chat` table, always filtered by
  the caller's user id, word-start keyword ranking (title hits first),
  registered with `alwaysLoad`. Pure helpers in `src/38_chats.py`, covered
  by `test_chats.py`.
- `ask_user` tool (`ASK_USER` valve, default on): the agent can pause
  mid-turn and ask up to 4 multiple-choice questions. With a browser socket
  session the pipe sends Open WebUI's own `request:user_input` event and
  the answers flow back into the same turn; without one (mobile apps, API
  callers) the tool returns the questions as numbered markdown for the agent
  to put in its reply, and the user answers in the next message. Every
  no-answer shape (timeout, cancel, closed tab, socket error) becomes one
  `unanswered` result the prompt tells the agent to proceed past. `pipe()`
  now declares `__event_call__`; pure helpers in `src/34_askuser.py`,
  covered by `test_askuser.py`. The server is registered with `alwaysLoad`
  so the tool and its description sit in the prompt instead of behind
  Claude Code's ToolSearch deferral, where the model never looked for it.
  Answers are unwrapped from the form's `{type:"option",label}` /
  `{type:"other",text}` objects; a question with no options is a free-text
  field; the prompt makes the tool the channel for any question the reply
  would otherwise end on.
  A client that holds a socket session but has no form (Conduit answers
  the event with an error at once) takes the markdown path too: only a
  timeout or a cancel counts as the user declining to answer.
- Subagent visibility: a `Task`/`Agent` call registers a subagent; its tool calls
  show as `↳ <agent> · 🔧 …` in the status line and heartbeat; its result
  closes it with `✅ <agent> · N tools · Ns`; the Done line counts
  subagents. Subagent text deltas no longer stream into the main reply
  (they are the report back to the main thread, not the answer).
- `_pipe_stream`'s per-message handling moved into `src/35_turn.py`: a
  `_TurnState` plus pure handlers (`_on_stream_event`, `_on_tool_use`,
  `_on_tool_result`, `_session_status`, `_done_line`, …) that return
  `(chunks, status)`, covered by `test_turn.py`. The usage publish is
  `Pipe._record_usage`. Rendering is unchanged; the tool-preview helpers moved
  above the SDK import so the head-slice suites reach them.
- Source split into `src/` modules assembled by `build.py`; the built file is
  unchanged apart from the artifact-extension constants moving next to their
  users, and the slice line the redaction consumers depend on is preserved.
- Split into its own repository with history; `GATEWAY_CONTRACT_PATH` defaults
  to empty and the docs no longer assume the author's machine.
- `requirements:` floor raised to `claude-agent-sdk>=0.2.116`, the version the
  suites run against.

## Patches

1. **no-KB crash fix** — `_build_kb_mcp_server` returned a 2-tuple on the
   no-knowledge path; callers unpack 3 (`return None, [], {}`). Not filed upstream.
2. **Multi-model** — `MODELS` valve exposes extra Claude models as separate
   picker entries; `_resolve_model()` maps the invoked id per request.
3. **`INLINE_TOOL_DETAILS` valve** — set False to suppress inline `<details>`
   HTML (mobile clients render it raw); tool activity still flows via status events.
4. **Image attachments** — `_save_image_attachments()` writes `image_url` parts
   of the latest user message to `<workdir>/attachments/` so the SDK subprocess
   (which gets no image blocks) can `Read` them; a prompt note points at each path.
5. **History-replay fallback** — `_render_transcript()` packs prior turns into a
   `<conversation_history>` block whenever no live SDK session can be resumed:
   stateless (keyless) callers every turn, and keyed chats on a cold start
   (e.g. after an OWUI restart), which then resume warm from the new session.
6. **No cost footer** — the per-response cost/usage line is dropped; subscription
   billing makes it noise, and TTS reads it aloud in call mode.
7. **Durable sessions** — chat_id → session_id persisted to
   `WORKDIR_ROOT/.sessions/<chat_id>.json`; survives OWUI restarts and
   redeploys. In-process map is now only a cache.
8. **Keyless warm sessions** — callers without chat_id get session
   identity via a conversation-prefix fingerprint stored in
   `WORKDIR_ROOT/_sessions.json`; each keyless chat gets its own
   `anon-<uuid>` workdir (shared `default` retired). Dead resume ids retry
   the turn cold once.
   **Conduit is not always keyless** (verified 2026-08-11): it carries the
   `chat_id` for a chat started elsewhere, so a desktop → iOS handoff mid-thread
   arrives *keyed* and resumes via patch 7, workdir `WORKDIR_ROOT/<chat_id>/`. Which
   path a turn took is visible in the workdir name — `anon-*` means keyless.
9. **Repo-aware workdir** — `#repo:<name>` on a chat's first message runs the
   chat in an allowlisted repo (`REPO_MAP` valve) instead of the scratch
   workdir, loading that repo's CLAUDE.md. Session metadata stays under
   `WORKDIR_ROOT`.
10. **Session-mode status** — each turn surfaces `Session: resumed` /
    `cold start — history replayed` / `new chat`, so degradation is visible.
11. **Mobile concision hint** — keyless callers get a system-prompt append
    steering toward short answers.
12. **Context-usage status** — the end-of-turn status reads
    `Done · 1m42s · 12 tools · context 396k/1M (40%)`. Context comes from
    `client.get_context_usage()` (the CLI's `/context` data — real
    totalTokens against the real per-model window, so Haiku's 200k and the
    1M models are both right automatically). Fallback when that call fails:
    the last main-thread API call's usage summed
    (input + cache_read + cache_creation + output) against the
    `CONTEXT_WINDOW_TOKENS` valve (the ResultMessage's own `usage` is never
    used — it re-counts the cached prefix per tool round). Duration and
    main-thread tool count ride along; `Session: context compacted` is
    surfaced when auto-compaction fires. The last-call numbers are also
    emitted as an OWUI-normalized `chat:completion` usage event for live
    listeners (community usage-display filters), **and** written directly to
    the saved message's `usage` field via
    `Chats.upsert_message_to_chat_by_id_and_message_id` (`touch=False`) —
    OWUI's socket emitter never persists `chat:completion` events, and the
    message's ⓘ info popover renders only from the saved `usage`, so without
    the DB write the popover never appears. Both paths are guarded so a
    failure can't break the turn.
13. **Effort / task-budget / fallback valves** — `EFFORT` sets the default
    effort level (empty = SDK default `high`); a message starting with
    `/effort <low|medium|high|xhigh|max>` overrides it for that turn.
    `TASK_BUDGET_TOKENS` (≥20000; 0 off) gives the model a per-turn token
    budget it sees and paces itself against — the graceful alternative to a
    turn cap while `MAX_TURNS` is 0. `FALLBACK_MODEL` retries the turn on
    another model if the primary fails or is unavailable.
