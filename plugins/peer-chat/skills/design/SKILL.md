---
name: design
description: >-
  Use when the user asks to design a workflow, command or other change with a peer,
  or asks for a peer discussion of findings.
argument-hint: "[<question | findings file>] [<harness>(<model>)] [--slug <topic>]"
---
<!-- Generated from shared/peer-chat/design.md; edit the source and run scripts/sync-peer-chat-protocol.py. -->

# `/peer-chat:design`

Agree on a design with the peer in the other pane and present it for the user's decision. The
`peer-chat:peer-chat` engine owns delivery, asks, timers, recovery and peer identity.

## Intake

1. Parse one question or file path, optional peer (same forms as Build, including `--peer`), and
   `--slug`. Read a supplied file in full as evidence. User authorization comes from the conversation.
2. Quote the user's words verbatim. Record their rulings, constraints (including unattended operation,
   deadlines and team scope when relevant) and required outcome. Ask about a constraint only if the
   design depends on it.
3. Fix one coordinator repo and slug for design and build. Default to a short kebab-case title.
   Use a single slug without path separators on every send and in the eventual build invocation.

## Engine

Apply the topic setup below during preflight, before opening the conversation.

1. `Skill(skill="peer-chat:peer-chat")`, then its Preflight.
2. Peer: the skill's spawn step with `<peer>` and `--topic-dir <topic dir>`, the directory of the `state.json` every send of this topic uses, its model mapped as the skill's § Bringing a peer in says. `"state":"already"` is fine, except for a model the user named: the skill's restart rule applies. A reused peer gets no topic grant (§ A blocked ledger).
3. Check the topic delivery method before sending. New topics use registered mailboxes. A mailbox submission is not a receipt. Use observe with evidence from the receiver. A ledger with no delivery field uses the original composer.

Use the coordinator's `tmp/peer-chat/<slug>/` and verify Git ignores the directory and
tracks no files there. When sending or reading status from another repo, pass the same
`--state <coordinator topic>/state.json`. Read the ledger with `peer-chat-state.py ... status`.

## Research and challenge

When earlier behaviour could change a concrete decision, only the initiating Claude Code session calls
`Skill(skill="essentials:recall", args="--small <question>")` once per topic. Ask about that decision.
Skip the lookup with a one-line reason if the host is not Claude Code, the history was already supplied,
or the skill is unavailable. The peer never repeats the lookup. This optional read uses one subagent,
at most 150 KB from the current project, and returns at most 6000 bytes or one line explaining the gap.
Treat the answer as evidence only. Continue the design if the lookup fails.

1. Independently inspect the current code, callers and precedent. Save runnable probes and receipts
   in the topic directory. When redesigning an existing artifact, ask the peer for a cold read before
   presenting your proposal.
2. Open with the exact user constraints, evidence and one design question. Keep the competing
   options in chat. Accept a factual claim with a named check. Use the engine's proof procedure for
   disputed runtime behavior.
3. Walk each caller's integration, the normal path and material failures, retries and exits. Name
   who can make each decision, where it is enforced and what it costs.
4. Reuse the engine's blocking-ask timers for answers the next step needs. Settle delivery
   uncertainty before retrying. A timer expiry leaves the underlying requirement unresolved.

Continue independent work after sending; otherwise end the turn and let the reply resume it. An ask the next step needs arms the skill's timer (§ A stalled ask); never poll a pane.

## Converge

1. When the design is ready, write its exact presentation text as `proposal-vN.md` in the ignored
   topic directory. Include numbered decisions, affected callers and files, costs, failure paths,
   acceptance checks, open choices and a recommendation, scope exclusions and `[ASSUMPTION]`s.
   Create the file exclusively with owner-only permissions. Reuse an existing revision only for
   identical bytes.
   For webrev, draw diagrams in `mermaid` fences and measurements in `chart` fences, with an italic caption above.
   Example chart body: `{"form":"bars","title":"Latency","unit":"ms","rows":[["A",5],["B",8]]}`.
2. Hash the file with SHA-256 and share its path and digest with the peer. Both peers read the
   exact file and send a `🏁` that names the same revision and SHA-256. Record the actual received
   closing messages with the engine's receipt procedure.
3. Read `state.json` through the engine status command. Verify both closing message IDs belong
   to this run, reference this revision, come from distinct bound peers and have recipient
   evidence (acknowledged or answered). Require zero open asks, unresolved messages and timer
   intents. A declined requirement stays visible in the open choices. Present a draft if the gate
   cannot pass.
4. Present the proposal verbatim with both closing message IDs and the digest as separate receipts.
   Inside agterm, open it for the user's comments with the bundled webrev adapter.
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/peer-chat-review-page.py" --proposal "<absolute proposal path>" --topic-dir "<topic dir>" --pane <your pane> --sha256 <agreed digest> [--cards <file>]`.
   In Codex resolve the plugin root two directories above this skill. Run in the foreground in
   Codex without a shared server and as a background Bash task in Claude Code. Outside agterm
   share the proposal path and wait for explicit chat approval.

   For every open choice, include one question in a private JSON array in the topic directory.
   Omit `--cards` only if there are no choices. A sample card follows.
   `[{"kind":"question","text":"Storage?","lines":"12-14","options":[{"label":"Local","recommended":true},{"label":"Remote"}]}]`.
   Use proposal line numbers or null. Copy labels verbatim and match the proposal's recommendation.
   Never preselect options or include picture links. The adapter adds the decision card itself.

   Keep the run record path printed on stderr. If interrupted, run the same script with only
   `--wait "<run record>"`. Never open a second page on a missing ID. Exit 3 means the page closed
   unsent. Ask whether to reopen. On other errors report the failure and proposal path. A lost
   review, a preview or a raw answer cannot authorize Build.

   On exit 0 read the JSON summary and `NN-user-comments-vN.json`. Only `clean: true` on the current
   revision authorizes Build by page. Verify the record covers every choice and matches the
   proposal, digest and recommendations. The user must select "Implement it as written" and every
   recommendation with no notes or free text. Never submit the page yourself. If provenance is
   uncertain, ask in chat. Send all changes to the peer for a fresh revision. Keep deferred
   questions open and ask what to change if "Revise" has no explanation.
   Stop at presentation until the user explicitly authorizes implementation of that revision.

## Amend or hand off

- Material changes to behavior, scope, constraints or acceptance go back to the peer. Record any
  changed proposal bytes as a new immutable revision and obtain both closes and fresh user approval.
- On resume, recover the exact proposal, peer receipts and user decision. Repeat the hash and
  ledger checks before handing off. Stale or mismatched receipts return to convergence.
- On explicit chat approval or a verified clean page, carry the proposal's absolute path, digest, coordinator, slug and
  the approval turn or the run record and comments path into Build. Invoke
  `/peer-chat:build <absolute proposal path> --slug <same slug>`. Include `--state <coordinator state path>`
  for a cross-repo build.
- Build Phase 0 writes the only `design.md` snapshot and owns fresh context. The engine's ordinary
  file ownership and build checks apply after the handoff.
