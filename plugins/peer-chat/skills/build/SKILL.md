---
name: build
description: Implement an agreed design with a peer through accepted lanes, frozen cross-review targets and recorded QA.
argument-hint: "[<design file | ticket url or key>] [<harness>(<model>)] [--slug <topic>]"
model: opus
---
<!-- Generated from shared/peer-chat/build.md; edit the source and run scripts/sync-peer-chat-protocol.py. -->

Start only when the user requests implementation of an agreed design. In a host without the `Skill` tool, load `../peer-chat/SKILL.md` relative to this file instead of calling `Skill`.

# `/peer-chat:build`

Implement a design that already exists, in this session, with the peer in the other pane. The
`peer-chat` skill is the engine: transport, asks, ownership, proofs and host lifecycle. This command
adds the build flow; where the two disagree, the skill wins.

## Engine

1. `Skill(skill="peer-chat:peer-chat")`, then its Preflight.
2. Peer: the skill's spawn step with `<peer>` and `--topic-dir <topic dir>`, the directory of the `state.json` every send of this topic uses, its model mapped as the skill's § Bringing a peer in says. `"state":"already"` is fine, except for a model the user named: the skill's restart rule applies. A reused peer gets no topic grant (§ A blocked ledger).
3. Check the topic delivery method before sending. New topics use registered mailboxes. A mailbox submission is not a receipt. Use observe with evidence from the receiver. A ledger with no delivery field uses the original composer.

## Input

