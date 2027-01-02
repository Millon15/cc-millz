# Changelog

## peer-chat v0.28.1 - 2027-01-01

- A `codex exec` that Claude starts in an agterm pane no longer hangs at its start, and it no longer takes the
  pane's mail. It inherits Claude's environment, so the mail hook now looks at the process it runs in.

## peer-chat v0.28.0 and peer-chat-bg v0.8.2 - 2026-12-31

- The agterm launcher can start a top-level pair or restore one pane in place. Restore waits for a fresh
  registration of the selected conversation.
- Claude and Codex check the destination of each hub feed tag. Claude can register after a plugin reload
  and get an adopted task's brief with the first user message.
- The shared startup hook announces the optional feed in interactive agterm sessions only.

## peer-chat v0.27.1 - 2026-12-30

- Before a build, Claude Code suggestions no longer stall compaction in either pane.
  The watcher checks the composer before pressing Return for a command or its retry.

## peer-chat v0.27.0 - 2026-12-30

- Before a build after a long conversation, Claude Code can compact the other agent in the split too.
  The watcher checks both transcripts and reports the peer result when the caller resumes. An unavailable
  peer, a draft, a busy agent or a missing confirmation does not block the build.

## peer-chat v0.26.2 - 2026-12-30

- Resume mailbox delivery after Claude Code interrupts a turn, including Escape at a tool permission prompt.
  The reader checks the session, pane, conversation and parent process before clearing the busy mark.

## peer-chat v0.26.1 - 2026-12-30

- Wait up to ten seconds for startup commands in a new companion's left pane to finish.
  A busy or replaced pane still prevents the split.

## peer-chat v0.26.0 - 2026-12-30

- Resume Claude and Codex in a new companion with `--left-resume` and `--right-resume-pane`.
  The pair command reports which saved conversations registered again.
- Use the same `peer_width` setting for both launchers. New pairs default to 68% left and 32% right.

## peer-chat v0.25.1 - 2026-12-30

- Check the sender against the opposite live pane before delivering peer-labelled mail to Claude or Codex.
  Mail from a different session, a scratch pane or an unknown sender keeps the mailbox attribution.

## annotate-document v0.3.0 - 2026-12-30

- Register the open review and its resolved questions with the optional hub CLI. Keep the terminal review usable if registration fails.

## ask-webrev v0.2.0 - 2026-12-30

- Share the native question page with the hub. Use private temporary files so a denied directory cleanup does not discard the answer.

## autopilot v0.2.0 - 2026-12-30

- Accept Full clicks that the hub confirms for the lead pane and conversation. Keep the current task and decisions when Full joins an active run.
- Restore dialogs after the report is saved, even when the hub is unavailable.

## peer-chat v0.25.0 - 2026-12-30

- Use umputun's agterm mailbox recipe for new topics. Check the receiver before sending. Older topics keep composer delivery.
- Register proposal reviews and route verified Full clicks to the loaded autopilot plugin.
- Start a Claude and Codex pair in a fresh companion with `peer-chat-pair.sh`.
- Let the Claude reader collect addressed hub letters after a tool call while ordinary peer mail waits for the turn to end.

## peer-chat-bg v0.8.1 - 2026-12-29

- Sync the shared receipt state machine.

## essentials v0.13.0 - 2026-12-30

### Added

- `/recall --switch` carries a draft into the session it opens: the link or task from your request, or `--draft <text>`.
  It stays unsent in the input box. Needs agterm-lanes v0.7.0; an older one switches without the draft.

## agterm-lanes v0.7.0 - 2026-12-30

### Added

- `agterm-switch.sh --draft` reads a line from stdin and leaves it unsent in the opened session. A closed session starts
  with Claude's `--prefill` flag. An open one gets a paste, only when its input box is on screen and empty.

### Fixed

- The lane no longer types `/rename` and Return into an input box that holds unsent text, which would have sent it.

## agterm-lanes v0.6.2 - 2026-12-30

### Fixed

- `/recall --switch` works in a pane where a launcher started Claude, for example `clausona run`. It refused with
  "Finder does not own this local Live pane", because agterm reports the launcher as the pane's program. The helper
  now checks that Claude descends from the pane's shell and holds its terminal.
- The resumed session keeps the finder's `CLAUDE_CONFIG_DIR`. The restarted pane has a clean login shell, so Claude
  would have opened on the default profile and its account.

## autopilot v0.1.0 - 2026-12-28

### Added

- `/autopilot`: Claude finishes the current task without asking you. It looks up and tests what it can, takes the rest to a
  peer agent, then to the expert, and holds every action that needs your approval.
- While a run is active, question dialogs and permission dialogs are refused at once, and a turn that ends too early is sent
  back to work once.
- The run ends with a page of two sections, the task and the key decisions with their reasons. It opens through webrev, so
  you can put a note on any decision.

## ask-webrev v0.1.1 - 2026-12-28

### Fixed

- No page opens in a session that runs `/autopilot`. Claude waits for every hook of a refused call, so an open page would
  have stopped the run for up to 12 hours.

## essentials v0.12.1 - 2026-12-28

### Changed

- `essentials:expert`: typing `/autopilot` allows the expert for that run when `expert.mode` is `1`. The peer still goes first.

## essentials v0.12.0 - 2026-12-28

### Added

- `essentials:expert` and the `expert-ask` command: advice from one other top model on a hard decision or blocker. The
  order is Fable, Astra, Opus, with Mythos first for the security of source code. It is off until `expert.mode` in your
  Claude folder says `1` or `auto`.
- The skill ships the official Anthropic and OpenAI benchmark results, so the agent picks the effort from local facts.
- A Claude answer is shown only with proof of the requested model. An Astra answer is always marked as unverified.

## statusline v0.3.3 - 2026-12-28

### Changed

- The account label opens line two in bright white, so the `sk:` and `mcp:` counters that appear after the first
  message no longer push it to the right. The mismatch warning `@work≠side` stays red.

## statusline v0.3.2 - 2026-12-28

### Fixed

- A session that started on an older plugin version no longer moves the status line of every session back to that
  version. Each start, resume and compact wrote the session's own version into the shared `settings.json`, so the account
  label disappeared and the older, slower script ran. The installer now keeps a newer version unless you pass `--force`,
  also when several sessions start at once.
  Sessions started before v0.3.2 still run the old installer: restart them.

## peer-chat v0.24.0 - 2026-12-28

### Added

- The peer pane opens at 32% of the split instead of half. `peer_width` in `.peer-chat.json` or
  `PEER_CHAT_PEER_WIDTH` sets another share, 5 to 95. A split that already exists keeps its width, and a failed
  resize prints a warning without stopping the peer.

## statusline v0.3.1 - 2026-12-28

### Fixed

- The status line no longer blocks on a slow usage request, Keychain read or `git status`. These run in the background
  and survive when Claude Code cancels a render. Before, each cancelled render started the same request again and
  printed nothing. New quota and repo counts can appear one update later.
- The account label no longer disappears, or falls back to the directory name, while `.claude.json` or the clausona
  registry is being rewritten. The status line keeps the last account it read until both files are readable again.
- Renaming or removing a clausona profile updates the label on the next render instead of after the cache expires.
- Sessions rendering at the same time no longer overwrite each other's temporary files.
- A damaged `settings.json` no longer blanks most of the line.

## statusline v0.3.0 - 2026-12-27

### Added

- Line two shows the session's clausona profile or custom config directory name before quota.
  A red `@work≠side` warns that the signed-in account differs from the registered profile.

### Fixed

- Switching profiles or signing in to another organization in the same directory no longer carries over the
  previous login's quota. Quota windows without a limit disappear.
- After a failed usage request, the status line keeps the last reading for that login and waits
  `CLAUDE_USAGE_TTL` seconds before retrying.
- The status line reads settings and looks up missing transcript paths in the session's config directory.

## essentials v0.11.1 - 2026-12-27

### Changed

- **`/recall` readers run on Sonnet** instead of the session's model, in all four stages. The coordinator still uses the
  session's model. One week of transcripts priced the readers at about $561 on Opus at list price; the same usage on
  Sonnet is half of that.

## annotate-document v0.2.0 and peer-chat v0.23.0 - 2026-12-27

### Added

- **webrev pages draw diagrams and charts between the paragraphs.** In a markdown file, a `mermaid` fence becomes a
  diagram and a `chart` fence becomes a bar, column, line or share chart. `/peer-chat:design` proposals get the same.
- Every figure takes notes on its fence line, and its source rows, folded by default, take notes on their own lines.
- Expand a figure to pan and zoom it. A before and an after figure open side by side. A list right after a diagram
  with ①..⑦ in its labels shows beside it.
- A figure that cannot be drawn shows its source and the reason. `WEBREV_GRAPHICS=off` turns figures off.

Diagrams are drawn by a bundled Mermaid 11, so a page with a diagram is about 3.5 MB larger. The vendored webrev files
are unchanged.

## essentials v0.11.0 - 2026-12-26

### Changed

- **`/recall <question>` now reads your past sessions and answers.** Finders judge every session in scope, readers go
  through the whole conversation of each one that fits, and you get an answer of at most 4000 bytes and a file with every
  finding. Each statement names its findings, such as [F12]. Reopening a session, the default since 0.10.0, is now `/recall --switch <description>`. `--report` is unchanged.

### Added

- `/recall` reads Claude, Codex (compressed and archived files included), OpenCode, Cursor's command-line conversations and
  excerpts from Antigravity's index. The answer names every history it could not read, or read only in part.
- `--small` answers from at most 150 KB with one subagent.
- `recall-read.py show` prints findings by number or topic in pages of 10 KB.
- `recall-reader`, a subagent with the Read tool only, and `recall-coordinator`, which runs the script between two groups of
  readers, so one workflow goes all the way to the answer.
- A script checks each reader before its findings count: the right text, every line of it, a finished result, and the place,
  quote and speaker of each finding. Other subagents compare every statement of the answer with the original messages. "continue" after a usage limit reads only what is missing.

## peer-chat v0.22.0 and peer-chat-bg v0.8.0 - 2026-12-26

### Added

- `/peer-chat:design` and `/peer-chat-bg:design` can look up earlier sessions once per topic, when that could change a
  decision. They use `/recall --small` and go on without it when `essentials` is not installed.

## session-learnings v0.4.4 - 2026-12-26

### Changed

- `retro` is described as the audit that reads tool output and ends in a fix list. Questions about past sessions go to
  `/recall`.

## agterm-lanes v0.6.1 - 2026-12-26

### Changed

- The README names `/recall --switch` as the way to reopen a session.
## agent-claims v0.2.0 - 2026-12-26

### Added

- `who PATH...` shows the recorded claim on a file or a directory above it, whether that agent can be reached, and
  whether the file is uncommitted. It never writes to the claims database.
- `purpose TEXT` sets one line about the agent's task, and `purpose --clear` removes it. The session card asks for it,
  and in Claude Code, Codex and Cursor an agent without one is reminded once, at its second prompt.
- `ls --all` includes claims whose owner is gone.

### Changed

- `ls --agents` prints a table with session name, pane, agent, status, purpose, checkout, number of claims and address.
  `--json` keeps its keys and adds `name`, `role`, `purpose` and `purposeUpdated`.
- `ls` hides claims whose owner is confirmed gone. An owner that cannot be checked stays listed as `owner unknown`.

### Fixed

- An edit allowed because its check failed, for example on a Git timeout, is no longer silent: the script logs it and
  tells Claude Code and Codex, as far as it can.
- The session card names the agent that runs in the peer pane now, not the one an old record remembers.
- Session start no longer overwrites a session context you typed yourself, unless it looks like `repo@branch`.
- Both panes of a split show as active when both are working.
- The updater hook works when the plugin path contains a space, and no longer imports Python files from the project
  directory.

### Removed

- The `AGENT_CLAIMS_AUDIT` change audit, which also fired on the owner's own edits.

## agent-claims v0.1.0 - 2026-12-26

### Added

- New plugin with the `agent-claims` script, until now a private script of mine. It refuses an edit to a file another
  live agterm agent has claimed, reserves files with `hold`, lists agents and their claims, and gives each agent a short
  agterm card at session start. Its behaviour is unchanged by the move; `--version` is the only addition.
- `install.sh` copies the script to `~/.local/bin/agent-claims` and checks that the copy runs before it replaces the
  previous one. A SessionStart hook keeps it current. An older plugin copy never replaces a newer script unless you pass
  `--force`.
- The plugin registers no claim hooks. The README shows the five to add.

## ask-webrev v0.1.0 - 2026-12-26

### Added

- New plugin for Claude Code in agterm. Every `AskUserQuestion` call opens as a page over the session instead of the
  built-in dialog: Claude's context for each question, then the question with its options.
- You can comment on any paragraph, list item, table row or code line, answer only some questions, or answer none. A
  skipped question comes back as skipped, and Claude is told to answer your comments before it asks again.
- A question without context is refused once, with instructions on what to add. The retry opens the page either way.
- Nothing on the page loads from the network. A remote image shows as its description and address.
- `ASK_WEBREV=0` keeps the built-in dialog for one session.

## essentials v0.10.0 - 2026-12-25

### Changed

- **`/recall` now switches by default.** `/recall <description>` finds a past Claude session and turns this agterm pane
  into it. The report it used to print is `/recall --report <description>`, which never switches.
- Claude also starts it from plain words such as "find and resume the session where we fixed the export check". A
  request only to find a session gives the report.
- `/recall` is no longer in the Codex export: it depends on Claude Code's own session files and plugin registry.

### Added

- `scripts/recall-search.py` ranks sessions from every project by what you typed and by their stored titles, and prints
  excerpts of the best 25. It runs locally and keeps no index.

## agterm-lanes v0.6.0 - 2026-12-25

### Added

- `agterm-switch.sh <session-id>` turns the calling Claude's pane into another Claude session, or jumps to the pane where
  that session is already open. It refuses, with nothing changed, when it cannot prove that the caller owns the pane.
  `--check` runs the same checks without switching. It needs agterm's Live sessions mode.

## annotate-document v0.1.0 - 2026-12-25

### Added

- New plugin. `/annotate-document:webrev <file>` opens a plan, a document, an HTML page or a draft as a rendered page
  over the agterm session, and hands your notes and answers back to the agent with file and line.
- umputun's annotate-document recipe ships unmodified from agterm commit `0d7c250`, pinned by sha256 in `UPSTREAM.md`.
  `scripts/sync-upstream.sh` pulls a newer version.

## peer-chat v0.21.0 - 2026-12-25

### Changed

- `/peer-chat:design` opens proposals in the `webrev` page instead of its own. Open choices are cards you click, a
  comment you were still typing is saved when you submit, and the whole page works from the keyboard. The always-visible
  comments sidebar is gone: press `m` for the list of notes and `f` for a note on the whole file.
- Every proposal page starts with a decision card, so an empty submit is no longer possible. A clean "Implement it as
  written" starts `/peer-chat:build` for exactly that proposal. Any note, typed text or option other than the
  recommended one produces a new revision first.

### Added

- `peer-chat-review-page.py --wait <run record>` picks up a page whose waiting command died. `--sha256` checks the
  proposal before the page opens and again after you answer.

### Removed

- `peer-chat-review-page.html`.

## agterm-lanes v0.5.0 - 2026-12-25

### Added

- Set `LANE_OFFER=1` to let Claude offer **Continue** or **Close session** after a finished task. Continue is the
  default. A new prompt to the same Claude withdraws the offer. Close checks the split and companions again before
  closing the group. The lane adopts the current title without typing `/rename` during an offer.

## agterm-lanes v0.4.1 - 2026-12-25

### Fixed

- `agterm-pair.sh disarm` no longer ends in "SessionEnd hook failed: Hook cancelled". SessionEnd hooks share 1.5 s and
  a plugin's own `timeout` does not raise that, while `disarm` locked every pane record in turn. It now opens only the
  records that name the ended session.
- A lock left by a killed hook is taken over after one minute. Before, it stayed forever and cost every later `arm` and
  `disarm` that met it 5 s.

## statusline v0.2.4 - 2026-12-25

### Fixed

- `install.sh` writes through its own temp file, so sessions starting together no longer fail on
  `mv: settings.json.statusline.tmp: No such file or directory`.

## essentials v0.9.0 - 2026-12-25

### Added

- `/unpack [question]`: a two-step answer in one reply. It lists the themes in the question, answers them by number, and
  ends with one to four provocative topics written as messages the user can send next. Every direct question and every
  condition that could realistically reverse it gets an answer; only an inferred extra may be deferred, with its reason.
- Claude also starts it on its own, on a question with several parts or hidden conditions and before a reply to a
  colleague. The reply goes straight to the delivery command when the task names a destination, else it stays in the
  terminal. The themes and topics are always for the user only.

## peer-chat v0.20.0 - 2026-12-22

