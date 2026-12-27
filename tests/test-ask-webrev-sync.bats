#!/usr/bin/env bats

setup() {
    ROOT="$(cd "${BATS_TEST_DIRNAME}/.." && pwd)"
    SOURCE="${ROOT}/plugins/annotate-document/skills/webrev"
    COPY="${ROOT}/plugins/ask-webrev/scripts/webrev"
    export PYTHONDONTWRITEBYTECODE=1
}

@test "ask-webrev ships the pinned renderer, assets and licenses without the skill" {
    [ ! -e "${COPY}/SKILL.md" ]
    diff -r --exclude=SKILL.md --exclude=__pycache__ "${SOURCE}" "${COPY}"
    python3 "${ROOT}/scripts/sync-peer-chat-shared.py" --check
}

@test "ask-webrev renders from its plugin directory alone" {
    cp -R "${ROOT}/plugins/ask-webrev" "${BATS_TEST_TMPDIR}/plugin"
    cd "${BATS_TEST_TMPDIR}/plugin/scripts"
    python3 - <<'PY'
import ask_page
question = dict(question="Store?", options=[dict(label="SQL"), dict(label="JSON")])
page = ask_page.build(dict(questions=[question]), "isolated")
assert "Questions for isolated" in page.html and "Claude gave no context" in page.html
PY
}

@test "sync detects drift and reports orphaned files in each copy without removing them" {
    cd "${BATS_TEST_TMPDIR}"
    mkdir -p scripts plugins/annotate-document/skills shared
    cp "${ROOT}/scripts/sync-peer-chat-shared.py" scripts/
    cp -R "${SOURCE}" plugins/annotate-document/skills/
    mkdir -p plugins/annotate-document/scripts
    cp -R "${ROOT}/plugins/annotate-document/scripts/graphics" plugins/annotate-document/scripts/
    cp -R "${ROOT}/shared/peer-chat" shared/
    python3 scripts/sync-peer-chat-shared.py
    [ ! -e plugins/ask-webrev/scripts/graphics ]
    local graphics=plugins/peer-chat/scripts/graphics
    diff -r --exclude=__pycache__ plugins/annotate-document/scripts/graphics "$graphics"
    echo stale >> "$graphics/chart.js"
    echo orphan > "$graphics/old.js"
    for plugin in ask-webrev peer-chat; do
        echo stale >> "plugins/${plugin}/scripts/webrev/assets/shared.js"
        echo orphan > "plugins/${plugin}/scripts/webrev/old.js"
    done
    run python3 scripts/sync-peer-chat-shared.py --check
    [ "$status" -eq 1 ]
    [[ "$output" == *"$graphics/chart.js"* ]]
    [[ "$output" == *"$graphics/old.js"* ]]
    for plugin in ask-webrev peer-chat; do
        [[ "$output" == *"plugins/${plugin}/scripts/webrev/assets/shared.js"* ]]
        [[ "$output" == *"plugins/${plugin}/scripts/webrev/old.js"* ]]
    done
    run python3 scripts/sync-peer-chat-shared.py
    [ "$status" -eq 1 ]
    cmp plugins/annotate-document/scripts/graphics/chart.js "$graphics/chart.js"
    [ -f "$graphics/old.js" ]
    for plugin in ask-webrev peer-chat; do
        cmp "${SOURCE}/assets/shared.js" "plugins/${plugin}/scripts/webrev/assets/shared.js"
        [ -f "plugins/${plugin}/scripts/webrev/old.js" ]
    done
}
