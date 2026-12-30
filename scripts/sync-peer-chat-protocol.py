#!/usr/bin/env python3
"""Package the shared design and build protocols into both peer plugins."""

from pathlib import Path
import argparse
import sys

ROOT = Path(__file__).resolve().parent.parent
SKILL_DESCRIPTION = "Implement an agreed design with a peer through accepted lanes, frozen cross-review targets and recorded QA."


MAIL_RECEIPT = (
    "\n3. Check the topic delivery method before sending. New topics use registered mailboxes. "
    "A mailbox submission is not a receipt. Use observe with evidence from the receiver. "
    "A ledger with no delivery field uses the original composer."
)

FRESH = {
    "peer-chat": (
        "Claude Code in agterm, after a long conversation. Run\n"
        "   `peer-chat-fresh.sh --focus \"<slug> build, design at <absolute design path>\" --peer --resume\n"
        "   \"/peer-chat:build <absolute design path> --slug <slug>\"` and end the turn. Include any explicit\n"
        "   `--state <path>` in the resume line. The watcher compacts the caller and, when idle with an empty\n"
        "   composer, the peer in the other pane. It checks each session's own record before resuming the\n"
        "   caller. A missing, fresh, busy or unverified peer is skipped. A peer timeout does not stop the build.\n"
        "   Never retry `/compact`, send a manual Return or restart a peer for this step. Exit 3 (another harness,\n"
        "   no agterm or no caller transcript): continue in this context."
    ),
    "peer-chat-bg": (
        "none in this engine; after a long conversation the user may run `/compact`, then this\n"
        "   command again on the snapshot."
    ),
}

ARTIFACT_ROOT = {
    "peer-chat": "tmp/peer-chat",
    "peer-chat-bg": "tmp/peer-chat-bg",
}

BUILD_COORDINATOR = {
    "peer-chat": (
        "An optional `--state <path>` names the coordinator's existing `state.json`. Parse it as a flag\n"
        "before resolving the design input. Verify the state and use its repo for Phase 0. When the flag\n"
        "is omitted, use the initiator's topic state. For a build spanning repositories, name one\n"
        "coordinator state path in the opening message. Every lane passes that path with `--state`\n"
        "on sends and freezes from another repo. Preserve the coordinator across resume.\n\n"
        "On the watcher's resume line, consume `--peer-status <result>` before parsing the other arguments.\n"
        "Report the peer outcome in one line (`compacted`, a skip reason or unconfirmed). For `check-input`,\n"
        "warn that the peer composer may still contain the command. Do not submit it. Resume at Phase 1\n"
        "with the saved design. Do not run the watcher again."
    ),
    "peer-chat-bg": (
        "Resolve `values.state_dir` with `BG --explain`. A Design proposal's reserved checks are\n"
        "`acceptance` and `security`. Record the acceptance check as passed only when its evidence\n"
        "records every proposal check passing."
    ),
}

DESIGN_TOPIC = {
    "peer-chat": (
        "Use the coordinator's `tmp/peer-chat/<slug>/` and verify Git ignores the directory and\n"
        "tracks no files there. When sending or reading status from another repo, pass the same\n"
        "`--state <coordinator topic>/state.json`. Read the ledger with `peer-chat-state.py ... status`."
    ),
    "peer-chat-bg": (
        "Read `values.state_dir` from `BG --explain`. Use its ignored `<slug>/` topic directory.\n"
        "For a new design run, reserve `--check acceptance --check security` at `BG ... init` so Build\n"
        "can reuse the same run. Keep the coordinator `--repo`, `--slug`, `--run` and native peer bound.\n"
        "Read the ledger with `BG ... status`."
    ),
}

DESIGN_HANDOFF = {
    "peer-chat": (
        "Invoke\n  `/peer-chat:build <absolute proposal path> --slug <same slug>`. "
        "Include `--state <coordinator state path>`\n  for a cross-repo build."
    ),
    "peer-chat-bg": (
        "Invoke\n  `/peer-chat-bg:build <absolute proposal path> --slug <same slug>` in the coordinator repo, "
        "preserving its\n  run ID, peer identity and state directory."
    ),
}

DESIGN_PRESENTATION = """Inside agterm, open it for the user's comments with the bundled webrev adapter.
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
   """