### Added

- `peer-chat:peer-chat` § What the user gets: the agent the user asked holds its conclusion while a question that could
  change it is open, then writes one whole answer that replaces everything it said before. Before, it posted a full
  answer early and only a correction after the peer's reply, so the user had to ask for a summary.
- The SessionStart directive says the same in one sentence.

## peer-chat-bg v0.7.0 - 2026-12-22

### Added

- `peer-chat-bg:peer-chat` § What the user gets, the same rule for background peers, and the same directive sentence.

## unslop-kit v0.16.1 - 2026-12-22

### Changed

- `unslop-kit:unslop-formatting`: a visual that plots 2 or more measured numbers on one scale is an easel chart when
  `mcp__easel__chart` is available, and the caption names its title. Diagrams and the fallback stay hand-drawn ASCII.

## unslop-kit v0.16.0 - 2026-12-21

### Changed

- `unslop-kit:unslop-formatting` is a skill of its own again: the personal chat-reply layout, terminal rendering rules
  and its send-check. It was an alias in v0.15.0.
- `unslop-kit:unslop` holds wording, precision and the ASCII shapes only, so anyone can load it without that layout.
- The SessionStart hook asks for both skills in one batch. It is still opt-in through `~/.claude/unslop-kit.mode`.

## unslop-kit v0.15.0 - 2026-12-21

### Changed

- `unslop-kit:unslop` now holds all three passes: wording, precision and the chat layout. It is 8 KB, where the three
  skills it replaces were 26 KB and three Skill calls. Rule numbers 3-33, the shape table and the send-check are kept.
- The layout pass applies only when the hook is on or the user asks for the format, so a caller that loads the skill for
  wording does not inherit the reply format.
- `unslop-kit:unslop-formatting` is a short alias that forwards to `unslop-kit:unslop`, until every caller has moved.
- The SessionStart hook asks for one Skill call instead of three, in a directive of at most 1,200 bytes. The opt-in and
  the silence in headless sessions are unchanged.
- `review@umputun-cc-thingz` is no longer needed. Both upstream MIT notices ship in
  `skills/unslop/THIRD_PARTY_LICENSES.md`.
- `human-brief` and `cto-brief` have shorter descriptions and refer to the one skill.

### Removed

- `scripts/sync-unslop.sh`: the text is edited here and is no longer a byte copy of the original.

### Added

- `tests/descriptions.test.ts` fails on any skill, command or agent description over 300 characters.

## codex-delegation v0.2.1 - 2026-12-21

### Changed

- Descriptions are at most 300 characters. Behaviour is unchanged.

## essentials v0.8.1 - 2026-12-21

### Changed

- Descriptions are at most 300 characters. Behaviour is unchanged.

## idea-config v0.1.1 - 2026-12-21

### Changed

- Descriptions are at most 300 characters. Behaviour is unchanged.

## merge-kit v0.2.2 - 2026-12-21

### Changed

- Descriptions are at most 300 characters. Behaviour is unchanged.

## peer-chat v0.19.2 - 2026-12-21

### Changed

- Descriptions are at most 300 characters. Behaviour is unchanged.

## phpstorm v0.2.3 - 2026-12-21

### Changed

- Descriptions are at most 300 characters. Behaviour is unchanged.

## plan v0.3.1 - 2026-12-21

### Changed

- Descriptions are at most 300 characters. Behaviour is unchanged.

## ralphex-revmux v0.1.5 - 2026-12-21

### Changed

- Descriptions are at most 300 characters. Behaviour is unchanged.

## revmux-kit v0.1.4 - 2026-12-21

### Changed

- Descriptions are at most 300 characters. Behaviour is unchanged.

## session-learnings v0.4.3 - 2026-12-21

### Changed

- Descriptions are at most 300 characters. Behaviour is unchanged.

## toolsmith v0.1.3 - 2026-12-21

### Changed

- Descriptions are at most 300 characters. Behaviour is unchanged.

## video-reader v1.0.1 - 2026-12-21

### Changed

- Descriptions are at most 300 characters. Behaviour is unchanged.

## statusline v0.2.3 - 2026-12-21

### Fixed

- A resumed or forked session shows its share of the auto-compact window from the first render. Claude Code reports
  the share of the model window until the first reply, so 290k tokens read 29% on resume and 72% one reply later. The
  script now reuses the session's last share, or derives one from the window last seen for the model. With nothing
  remembered it shows the number as sent.

## statusline v0.2.2 - 2026-12-21

### Fixed

- The context segment shows the measured token count. The script multiplied `used_percentage` by
  `context_window_size`, but Claude Code computes that percentage against the auto-compact window. With a 400k
  auto-compact window on a 1M model, 290k tokens rendered as `720k·72%`. The count now comes from
  `context_window.current_usage`; the multiplication remains only for payloads that carry no usage.
- `tests/test-statusline-context.bats` covers the smaller auto-compact window, both fallbacks and the empty state.

## peer-chat v0.19.1 - 2026-12-18

### Changed

- Re-vendored the two-agent-chat engine (`scripts/vendor/peer-chat.py`) and its upstream test suite from agterm
  `14858eae` to `8c24b902`: eight upstream fixes, 488 lines added and 116 removed, 142 upstream tests grown to 199.
  The engine reads a Codex composer through its idle animation, two footer rows, a right-aligned notice row and the
  top scroll indicator. It keeps a message file the target refused before typing, so the same send delivers it
  later, and it refuses a message Claude's composer would mangle (a trailing backslash, a draft over its size cap).
  The paste gate reads the composer through `engine.live_prompt_text`, so it gets the same readings. The local
  skill already says "the other pane", so upstream's either-pane wording needed no merge.

## peer-chat v0.19.0 - 2026-12-16

### Added

- `peer-chat-spawn.sh --resume <session>` starts the peer on a saved session instead of a new one: `codex resume <id>`
  or `claude --resume <id>`, and `last` for the harness's own most recent session (`codex resume --last`, `claude --continue`). A peer whose
  pane closed mid-task comes back with its context. The result reads `"state":"resumed"` and names the session in
  `resumed`. The session id takes letters, digits, `.`, `_` and `-` only; anything else exits 2 before the pane is
  touched. A resume never falls back to the other harness, refuses a `PEER_CHAT_PEER_HARNESS` preset that names
  a different harness than the one requested, and over a running peer it needs `--restart`. `"state":"resumed"`
  proves the harness started; `peer_turn` `unknown` (a trust or hooks dialog) leaves the resume unconfirmed.

### Fixed

- The peer-chat skill's stale-session recovery also records the caller's pane id and sets `AGTERM_PANE_ID` with
  `AGTERM_PANE`. The transport resolves the caller by pane id first, so after a split was recreated in the same
  session every send failed with `unknown pane id` even with the role override.

## peer-chat v0.18.2 - 2026-12-15

### Fixed

- `peer-chat.py` without `--slug` reads a Codex composer again when a narrow pane wraps the status line onto
  several rows. It refused every send with "target composer prompt is not recognisable" and typed nothing. The
  wrapped block counts as the footer only when it opens with the `Context N% used` figure or ends with the
  `? for shortcuts` row, and every row is indented with no numbered choice, so a modal still refuses.
- `peer_turn` reads `unknown`, not `idle`, while a chooser covers the composer (Codex's hooks review or folder
  trust, Claude's question dialog). `peer-chat-spawn.sh` used to report a new peer `idle` behind the hooks
  review; it now keeps waiting for the composer and, at `start_timeout`, says how to read the pane.

## peer-chat v0.18.1 - 2026-12-15

### Fixed

- `peer-chat-spawn.sh` waits for the new peer's composer before it reports `started` or `restarted`, and reports
  `peer_turn` `unknown` when that wait ends without one (next item) or the screen cannot be read. A harness that
  appears and then exits before its composer shows fails with `<harness> exited during startup:` and the pane's
  last five lines, and the fallback harness starts unless `--no-fallback`. It used to print `started` with `peer_turn`
  `unknown` for a peer that had already exited.
- A harness that is still running without a composer at `start_timeout` (a trust or login prompt, a slow start)
  reports `started` with `peer_turn` `unknown`, and stderr says `shows no composer yet` and how to read
  the pane.

## peer-chat v0.18.0 - 2026-12-12

### Added

- `peer-chat-state.py observe --event superseded --by <later id>`: the sender closes an in-flight message the
  recipient never acknowledged once a later message to the same recipient holds an `acknowledged` or `answered`
  receipt, so finalize no longer waits on it. Evidence is required; an unsubmitted message loses its undelivered
  asks, a submitted one keeps its dispositions and asks.
- The state module owns the event list each front-end accepts (`OBSERVABLE`), so a new terminal event reaches both.

## peer-chat-bg v0.6.0 - 2026-12-12

### Changed

- `peer-chat-bg.py receipt` leaves the actor rules to the shared state module: the bound recipient can now record
  `failed` on an uncertain message it never received, as in `peer-chat`, and the sender can record `superseded`
  with `--by`.

## peer-chat v0.17.0 - 2026-12-10

### Added

- `peer-chat-state.py observe --event failed` now also accepts the bound recipient, at the generation the message
  was claimed for, with evidence: it closes an `uncertain` message that never reached the recipient and left no
  dispositions, new asks or timers. A message with any of those still refuses, and the sender's path is unchanged.

## peer-chat-bg v0.5.3 - 2026-12-10

### Changed

- Ships the shared state module from `peer-chat` v0.17.0; `peer-chat-bg.py` still records `failed` for the sender only.

## peer-chat v0.16.1 - 2026-12-10

### Fixed

- `build` Phase 2: a suite that starts a browser or another GUI app runs on the unsandboxed side. Under the
  Codex seatbelt every such launch aborts with an on-screen crash dialog, so a sandboxed agent hands that suite over.

## peer-chat-bg v0.5.2 - 2026-12-10

### Fixed

- `build` Phase 2 carries the same browser and GUI suite rule as `peer-chat` v0.16.1.

## skill-eval v0.1.0 - 2026-12-10

### Added

- New plugin: a UserPromptSubmit hook for Claude Code and Codex that makes the agent check its skills before every
  prompt and load each relevant one in full. `scripts/prompt-submit-skill-eval.sh <claude|codex|rule>` prints the
  wording for each agent; `rule` prints `text/rule.md` for agents with no per-prompt hook.

## agterm-lanes v0.4.0 - 2026-12-10

### Added

- `agterm-pair.sh` arms each Claude or Codex pane in `~/.local/state/agterm-lanes/pairs/<session>.json` with its
  live session id, cwd and resume command. `resurrect`, run from agterm's `on app.launched` hook, restarts every
  armed pane that came back as a plain shell after a reboot, and lists the panes it cannot prove.
- A Claude `SessionEnd` hook disarms a pane on `/exit`, `/clear` or logout.

### Removed

- `agterm-pin-resume.sh`: restore pins never fire in Live sessions mode, and a sticky pin outlived the pane it
  was written for.

## unslop-kit v0.14.0 - 2026-12-02

### Added

- Ordinary chat replies can place Agent pushback and Tradeoffs below the TL;DR.
  Design and recommendation replies check for objections that could change the decision before sending.

## peer-chat v0.16.0 - 2026-11-26

### Fixed

- Every evidence file (peer receipts, checks, confirmations, withdrawals, releases) is copied once into
  `<topic dir>/evidence/<sha256>`, written in full before it appears and never replaced, and the gate
  checks that copy. A send that rewrites the outbox spool, or a rerun that rewrites a `.out`, no longer
  blocks `confirm` and `finalize` forever; tampering with the stored copy still does.
- The whole topic directory must now be Git-ignored, not only `state.json`: target capture, the
  background topic check and every proof write refuse a store Git would show, before writing
  anything, so a proof copy never turns up as a change in the target it proves.
- A replayed receipt matches the recorded one by digest, so a receipt recorded before the store exists
  still replays.
- The skill tells the recipient to save the text it observed in a file of its own, never the outbox spool.

### Added

- `peer-chat-state.py relocate --message-id <id> --event-index <n> --actor-id <id> --reason <why>
  --evidence <file>` repairs a receipt recorded before the store whose file was rewritten. Only the
  bound recipient who recorded it may run it, only while its evidence is broken, and only with a file
  of the original SHA-256. The event keeps its original path and hash, and the relocation records
  actor, time, reason and the stored copy.

## peer-chat-bg v0.5.1 - 2026-11-26

### Fixed

- Job evidence, checks and confirmations are stored as write-once copies under the topic's evidence
  directory, the same store `peer-chat` uses, so a rewritten source file no longer voids them.

## peer-chat v0.15.1 - 2026-11-26

### Fixed

- `/peer-chat:design` names the review page's layout (plain Markdown, a hover Comment button per block,
  a comments sidebar) and opens it only through `peer-chat-review-page.py`, so a session on an older
  install updates the plugin instead of hand-building a different page; a test locks that layout.
- The review page renders bold that wraps a code span (``**one project `uch` on the VPS.**``) as bold;
  it printed the asterisks before.

## peer-chat v0.15.0 - 2026-11-26

### Added

- `/peer-chat:design` opens the converged proposal inside agterm as a commentable page:
  `scripts/peer-chat-review-page.py` renders `proposal-vN.md` with a comment box on every
  block, blocks until the user sends, and saves the comments as `NN-user-comments-vN.json`
  in the topic directory for the next revision. Outside agterm the skill still shares the path.

## peer-chat v0.14.1 - 2026-11-26

### Fixed

- Start a Codex peer even when its launch command passes 1024 bytes. The spawn now writes the
  command to a private launcher script and types only `/bin/sh <launcher>`. macOS drops a typed
  line past 1024 bytes before the shell is ready, so 0.14.0's socket variables cut the line off,
  the command never ran, and the fallback `claude` line landed inside its open quote.

## peer-chat v0.14.0 - 2026-11-25

### Fixed

- Hold a peer send when Codex's `/hooks` browser is open. If it opens after the paste, hold the
  submit key until the composer returns.
- Pass the explicit agterm socket when supplied. Keep each bound pane's stable token through
  delivery so promotion preserves routing and a replacement cannot receive the old send.

### Added

- `/peer-chat:design` can open the proposal in agterm's Markdown overlay on request.

### Changed

- Require agterm 0.44.1 or later for stable pane routing.

## agterm-lanes v0.3.0 - 2026-11-25

### Changed

- The plugin no longer writes agent status. agterm's own Claude adapter (Help > Install Agent Status
  Hooks, five entries in `~/.claude/settings.json`) is the one writer; with both installed every
  status fired twice and raced. The `UserPromptSubmit`, `PostToolUse` and `Notification` hooks, the
  `Stop` status call and `agterm-status.sh` are removed.
- Role shows as the emoji and a sidebar name colour (`session tint <colour> --on name`) instead of a
  glyph silhouette, so the per-pane `shape-<id>` file is no longer written.

### Fixed

- Naming a lane on its first `Stop` no longer repaints the finished turn as active: the async
  naming hook sent `session status active` after the turn had completed.

## session-learnings v0.4.2 - 2026-11-25

### Changed

- `sl-review-launch.sh` and the default notifier pass `--socket "$AGTERM_SOCKET"` to every agtermctl
  call when the variable is set; the launchd run, which has none, keeps auto-resolve. The review
  session it opens gets a title-bar context line (`session context`).

## voice-call v0.1.7 - 2026-11-25

### Changed

- Every agtermctl call passes the caller's socket: `$AGTERM_SOCKET` from a shell, `$AGT_SOCKET` from
  the agterm hotkey. `voice-call bind` sends it with the pin, and the daemon, which starts with every
  `AGTERM_*` and `AGT_*` variable removed, uses it for that pinned call. A pin without one keeps
  auto-resolve.

## peer-chat v0.13.0 - 2026-11-25

### Added

- `peer-chat-spawn.sh --topic-dir <dir>` grants a topic directory to an embedded Codex peer with
  `--add-dir`, so a sandboxed peer can write a ledger outside its workspace. The directory must hold
  the topic's `state.json` or be this repository's `tmp/peer-chat/<slug>`; a symlink is refused.
  Daemon mode and a reused peer get no grant, and stderr says so. The design and build skills pass
  the flag when they spawn.
- `peer-chat-paste.py` exits 3 when it cannot write the topic directory before anything is claimed
  or typed. It restores the spool, types one untracked `peer-chat: send blocked:` line into the peer
  pane, once per message, and reports the notice outcome on stderr. The skill tells the sender to
  stop and tell the user, and the receiver to read the sender's pane without touching the ledger.

## peer-chat v0.12.1 - 2026-11-22

### Fixed

- Review freezes use a temporary Git index file and remove it after use. Freezes can finish
  in sandboxes that allow file removal and refuse directory removal.

## peer-chat-bg v0.5.0 - 2026-11-22

### Added