`$ARGUMENTS`: `[<design>] [<peer>] [--slug <topic>] [--state <path>]`. `<peer>` is `claude` or `codex`, with an
optional model in parentheses (`codex(astra)`, `claude(fable)`) or after a colon (`codex:astra`).
After parsing flags, a positional value matching `^(claude|codex)(\(.+\)|:.+)?$` is the peer.
Any other positional value is the design.
`--peer=<value>` and the older `--peer <value>` accept the same forms. Pass that value to the
engine's peer-selection step; when absent, pass no model override. `<design>` is a file path, a
ticket url or key (fetched with the project's tracker tooling), or empty: the one proposal the user
approved in this conversation. Several incompatible proposals: ask the user which, before the first
send. `--slug` defaults to the design title in kebab-case, at most four words; every send of this
build carries it.

An optional `--state <path>` names the coordinator's existing `state.json`. Parse it as a flag
before resolving the design input. Verify the state and use its repo for Phase 0. When the flag
is omitted, use the initiator's topic state. For a build spanning repositories, name one
coordinator state path in the opening message. Every lane passes that path with `--state`
on sends and freezes from another repo. Preserve the coordinator across resume.

On the watcher's resume line, consume `--peer-status <result>` before parsing the other arguments.
Report the peer outcome in one line (`compacted`, a skip reason or unconfirmed). For `check-input`,
warn that the peer composer may still contain the command. Do not submit it. Resume at Phase 1
with the saved design. Do not run the watcher again.

Use the engine's timing budgets for blocking review asks. Ownership handovers and held
experiments never get timers.

## Phase 0: Snapshot the design (HARD GATE)

Chat dies at the next compaction, the peer does not inherit the entire parent conversation, and the user's own file must not
grow orchestration state. Every input form gets ONE task file, written by the integrator only:

1. Location: `tmp/peer-chat/<slug>/design.md` when `git check-ignore -q tmp/peer-chat` exits 0,
   else `design.md` in a directory the integrator allocates with
   `mktemp -d "${TMPDIR:-/tmp}/peer-chat.<slug>.XXXXXX"`. An existing snapshot is never overwritten:
   resume that build or allocate a fresh slug. The opening message carries the absolute path.
2. Content: the design verbatim (sections, tables, acceptance checks, open decisions) plus a
   `Source:` line (chat, path, or ticket url). This is the skill's task-input exception
   (§ Artifacts): design, acceptance checks and lane agreement, nothing else.
   For `proposal-vN.md`, verify the approved SHA-256, copy the bytes verbatim and cite the path,
   SHA-256 and user's approval in the single `Source:` line.
   A clean proposal review is an explicit request to build. For page approval, verify the latest
   run record, page ID, reviewed proposal path, digest and both peer receipts. Recheck with
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/peer-chat-review-page.py" --wait "<run record>"` and require
   exit 0 with `clean: true`. In Codex resolve the plugin root two directories above this skill.
   Check all choices and recommendations against the proposal. Cite the
   record and validated comments path in the Source line. A stale, superseded or uncertain answer
   needs fresh user approval. Never submit an answer for the user.
3. Open decisions: a reversible implementation choice takes the design's recommendation, else the
   safer default, listed as `defaults taken`. A decision the user's authorization does not cover
   goes to the user before the first send.
4. Fresh context: Claude Code in agterm, after a long conversation. Run
   `peer-chat-fresh.sh --focus "<slug> build, design at <absolute design path>" --peer --resume
   "/peer-chat:build <absolute design path> --slug <slug>"` and end the turn. Include any explicit
   `--state <path>` in the resume line. The watcher compacts the caller and, when idle with an empty
   composer, the peer in the other pane. It checks each session's own record before resuming the
   caller. A missing, fresh, busy or unverified peer is skipped. A peer timeout does not stop the build.
   Never retry `/compact`, send a manual Return or restart a peer for this step. Exit 3 (another harness,
   no agterm or no caller transcript): continue in this context.

Done when the file exists and `git status` shows the worktree you start from. Given an existing
snapshot as `<design>`, Phase 0 is already done: continue at Phase 1.

## Phase 1: Split and get it accepted

Two agents are two lanes, not five parallel activities. One opening message, mirrored into the
`## Lanes` section of the design file in state `proposed`:

- lanes: two, DISJOINT file sets; a file both need gets one owner, the other lane a contract.
- contracts: the exact shape at each seam, written out: CLI verb, flags, exit codes; JSON keys; a
  signature; a path.
- integrator: the agent that owns the design file, the git index, commits, pushes and every
  stateful QA resource (a database, a running stack); no edit right on the peer's files.
- project rules, one line each: worktree and branch, commit path, test command.
- assignment: you take the lane whose files you already read; the peer takes the rest.
- one `❓`: "accept or amend the split, contracts and integrator".

The peer's `accepted:` line flips `## Lanes` to `accepted` (the integrator writes it); only then do
lane edits start. Until then: read the code, write the QA cases, script the acceptance checks, run
the baseline tests; nothing independent left, end the turn and let the reply resume it. Silence
never accepts. A later contract amendment sits under `proposed` beside the last accepted contract
until its owner accepts it.

## Phase 2: Build

| Runs in parallel | Waits for |
| --- | --- |
| both lanes' implementation | `## Lanes` in state `accepted` |
| a review of one stable lane, the other lane's build | that lane's frozen target |
| both cross-reviews, both owners' fixes | both lanes stable |
| a re-verify of a fix | the fix |
| integrated QA | both lanes integrated, the final state |

- Own files only. A breaking seam change is a `🎯` first and gets the affected owner's `accepted:`
  before any dependent edit; unrelated work continues meanwhile.
- Self-check each lane with what the project has: typecheck, lint, the unit tests on its files.
- A suite that starts a browser or another GUI app runs on the unsandboxed side. Under an OS sandbox
  (Codex seatbelt) every such launch aborts and pops a crash dialog on the user's screen, and its red
  run says nothing about the code: a sandboxed agent hands that suite to the other side.
- Freeze a review target: the integrator commits it when the user's instructions and the project's
  policy allow a commit now; otherwise `peer-chat-freeze.py --slug <slug> -- <lane files>` (add
  `--dir <task dir>` when the snapshot lives outside the repo) prints the tree sha, untracked files
  included. A lane in another repo passes `--state <coordinator topic>/state.json`; every send
  of the build uses that same state path. Freeze history selects the previous tree from this
  repository only. The output includes
  the `git diff <previous> <tree>` the reviewer reads. Edits pause until the findings
  arrive. `🎯 lane <n> ready for review: <tree>` with that diff command; a re-freeze after fixes
  sends only its new diff.

## Phase 3: Cross-review

- Open each review with its coverage: `📎 coverage lane <n> @ <target>` and every file read, the
  target being the sha or token it was frozen at. A file of the target that no coverage
  line names stays `pending`, never reviewed by silence; a re-freeze after fixes gets its own
  coverage line for the files it changed.
- Review the peer's frozen target against the accepted contracts and the design, then send the
  whole round in ONE message: each finding its own `🎯` with a `🔎 path:line` and the probe that
  shows it (a command, or a script under `tmp/peer-chat/<slug>/`), worst first; questions as `❓`.
  A finding spotted after the send waits for the next round unless it blocks the lane.
- The owner fixes its own files for the whole round, re-runs every probe of the round itself, and
  answers in ONE message: per finding `fixed` quoting the probe's fresh output (skill § Proofs),
  `🎯 unproven:`, or `declined(<why>)`. Then one re-freeze.
- The reviewer re-verifies the round in one pass on the re-freeze's diff. At most two rounds per
  lane: a finding still open after round two goes to the user with both positions, not to round three.

Done when both coverage lines name every file of both targets, both targets have zero open
findings and the ledger zero open asks. A `declined` closes an ask; the requirement behind it stays
open until fixed or accepted within the user's scope.

## Phase 4: Prove

- Acceptance checks: every check the design names, on the integrated final state. None named:
  derive one per lane from the design's "done" wording and send it as a `🎯` before running it.
- The non-author runs a lane's check where the environment allows; the integrator runs anything
  stateful. Output lands under `tmp/peer-chat/<slug>/NN-<role>-<what>.out`, cited in a `📎`.
- Security review, in parallel with the suites: Claude Code calls `Skill(skill="security-review")`
  on the integrated diff; another host runs its own security review, or records the check
  `incomplete`. Each finding is fixed by the owner of its file, or declined in chat with the reason,
  before Phase 5.
- A red check returns the lane to Phase 2 for its owner.

Done when every acceptance check has a recorded outcome and every required one is green. A check
that could not run is `incomplete`, never green.

### Record the integrated target set

The integrator writes an ignored JSON spec with every repository and its required checks. Include the coordinator:
`{"repos":[{"repo":"/absolute/worktree","checks":["suite","security"],"paths":["src","tests"]}]}`.
Optional `paths` selects a nonempty list of unique, literal repo-relative paths without a `..` segment.
A directory covers its tracked and unignored untracked files. Omit `paths` to cover the whole worktree.
Include the build files and the inputs its required checks use in a scoped target.

Run `peer-chat-state.py --slug <slug> --state <coordinator state> target --spec <spec path>`.
The target id covers file bytes, kinds, modes, the selected paths and the required checks.
A change within scope or to the selected paths or checks clears both confirmations and checks.
Record each actual result using `... check --repo <worktree> --name <check>
--state passed|failed|incomplete --target-set <id> --evidence <receipt>`. Receipts stay inside
the coordinator's ignored topic directory. Committing exactly the checked files preserves the id;
any hook-induced edit still requires a fresh target and checks.

During Phase 5, exchange the closing messages and record each recipient's actual observed peer
text with `... observe --message-id <id> --event acknowledged|answered --actor-id <recipient>
--evidence <received text>`. Pasted text and a submit key cannot finalize a build.
Both peers then run `... confirm --target-set <id> --actor-id <own identity> --evidence <proof>`.
Name the covered paths or whole worktree for each repository in the proof.
The integrator runs `... finalize --target-set <id> --actor-id <own identity>`. Finalize rechecks
all repository snapshots and evidence hashes, requires zero open asks, unresolved messages,
timer intents or unreleased stopped scopes, passed checks and both current confirmations.
Completion requires `phase: finalized`. A later edit within scope needs a new target and checks.

## Phase 5: Close

- Both peers name the same final target: the `target_set` id covering every repository and its required checks, unchanged since
  the last green check and both confirmations. A confirmation sent before the last green check,
  or before the last fix landed, does not count: confirm again on the final target.
- Commit and push only as the user's instructions and the project's policy allow, through the
  project's commit command or agent when one exists; the command grants no publish authority.
- `🏁` from both sides: commits, proof paths, leftovers and why. Report to the user: lanes,
  commits, recorded outcomes, leftovers, design path, ledger path.

## Guardrails

- MUST hold every lane edit until `## Lanes` reads `accepted`, on a first run and after a recovery.
- Continue independent work after sending; otherwise end the turn and let the reply resume it. An ask the next step needs arms the skill's timer (§ A stalled ask); never poll a pane. Never claim completion while an ask is open.
- NEVER edit a file the peer owns: a patch through the skill's patch protocol instead.
- NEVER claim "fixed", "passes" or "works" from a reading: run it, or write `🎯 unproven:`.
- After compaction or an interruption: re-read the design file, `git status`, the diff and
  `state.json` before anything; a `## Lanes` not in `accepted` is re-agreed first.
- A peer agreement never widens what the user authorized (skill § Organizing the work).