PAGE_APPROVAL = """
   A clean proposal review is an explicit request to build. For page approval, verify the latest
   run record, page ID, reviewed proposal path, digest and both peer receipts. Recheck with
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/peer-chat-review-page.py" --wait "<run record>"` and require
   exit 0 with `clean: true`. In Codex resolve the plugin root two directories above this skill.
   Check all choices and recommendations against the proposal. Cite the
   record and validated comments path in the Source line. A stale, superseded or uncertain answer
   needs fresh user approval. Never submit an answer for the user."""


FREEZE = {
    "peer-chat": (
        "- Freeze a review target: the integrator commits it when the user's instructions and the project's\n"
        "  policy allow a commit now; otherwise `peer-chat-freeze.py --slug <slug> -- <lane files>` (add\n"
        "  `--dir <task dir>` when the snapshot lives outside the repo) prints the tree sha, untracked files\n"
        "  included. A lane in another repo passes `--state <coordinator topic>/state.json`; every send\n"
        "  of the build uses that same state path. Freeze history selects the previous tree from this\n"
        "  repository only. The output includes\n"
        "  the `git diff <previous> <tree>` the reviewer reads. Edits pause until the findings\n"
        "  arrive. `🎯 lane <n> ready for review: <tree>` with that diff command; a re-freeze after fixes\n"
        "  sends only its new diff."
    ),
    "peer-chat-bg": (
        "- Freeze a review target: the integrator commits it when the user's instructions and the project's\n"
        "  policy allow a commit now. Otherwise use the engine's `target --output <fresh ignored path>`.\n"
        "  Repeat `--path <repo-relative path>` to scope the manifest to literal files or directories.\n"
        "  On a re-freeze, use the same scope with `--since <previous token>` to list the changed files.\n"
        "  Edits pause until the findings arrive. `🎯 lane <n> ready for review: <token>`."
    ),
}

AGTERM_GATE = """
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
"""


def invocation_keys(frontmatter):
    """Top-level frontmatter lines minus the multi-line description."""
    kept, in_description = [], False
    for line in frontmatter.splitlines(keepends=True):
        if not line.startswith(" "):
            in_description = line.startswith("description:")
        if not in_description:
            kept.append(line)
    return "".join(kept)