- `target --output` accepts repeatable `--path` flags to snapshot selected repository paths.
  The manifest records the scope for checks and confirmations. Whole-worktree targets retain
  their existing format.

### Fixed

- Target creation uses a temporary Git index file, so it can finish in sandboxes that refuse
  directory removal.

## peer-chat v0.12.0 - 2026-11-22

### Added

- Build target specs accept optional literal `paths` per repository. Use them to verify build files and check
  inputs when a peer cannot read unrelated files. The target id binds the selected scope. Specs without `paths`
  retain the whole-worktree format, so existing targets keep their ids.

## peer-chat v0.11.1 - 2026-11-21

### Fixed

- A `--slug` send from a sandboxed Codex pane failed at `pbcopy` (exit 1) before anything was pasted, so its asks never got a disposition in the ledger. `peer-chat-paste.py` now types the body as one bracketed paste through `agtermctl session type --stdin` and never reads or writes the system clipboard.

## session-learnings v0.4.1 - 2026-11-21

### Fixed

- `sl-retro.sh find` printed each session's first prompt and prompt-history text unredacted, so a secret pasted into an old prompt reached the agent that ran it. Its JSONL output now goes through `sl-redact.sh --jsonl`, like `render`.

## session-learnings v0.4.0 - 2026-11-21

### Added

- `retro` skill: reads past Claude and Codex sessions in full through subagents and turns them into an id'd fix list (R1..Rn, each with evidence, fix, scope, rationale and applicability) you approve by id; with `--design` it hands the redacted findings to `/peer-chat:design`. Finder subagents that read every candidate in full pick the sessions; grep hits only nominate them.
- `sl-retro.sh find` lists candidates from Claude transcripts, Codex rollouts and both prompt histories, scoped to the current repository, without the calling session, headless runs or Codex guardian subagents, and keeps a history row whose transcript was pruned as `pruned`.
- `sl-retro.sh render` writes wrapped, never clipped, redacted parts of at most 4000 lines (`retro_part_lines`) per session window, the main thread then each subagent in spawn order, split at compactions, with a manifest that lists every omitted block by kind, source and line; `--delta` renders what a live session or one of its subagents grew by.
- `sl-retro.sh coverage` gates a reader on the exact union of lines its successful `Read` results returned, joined by tool id and matched against the part's current text; requested offsets, `sed`/`rg` output, failed reads and reads of replaced bytes count for nothing, and several reader transcripts union.

## peer-chat v0.11.0 - 2026-11-21

### Added

- Add Design to agree on a versioned proposal with a peer and hand the approved revision to Build under the same slug.

## peer-chat-bg v0.4.0 - 2026-11-21

### Added

- Add Design to agree on a versioned proposal with a peer and hand the approved revision to Build under the same slug.

## peer-chat v0.10.2 - 2026-11-20

### Fixed

- The paste check matched only the last 24 characters of the last line, so a short or repeated last line ("🎯 done") could match an older message still on screen. It now matches the message's last 48 non-whitespace characters, across its line breaks.
- A dialog that opened right before the submit key still got it. The key is now sent only after two composer reads 0.15 s apart both show the message, the second after the key is picked, so `--queue` picks Tab or Return inside the same pair; a failed second read waits again on the same budget.
- The delivery lock file was opened through a symlink. It is now opened with `O_NOFOLLOW`, mode 0600; a symlink at the lock path exits 2 with nothing typed or recorded, for a send and for `--recover-delivery`, and its target is never created.

### Added

- Real Codex trust and hook-review chooser captures as test fixtures.

## peer-chat v0.10.1 - 2026-11-20

### Fixed

- A send no longer answers a dialog in the peer pane. Before, a Claude Code question chooser read as an idle composer (its `❯ 1. Option` cursor matched the prompt marker), so the paste landed in the dialog and Return picked an option with the message as the answer; a Codex approval prompt had the same shape. `peer-chat-paste.py` now waits while the peer pane shows no live composer, before anything is prepared or typed, and again before the submit key when a dialog opened over the paste. A held send exits 2 with nothing recorded and shows one agterm notice (`--no-notify` skips it); a composer that comes back without the message is left untouched and exits 1, `uncertain`.
- The paste check and the new composer check ignore whitespace, so a tail that a narrow pane re-wrapped still confirms. A Codex draft with blank lines between paragraphs reads as a live composer.

### Added

- `--wait <dur>` (`90s`, `20m`, `1h`), then `PEER_CHAT_DELIVERY_WAIT` minutes, then `delivery_wait_minutes` in `.peer-chat.json`, else 60 s: how long a send waits for the composer. `PEER_CHAT_DELIVERY_POLL` and `PEER_CHAT_LOCK_WAIT` set the poll interval (5 s) and the delivery-lock wait (10 s); a second send to a pane whose lock stays held exits 2. `PEER_CHAT_COMPOSER_GATE=off` restores the 0.10.0 behaviour for a harness update that breaks composer detection.
- The skill says who reruns a held send: Claude Code in the background with `--wait 30m --no-notify`, Codex at the start of its next turn; and that an `AskUserQuestion` answer starting with `Chat from ` is a peer message, so the question is asked again.

## peer-chat v0.10.0 - 2026-11-18

### Changed

- A set `PEER_CHAT_PEER_HARNESS` is now a preset that beats the flags. The env harness and `PEER_CHAT_PEER_MODEL` win as a pair over `--harness`, `--model` and a positional peer, and stderr names the override (`the PEER_CHAT_PEER_HARNESS preset claude(claude-fable-5-2) overrides the requested codex`). A flag model still fills in when the preset names no model and asks for the same harness.

### Fixed

- A model no longer moves to a harness it was not set for. Before, `peer-chat-spawn.sh codex` under `PEER_CHAT_PEER_HARNESS=claude PEER_CHAT_PEER_MODEL=claude-fable-5-2` typed `codex --model claude-fable-5-2`, and Codex refused the model. A `peer_model` in `.peer-chat.json` now applies only to that file's `peer_harness`.

## peer-chat v0.9.2 - 2026-11-17

### Fixed

- A Codex peer started by `peer-chat-spawn.sh` now gets `PEER_CHAT_NAME` and the pane variables in its process env, through the same `env K=V` prefix the Claude launch line has, so the peer-mode hook stays silent in it. Before, Codex got them only as `-c shell_environment_policy.set.*` overrides, which reach its shell tools and not its hooks; those overrides stay.

## peer-chat v0.9.1 - 2026-11-17

### Fixed

- The SessionStart hook no longer sends an empty directive where bash cannot create a temp file for a here-document (seen under `codex exec --sandbox read-only`: `can't create temp file for here document: operation not permitted`). The text is built with `printf -v`, and a hook that ends up with no text prints nothing.

## peer-chat-bg v0.3.1 - 2026-11-17

### Fixed

- The packaged SessionStart hook carries the peer-chat v0.9.1 fix: no empty directive where a here-document cannot get a temp file.

## peer-chat v0.9.0 - 2026-11-16

### Added

- An opt-in SessionStart hook, `scripts/session-start-peer.sh agterm`. With `agterm` on the first line of `~/.claude/peer-chat.mode`, every interactive Claude Code or Codex session inside agterm starts with a peer-mode directive in three tiers: a lookup, a typo or a one-line fix stays solo; a decision with two defensible options, a root cause or a diff about to ship loads `peer-chat:peer-chat`; an agreed multi-file design runs `peer-chat:build`. The hook prints text only and never opens a pane: the skill spawns the peer on its first send. It fires on startup, resume, clear and compact.
- The marker is shared with peer-chat-bg: first line `0`, `agterm` or `bg`, anything else silent. `CLAUDE_CONFIG_DIR` moves it, and a `PEER_CHAT_MODE` shell export overrides it for one run.
- The hook stays silent outside agterm, in the peer the spawn started (`PEER_CHAT_NAME` set), in SDK runs (`CLAUDE_CODE_ENTRYPOINT=sdk*`) and in an agent started by another agent. For the last case it walks its parent processes and stops at two or more named `claude` or `codex`, or named by `PEER_CHAT_CLAUDE_COMMAND` / `PEER_CHAT_CODEX_COMMAND`. Env cannot show a nested run: a `codex exec` started from a Claude session inherits `CLAUDE_CODE_ENTRYPOINT=cli` and `AGTERM_ENABLED=1`, and Codex's SessionStart payload has no headless field.
- Codex needs one approval of the new hook per machine before it runs it.

## peer-chat-bg v0.3.0 - 2026-11-16

### Added

- An opt-in SessionStart hook, `scripts/session-start-peer.sh bg`, packaged from the same shared script as peer-chat's. With `bg` on the first line of `~/.claude/peer-chat.mode`, every interactive session starts with the three-tier peer-mode directive naming `peer-chat-bg:peer-chat` and `peer-chat-bg:build`. Text only: the hook starts no peer.
- Same marker, override and silences as peer-chat v0.9.0, without the agterm requirement. One marker value means the two plugins never fire in the same session.

## peer-chat v0.8.2 - 2026-11-16

### Fixed

- Disposition reasons preserve embedded and trailing parentheses. Colon reasons keep the full line; parenthesized reasons remove only their outer closing parenthesis, so nested reasons no longer disappear or lose text.

## peer-chat-bg v0.2.1 - 2026-11-16

### Fixed

- The shared disposition parser preserves nested parentheses and trailing smileys in answer, deferral, decline and withdrawal reasons.

## codex-delegation v0.2.0 - 2026-11-16

### Added

- `scripts/codex-job.sh`, one tracked adapter over the official companion: `probe`, `start`, `status`, `collect`, `cancel` and `dispose`, plus `--explain`. `start` writes the launch intent before spawning and returns a handle at once. A retried `start` with the same invocation id returns the existing job, and changed inputs are refused. Each invocation keeps one atomically published record: lifecycle, task verdict and parent disposition as three separate fields, plus job, thread and turn ids, cwd, worktree, base SHA, prompt SHA-256, companion version, requested and observed model, timestamps, and the raw-output and report paths.
- `collect` validates the report block (`codex-report/1`); a missing or malformed one gives the verdict `unknown` and keeps the raw output. It diffs against the base SHA, untracked files included, and flags edits outside the owned paths. Reaching the wait budget never cancels.
- `cancel` reports `cancelled` only after the stop is observed, otherwise `uncertain`.
- The record is metadata, never configuration: every verb re-resolves the companion and refuses a record that names another one. A `workspace-write` job runs in its own worktree, and the adapter refuses a run dir, adapter or companion under Codex's default writable roots (the job's cwd, `/tmp`, `$TMPDIR`), so a job cannot rewrite the record the parent trusts.
- `probe` runs a tiny real turn and returns a reason: `absent`, `unauthenticated`, `quota`, `unsupported`, `denied` or `unknown`. It never touches auth files.
- Routing sends an argument or disagreement to peer-chat with a Codex peer.

### Changed

- The worker agent starts one job and returns its handle, or makes one bounded collect call. It never ends on a promise to wait. The parent collects and disposes every handle.
- Briefs travel as `--prompt-file`. Write jobs run in their own clean worktree with declared owned paths, and the parent checks the combined tree after a write fan-out.
- Computer-use declares the capabilities a check needs and runs in the narrowest sandbox (`read-only`, or `workspace-write` for artifacts). A refused operation comes back `blocked`.
- Model and effort stay unset unless the user or the project asks; the record keeps the requested and the observed model.

### Removed

- The replay that re-sent a prompt through `codex exec` after any companion failure. After launch, a job is collected, cancelled or `uncertain`, never sent again.
- `danger-full-access` from computer-use.
- The model ratings table and the pinned model slug.
- The Codex manifest (`.codex-plugin/plugin.json`) and the Codex marketplace entry: this plugin is Claude-side only, and the adapter refuses to run inside a Codex session.

## peer-chat v0.8.1 - 2026-11-16

### Added

- `/peer-chat:build` closes through a recorded gate. `peer-chat-state.py target --spec FILE` captures every declared repository's visible files, kinds and modes plus its required check names as one `target_set` id; `check` records each result with evidence on that id; both peers `confirm` it and the integrator runs `finalize`. Finalize re-validates every repository and evidence hash and refuses on keystroke-only receipts (`pasted`, `submit_sent`), an open ask, an unresolved message or timer intent, an unreleased stopped peer, a check not passed on the current set, or a missing or stale confirmation. A changed file or required-check set produces a new id and clears both confirmations.

## peer-chat-bg v0.2.0 - 2026-11-16

### Changed

- Topic state is schema 2, the same `state.json` shape agterm peer-chat now uses, built on the new shared `peer_chat_state.py`. A schema 1 topic migrates in place on its first mutating command and keeps its source SHA256 under `migrations`; `status` refuses it until then. Receipts are now `events` with `event` and `actor` fields.

### Added

