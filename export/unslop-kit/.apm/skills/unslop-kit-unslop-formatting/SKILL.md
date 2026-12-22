---
name: "unslop-kit-unslop-formatting"
description: "Old name of `unslop-kit:unslop`, kept for callers that have not moved. Load `unslop-kit:unslop` instead."
---

# unslop-formatting

This skill merged into `unslop-kit-unslop`, which now holds all three passes: wording, precision and the chat layout.

Call `Skill(skill="unslop-kit-unslop")` now, unless this context window already holds that call, and follow it. In a
host without the `Skill` tool, load the skill of that name your host lists. Asking for this skill on a chat reply asks
for its Pass 3 layout, also when the hook is off. "Passes 1 and 2", the shape table under "Drawing the visual" and the
rule numbers mean the same there. `review:writing-style` no longer needs a call of its own.