def outputs():
    template = (ROOT / "shared/peer-chat/build.md").read_text()
    design = (ROOT / "shared/peer-chat/design.md").read_text()
    background_design = "".join(line for line in design.splitlines(keepends=True) if not line.startswith("@PANE@"))
    for plugin, peer, engine, lifecycle in (
        (
            "peer-chat",
            "peer in the other pane",
            '1. `Skill(skill="peer-chat:peer-chat")`, then its Preflight.\n'
            '2. Peer: the skill\'s spawn step with `<peer>` and `--topic-dir <topic dir>`, the directory of the `state.json` every send of this topic uses, its model mapped as the skill\'s § Bringing a peer in says. `"state":"already"` is fine, except for a model the user named: the skill\'s restart rule applies. A reused peer gets no topic grant (§ A blocked ledger).',
            "Continue independent work after sending; otherwise end the turn and let the reply resume it. An ask the next step needs arms the skill's timer (§ A stalled ask); never poll a pane.",
        ),
        (
            "peer-chat-bg",
            "background peer",
            "1. Load `peer-chat-bg:peer-chat` (Claude: `Skill`; Codex: read `../peer-chat/SKILL.md` relative to this skill).\n"
            "2. Apply its Peer selection rules to `<peer>` or `--peer`, complete preflight and bind the returned native child identity. Without a model, the child inherits; a different runtime is refused.",
            "Continue independent work after sending. Use the host completion/yield mechanism; use a bounded native wait only when the next step is blocked. Do not loop-poll.",
        ),
    ):
        rendered = (
            template.replace("@PLUGIN@", plugin)
            .replace("@PEER@", peer)
            .replace("@ENGINE@", engine + MAIL_RECEIPT if plugin == "peer-chat" else engine)
            .replace("@LIFECYCLE@", lifecycle)
            .replace("@FRESH@", FRESH[plugin])
            .replace("@BUILD_STATE_ARGUMENT@", " [--state <path>]" if plugin == "peer-chat" else "")
            .replace("@BUILD_COORDINATOR@", BUILD_COORDINATOR[plugin])
            .replace("@PAGE_APPROVAL@", PAGE_APPROVAL if plugin == "peer-chat" else "")
            .replace("@FREEZE@", FREEZE[plugin])
            .replace("@GATE@", AGTERM_GATE if plugin == "peer-chat" else "")
        )
        rendered = rendered.replace(
            "@ARTIFACT_ROOT@", ARTIFACT_ROOT[plugin],
        ).replace(
            "@ASK_STATE@", "state.json"
        )
        if plugin == "peer-chat-bg":
            rendered = rendered.replace(
                "## Engine\n\n",
                "## Engine\n\n"
                "For a Design handoff, verify and reuse its coordinator repo, run ID and bound peer. "
                "Load the engine below and resume that peer. Start and bind a peer only for a new run.\n\n",
            )
            rendered = rendered.replace(
                "## Input",
                "The paths below use the default `tmp/peer-chat-bg`. Substitute `values.state_dir` from `BG --explain` when configured. The ask/message ledger is `<state_dir>/<slug>/state.json`, not a TSV file. Use the engine's target/check/finalize commands to validate the unchanged integrated tree and close both peer confirmations.\n\n## Input",
            )
            rendered = rendered.replace(
                "a commit or tree sha",
                "a validated `git:<full-sha>` token on a clean HEAD, or the `manifest:<path>#<sha256>` token returned by the engine's `target --output` command",
            )
            rendered = rendered.replace(
                "  or before the last fix landed, does not count: confirm again on the final target.",
                "  or before the last fix landed, does not count: confirm again on the final target.\n"
                "  Include the build files and check inputs in a scoped final manifest. Name the selected paths\n"
                "  or whole worktree in each confirmation's evidence (engine § 5 Close).",
            )
        else:
            rendered = rendered.replace("a commit or tree sha", "the `target_set` id covering every repository and its required checks")
        header = "<!-- Generated from shared/peer-chat/build.md; edit the source and run scripts/sync-peer-chat-protocol.py. -->\n\n"
        frontmatter, body = rendered.split("---\n", 2)[1:]
        skill_front = (
            f"---\nname: build\ndescription: {SKILL_DESCRIPTION}\n"
            + invocation_keys(frontmatter)
            + "---\n"
        )
        yield (
            ROOT / f"plugins/{plugin}/skills/build/SKILL.md",
            skill_front
            + header
            + "Start only when the user requests implementation of an agreed design. In a host without the `Skill` tool, load `../peer-chat/SKILL.md` relative to this file instead of calling `Skill`.\n\n"
            + body.lstrip(),
        )
        frontmatter, body = (
            (design.replace("@PANE@", "") if plugin == "peer-chat" else background_design)
            .replace("@PLUGIN@", plugin)
            .replace("@PEER@", peer)
            .replace("@ENGINE@", engine + MAIL_RECEIPT if plugin == "peer-chat" else engine)
            .replace("@LIFECYCLE@", lifecycle)
            .replace("@DESIGN_TOPIC@", DESIGN_TOPIC[plugin])
            .replace("@ASK_STATE@", "state.json")
            .replace("@DESIGN_APPROVAL@", "explicit chat approval or a verified clean page" if plugin == "peer-chat"
                     else "the user's explicit go-word")
            .replace("@APPROVAL_EVIDENCE@", "the approval turn or the run record and comments path" if plugin == "peer-chat"
                     else "the actual approval turn")
            .replace("@DESIGN_HANDOFF@", DESIGN_HANDOFF[plugin])
            .replace("@DESIGN_PRESENTATION@", DESIGN_PRESENTATION if plugin == "peer-chat" else "")
        ).split("---\n", 2)[1:]
        yield (
            ROOT / f"plugins/{plugin}/skills/design/SKILL.md",
            "---\n" + frontmatter + "---\n"
            + "<!-- Generated from shared/peer-chat/design.md; edit the source and run scripts/sync-peer-chat-protocol.py. -->\n\n"
            + body.lstrip(),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    stale = []
    for path, body in outputs():
        if args.check:
            if not path.exists() or path.read_text() != body:
                stale.append(str(path.relative_to(ROOT)))
        elif not path.exists() or path.read_text() != body:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)
    if stale:
        print("out of sync: " + ", ".join(stale), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