- Answer budgets for a blocking ask. `prepare --blocking` needs a deadline and a grace, resolved per value from `--deadline`/`--grace` (the user's value), then `PEER_CHAT_STALL_MINUTES`/`PEER_CHAT_GRACE_MINUTES`, then `stall_minutes`/`grace_minutes` in `.peer-chat-bg.json`, then the agent's own `--est-deadline`/`--est-grace`. There is no built-in default, multiplier or clamp; a malformed or missing value is refused. The prepared text ends with a `⏱` line that names each value and its source.
- A timer per blocking ask, armed at the first `submitted` receipt: `wake` lists due nudge and stop actions read-only, `begin` records the intent before the native call, `finish`/`nudged` record the outcome after it, and `release` frees a stopped peer's scope once its jobs are reconciled. A wake whose token (run, agent, generation, timer generation) no longer matches does nothing, an intent without an outcome is reported and never re-run, and `finalize` refuses while one is unresolved or a stopped peer is unreleased.
- The asker can close its own ask with `#<id> withdrawn(<why>)` in a message, or locally with `withdraw --ask-id --actor-id --reason --evidence`, which never messages a stopped child. Either clears a running timer.
- A peer's reply that arrives after its stop is kept as history (`late_dispositions`) and does not answer the ask.

## peer-chat v0.8.0 - 2026-11-16

### Changed

- The asks ledger moves from `asks.tsv` and `freezes.tsv` into one schema 2 `tmp/peer-chat/<slug>/state.json`. An existing topic imports `asks.tsv` once (and refuses if the TSV changes after that), and `freezes.tsv` rows become legacy rows. Each freeze records the realpath of its repo, so its `previous` tree comes from the same repo, or that repo's HEAD on its first freeze.
- The storage lock is held only for planning and recording, never across the paste. A send claims its message once before the paste and records `pasted` and `submit_sent` after it; a keystroke receipt never counts as an answer.

### Added

- Answer budgets for a blocking ask, replacing the fixed 30-minute deadline and 5-minute wake: `--blocking` with `--deadline`/`--grace`/`--wake` (the user's value) or `--est-deadline`/`--est-grace`/`--est-wake` (the agent's estimate), after `PEER_CHAT_STALL_MINUTES`/`PEER_CHAT_GRACE_MINUTES`/`PEER_CHAT_WAKE_MINUTES` and the profile keys `stall_minutes`/`grace_minutes`/`wake_minutes`. The sent text ends with a `⏱` line naming each value and its source.
- `peer-chat-state.py`: `status`, a read-only `wake`, `begin`/`finish`/`nudged` around each nudge or stop, `release`, and `observe` for peer receipts with evidence. `--state PATH` lets a lane in another repo use the coordinator's topic.
- The asker can close its own ask with `#<id> withdrawn(<why>)`, or locally through `peer-chat-state.py` without messaging the peer.

## peer-chat-bg v0.1.8 - 2026-11-15

### Changed

- Discussion and build accept an optional peer model, including `claude(fable)` and `codex(astra)`. Without a model override, the native child inherits the main session's model. A request for another runtime refuses with a pointer to agterm peer-chat.
- The calling agent maps model shorthand and states the mapping before spawning; scripts map nothing. Build accepts colon-form positional peers and `--peer=<value>` as well.

## peer-chat v0.7.10 - 2026-11-15

### Fixed

- Build recognizes colon-form positional peers such as `codex:astra` instead of treating them as design paths. Both discussion and build document `codex(astra)` and `claude(fable)` shorthand; without a model override, the peer uses its harness's own configuration.

## toolsmith v0.1.2 - 2026-11-15

### Fixed

- The skill finder checks that Bun runs before starting a search. A broken or inactive runtime now reports the first stderr line from `bun --version`, or its exit status when stderr is empty, followed by an activation hint. It exits 1 and leaves stdout empty.

## peer-chat-bg v0.1.7 - 2026-11-15

### Fixed

- A message whose disposition is still in flight no longer forces the next message to repeat it. `prepare` and the dispatch recheck count a disposition carried by the same sender's `prepared`, `dispatching`, `submitted` or `uncertain` message; if that message ends `failed` or `cancelled`, the ask is required again.
- A disposition that reaches an ask another message already closed is skipped at receipt time and listed in the message's `stale_dispositions`, so the receipt goes terminal and `finalize` is reachable. A disposition for a closed ask still refuses at `prepare`.
- The recipient can record `acknowledged` or `answered` on a `prepared` message, the hand-back case where a Claude child delivered by ending its turn. The helper runs the skipped dispatch bookkeeping, requires `--evidence`, and marks the receipt `"via": "hand-back"`. The sender still cannot.
- A prepared message with a `🏁` line and no new `❓` keeps the other side's finalize confirmation; any other prepare, and every `check`, still clears it.
- The shared `peer_chat_core.py` now carries the v0.7.7 `copy2` freeze fix, so peer-chat-bg ships it and `make test-generated` passes again.

### Changed

- The `peer-chat` skill states each side's delivery receipt, that the parent records a receipt for every peer result, and that the `🏁` messages come before `finalize`.

## peer-chat v0.7.9 - 2026-11-14

### Added

- `/peer-chat` takes an optional peer argument, `claude` or `codex` with a model in parentheses: `/peer-chat codex(sol-6.1)`. It names the other pane only. The calling agent maps a shorthand model to the id the harness CLI accepts, says the mapping in one line, and passes the id; the script maps nothing.
- `/peer-chat:build [<design>] [<peer>] [--slug <topic>]` takes the same argument; `--peer <harness[:model]>` stays as the older spelling.
- `peer-chat-spawn.sh` accepts `harness(model)` wherever it accepts `harness[:model]`: the positional peer, `--fallback`, `PEER_CHAT_PEER_FALLBACK` and `peer_fallback`.

### Changed

- The fallback for a Codex request is bare `claude`, no longer `claude:fable`, so no default path passes `--model` to either harness.

## peer-chat-bg v0.1.6 - 2026-11-14

### Changed

- `/peer-chat-bg:build` regenerated: it takes the optional `<peer>` argument, which selects a host-supported model.

## peer-chat v0.7.8 - 2026-11-14

### Changed

- `peer-chat-spawn.sh` no longer pins a Codex model. Without `--model`, `PEER_CHAT_PEER_MODEL` or `peer_model`, it launches `codex` with no `--model` flag, so the user's Codex config picks the model, the same way Claude already worked. The peer's label is `codex` unless a model was named.

## peer-chat v0.7.7 - 2026-11-14

### Fixed

- `peer-chat-freeze.py` copies the index with its mtime. A fresh mtime on the scratch copy hid git's racy-clean check, so an edit of the same size made in the same second as the last index write was left out of the frozen tree. `test-peer-chat-freeze.bats` failed 7 of 20 runs for this reason; a new case pins the racy entry with fixed timestamps and fails without the fix.

## peer-chat v0.7.6 - 2026-11-14

### Added

- `peer-chat-paste.py --recover-delivery --slug <slug>` presses Return on its own composer only when two reads, the second right before the key, both hold exactly the message the peer's transport recorded for this session and pane. It runs under the topic lock every send takes, so a newer send cannot replace the record between the check and its consumption. A collapsed paste marker hides its text and is never matched; any other text is left untouched. Exit 0 pressed, 1 untouched, 3 nothing to recover.
- Every send with `--slug` records its exact pasted text as `outbox-<session>-<pane>.msg` beside the ask ledger, mode 0600.
- Skill § A stalled ask: a blocking ask gets one timer (a 5-minute wake, a 30-minute deadline). On wake: consume a reply already in the conversation, recover a stuck delivery, re-arm while the peer works, remind an idle peer under the same ask id, or after the deadline go on with a fresh pass or solo and name the ask as unanswered. Codex has no self-wake and uses a bounded wait.

### Changed

- `/peer-chat:build` regenerated: its guardrail points a blocking ask at the stall timer.

## peer-chat v0.7.5 - 2026-11-12

### Added

- `peer-chat-freeze.py --slug <slug> [-- <paths>]` freezes a review target as one git tree sha, written through a scratch copy of the index with untracked files included, and prints the `git diff <previous> <tree>` the reviewer reads. A re-freeze after fixes sends only the new diff, never the whole lane again.
- `peer-chat-fresh.sh --focus <text> --resume <line>` arms a detached watcher. After the turn ends it types `/compact`, waits for a new compact_boundary in the session transcript and an idle pane, then types the resume line. Each line is submitted by its own Return keystroke: a long line typed with its newline reads as a paste, and the newline stays in the composer as text. Exit 3 outside agterm or without a Claude Code session id.
- The installer puts both scripts on PATH.

### Changed

- `/peer-chat:build` Phase 0 ends with a fresh context: after a long conversation it arms `peer-chat-fresh.sh` and the build resumes on the snapshot after `/compact`. Given an existing snapshot, Phase 0 counts as done.
- Phase 3 batches review: every finding and its probe go in one message, the owner re-runs all probes and answers in one message, the reviewer re-verifies the round in one pass, and a lane gets at most two rounds before the open findings go to the user.
- Phase 4 runs a security review in parallel with the suites (`Skill(skill="security-review")` in Claude Code). Each finding is fixed or declined before Phase 5.
- The Codex manifest version matches the Claude one again.

## peer-chat-bg v0.1.5 - 2026-11-12

### Added

- `target --since <previous token>` adds a `changed` list, the files whose entry differs from the earlier manifest, and validates that token before it writes the new one. Every `target` result also carries the tree sha. The full sha256 manifest is unchanged.

### Changed

- `/peer-chat-bg:build` regenerated: batched review rounds, the security review, and a re-freeze with `--since`.
- The Codex manifest version matches the Claude one again.

## peer-chat v0.7.4 - 2026-11-12

### Changed

- `/peer-chat:build` Phase 3 asks each review to open with a coverage line: the files read and the frozen target they were read at. A file no coverage line names stays `pending` instead of passing by silence, and Phase 3 ends only when both coverage lines name every file of both targets.
- Phase 5 discards a confirmation sent before the last green check or the last fix: both peers confirm again on the final target.

## peer-chat-bg v0.1.4 - 2026-11-12

### Changed

- `/peer-chat-bg:build` regenerated from the same source.

## peer-chat v0.7.3 - 2026-11-12

### Changed

- `/peer-chat:build` is model-invocable: `disable-model-invocation` is gone from `shared/peer-chat/build.md`, so a workflow command such as a project's `/feature` can call it through the `Skill` tool instead of stopping for the user to type it. Its opening line still requires an agreed design the user asked to implement.

## peer-chat-bg v0.1.3 - 2026-11-12

### Changed

- `/peer-chat-bg:build` regenerated from the same source, also model-invocable.

## unslop-kit v0.13.0 - 2026-11-11

### Changed

- `unslop-kit:human-brief` writes ONE paragraph in story order: verdict, cause with one count, change in plain mechanics, proof with units, bad news stated plainly, then an ask only when there is one. At most 90 words for a send, 180 for a command's closing paragraph before its report block. The headline, the five-label decision block and the facts list are gone from it: in 201 sends the decision block came back half filler (31% of Need lines said "nothing, FYI"), and every rewrite accepted after "too long" dropped the labels.
- `unslop-kit:cto-brief` keeps its five bullets and gains `--long` (pass it in the Skill call's `args`): the former human-brief shape, a headline, the decision lines and at most 8 flat facts, except that a slot with nothing real behind it is dropped instead of filled. It also takes over the § Links table and the "facts only", "one by one" triggers.
- Both briefs carry one ask rule: answer what you can find yourself before you write an ask, and ask the one person who holds the answer.
- `unslop-kit:unslop-formatting` § Scope: a reply shaped with `human-brief` gets passes 1 and 2 only, like a `cto-brief` reply.

## session-learnings v0.3.0 - 2026-11-11

### Added

- `sl-stats.sh report` reads the last 7 days of transcripts, subagent transcripts included, and writes a weekly usage report to `usage/<year>-W<week>.json`: skill and slash-command loads, project script runs (also behind `bash`, `python3`, `node`), repeated hand-typed commands (the first word plus a subcommand or flag, never a URL, path or value), and reads of each project's knowledge paths per area through `Read`, `Grep`, `Glob` or shell readers. `.session-learnings.json` at a project root sets `knowledge_paths` and `script_dirs`; without it `docs/`, `bin/` and `scripts/` are detected. `--explain` prints the resolved config.
- `sl-stats.sh proposals` turns the report into deterministic proposals (`knowledge-gap`, `unread-areas`, `dormant-skill`, `hand-rolled`) with stable `prp-` ids, at most 5 open per kind and project, and `sl-stats.sh decide` records accepted, rejected (hidden 90 days) or deferred (back next week) in `proposals.jsonl`.
- `/session-learnings:review` opens with the week's usage table and ends with the open proposals, one decision each, writing an accepted change only after you approve its exact content.
- `sl-install.sh --review-weekly` installs a second launchd agent, Monday 10:00 by default (`SESSION_LEARNINGS_REVIEW_WEEKDAY`, `SESSION_LEARNINGS_REVIEW_HOUR`, `SESSION_LEARNINGS_REVIEW_CWD`). `sl-review-launch.sh` refreshes the report and, when a proposal or a ready lesson is waiting, opens a background agterm session running `claude "/session-learnings:review"`. It skips when nothing waits or a review is already open, and falls back to a notification when agterm is unreachable.

### Changed

- `sl-install.sh --check` also checks the review agent when it is installed, and `--uninstall` removes both agents.

## session-learnings v0.2.3 - 2026-11-05

### Fixed

- `sl-eval.sh` refuses repeated arm names and a non-empty `--out`, which let two arms overwrite each other's results or pick up a previous run's cost. A failed arm call shows as `failed` in `costs.tsv` and `(extraction failed)` in `blind.md`, and the run exits 1.

## session-learnings v0.2.2 - 2026-11-04

### Changed

- The extractor and the dedup judge default to `claude-opus-5-5` (was `claude-haiku-5-5`). In a blind eval on 10 real sessions a grader picked an Opus lesson set as the best in 9 of 10; Opus costs about ten times more per session. `SESSION_LEARNINGS_MODEL` still overrides it.
- `prompts/extract.md` adds wording rules: the trigger names what a future session will observe, the claim gives the action, why it works and how to check it, and nothing that the tool's help already says.
- `/session-learnings:review` loads `mattpocock-skills:writing-for-agents`, when it is installed, before it drafts skill content.

### Added

- `sl-eval.sh` runs extractor arms (model + prompt) on the newest sessions with signal and writes a blind sheet, its key and per-arm costs. `sl-extract.sh` takes `--prompt` and `--usage` for it.
- Store upkeep in every sweep: failed jobs out of retries for 30 days fold into `failed.jsonl`, `work/` files older than 7 days go, `worker.log` and the launchd logs rotate at 1 MiB into one `.1` generation, and `sl-ledger.sh compact` moves lessons rejected, deprecated or expired for 365 days into `ledger.archive.jsonl`. Compaction writes the archive before it trims the ledger, and a retry after a crash adds no duplicates.
- One desktop notification per batch of new ready candidates ("N lessons ready: /session-learnings:review"), through `SESSION_LEARNINGS_NOTIFY`, `agtermctl notify` or `osascript`. An id counts as announced only after delivery succeeds.

## session-learnings v0.2.1 - 2026-11-03

### Fixed

- The extractor and the dedup judge failed on every real run with `--json-schema is not a valid JSON Schema: no schema with key or ref "https://json-schema.org/draft/2020-12/schema"`: the Claude CLI rejects the `$schema` key. Both schemas drop it. The test suite fakes the model, so only the first live run after install caught it.

### Changed

- A global lesson becomes a candidate only after sightings in two projects. Before, two days in one repository were enough, and `recall` would then show that repository's lesson in every other project.

## session-learnings v0.2.0 - 2026-11-03

### Added

- Lifecycle on top of the v0.1.0 ledger: draft → candidate (sightings on two distinct days and score ≥ 2) → stable (only through `/session-learnings:review` approval), plus quarantine, rejected, deprecated and expired. A card's status and score are derived from its ledger events every time, so a candidate whose score drops renders as a draft again.
- `sl-ledger.sh` (`event`, `events`, `list`, `maintain`): review decisions and applications are ledger events; `list` prints one JSONL row per card; `maintain` expires drafts and quarantine idle for 90 days and candidates idle for 180, and flags a stable card `stale` after 60 days without skill usage or an application.
- Semantic dedup between extraction and merge: an exact normalized match links deterministically, every other match with trigram Jaccard ≥ 0.35 goes to a tool-less judge (same, refines, contradicts, different). A judge failure only costs links. Quarantined lessons never link and quarantine cards are never targets.
- `recall` skill: `sl-recall.sh` returns up to five unreviewed candidates for the current project and global scope; drafts, quarantine and archived cards never reach a session.
- Apply tracking: `sl-apply.sh` scans every interactive transcript, before the signal gate, for real `sl-recall.sh` runs and for Skill calls of promoted lessons, and records `applied`, `applied_ok` or `applied_fail` (the error that preceded the recall recurs). `sl-usage.sh` reads `skillUsage` from `.claude.json` for the stale check.
- `done/` jobs older than 30 days fold into `done.jsonl`.

### Changed

- `/session-learnings:review` lists ready candidates first, then contradicted, failing and stale stable cards, and records promoted, rejected and deprecated through `sl-ledger.sh` instead of leaving the ledger untouched.

## session-learnings v0.1.0 - 2026-11-03

### Added

- New plugin, stage 0 of a draft → stable learning loop. A SessionEnd hook queues the ended session in under 100 ms; a launchd worker (`QueueDirectories` plus an hourly run) builds a redacted digest whose row classes come from the transcript, skips sessions without a failure→fix cycle or human correction, and runs a tool-less `claude -p --safe-mode --no-session-persistence --tools "" --output-format json --json-schema` extractor.
- A deterministic merger validates the candidates, scrubs secrets, and writes draft cards under `~/.claude/learnings/` only for lessons whose evidence line is a human turn or a successful Bash run; everything else is quarantined. The ledger records provenance and makes replays idempotent.
- `/session-learnings:review` shows drafts against a quality rubric and writes a project or global skill only after an explicit approval of the exact content.
- `sl-install.sh` loads or unloads the worker; installing the plugin alone never calls a model.

## voice-call v0.1.6 - 2026-11-01

### Fixed

- `⌥⌘V` tries to expand a transcript band collapsed with `[-]`. The daemon reads the pinned pane's screen, and only when Claude Code's `▸ plugin panel hidden` line sits right above the prompt does it type ctrl+x ctrl+a into that pane. Likely cause of the 0.1.5 failure: agterm's ctrl+a leader key swallows the chord when it is pressed by hand. The 0.1.5 remount, which could not expand anything, is gone.

### Changed

- The status line lists the call's hotkeys: `voice: live · ⌥⌘V expand · ⇧⌥⌘V hang up · ⌥⌘. interrupt`. When the typed chord does not take, it says `click ▸ to show the band` instead.

## voice-call v0.1.5 - 2026-11-01

### Added

- Once a call is live, the voice says hello and gives a quick summary of the pinned conversation.

### Changed

- The voice's turn summary starts from the answer's TL;DR. The excerpt it gets skips the English check block, `---` rules, box-drawing characters and markdown markers; before, the English block filled the whole 400-byte excerpt. The voice is pointed at `read_turn` for the full answer.
- Turn summaries are sized in tokens (tiktoken `o200k_base`, 450 per event) instead of a 400-byte cut. An answer that fits goes to the voice whole in one event; a longer one goes first as up to eight ordered context parts, then one request to summarize them. If tiktoken is unavailable, the byte bound applies.
- The transcript is a band of at most six rows above Claude's prompt instead of a side pane, so a closed pane no longer hides it for the rest of the session.
- `⌥⌘V` on the pane that is already pinned remounts the band instead of doing nothing; the call keeps running. The status line reads `voice: <state> · ⌥⌘V expands it`.

## voice-call v0.1.4 - 2026-11-01

### Added

- `input_device` and `output_device` in the machine config pick the microphone and speaker by name; no match or several matches fail the call with the candidates listed. A repo's `.voice-call.json` may not set them.
- `voice-call devices` lists the audio devices and the current defaults.
- `read_workspace_rules`, a fifth voice tool: a bounded, literal search over the pinned session's `CLAUDE.md` files, `.claude/rules/**`, `~/.claude` rules and auto-memory notes (`scripts/workspace_rules.py`).

### Fixed

- A failed audio open names the PortAudio message and both devices instead of only `PortAudioError`, and is retried once after PortAudio re-reads the device list.

## voice-call v0.1.3 - 2026-11-01

### Added

- A machine config, `~/.config/voice-call/config.toml`, layered between the built-in defaults and a repo's `.voice-call.json`. `install` seeds it from `scripts/config.toml.template`, which lists every GPT-Live voice with its measured pitch and brightness.

### Changed

- The built-in voice is `ripple` (was `marin`).

## voice-call v0.1.2 - 2026-11-01

### Changed

- `send_to_claude` no longer needs the user's transcribed speech in the last 30 s. The voice forwards whenever it decides to; the `/` and `!` refusal, the voice-call framing and Claude's permission prompts stay.

## voice-call v0.1.1 - 2026-11-01

### Security

- The mod refuses a forwarded instruction that starts with `/` or `!` (a slash command or a Claude Code shell escape), and submits without `asUser`, so Claude sees the voice-call frame instead of the user's own words.
- The daemon forwards with `send_to_claude` only within 30 s of the user's own transcribed speech, rejects `idle_hangup_min` above 120 and names the active profile when a call starts. The time gate narrows prompt injection from transcript text; it does not prove an instruction came from the user.

## voice-call v0.1.0 - 2026-11-01

### Added

- Mod `hooks/register.tsx`: registers each agterm Claude pane with the daemon, draws the **Voice call** side pane in the pinned session, forwards finished turns and typed prompts, and delivers `send_to_claude` through `$.prompt.submit` with replay, stale-pin and stale-session refusals.
- `scripts/voice-call` daemon and CLI: OpenAI GPT-Live with Responses delegation (`search_transcript`, `read_turn`, `session_overview`, `send_to_claude`), Realtime fallback on a missing key scope, HTTP over a unix socket, Keychain key import, `--explain`.
- agterm hotkeys: `⌥⌘V` pin, `⌥⌘.` stop speaking, `⌥⌘⇧V` hang up.
- `scripts/test-mod.sh` and `make test-mods`: run a mod's native suite with `claude plugin test`.

## idea-config v0.1.0 - 2026-10-24

### Added

- `idea-config` skill: read, diagnose and hand-edit a JetBrains `.idea/` directory for any IntelliJ-platform IDE, with a safety protocol for edits made while the IDE runs.
- References for the project model (modules, `.iml` roots, `vcs.xml`, sharing rules), run configurations, debuggers (Xdebug, Delve, pydevd/debugpy, Node) and interpreters/SDKs, each citing a tiered source corpus.
- `scripts/idea-config.sh`: `--explain`, a read-only `doctor` (stale paths, unmapped nested git repos, dead mappings, duplicate entries, invalid XML, running IDE) and `backup`.

## peer-chat v0.7.2 - 2026-10-13

### Fixed

- `/peer-chat:build` shows once in the slash menu: the same-named command is gone, the skill carries its argument hint, user-only invocation and model.

## peer-chat-bg v0.1.2 - 2026-10-13

### Fixed

- `/peer-chat-bg:build` shows once in the slash menu: the same-named command is gone, the skill carries its argument hint, user-only invocation and model.

## peer-chat v0.7.1 - 2026-10-13

### Fixed

- Codex peers now default to embedded mode with `--no-daemon`, even with custom launch arguments.
- Shared local daemon mode requires `codex_mode: "daemon"` or `PEER_CHAT_CODEX_MODE=daemon`.

## unslop-kit v0.12.0 - 2026-10-12

### Changed

- `human-brief` opens with the conclusion, then a decision block of five labeled lines: Decided, Why it matters,
  Need from you (`@person` and a verb-first ask), By (the date and what happens with no reply) and Risk if wrong.
  An FYI stops at "Need from you: nothing, FYI"; the facts follow under their own label line.
- `cto-brief` grows from three bullets to five with the same labels, at most 12 words each after the label; an FYI
  stays at three. Slot 5 must name a different cost than slot 2.
- `unslop-formatting` § Scope no longer counts cto-brief's bullets.

## unslop-kit v0.11.1 - 2026-10-12

### Changed

- `cto-brief` carries the link rule itself in its own § Links (same table and accounting as `human-brief`, budget 12
  words) instead of pointing at `human-brief`, so it runs with no other brief loaded.

## unslop-kit v0.11.0 - 2026-10-12

### Changed

- `human-brief` links every noun the reader may open, several per bullet, and adds the links nobody asked for: a
  record the reader will check or edit gets a deep link to the admin page and tab where they act. New § Links holds
  the rule; a label counts toward the 15 words, its URL does not. The example shows two such unasked links.
- `cto-brief` drops its one-link cap and follows `human-brief` § Links; URLs cost no words.

## unslop-kit v0.10.0 - 2026-10-11

### Added

- `cto-brief` skill: `human-brief`'s place in the pipeline, for a decider instead of a colleague. Exactly three
  bullets of at most 12 words in fixed slots (what changed, why it matters with one number a decider weighs, the
  ask with a deadline or "Nothing needed, FYI."), at most one link, no proof block. On `human-brief`'s own example
  it cuts 44 words to 29.

### Changed

- `unslop-formatting` § Scope: a reply shaped by `cto-brief` takes passes 1 and 2 only and is its three bullets,
  ready to paste.

### Fixed

- The marketplace description still named `pstack:unslop` as pass 1 and required `pstack@cc-millz`, both stale
  since v0.8.0, and never mentioned `human-brief`.

## phpstorm v0.2.2 - 2026-10-10

### Changed

- `phpstorm-mcp` routes code search to `rg` / `rg --files` via Bash and keeps the IDE for inspections (on demand and in review), quick fixes, rename refactoring and project metadata. The tool map, the call-hierarchy section, the database section and the 2026.2 rename table are gone: the IDE's structural search lost to `rg` on every measured axis (no extra callers found, timeouts, silent empty results against unindexed worktrees).
- Inspections are no longer an after-every-edit step: run them before handing back a non-trivial PHP change, and verify worktree findings against the checkout they describe.
- Plugin, marketplace and README descriptions drop "code navigation" and "call hierarchy".

## peer-chat-bg v0.1.1 - 2026-10-07

### Fixed

- Cancelled receipts require `--evidence FILE` like failed ones, including cancellation of an unsent draft.

## peer-chat-bg v0.1.0 - 2026-10-07

- Add native background peer-chat and build workflows for Claude Code and Codex, without agterm.
- Share the question machinery and build contract with the pane plugin through deterministic, standalone packaging.
- Record transactional message reservations, real peer bindings, uncertain sends, dispositions and final-target QA receipts.
- Preserve host approval policies; document same-runtime native peers and the separate cross-runtime bridge requirement.

## peer-chat v0.7.0 - 2026-10-07

- Extract reusable question machinery and build protocol; keep agterm transport and installer compatible.
- Serialize legacy paste planning through delivery/recording and reject stale duplicate question IDs.
- Add the build skill to Codex packaging and validate generated-source drift.

## plan v0.3.0 - 2026-10-07

- Add Codex plugin packaging and a thin native researcher/proover orchestration adapter.
- Preserve the Claude research command, agent prompts and empirical proof verifier unchanged.


## peer-chat v0.6.4 - 2026-10-06

### Fixed

- `peer-chat.py` hands a send that carries `--slug` or `--queue` to `peer-chat-paste.py` with the same
  arguments. Before, it rejected `--slug`, and a `--queue` note to a busy Codex peer failed after five
  tries, because the one-line sender cannot type into a busy composer. `--prepare-message` still reserves
  the spool name itself and ignores both flags.
- `peer-chat-paste.py` takes `--queue` for a Codex peer. It reads the peer's screen again once the paste
  shows up and presses Tab only if the peer is still working; an idle peer, one that finished meanwhile, or
  an unreadable screen gets Return, so a note is never left sitting in the composer while the send reports
  success. The skill's `--queue` example now uses this script.

## peer-chat v0.6.3 - 2026-10-06

### Fixed

- The skill recovers stale session and window ids by inspecting the live split and verifying both
  conversations before retrying with explicit selectors. Ambiguous recipients still require the
  user to identify the split; recovery never restarts an agent or types through raw agterm calls.
- Failed multi-line sends restore their spool body, including target-resolution errors and
  unconfirmed pastes. Delivery-stage retries require screen inspection to prevent duplicates.

## merge-kit v0.2.1 - 2026-10-06

### Fixed

- `/merge-kit:resolve` and `/merge-kit:verify` are now model-invocable. Both shipped with
  `disable-model-invocation: true` from the command template, so a command or agent that hands its conflict to
  `/merge-kit:resolve` (a pull-request flow, a monorepo update) stopped on a Skill tool error instead of starting
  the walk. `resolve` still stops on every AMBIGUOUS hunk for a decision, and `verify` only reads.

## codex-delegation v0.1.3 - 2026-10-05

### Changed

- Name models by family in the rubric and docs (`sol`, `fable`, `opus`) instead of pinned versions.
- Run Codex work on `sol` and pass its full slug, `gpt-6.1-sol`: Codex has no family alias. Bulk work moves to
  `sol` at a lower effort, since the separate bulk model retires on 2026-10-14.
- Every Codex transport passes the model: the companion `task` shape, both `codex exec` fallbacks and the
  computer-use run. The fallbacks pass the effort too; before, they ran the user's config default.

## revmux-kit v0.1.3 - 2026-10-05

### Changed

- The `sol-panel` and `sol-final` rosters run `codex/gpt-6.1-sol:xhigh`, the current sol model; the docs name the
  family instead of the version.

## ralphex-revmux v0.1.4 - 2026-10-05

### Changed

- The config snippet pins `codex_model = gpt-6.1-sol`, the current sol model.

## codex-delegation v0.1.2 - 2026-10-02

### Changed

- Run Codex forwarding agents on the `opus` alias, including workflow fan-out instructions.
- Update the delegation rubric to Opus 5.5 and remove Sonnet from the model choices.

## plan v0.2.1 - 2026-10-02

### Changed

- Run the researcher and proover agents on the `opus` alias and update the agent table.

## ralphex-revmux v0.1.3 - 2026-10-02

### Changed

- Run the result reporter on the `opus` alias.

## peer-chat v0.6.2 - 2026-09-30

### Added

- `peer_turn` in every `peer-chat-spawn.sh` result: `working`, `idle` or `unknown`, read from the
  peer pane's screen (Claude Code's spinner or running-tool line, Codex's `Working (… esc to
  interrupt)`). An `already` on a working peer says on stderr that a send queues behind its current
  task and that `--restart` replaces it; nothing waits and nothing restarts by itself. agterm's tree
  has one status and one title per session, both last-writer, so the screen is the only per-pane
  signal.
- `peer-chat-paste.py --message-file <path>`: a value with a `/` is a path (an owned regular file,
  no symlink, at most 64 KiB), read verbatim and kept. It is the form for a body that quotes code
  or a bot comment, whose `$(...)`, `<(...)` and pipes a shell guard blocks inside a heredoc. A bare
  name keeps the spool contract. Every send also reads the peer's screen and warns once on stderr
  when the peer is mid-turn; the send proceeds.

## peer-chat v0.6.1 - 2026-09-29

### Fixed

- Codex peers connect explicitly to the shared local daemon, avoiding the automatic embedded-mode
  fallback caused by pane-context `-c` overrides. The launcher starts the daemon if needed and
  supplies the caller's working directory. Context remains scoped to each thread.
- Daemon startup failures follow the existing harness fallback. `peer_args: ["--no-daemon"]`
  retains embedded operation; profile and other local-only options require it.

## peer-chat v0.6.0 - 2026-09-29

### Added

- `/peer-chat:build`: implement an already-proposed design with the peer in the other pane. Pins
  the design to a file, cuts it into two lanes with disjoint files, written seam contracts and an
  integrator, waits for the peer's explicit acceptance before any lane edit, builds in parallel,
  reviews a frozen target, records every acceptance check, commits only under the project's policy.

### Changed

- Skill § Artifacts gains the one task-input exception: `/peer-chat:build` may persist the design,
  its acceptance checks and the lane agreement as `design.md` at the task path the command selects,
  the topic directory or a per-run scratch directory outside the repo. Reasoning still never goes
  to a file.

## peer-chat v0.5.2 - 2026-09-28

### Changed

- `peer-chat-paste.py` no longer refuses a body with a control character: a tab becomes one space,
  CR and every other control character but newline are dropped before the paste. A finding quoted
  verbatim from a bot comment (CRLF, tabs) now sends as it is. `peer-chat.py --stdin`, the one-line
  transport, keeps the vendored engine's refusal.


## video-reader v1.0.0 - 2026-09-22

### Changed

- Renamed from `short-video-reader`, and every name with it: the plugin and skill are `video-reader`,
  the script is `scripts/video-read.sh`, the environment variables are `VIDEO_READER_DIR` and
  `VIDEO_READER_WHISPER_MODEL`, the profile is `.video-reader.json`, the run marker is
  `.video-reader-run` holding `video-reader/run/v1`, and the default base is
  `${TMPDIR:-/tmp}/video-reader`. No alias keeps the old names.
- No limits by default. `--max-duration` and `--max-size` are opt-in, compared against the exact
  float duration and byte count, and exit 2 naming the flag; a URL's duration is checked from a
  `yt-dlp -J` preflight before any media downloads, a URL's size by yt-dlp and again on the merged
  file. yt-dlp's `--match-filter` is gone.
- Speech-to-text runs. When no caption track qualifies, the script runs `whisper-cli` itself and
  writes the canonical transcript; `--stt` forces it, `--no-stt` skips it. The language is
  `--stt-lang`, the profile, the metadata language with its region stripped, then `auto`.
- Captions are chosen from the metadata: manual original language > manual English > auto
  `<lang>-orig` > auto original > auto English > another manual track, with an English companion
  beside a non-English track. `transcript.txt` is the reading text, `transcript.srt` the
  untouched track; only auto captions get the rolling-duplicate collapse.
- Frames are pulled by input seek every max(2 s, ceil(duration / 120)), so cost follows the frame count.
  Scene cuts come from a full scan up to 1200 s (`--scene N` beyond it, `--no-scene` off), spread
  over the whole timeline instead of the first 60 cuts.
- Contact sheets are built from a numerically ordered list, with `sheets/index.tsv` mapping every
  cell to its timestamp, since common ffmpeg builds ship without `drawtext`.
- Every yt-dlp call adds `--ignore-config --no-geo-bypass` to the cookie flags, so a user's
  yt-dlp config cannot inject credentials, a proxy or another output path.
- A re-run of a slug drops the artifacts this tool wrote before acquiring again.
- `--no-audio` is replaced by `--no-stt`; `--audio-only` and `--no-scene` are new. `--video-only`
  now turns speech-to-text off for any input, and `--video-only --stt` is exit 2.

### Added

- `--window <run-dir> <from> <to> [step]`: dense frames and sheets for one stretch of an acquired
  video, no second download. Times are seconds or `[hh:]mm:ss`.
- `chapters.tsv` and `report.json` `.chapters`, `.transcript` and `.frames.scene` blocks.
- A playlist, a live stream and a scheduled premiere are refused with exit 2 before any download.

### Fixed

- ffmpeg 9.0.1 rejects `-vsync` (deprecated since 5.1) with "Unrecognized option 'vsync'": the frame
  passes failed and the run still exited 0 with zero frames. The script no longer passes `-vsync`, and a video stream that yields no
  frame, or a sheet the index names that was not written, is exit 1 naming `logs/ffmpeg.log`.
- A profile value that is not a positive number (`interval: 0` looped forever) is exit 2.

## peer-chat v0.5.1 - 2026-09-27

### Added

- `peer-chat-spawn.sh` falls back to the other harness when the requested peer cannot start:
  executable not on `PATH`, no appearance within `start_timeout`, or the other pane already running
  that harness. Default `claude:fable` for a Codex request and `codex` (gpt-6-astra) for a Claude
  request; `--fallback <harness[:model]>`, `PEER_CHAT_PEER_FALLBACK` and `peer_fallback` in
  `.peer-chat.json` change it, `--no-fallback` turns it off. The JSON result carries `fallback_from`,
  stderr names the reason, and the fallback never falls back again. A busy unknown program, an
  agterm error or a config error still fail as before.
- Skill § Bringing a peer in tells the agent to report which peer it got.

## peer-chat v0.5.0 - 2026-09-22

### Changed

- Peers are equal and interchangeable. One `skills/peer-chat/SKILL.md` serves Claude Code and Codex
  alike; `codex/SKILL.md` is gone, and the Codex manifest now exports the shared body. A pair can be
  Claude + Codex, two Claudes or two Codexes, each on any model.
- A participant is a pane slot. `peer-chat.py` is now a local adapter over the vendored engine,
  which moved to `scripts/vendor/peer-chat.py` byte for byte: it addresses the other pane with
  `--to peer` (the default), picks the recipient's composer protocol from the harness running
  there, and labels the sender `Chat from <PEER_CHAT_NAME or harness (pane)>:`. `--to claude|codex`
  still works when exactly one pane runs that harness.
- Ask ids name the asker's pane (`#left-004`). Existing ledgers keep their `#claude-NNN` /
  `#codex-NNN` ids, read as asked by the left / right pane, and new ids continue their numbering.
- No fixed roles: the skill's "Organizing the work" replaces the sole-writer default. Peers agree
  who owns which files or worktree, disjoint owners are fine, and overlapping writes need an
  explicit release and acceptance.
- The installer copies the adapter, the engine (`peer-chat-engine.py`) and the paste sender onto
  PATH, writes `--to peer` approval rules, and retires the standalone
  `~/.codex/skills/peer-chat/SKILL.md` it wrote before once Codex has the plugin installed.
- `UPSTREAM.md` pins the sha256 of both verbatim files, and `tests/test-peer-chat-upstream.bats`
  checks the pins.

## statusline v0.2.1 - 2026-09-22

### Fixed

- The effort label shows the live session level. Claude Code sends it on stdin as `effort.level`; the script read
  an `.effortLevel` key that stdin never carries, so it always fell back to the top-level `effortLevel` in
  settings.json. `/model` saves a per-model level under `modelSettings`, which left the label on a stale top-level
  value (`High` while the session ran `xhigh`).
- `tests/test-statusline-effort.bats` covers the stdin level, the settings fallback, and no effort at all.

## peer-chat v0.4.5 - 2026-09-18

### Fixed

- Claude and Codex can exchange implementation/review roles by explicit peer agreement without
  requiring the user to reassign them in each pane. The outgoing writer stops and releases the
  worktree, the incoming writer accepts, and the handoff persists across interruptions. One writer
  at a time and the user's task/approval boundaries remain in force.
- Both skill bodies share the same handoff contract; installer tests guard against restoring the
  user-only reassignment requirement.

## Codex manifests for every skill-bearing plugin - 2026-09-17

### Added

- `.codex-plugin/plugin.json` and a `.agents/plugins/marketplace.json` entry for codex-delegation 0.1.1,
  gws-workspace 0.1.1, peer-chat 0.4.4, phpstorm 0.2.1, ralphex-revmux 0.1.2, revmux-kit 0.1.2,
  short-video-reader 0.1.1 and toolsmith 0.1.1 (patch bumps, no content change), so `codex plugin add <name>@cc-millz`
  installs their skills into Codex the way essentials and unslop-kit already do. agterm-lanes, merge-kit, plan,
  security-audit and statusline ship only commands, agents or hooks, which a Codex manifest cannot carry, so they
  stay Claude-only.

## unslop-kit v0.9.0 - 2026-09-17

### Added

- `human-brief` skill: the shape of a send to a human colleague. A 1-2 line headline, at most 8 flat facts of at
  most 15 words with at most one link each, and every path, method name, query, timing, caveat or hedge moved into
  an optional "How to verify" block after the facts or into the ticket. Sits after the cut and before the reword;
  a project outbound skill loads it as its shape step. Born from two sends the same day that shipped 2000+ chars
  of proof to a colleague who wanted eight lines.
- Codex manifest (`.codex-plugin/plugin.json`) and a marketplace entry, so `codex plugin add unslop-kit@cc-millz`
  installs the same three skills into Codex.

## essentials v0.8.0 - 2026-09-14

### Added

- `qsv` skill: dathere's qsv CLI (23.x) as the CSV toolkit beside q-sql. Names the Homebrew build's
  missing Polars commands (no sqlp/joinp/pivotp, SQL stays with q), the sniff/stats/frequency workflow,
  a command matrix (select, search, sort, dedup, join, safenames, luau, schema, validate, to, excel),
  input rules (delimiter by extension, ragged rows fail, space-aligned output is not CSV) and the side
  files stats/index/schema leave beside the data. Every row probed on qsv 23.0.1 and reviewed by Codex.
- `q-sql`: the closing section now points SQL-free CSV work at `essentials:qsv`.

## essentials v0.7.2 - 2026-09-14

### Added

- Codex manifests: `.agents/plugins/marketplace.json` at the repo root and
  `plugins/essentials/.codex-plugin/plugin.json`, so `codex plugin marketplace add Millon15/cc-millz`
  followed by `codex plugin add essentials@cc-millz` installs the same skills into Codex.

## essentials v0.7.1 - 2026-09-14

### Fixed

- `q-sql`: `-H` on a headerless input consumes the first data row when its values pass as names,
  and a headerless glob works without `-H`; both rows now say so instead of claiming an error.

## essentials v0.7.0 - 2026-09-14

### Added

- `q-sql` skill: harelba's `q` CLI (3.x) for SQL over CSV/TSV/delimited files, command output and
  sqlite files. Covers the flags its defaults get wrong (space delimiter, no header, lossy type
  detection), `-A` when the schema is unknown, the stdin table `-`, joins across files, `.qsql` cache
  side-files, `-S` saving inputs without running the SELECT, strict-mode width checks, and when DuckDB or
  qsv is the better tool. Every claim probed on q 3.1.6 and cross-checked by Codex, not copied from the README.

## peer-chat v0.4.3 - 2026-09-13

### Changed

- Comment out the paste wrapper's composer-occupancy guards before paste and after
  submit for both Claude and Codex. Grey suggestions, existing drafts, IDE labels,
  and cursor state no longer block this transport. Keep the guard code for reference.
- Success now means the paste was observed and the submit key sent; composer clearing
  is not checked. Existing drafts are not erased. Target, body, ledger, and paste
  confirmation checks remain active.
- Cover both targets with 32 combinations of initial composer contents and post-submit
  occupancy, including the reported free-form suggestion and unavailable cursor data.

## peer-chat v0.4.2 - 2026-09-13

### Fixed

- Separate Claude's `⧉ In <filename>` IDE context from editable composer text and
  account for its cursor offset throughout delivery. Switching active files no
  longer blocks an empty composer; draft text after the label still blocks it.

## peer-chat v0.4.1 - 2026-09-11

### Fixed

- `peer-chat-spawn.sh --restart` typed `/quit` and its Return in one burst; Codex's slash-command
  popup swallowed the Return and the composer kept `/quit` unsubmitted (two live failures on
  2026-09-10). The text and the Return are now two keystroke batches with a settle between
  (`PEER_CHAT_QUIT_SETTLE`, default 3s), and a `/quit` already sitting in the composer gets only the
  Return.
- `peer-chat-install.sh` stamps the installed version in `~/.codex/skills/peer-chat/.version` and a
  copy from an older plugin never overwrites a newer install: `--check` reports ok and the install
  changes nothing. A Claude session still holding the 0.3.0 skill in context had "refreshed" the
  0.4.0 files back to 0.3.0 on its preflight (2026-09-10 22:31).

## peer-chat v0.4.0 - 2026-09-10

The first long run (a devbox spec and its Phase A, 2026-09-09) was audited against both transcripts:
a "fixed" that never re-ran the peer's fixture, a question the sender's own search could have
answered, a 29-minute silence on an open ask, a dropped ask, a silent reversal, zero pushback on
claims neither side had checked, and reasoning written to `.txt` files because the message cap
did not fit it. Every change below is keyed to one of those.

### Changed

- Message shape, both skills: the 50-character and 20-line caps are gone. A message is as long as
  the thought needs, one segment per line; `peer-chat-paste.py` wraps prose at `PEER_CHAT_WRAP`
  columns (default 50) on a word boundary and leaves a token with no spaces whole. "One claim per
  message" becomes "one thread per message", the steps of the reasoning included.
- Artifacts, both skills: prose never goes to a file. `tmp/peer-chat/<slug>/` holds scripts,
  outputs, queries, pages, fixtures and diffs only; a `.md` or `.txt` of reasoning there is a
  violation the peer names. The "markdown file when reasoning does not fit a line" clause is gone.
- Proofs, both skills: a runtime claim that either agent disputes goes through `/plan:research` or
  `plan-research.sh`; an undisputed measurement stays a hand script. "Fixed" is claimed only by
  quoting the re-run of the peer's own proof (`plan-research.sh --verify`), otherwise
  `🎯 unproven: fix applied, fixture not re-run`.
- Manners, both skills: a reversal is named before the new claim (`🎯 I said X; Y is right because
  Z`); a peer's claim is accepted only as `accepted: "<their words>"; checked <path:line>`; one tool
  call of your own before any `❓` about the code.

### Added

- The ask ledger in `peer-chat-paste.py`: `--slug <topic>` (or `PEER_CHAT_SLUG`) stamps every `❓`
  with a script-issued, topic-scoped id (`#claude-004`) and records it in
  `tmp/peer-chat/<topic>/asks.tsv` after delivery is confirmed. The peer's next send must carry
  `#id answered`, `#id deferred(<when>)` or `#id declined(<why>)` for each new ask or the send is
  refused before anything is written, the questions listed; a `--message-file` send that is
  refused gets its spool file restored. `deferred` keeps the ask open and, after
  `PEER_CHAT_DEFER_MINUTES` (default 20), the deferrer's next send opens with `overdue: #id`.
  Delivery and disposition are separate columns. Without `--slug` the script warns and tracks
  nothing.
- `peer-chat-paste.py` warns on a `❓` with no `🔎` anywhere in the message, naming the rule.
- The send report gains `asks` (ids issued) and `disposed` (ids answered, deferred or declined).

## peer-chat v0.3.0 - 2026-09-09

### Added

- `scripts/peer-chat-paste.py` — the multi-line send. The vendored transport types keystrokes and a
  typed newline submits, so every message became one line; in a thin split pane that is a wall the
  user cannot follow. The paste sender loads `peer-chat.py` as a module for the same target and
  composer checks, refuses a composer that is not empty, puts the body in through a bracketed
  paste (`agtermctl session paste`, the clipboard saved and restored around it), confirms the last
  line is visible, sends the submit key and confirms the composer cleared. `--message-file` is the
  transport's own spool contract, so the Codex side keeps `--prepare-message`.
- Message shape, both skills: one segment per line, a blank line between segments, lines under 50
  characters, the whole under 20 lines; `peer-chat.py` is kept for one-line notes and `--queue`.
- The installer copies the paste sender onto PATH and appends its one approval rule for Codex;
  `--check` reports both.

## plan v0.2.0 - 2026-09-10

### Added

- The proof contract. Every artifact prints `PROOF <case>: <got>` lines and the proover writes
  `tmp/a/<slug>/<n>-proof.json` beside it: the run line, the artifact and raw output paths, the
  tree sha, and each case with `expect` (what the requirement demands) and `got`. The honesty gate
  gains a fifth question; a proof without a contract is INCONCLUSIVE. An `expect` is never edited
  in place: a change is a reviewed revision (`case`, `old_expect`, `new_expect`, `requirement`,
  `reviewer`) appended to `revisions`, and unresolved intent goes to the user.
- `plan-research.sh --slug <slug> --verify <n>` re-runs one proof against its contract: exit 0 when
  every case matches, 1 on a regression with the cases listed, 2 when the artifact fails to run,
  3 with no usable contract (missing, no cases, no run line, or a revision missing a field). Every
  run is appended to `<n>-proof.runs.tsv` with the tree sha and the contract's sha256, and the
  verify output lands in `<n>-proof.verify.out`. The `peer-chat` skills quote that exit line for a
  "fixed" claim.

## plan v0.1.1 - 2026-09-09

### Fixed

- `plan-research.sh` no longer glob-expands a `claude_args` allow-list entry such as `Bash(docker:*)`
  against the working directory before handing it to claude.

## plan v0.1.0 - 2026-09-09

### Added

- `plan` — `/plan:research` and its two subagents, extracted from a private monorepo and made neutral:
  `answer-researcher` (Sonnet, read-only, facts with `file:line` cites and suggested hypotheses) and
  `answer-proover` (Sonnet, runnable artifacts under `tmp/a/<slug>/` that try to DISPROVE each claim,
  honesty gate, raw output kept as `<n>-proof.out`). The command is model-invocable, so a skill such as
  peer-chat can fire it on a contested claim. Project facts (skills to load, container, test-runner
  and read-only DB command shapes, knowledge indexes) come from a committed `.plan.json`.
- `scripts/plan-research.sh` — the same pipeline headless (`claude -p "/plan:research slug=<slug> …"`
  with every MCP server off), so a peer agent or a CI job can ask for a proof and read
  `tmp/a/<slug>/answer.md`. Permissions stay Claude's: the default is `--permission-mode acceptEdits`,
  a project widens it through `claude_args`. `--explain` under the marketplace contract; `--install`
  writes a launcher onto `PATH` that resolves the newest plugin copy; `--check` is the preflight. No
  Codex approval rule is written; that decision is the user's.

## peer-chat v0.2.0 - 2026-09-09

### Added

- Message shape, both skills: one line the user can follow in the pane, as an emoji ledger
  (`🎯` claim, `🔎` evidence, `📎` artifact with how to run it and what it showed, `❓` the one
  question, `🏁` closing), under 700 characters, one claim per message, no "round n of m" staging.
- Artifacts, both skills: code, data and pages go to `tmp/peer-chat/<slug>/` under the repo root as
  `NN-<agent>-<what>.<ext>`; a markdown file only when reasoning does not fit a line, and the chat line
  still carries the claim. The artifact dirs (`tmp/peer-chat/`, `tmp/a/`) are outside the sole-writer
  rule.
- Proofs, both skills: a contested claim about runtime behaviour gets a proof before the next send —
  Claude through `/plan:research` (plugin `plan@cc-millz`), Codex through `plan-research.sh` or a
  script of its own; an unproved claim goes out marked `🎯 unproven:`.
- `peer-chat-spawn.sh --restart` — quits the Codex already in the right pane with one `/quit` line and
  starts a fresh one, for a Codex that predates a skill update; reports `{"state":"restarted"}`, exit 1
  with a read-back hint when Codex ignores the quit.

### Fixed

- The spawn suite's missing-tool test no longer passes by accident when a real `peer-chat.py` sits in
  `~/.local/bin`.

## peer-chat v0.1.0 - 2026-09-08

### Added

- `peer-chat` — umputun's agterm `two-agent-chat` cookbook recipe as a plugin: `peer-chat.py` and its
  135-test unittest suite vendored byte for byte from `umputun/agterm@14858ea` (MIT), the Claude-side
  skill edited, the Codex-side skill shipped under `codex/` for the installer to place.
- `scripts/peer-chat-spawn.sh` — the one departure from upstream, which leaves starting Codex to the
  human. Opens the split when it is missing, waits for a shell prompt to draw, types the single codex
  launch line with this pane's session id injected through `shell_environment_policy`, and waits until
  `tree --json` reports codex as the right pane's foreground. Refuses a busy right pane, a Claude that
  is not the main pane's foreground, and anything outside agterm; `--explain` prints `codex_args`,
  `codex_command`, `claude_command` and `start_timeout` with their sources (env, a committed
  `.peer-chat.json`, or default) under the marketplace's `--explain` contract.
- `scripts/peer-chat-install.sh` — copies `peer-chat.py` onto `PATH` (a copy, since a symlink into the
  plugin cache dies on the next version bump), installs the Codex skill into `~/.codex/skills/peer-chat/`
  and appends the two `prefix_rule` approval lines to `~/.codex/rules/default.rules` once; `--check`
  is the skill's preflight.
- The skill's description gains an autonomous branch: fire on your own when a design has two
  defensible options, a root cause has not been disproved, a diff ships unreviewed, or an investigation's
  reading can be split — and say so in one line before the first send.
- `scripts/sync-upstream.sh` re-vendors the verbatim files and stages upstream's two skill files for a
  hand merge; `UPSTREAM.md` pins the commit.
- Tests: `tests/test-peer-chat-spawn.bats` drives the spawn against a stubbed `agtermctl` state machine
  and asserts what is typed and, for a pane already running codex, what is not; `test-peer-chat-install.bats`
  proves idempotence against a temp `CODEX_HOME`; `test-peer-chat-upstream.bats` runs the vendored suite.

## unslop-kit v0.8.0 - 2026-09-08

### Added

- `unslop-kit:unslop` — poteto's unslop body vendored byte for byte under a model-facing frontmatter
  (MIT, Lauren Tan). Upstream cursor/plugins PR #300 (2026-09-01, `73f8be4`) set
  `disable-model-invocation: true` on `pstack:unslop`, which drops it from the model's skill list and
  makes the Skill tool answer "cannot be used with Skill tool due to disable-model-invocation". The
  kit's pass 1 needs the 31 patterns reachable by the model and by other skills, so it ships its own
  copy. Vendored from pstack `71ed0d1076fe`; rule ids 3-33 unchanged.
- `scripts/sync-unslop.sh` — re-vendors the skill from the installed `pstack@cc-millz` (path from
  `installed_plugins.json`, `CLAUDE_CONFIG_DIR`-aware) or from a path argument, and writes a provenance
  line with the upstream sha and date. `--check` exits 1 on drift, 2 when no source is found.
- `tests/test-unslop-kit-sync.bats` covers the render, the provenance line, `--check` and the no-source
  exit.

### Changed

- The SessionStart hook and `unslop-formatting` name `Skill(skill="unslop-kit:unslop")` for pass 1.
  The pstack install check and the "fallback while pstack is installed is a violation" wording are
  gone: the pass-1 skill always ships with the kit, so only the writing-style call stays gated.
- `unslop-formatting` no longer scopes pstack's "Adding soul" step: upstream `e8d856f` (2026-09-07)
  removed that step, so the paragraph overrode nothing.
- `pstack@cc-millz` is no longer a runtime requirement of unslop-kit; it is needed only to re-run the
  sync script.

## merge-kit v0.2.0 - 2026-09-04

### Added

- `/merge-kit:resolve <repo>` — a bare repo alias with no mode word now adopts whatever operation is
  already stopped in that repository. The strategy, SOURCE and TARGET are read from `.git/MERGE_HEAD`
  or from `.git/rebase-merge/{head-name,onto}`, the same files `merge-forensics.sh --in-progress`
  reads, so the walk and the audit agree on the three references by construction. The form was
  already what a caller mid-rebase reached for; it was not in the input table, so everything below it
  ran on inference.

### Fixed

- The rebase lane was one sentence, and every phase after it was written for a merge. It is now a
  loop that is spelled out: per stopped step, Phase 3.5, the walk, Phase 5.5, then
  `rebase --continue`. Phase 5 is explicitly outside that loop and runs once, after the last step
  lands, because a branch mid-rebase carries a half-replayed history whose failures say nothing about
  the result and whose greens prove nothing either.
- Phase 5.5 could not run at all where it mattered. `--in-progress` reads the rebase state directory
  and the final `rebase --continue` deletes it, so an audit deferred to the end of the rebase exits 2
  — correctly, since a rebase leaves no merge commit for the finished form to audit either. The phase
  now says to run it before every `--continue`, and names the only honest recovery when the state is
  already gone: a hand read of `git diff {TARGET}..HEAD` for deletions of lines the target owns.
- Phase 2 told the run to confirm the current branch is SOURCE, which a stopped rebase can never
  satisfy: HEAD is detached by design and SOURCE lives in `rebase-merge/head-name`. The phase is now
  skipped outright for an adopted or stopped operation, where fetching and pulling are a way to lose
  the state rather than a preparation for it.
- Phase 6 assumed a `MERGE_MSG` that a rebase never writes. Steps 1 to 4 are now marked merge-only,
  since each rebase step was already committed by its own `--continue`, and the no-push rule covers
  the adopted mode alongside LOCAL.

## unslop-kit v0.7.1 - 2026-08-24

### Fixed

- The receipt ledger printed two grey bars. The skill named the ledger by the glyph the TUI paints
  for a blockquote, "a `▎` blockquote ledger", in the pass-3 recipe, in the CLI rendering table and
  in the send-check, so replies typed `> ▎ fact` and the terminal drew its own bar beside the
  literal one. All three mentions now say what to type: one plain `>` and a space per line, no bar
  glyph inside the quote, no nested `> >`. A new send-check line catches both shapes and keeps `▌`
  legal inside a bar visual.

## gws-workspace v0.1.0 - 2026-08-21

### Added

- New plugin. One skill and six references drive Google Workspace through the `gws` CLI instead of
  a Workspace MCP server: the `<service> <resource> <method>` call shape, the shared flag set, and
  per-service tables for Docs, Sheets, Slides, Tasks and Drive, plus the `+read` / `+write` /
  `+append` / `+upload` helpers and the `gws schema` discovery commands that answer a method's
  required params without a web search. Extracted from a private monorepo.
- The Google Docs comment finding travels intact, because it is the part that costs an afternoon to
  rediscover: `gws drive comments create` posts an **unanchored** card whatever anchor you supply.
  Drive echoes the anchor back and Docs then renders the comment as "Original content deleted" —
  for a Docs-API `createNamedRange` id and for the documented JSON region alike — so a highlighted
  inline comment is a browser-UI path only, and `anchor != null` on a listed comment proves nothing
  about how it was created. The reference carries the working recipe for both paths, the focus traps
  that put your text into the document body instead of the comment box, and the export-and-`diff`
  check that proves the body came out untouched.
- Authentication is a three-command ladder rather than a link. The private version pointed at an
  internal auth guide that is not coming along, so the skill now names `gws auth setup` — the CLI's
  own help describes it as configuring the GCP project and OAuth client, and it shells out to
  `gcloud` — beside the `gws auth login` and `gws auth status` it already carried. A fresh machine
  is covered end to end by the shipped body.
- Nothing is written beside tracked source. The five scratch paths that were repo-relative — a
  downloaded `.pptx`, the long-comment helper, the stray zero-byte `download.html` that
  `comments delete` drops into the current directory, and the before/after export the verify step
  diffs — now resolve through `${TMPDIR:-/tmp}`, so an export lands somewhere every user can write.
- The safety rules are unchanged and are the reason this is safe to publish: confirm with the user
  before any write or delete, rehearse destructive operations with `--dry-run`, never print secrets.
- The plugin ships **no command and no script**, so it claims no `/name` and adds nothing to PATH.
  The one executable involved is the third-party `gws` binary from the `@googleworkspace/cli` npm
  package, named in the README as a hard requirement with no fallback and never installed for you.
- `tests/test-gws-workspace-body.bats` holds the shipped bodies to all of that — the three auth
  commands, the anchored-comment finding, the safety rules, the six references and the links into
  them, the empty `dependencies`, the absence of any command or executable, and the absence of any
  origin-project path literal, absolute home path or repo-relative scratch dir. There is no entry
  script to drive and the one binary belongs to somebody else, so the suite is a static grep paired
  with a captured smoke log of the real CLI, exactly as `security-audit` was.

## short-video-reader v0.1.0 - 2026-08-21

### Added

- New plugin. One skill and one script read ONE short video end-to-end from local artifacts and
  report what is *visible*, never what is guessed: acquisition from a URL or a local file with its
  provenance, an `ffprobe` stream inventory, scene-cut and interval frames collected into contact
  sheets, the captions the source already carried, `--zoom` close-ups, and a transcript only when a
  free offline speech-to-text route already exists on the machine. Nothing authenticates, nothing is
  installed for you, and nothing leaves the machine. Extracted from a private monorepo.
- `scripts/short-video-read.sh --explain` resolves the scratch base through three rungs and reports
  which one answered: the `SHORT_VIDEO_DIR` environment variable (`detected:env`), a `workdir` in a
  committed `.short-video-reader.json` found by walking up to `$HOME` or `/` (`profile`), then a
  `short-video-reader` subdirectory of the OS temp dir (`default`) — a directory, never an error,
  because a user with no project is not a usage mistake. The environment leads so a committed
  profile stays overridable for one run without editing a committed file, and a relative value
  anchors to the profile's own directory rather than to the current one, so one profile answers with
  one path from every directory. `--probe` stays as the human twin, printing from the same detection
  pass, and the resolved base feeds `BASE_DIR`, the delete guard, `--zoom`'s path printing, the model
  cache and `report.json` alike.
- The `--remove-tmp` guard is an ownership proof, not a path prefix. A directory is deleted only when
  it carries `.short-video-reader-run` holding `short-video-reader/run/v1` — written the moment this
  tool created it, so a run killed halfway is still recognisably its own — *and* lies under the base
  the run resolved. A `report.json` proves nothing (several test reporters write one), a pre-existing
  directory without the marker is refused rather than adopted, and a base resolving to `/`, to
  `$HOME` or to a directory carrying a `.git` entry is rejected with the offending rung named.
- `ffmpeg`, `ffprobe` and `jq` are hard requirements, `yt-dlp` is hard for URL input only, and each
  missing one exits 3 with the line that installs it. whisper stays soft: with no local route the
  audio is reported `not_analyzed` with the reason and the read continues on frames and captions.
- Three suites cover it: `tests/test-short-video-workdir.bats` drives every rung and asserts the
  resolved absolute path, not only the source word; `tests/test-short-video-guard.bats` covers the
  marker, the refusals and the base sanity check; `tests/test-short-video-explain.bats` holds the
  shipped skill body to the toolchain it declares and drives the exit-3 paths against a `PATH`
  carrying the stub directory alone. Fixture trees are BUILT at setup under a redirected `HOME`, so
  no case depends on a directory git cannot carry.
- Publication fixed one bug the suites could not see: `--trim-filenames 80` trims the whole expanded
  output path rather than the file name, so on the OS-temp rung — a macOS `$TMPDIR` is around fifty
  characters before the plugin's own subdirectory — yt-dlp wrote a real download to a sibling of the
  run directory and the reader reported "produced no media file" over a clip that had just
  downloaded fine. The bound now lives in the output template, `%(id).80B`, where it applies to the
  only unbounded part.

## phpstorm v0.2.0 - 2026-08-21

### Added

- `/phpstorm:setup-xdebug [service]` — get the debugger loop working end-to-end: diagnose every
  check, walk the fixes that need a human in the IDE, re-verify until green, then prove it with one
  real pause rather than a passing config. Extracted from a private monorepo.
- `scripts/xdebug-doctor.sh` owns the checks — IDE process and listening port, both force-break
  flags, and per service the container, the loaded extension, `client_host`, `client_port`,
  `PHP_IDE_CONFIG`, the server entry and the path mapping. Three unrelated misconfigurations produce
  the identical *"Debug session was finished without being paused"*; it prints which one is live,
  with the exact fix per failure, and its `docker exec` probes run with `XDEBUG_MODE=off` so it never
  hangs on the fault it is diagnosing.
- The service rows are read from a committed `.xdebug-doctor.json` at the consuming project's root:
  container, port, server name and path mapping per service, with nothing hard-coded. There is
  nothing honest to detect here, so an absent profile exits 2 naming the marker instead of printing
  a green verdict over zero checks. A service argument that matches no row is rejected the same way.
- `--explain` follows the repo-wide contract: `services` always `profile`, `start_cmd` and
  `workspace_file` `profile` or `default`. The command reads `start_cmd` from that same output
  rather than carrying a start command of its own, so the two can never disagree about how the
  project starts; `{service}` in it is substituted per service.
- `tests/test-phpstorm-xdebug-doctor.bats` drives the CLI over `tests/fixtures/phpstorm/` — a
  declared-`start_cmd` project, a defaults-only one, and a directory with no profile — with stub
  container and port executables on `PATH`, and greps the shipped command body for the two things a
  run cannot show: that every script reference carries `${CLAUDE_PLUGIN_ROOT}`, and that no start
  command is hard-coded anywhere in it.

## toolsmith v0.1.0 - 2026-08-21

### Added

- New plugin. Four commands for the lifecycle of an agent dev tool: `/toolsmith:create` authors a
  skill, command, subagent, rule, script or hook; `/toolsmith:check` reviews one read-only;
  `/toolsmith:retire` removes it from the single place that owns it; `/toolsmith:man` prints
  tldr-style help for anything installed, or answers a project question.
  Extracted from a private monorepo.
- `scripts/toolsmith.sh --explain` is the layout adapter every command and script calls first. Three
  layouts, each chosen by a POSITIVE marker — a rulesync config file, a plugin manifest, or any
  agent-config marker — and no fallback: an unmarked directory exits 2 naming every marker it looked
  for. Layout, root, the four layer directories, `generated_dirs`, `vendor_registry` and
  `staged_registry` are always detected, so a `layout` or path key placed in `.toolsmith.json` is
  deliberately ignored; the profile carries only `sync_cmd`, `docs_cmd`, `knowledge_skill` and
  `task_runner`, each reported as `profile`, `detected:<signal>` or `default`.
- `scripts/find-skill.sh` ranks five tiers — this project, the user's own skills, installed plugins,
  marketplace clones and the public ecosystem — and its `--exact` mode compares invocations rather
  than strings, so an owned `/name` or `<plugin>:<name>` reads as taken. The remote tier runs before
  the exact verdict, and an unreachable one is a note, never a silent "free".
- `scripts/validate-dev-tool.sh` lints a layer without ever blocking (always exit 0, findings in
  `additionalContext`), with `--audit` and `--retire` modes behind the other two commands.
  `scripts/vendor-skill.sh` copies a public skill into the layout's own skills directory, records
  provenance in the layout's own record file, and refuses a name an enabled plugin stages.
- Both moved skills, `toolsmith:skill-discovery` and `toolsmith:dev-tool-authoring`, were rewritten
  against the adapter: a three-row layout table replaces the origin project's directories, the sync
  step is read from `values.sync_cmd` and reported as "none" when the project declares none, and the
  authoring scaffolds are split into one `.tmpl` set per layout.
- Companion skills are soft. The Phase 3 design dialogue uses a grilling skill when the session has
  one and asks the same five questions inline when it does not; the Phase 4 authoring standard uses a
  companion authoring skill when present and applies an eight-line checklist otherwise. The plugin's
  `dependencies` field is empty on purpose.
- Eight suites cover it: `tests/test-toolsmith-layout.bats`, `-exact`, `-skills`, plus
  `-create` (the shipped body, the soft-dependency fallbacks item by item, and each fixture layout
  driven to the template set it selects), `-find-skill` (the tiers, the offline default, and the
  ranking asserted against a committed truth table), `-man`, `-validate` (including the inversion
  where one path is a generated mirror in one layout and the authoring source in another),
  `-vendor` (offline, against a local fixture repo) and the `bun test` unit suite
  `tests/test-toolsmith-find-skill.test.ts`.

## merge-kit v0.1.0 - 2026-08-21

### Added

- New plugin. `/merge-kit:resolve` walks the conflicts of a merge or a rebase — TRIVIAL and OBVIOUS
  hunks auto-resolved against a stated fact, AMBIGUOUS ones walked one at a time — and
  `/merge-kit:verify` audits any merge, rebase or squash for work that landed on the target after
  the fork point and did not survive. Extracted from a private monorepo.
- `scripts/merge-kit.sh --explain` resolves the repo map (a committed `.merge-kit.json`, else the
  `origin` remotes of the working directory and one level of subdirectories), the test command
  (profile override, then a Makefile `test` target, then a package manager script with the runner
  read off the lockfile, then a language default) and the work directory, each with its own source
  word. The forge is never a profile field: it is read from each repo's own `origin` URL and always
  reported as `detected:origin-url`, so a repo that moves between hosts is right on the next run.
- `scripts/merge-forensics.sh` compares FORK, PRE and POST rather than the merge's own diff, so a
  change dropped without a conflict is visible. `--in-progress` autodetects a stopped merge from
  `MERGE_HEAD` and a stopped rebase from its state directory, reading POST from the index and
  worktree; a one-parent squash without `--fork` or `--source` exits 2 rather than fabricating a
  fork point. `--repo` is mandatory and every git call goes through it.
- The commands are profile-driven end to end: the repository comes from `values.repos`, the
  pull-request fetch branches on `values.forge` (`gh`, `bbkt`, `glab`, or asking when the host has
  no known CLI), the suite comes from `values.test_command` with its rung reported beside it, and
  both forensic phases of the resolve flow call `merge-forensics.sh --in-progress` — once before
  the walk, once before the commit. The worked example and the tier examples name no language.
- `tests/test-merge-kit-profile.bats` (profile precedence, every detection rung, the honest
  degrade, the ignored `forge` key, the origin-URL truth table), `tests/test-merge-kit-forensics.bats`
  (all four modes against generated fixtures) and `tests/test-merge-kit-commands.bats` (the shipped
  bodies, plus a driven check that the test command per fixture repo and the CLI per origin URL are
  what those bodies read off the JSON).

## security-audit v0.1.0 - 2026-08-21

### Added

- New plugin. `/security-audit:audit <target>` runs a pre-adoption audit of a repository, package,
  MCP server or raw script: 21 target types, nine phases applied per type, a terminal verdict under
  40 lines, a full report file with `file:line` evidence, and a final install/no-install banner.
  Extracted from a private monorepo.
- Every external tool is optional and every fallback is named in the body. Semgrep runs when
  `command -v semgrep` succeeds, otherwise an `rg` pattern pass covers the same sink list; an IDE
  search surface is used when the editor's MCP tools are in the session, ripgrep otherwise. A
  missing tool downgrades the evidence and is recorded in the report header — it never skips a phase.
- The report directory is configurable through `SECURITY_AUDIT_REPORT_DIR` and defaults to
  `${TMPDIR:-/tmp}/security-audits`, so nothing is written into an audited repo by default.
- `tests/test-security-audit-command.bats` asserts the shipped body statically — both fallbacks
  named, the cross-language sink vocabulary intact (PHP's `curl_exec` and Guzzle beside `axios`,
  `pickle`, `InsecureSkipVerify` and `reqwest`), the report directory configurable, and the command
  basename unique across every plugin.

## unslop-kit v0.6.2 - 2026-08-20

### Changed

- `unslop-formatting` names no specific project any more. The three sentences that pointed at one
  company's outbound skill now say that a project's outbound skill owns the layout of a send and
  may set its own precedence; layout > writing-style > unslop stays the ranking used here.

## unslop-kit v0.6.1 - 2026-08-20

### Fixed

- Rule 4 and the rendering table claimed a mermaid fence renders as a diagram in the Claude Code
  TUI ("user-verified 2026-08-20"). It does not: the TUI prints the source, and the reader got bare
  mermaid code under every caption. Chat visuals are now hand-drawn ASCII only. New "Drawing the
  visual" section maps content to shape (branch rail, state rail, sequence rail, box map, bar,
  edge list by layer) with two drawn examples; the mermaid row says Artifacts and HTML pages only;
  the send-check counts mermaid fences, must be 0. Hook directive, README row, plugin and
  marketplace descriptions follow.
