#!/usr/bin/env python3
"""The adapter's Codex composer reader: a status line a narrow pane wraps onto several rows."""

import importlib.util
import os
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests/fixtures/peer-chat"
PLACEHOLDER = "Ask Codex to do anything"
WRAPPED_STATUS = (FIXTURES / "codex-pane-wrapped-status.txt").read_text()
FOOTER = WRAPPED_STATUS.split("\n\n", 1)[1]


def load_adapter():
    os.environ.pop("PEER_CHAT_ENGINE", None)
    spec = importlib.util.spec_from_file_location(
        "peer_chat_adapter_under_test", REPO / "plugins/peer-chat/scripts/peer-chat.py"
    )
    adapter = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = adapter
    spec.loader.exec_module(adapter)
    return adapter


adapter = load_adapter()
CODEX = adapter.BoundProfile(
    "right", "codex", "codex", "Chat from claude (left): ", "\n", "pane"
)
CLAUDE = adapter.BoundProfile(
    "right", "claude", "claude", "Chat from codex (left): ", "\n", "pane"
)


def fixture(name):
    return (FIXTURES / name).read_text()


class WrappedStatusFooterTests(unittest.TestCase):
    def test_composer_above_a_wrapped_status_footer_is_live(self):
        cases = [
            ("captured live", WRAPPED_STATUS, PLACEHOLDER),
            (
                "context left",
                WRAPPED_STATUS.replace("14% used", "86% left"),
                PLACEHOLDER,
            ),
            (
                "draft with a continuation row",
                "» review the adapter\n  keep the working draft\n\n" + FOOTER,
                "review the adapter\nkeep the working draft",
            ),
            (
                "one-row status, upstream shape",
                f"› {PLACEHOLDER}\n\n  gpt high · repo\n",
                PLACEHOLDER,
            ),
            (
                "narrow pane without a context figure",
                fixture("codex-pane-empty-narrow.txt"),
                PLACEHOLDER,
            ),
        ]
        for name, screen, expected in cases:
            with self.subTest(name):
                self.assertEqual(adapter.live_prompt_text(CODEX, screen), expected)

    def test_screens_that_are_not_a_live_composer_stay_unrecognised(self):
        chooser = f"› review the adapter\n\n  Select a model\n\n  1. gpt high\n  2. gpt low\n\n  Press enter to confirm\n"
        cases = [
            ("approval modal", fixture("codex-approval-modal.txt")),
            (
                "approval modal above the footer",
                fixture("codex-approval-modal.txt").rstrip() + "\n\n" + FOOTER,
            ),
            (
                "/hooks table above the footer",
                fixture("codex-hooks-browser-narrow.txt").rstrip() + "\n\n" + FOOTER,
            ),
            ("model chooser above the footer", chooser + "\n" + FOOTER),
            (
                "footer block without the context figure",
                WRAPPED_STATUS.replace("Context 14% used · ", ""),
            ),
            (
                "numbered choice inside the footer block",
                WRAPPED_STATUS + "  1. Yes, proceed\n",
            ),
            (
                "unindented row inside the footer block",
                WRAPPED_STATUS.replace("  · 828K", "· 828K"),
            ),
            ("shell mode above the footer", "! echo probe\n\n" + FOOTER),
            ("footer alone", FOOTER),
        ]
        for name, screen in cases:
            with self.subTest(name):
                self.assertIsNone(adapter.live_prompt_text(CODEX, screen))

    def test_a_claude_screen_never_reaches_the_codex_footer_reader(self):
        screen = "❯ \n\n  GPT high · Context 14% used\n  wrapped tail\n"
        self.assertEqual(
            adapter.live_prompt_text(CLAUDE, screen),
            adapter.upstream_live_prompt_text(CLAUDE, screen),
        )


if __name__ == "__main__":
    unittest.main()
