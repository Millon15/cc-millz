# Upstream

Vendored from https://github.com/umputun/agterm/tree/8c24b90262e929fd500fa6485552dca752f20623/cookbook/two-agent-chat (MIT).

| local file | upstream file | how | sha256 |
| --- | --- | --- | --- |
| scripts/vendor/peer-chat.py | peer-chat.py | verbatim | d48a4e40449bc6f7b47a8f41e7805c1acfef56ab520c4f19cb99c100de6eeb20 |
| tests/fixtures/peer-chat/test_peer_chat.py (repo root) | test_peer_chat.py | verbatim | 7f5b17be7eaaacd473a25bd8b362cdb13f790749aa8a8fab9672fa4ff724aa1d |
| skills/peer-chat/SKILL.md | SKILL-claude.md + SKILL-codex.md | merged into one body for every harness; added: spawn step, Message shape, Asks, Artifacts, Proofs, Organizing the work | |
| scripts/peer-chat.py, scripts/peer-chat-paste.py, scripts/peer-chat-spawn.sh, scripts/peer-chat-install.sh | (none) | local; peer-chat.py adapts the engine to pane identity | |

## Mailbox transport

The file supplied for this build comes from [umputun/agterm, two-agent-mailbox-chat](https://github.com/umputun/agterm/tree/master/cookbook/two-agent-mailbox-chat).
It uses the [MIT license](scripts/vendor/LICENSE.agterm). The digest below pins the supplied copy.
Keep local changes in `shared/peer-chat/peer_mail.py` and the `scripts/mailbox-chat.py` entry point.

| local file | upstream file | how | sha256 |
| --- | --- | --- | --- |
| scripts/vendor/mailbox-chat.py | mailbox-chat.py | verbatim | 7d8c62e77c996ae1336bb24ecf6d19ddb5ca91141b87aae5fa356d3f9bfc1a80 |

## Original two-agent-chat adapter

Re-sync: `bash scripts/sync-upstream.sh`, then fold `upstream/*.md` into the one skill body
and delete `upstream/`. `tests/test-peer-chat-upstream.bats` fails until the sha256 column
matches the files.