- Converter route tested and rejected: `mermaid-ascii` 1.0.0 (npm) keeps the `A[...]` label syntax
  and repeats each node per edge; `beautiful-mermaid` 1.1.3 ships no CLI.

## unslop-kit v0.6.0 - 2026-08-20

### Changed

- Pass 3 body becomes figure-paragraphs: one emoji bold claim line, at most two prose sentences,
  at most one small numeric table, at least one italic caption above an ASCII (map/sequence/bar)
  or mermaid (state/flow/sequence) visual, a 2-7 line blockquote receipt ledger, `---` between
  paragraphs, nested lists banned outright. The CLI-rendering table gains a mermaid row and `---`
  is rehabilitated as the paragraph separator (the mermaid claim is reverted in 0.6.1). Hook
  directive, plugin description and README follow the same grammar.

## unslop-kit v0.5.2 - 2026-08-20

### Changed

- Tables must stay small and numeric: cells hold numbers, counts, identifiers, a few words at
  most. A wide table with sentence-length cells is worse than the prose it replaced, so shrink it
  or fall back to labeled paragraphs. Send-check updated to match.

## unslop-kit v0.5.1 - 2026-08-20

### Fixed

- Opt-in moves to a marker file, `~/.claude/unslop-kit.mode` (first line `0`/`1`/`force`); a
  shell export still wins per run. A `settings.json` `{"env":{...}}` block does not reach hook
  processes, and declaring `UNSLOP_HOOK` there even strips an inherited shell export from the hook
  env (observed 2026-08-20 on CLI 2.1.235), so the 0.5.0 opt-in path silently disabled the hook
  everywhere.

