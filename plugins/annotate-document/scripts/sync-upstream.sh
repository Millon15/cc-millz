#!/usr/bin/env bash
# sync-upstream — re-vendor the annotate-document recipe from umputun/agterm and show what moved.
#
#   sync-upstream.sh [ref]   # default ref: master; prints a diffstat, writes UPSTREAM.md
#
# Copied verbatim: webrev.py and its assets into skills/webrev/, test_webrev.py into the repo root's
# tests/fixtures/annotate-document/, agterm's LICENSE beside the skill. skills/webrev/SKILL.md is adapted by hand, so upstream's copy
# lands in upstream/ for merging. UPSTREAM.md pins the sha256 of each verbatim file.
#
# Needs gh (authenticated): the raw endpoint is rate-limited without it.
set -euo pipefail

REF="${1:-master}"
REPO="umputun/agterm"
UPSTREAM_DIR="cookbook/annotate-document"
HERE="$(cd "$(dirname "$0")" && pwd)"
PLUGIN_ROOT="$(cd "$HERE/.." && pwd)"
REPO_ROOT="$(cd "$PLUGIN_ROOT/../.." && pwd)"
SKILL_DIR="$PLUGIN_ROOT/skills/webrev"
FIXTURE="tests/fixtures/annotate-document/test_webrev.py"
STAGE="$PLUGIN_ROOT/upstream"

resolve_sha() { gh api "repos/$REPO/commits/$REF" --jq '.sha'; }

list_assets() { # list_assets <sha>
    gh api "repos/$REPO/contents/$UPSTREAM_DIR/assets?ref=$1" --jq '.[].name'
}

fetch() { # fetch <sha> <repo path> <target>
    mkdir -p "$(dirname "$3")"
    gh api -H 'Accept: application/vnd.github.raw+json' \
        "repos/$REPO/contents/$2?ref=$1" >"$3.part"
    mv "$3.part" "$3"
}

vendor_verbatim() { # vendor_verbatim <sha> <asset name>...
    local sha="$1" asset
    shift
    fetch "$sha" "$UPSTREAM_DIR/scripts/webrev.py" "$SKILL_DIR/scripts/webrev.py"
    chmod +x "$SKILL_DIR/scripts/webrev.py"
    for asset in "$@"; do
        fetch "$sha" "$UPSTREAM_DIR/assets/$asset" "$SKILL_DIR/assets/$asset"
    done
    fetch "$sha" LICENSE "$SKILL_DIR/LICENSE.agterm"
    fetch "$sha" "$UPSTREAM_DIR/test_webrev.py" "$REPO_ROOT/$FIXTURE"
}

pin_row() { # pin_row <local file column> <upstream file> <path>
    printf '| %s | %s | verbatim | %s |\n' "$1" "$2" "$(shasum -a 256 "$3" | cut -d' ' -f1)"
}

write_provenance() { # write_provenance <sha> <asset name>...
    local sha="$1" asset
    shift
    {
        cat <<HEAD
# Upstream

Vendored from https://github.com/$REPO/tree/$sha/$UPSTREAM_DIR (MIT, Umputun). The bundled markdown-it and
highlight.js keep their own license files in \`skills/webrev/assets/\`.

| local file | upstream file | how | sha256 |
| --- | --- | --- | --- |
HEAD
        pin_row skills/webrev/scripts/webrev.py scripts/webrev.py "$SKILL_DIR/scripts/webrev.py"
        for asset in "$@"; do
            pin_row "skills/webrev/assets/$asset" "assets/$asset" "$SKILL_DIR/assets/$asset"
        done
        pin_row skills/webrev/LICENSE.agterm "LICENSE (agterm root)" "$SKILL_DIR/LICENSE.agterm"
        pin_row "$FIXTURE (repo root)" test_webrev.py "$REPO_ROOT/$FIXTURE"
        cat <<'TAIL'
| scripts/graphics/vendor/mermaid-11.17.2.min.js | mermaid@11.17.2/dist/mermaid.min.js | verbatim | 581ed7d74bd9048d0e3a91363927d72ef22942d7722546b27f7cc29e35390eb8 |
| scripts/graphics/vendor/mermaid-11.17.2.LICENSE | mermaid@11.17.2/LICENSE | verbatim | ec9fb67dcb25eccc416ed56e1aab819222c805a2a4bfe4cb19e7556bf2ffde80 |
| skills/webrev/SKILL.md | SKILL.md | adapted: review launcher, figures, plugin paths, output safeguards and narrow tool approvals | |

The graphics adapter loads [Mermaid 11.17.2](https://registry.npmjs.org/mermaid/-/mermaid-11.17.2.tgz) (MIT)
from the plugin. The agterm sync keeps these two npm pins separate from the files it downloads.

Re-sync from a cc-millz clone:

1. `bash plugins/annotate-document/scripts/sync-upstream.sh`
2. Fold `upstream/SKILL.md` into `skills/webrev/SKILL.md` and remove `upstream/`.
3. `python3 scripts/sync-peer-chat-shared.py`, which refreshes both webrev copies and the graphics files in `peer-chat`.
4. Remove an asset that upstream dropped. `tests/test-annotate-document-upstream.bats` names any unpinned file.
TAIL
    } >"$PLUGIN_ROOT/UPSTREAM.md"
}

main() {
    command -v gh >/dev/null 2>&1 || {
        echo "sync-upstream: gh not found" >&2
        exit 3
    }
    [ -d "$REPO_ROOT/tests/fixtures" ] || {
        echo "sync-upstream: run it from a cc-millz clone, not from an installed plugin" >&2
        exit 2
    }
    local sha names asset
    local assets=()
    sha="$(resolve_sha)"
    names="$(list_assets "$sha")"
    while IFS= read -r asset; do assets+=("$asset"); done <<<"$names"
    vendor_verbatim "$sha" "${assets[@]}"
    fetch "$sha" "$UPSTREAM_DIR/SKILL.md" "$STAGE/SKILL.md"
    write_provenance "$sha" "${assets[@]}"
    git -C "$REPO_ROOT" --no-pager diff --stat -- "$PLUGIN_ROOT" "$FIXTURE"
    echo "sync-upstream: pinned to $sha; merge upstream/SKILL.md by hand, then remove upstream/"
}

main "$@"