## unslop-kit v0.5.0 - 2026-08-20

### Changed

- Strictly opt-in: the hook defaults to OFF everywhere, so a project that advertises the plugin in
  its tracked `.claude/settings.json` never pollutes a teammate's session. `UNSLOP_HOOK=1`
  (settings.local.json env block or shell export) opts a user in, interactive sessions only;
  headless/SDK runs stay silent even then. `UNSLOP_HOOK=force` fires everywhere, which is what the
  README A/B test now uses.

## unslop-kit v0.4.1 - 2026-08-20

### Fixed

- The SessionStart hook exits silently when `CLAUDE_CODE_ENTRYPOINT` is `sdk-*` (`claude -p`, SDK
  runs, ralphex/revmux workers; verified against `claude -p` on 2026-08-20: interactive is `cli`,
  headless is `sdk-cli`). The contract formats human-facing text. `UNSLOP_HOOK=1` forces the hook
  on, headless included, which keeps the README A/B test alive; `UNSLOP_HOOK=0` still forces it
  off.

## unslop-kit v0.4.0 - 2026-08-20

### Changed

- `review:writing-style` becomes a mandatory inner doll, pass 2 (exact path:line/PR refs,
  identities for findings, verdict over feeling, first-person corrections, named uncertainty),
  gated like pstack with its own install check and fallback; its User Override Check is voided by
  the wrapper. Layout is pass 3 and drops nested lists entirely: the body is prose paragraphs, one
  emoji glyph plus bold verdict lead-in each. Precedence layout > writing-style > unslop. The hook
  names three Skill calls and checks both inner installs.

## unslop-kit v0.3.1 - 2026-08-19

### Changed

- The five unslop overrides (emoji per bullet, bold lead-ins, ...) sit under pass 2 and apply to
  chat replies only; pass-1-only surfaces keep unslop as written.
- pstack's "Adding soul" step is scoped to chat replies and prose; sends, commits, PR bodies and
  comments run the 31 patterns plus the self-audit only.
- Scope names the project's outbound skill as the orchestrator for Slack/Jira/Linear bodies (it
  loads pstack:unslop, review:writing-style and essentials:concise-writing itself, writing-style
  above unslop on conflict).

## unslop-kit v0.3.0 - 2026-08-19

### Fixed

- The inner doll was getting skipped: a session loaded `unslop-kit:unslop-formatting` and wrote
  against the abridged fallback while `pstack@cc-millz` was installed, because the hook named
  only the wrapper and the skill's "load pstack:unslop" line read as optional. Now the hook checks
  `installed_plugins.json` for `pstack@cc-millz` and demands both Skill calls in one batch
  (`unslop-kit:unslop-formatting` + `pstack:unslop`) when it is there, or says once that the
  fallback is in force when it is not; pass 1 opens with a gate ("no visible
  `Skill(skill="pstack:unslop")` call in this context window = call it now, the fallback while
  pstack is installed is a violation"); the send-check starts with that same check.


## unslop-kit v0.2.0 - 2026-08-19

### Changed

- Skill renamed `unslop-millz` → `unslop-formatting` (hook directive, README, marketplace entry follow).
- Pass 2 gains "CLI rendering, the hard rules", verified by reproducing each element in the Claude
  Code TUI: a table or fenced code block renders only at top level with a blank line on each side;
  indented under a bullet or glued to one it falls back to raw pipes / loses its fence; headings
  inside lists flatten; `---` prints literally. Send-check carries the column-zero rule.

## unslop-kit v0.1.0 - 2026-08-19

### Added

- `unslop-kit:unslop-formatting`: two-pass reply contract. Pass 1 loads `pstack:unslop` (abridged
  fallback without it) with five explicit overrides (rules 13/15/16/17/18); pass 2 is the reply
  skeleton (English Check first, TL;DR, nested bullets with one emoji glyph per top-level item,
  tables for comparisons, fenced code, `[ASSUMPTION]`, send-check). Replaces the `Format:` line
  in the personal root CLAUDE.md.
- SessionStart hook `scripts/session-start-unslop.sh`: injects the load-now directive on every
  source (startup, resume, clear, compact); `UNSLOP_HOOK=0` opts a session out. Uses
  `read -r -d ''` because bash 3.2 mis-parses apostrophes in a heredoc nested in `$( )`.
- Marketplace: `pstack` mirrored from `cursor/plugins` via `git-subdir` (`strict: false`, no
  `.claude-plugin/plugin.json` upstream).

## ralphex-revmux v0.1.1 - 2026-08-18

### Changes

- Glue: `RALPHEX_ROOT_HEAD` pins the root repo's round-1 scope (other sessions' commits landing
  mid-run stay out); `goal.md` of a fixes round lists every finding already raised in the task
  (no re-cutting the same symbol as a new major); `rounds.jsonl` carries `reported`/`expected`.
- Eval prompt: pre-existing findings are never fixed inside the loop (a fix costs a whole round) —
  they ride into the PR description; a clean round commits + signals done regardless.
- Skill + command: `--skip-finalize` on stage ② (finalize opens PRs itself), archived-plan path
  after stage ①, progress-file snapshot before relaunch, converged-but-capped wording.

## revmux-kit v0.1.1 - 2026-08-18

### Changes

- `config` template: `hard-timeout = 20m` (a 35m ceiling only lengthened a stalled xhigh agent —
  measured 35m07s stall vs ~13m longest legitimate round).

## agterm-lanes v0.2.0 - 2026-08-17

### Bug Fixes

- Headless `claude -p` children (ralphex, revmux, any `--print` run started from a Bash tool) inherit the pane's `AGTERM_*` and mint a fresh session id per run, so the session-keyed claim was free on every run: each child typed a bare `/rename` into the pane the interactive Claude owns (a lane got renamed 4× in 30 minutes), re-tinted it and re-pinned its restore command to a throwaway session. `lib.sh` gains `headless_claude()` — walks the parent chain to the nearest `claude` and reads `-p`/`--print`/`--output-format` off its argv, the only witness since the child's env carries no marker — and all three hooks refuse on it. Replaces the `AGTERM_LANE_HOOK` guard, which nothing ever set
- The lane claim is keyed on the pane (`lane-<AGTERM_SESSION_ID>`), not on Claude's session id, so a pane is named once regardless of how many sessions run through it; a lane already wearing a role emoji counts as claimed even if its sentinel is gone
- A `/rename <name>` the user typed is honoured: the transcript is checked for one before typing, and a found one is adopted as-is instead of regenerated by a bare `/rename`

## ralphex-revmux v0.1.0 - 2026-08-17

### New Features

- New plugin — revmux as ralphex's external reviewer. `scripts/bootstrap.sh` installs the
  `custom_review_script` glue (`ralphex-revmux-review.sh`: one revmux round per ralphex
  external-review iteration, `full` round on the panel profile then `fixes` rounds on the final
  profile, findings converted to `file:line - [severity, conf, sources] …` lines), the live
  `review-preflight.sh` (a real `codex exec` turn + revmux + profile resolution; stale auth is a
  stop, codex absent falls to the `fable-*` twins), the `custom_review` / `custom_eval` prompts and
  the `.ralphex/config` snippet.
- `/ralphex-revmux:run <plan>` — preflight → `ralphex --tasks-only` → `ralphex --external-only`
  (ralphex's own multi-lane review loops skipped) → converged check → reporter + optimizer.
- Agents `ralphex-result-reporter` (post-run forensics: phase timings, rounds, fixes by P1–P4,
  hiccups, hygiene) and `ralphex-optimizer` (numbered proposals with the number behind each).

## revmux-kit v0.1.0 - 2026-08-17

### New Features

- New plugin — revmux project layer for any repo: `scripts/bootstrap.sh` writes `.revmux/config`
  (`profile = sol-panel`, `hard-timeout = 35m`, `idle-timeout = 4m`), a `profile.md` template, and
  four rosters — `sol-panel` (3× codex gpt-5.6-sol xhigh + claude fable adversarial), `sol-final`
  (major floor), `fable-panel` / `fable-final` (no codex).

## essentials v0.6.1 - 2026-08-13

### Changes

- `code-style` — new Core rule **"Shape a kept comment for the eye"**, covering the *form* of a
  comment that survived the keep/cut decision (the neighbouring "No narrating comments" rule owns
  *whether* to keep it). One clause per line, broken at the comma or semicolon rather than filled
  to the column limit; markdown throughout — `*emphasis*` on the pivot word, `**strong**` on the
  load-bearing claim, backticked identifiers, `-` bullets for a reasoning chain. Explicitly
  instructs using markdown **even though PHPDoc / Javadoc / JSDoc render none of it** and pass
  `*text*` through as literal asterisks: the reader is a human scanning source, not a rendered popup

## essentials v0.6.0 - 2026-08-05

### New Features

- `/recall` command — forensic search of past Claude Code sessions from a natural-language
  description ("the session where I discussed testing ABC-1162, last 3 days"). Encodes the
  session-archaeology procedure: transcripts in `~/.claude/projects/<flattened-cwd>/*.jsonl`,
  `~/.claude/history.jsonl` as the index of user prompts (and the source of session "names" —
  a session has no stored title, its name is its first prompt), loosened case-insensitive key
  matching, in-file timestamps over mtime, and the dialog-vs-headless-worker split (ralphex /
  review lanes / `claude -p` runs are reported separately, never as the user's conversations).
  Report contract: TL;DR first, table with FULL untruncated session UUIDs + models + activity
  windows, ready-to-paste `claude --resume <full-id>` line. `disable-model-invocation: true` —
  user-invoked only

## essentials v0.5.0 - 2026-08-04

### New Features

- `/tldr` command — re-renders the discussion already in context as `## Conclusions` +
  `## Actionable items`, nothing else. Same form as `/e15` (re-render what is on screen, no new
  work), opposite purpose: `/e15` simplifies the language, `/tldr` removes everything that is not
  a conclusion or a next step. Runs the `concise-writing` fact test, keeps numbers / `file:line` /
  SHAs / flag names and drops the derivation, caps each section at 7 one-line bullets, prefixes
  anything blocked on the user with `**Decide:**`, and emits `- None.` rather than padding
- `disable-model-invocation: true` on `/tldr` — user-invoked only. A model that can call it will
  reach for it as a summariser mid-turn, which is the one place compression loses facts

### Docs

- README: added the missing `essentials:concise-writing` row alongside the new `/tldr` row

### New Features

- `concise-writing` skill — the compression procedure (the "does the reader lose a FACT?"
  test, merge-repeats-upward, and a hard stop condition) as the concision floor for code
  comments, commit bodies, PR descriptions and team-visible sends. Extracted after a review
  found ~27% comment-to-code ratio in a shipped PR pair. `code-style` now delegates comment
  prose to it and adds a <10% prose-comment ceiling

## agterm-lanes v0.1.0 - 2026-07-30

### New Features

- New plugin: every agterm pane running Claude Code labels itself, moved from `~/.claude/hooks/`
- `agterm-lane.sh` — names the lane from Claude's own session title (a bare `/rename` typed into the pane, then the new title read back over OSC), then derives a role emoji, pane tint and sidebar glyph from it. Fires on the first `Stop` **or** the first `AskUserQuestion`/`ExitPlanMode`, whichever comes first: a turn that asks the user something never ends, so a session can otherwise sit unnamed forever on one unanswered question. The question path never injects keystrokes — a dialog is on screen and Return would answer it — and adopts the auto-title instead
- `agterm-status.sh` — agent-status indicator that **replays the lane's glyph on every call**, because `--shape` rides a single status call and reverts on the next one without it. Ships here rather than patching agterm's installer-written `agent-status` script, which an agterm upgrade silently overwrites
- `agterm-pin-resume.sh` — rewrites the pane's `session restore` pin to the live session id on every `SessionStart`, so a reboot reattaches the conversation instead of opening a bare shell. A per-pane pin bypasses `restore-denylist.conf` by design
- Role → style map is a decision table: hue and silhouette encode the **role**, never turn state — state keeps the status palette to itself

## essentials v0.2.0 - 2026-07-30

### New Features

- `/e15` command — re-explain the topic currently under discussion as if to a 15-year-old, simplifying the language without softening the facts. Moved from `~/.claude/commands/`

## phpstorm v0.1.0 - 2026-07-30

### New Features

- New plugin targeting PhpStorm 2026.2+, which exposes ~64 MCP tools including a full Xdebug debugger surface
- `phpstorm-debug` skill — live debugging loop built on the **attach, don't launch** pattern: the IDE's own launcher times out against remote/Docker interpreters, so arm a breakpoint, trigger the code externally in the background, and attach. Carries the three-condition preflight (listening / server-name mapping / force-break off), session hygiene (`sessionId` contention from background crons, `frameIndex` expiry, post-restart breakpoint ownership), and the empirically-confirmed dead ends — logpoint output never drains for Xdebug and `hitCount` is always `0`
- `phpstorm-mcp` skill — tool map for indexed code, leading with `analyze_calls` (resolved call hierarchy) over text search for finding callers; inspections + quick fixes after edits, `paths[]` glob scoping, IDE-backed SQL, and the 2026.2 tool renames (`search_in_files_by_text` → `search_text`, `find_files_by_name_keyword` → `search_file`)

## essentials v0.1.2 - 2026-07-21

### Other

- `code-style`: added Core bullets for canonical class layout (members declared at top, no `const`/property stranded between methods) and reaching for modern language features (PHP 8.0+ constructs over legacy idioms)

## essentials v0.1.1 - 2026-07-14

### Other

- Softened scope guidance: user-scope is the default, team-wide enablement is a deliberate repo-owner decision (plugin.json, README, CLAUDE.md)

## essentials v0.1.0 - 2026-07-14

### New Features

- `code-style` skill — personal code taste (declarative orchestrators, SLAP, flat control flow, typed VOs, fail-fast) moved from `~/.claude/skills/`

## codex-delegation v0.1.0 - 2026-07-14

### New Features

- `codex-delegate` skill — routing brain: intent → openai-codex plugin command/agent, model rubric (gpt-5.6 top tier / gpt-5.5 bulk), preflight, verification stance
- `codex-workflow-fanout` skill — gpt workers inside Workflow/Agent fan-outs (thin wrappers, `gpt-5.6:` labels, worktree isolation)
- `codex-computer-use` skill — independent UI/runtime verification via `codex exec`
- `codex-workflow-worker` agent — spawnable one-task Codex wrapper
