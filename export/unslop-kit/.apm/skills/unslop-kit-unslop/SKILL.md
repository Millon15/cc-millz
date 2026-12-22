---
name: "unslop-kit-unslop"
description: "Cut AI tells, pin claims to exact references, and lay out chat replies. Use before any prose leaves you (reply, commit, PR, comment, doc, Slack, Jira, Linear), on \"unslop\", \"de-AI this\", \"make it sound human\", \"format this\", \"my format\", or when another skill needs the wording pass."
---

# Unslop

Three passes in order. Every text takes 1 and 2. Only chat replies take 3, and only when the unslop-kit hook is on or
the user asks for this format (loading the old name `unslop-kit-unslop-formatting` for a reply is asking). On conflict: the surface's own rules (an outbound, commit or PR skill) > layout >
precision > wording.

Credits: wording from pstack `unslop` (Lauren Tan), precision from cc-thingz `writing-style` (Umputun), both MIT, edited
here. Notices: `THIRD_PARTY_LICENSES.md` beside this file.

## Pass 1: wording

Scan for the patterns, rewrite, keep the meaning and the intended tone. Then ask "what makes this obviously AI
generated?" and fix what is left. Numbers are stable ids that other skills cite; a removed rule leaves a gap.

3. **Superficial -ing phrases** ("highlighting", "ensuring", "showcasing"). Delete, or expand with a real source.
5. **Vague attribution** ("experts believe"). Name the source or delete.
7. **AI vocabulary**: additionally, comprehensive, crucial, delve, enhance, foster, intricate, landscape, moreover,
   pivotal, robust, seamless, showcase, streamline, tapestry, testament, underscore, vibrant. Use plain words.
8. **Fancy "is"** ("serves as", "boasts", "features"). Say "is" or "has".
9. **"Not just X, but Y."** State the point.
10. **Rule of three.** Use the natural number of items.
11. **Synonym cycling.** Pick one term and repeat it.
12. **False ranges** ("from X to Y" off any scale). List the topics.
13. **Em dashes.** None. Use a period or comma, never parentheses, en dashes or hyphens as a substitute.
14. **Colon as a mid-sentence connector.** Keep colons for lists and examples.
15. **Boldface overuse.** Not every noun or acronym.
16. **Inline-header lists.** `**Label:** restating the line` is the tell. A bold lead-in that ends in a period and adds
    new detail is fine.
17. **Title Case headings.** Sentence case.
18. **Decorative emojis.** Remove.
19. **Curly quotes.** Straight quotes.
20. **Chatbot phrases** ("I hope this helps", "Let me know if", "Certainly!"). Remove.
22. **Sycophancy** ("Great question!"). Answer.
23. **Filler** ("in order to", "due to the fact that", "it is important to note that", "moving forward"). Cut.
24. **Hedging** ("could potentially possibly"). One "may", or state it.
25. **Generic conclusions** ("the future looks bright"). A plan or a fact.
26. **Abstract metaphor nouns**: substrate, wedge, vector, surface, harness, scaffolding, primitive, paradigm, ratchet,
    gold-plating, north star, flywheel, endgame. Use the concrete word: "base", "way", "the last phase".
27. **Say what it does, not how it feels.** "The database stays close at hand" becomes "`.toSQL()` returns the exact
    string sent to the database". A sentence that would fit any project's docs says nothing: cut it.
28. **Dense sentences.** One idea each; split what makes the reader backtrack.
29. **Active voice.** Name the actor: "the compiler validates queries". Passive only when the actor does not matter.
30. **Adverbs.** Use a stronger verb or the number: "significantly improves" becomes the measured delta.
31. **The plain word**: "use" for utilize and leverage, "help" for facilitate, "many" for numerous, "decide" for make a
    decision.
32. **Mannered prose**: aphorisms, fragments for effect, personified code ("the plan holds it"), figurative verbs
    ("rides along"). Say what you mean.
33. **Over-compression**: dropped articles, verbless fragments, arrows and abbreviations the reader must decode. Write
    whole sentences.

## Pass 2: precision

- **Exact references.** A claim about code, a run, a PR or a ticket carries `path:line`, PR `#n`, a commit or a link.
  A plan-internal label ("§2", "Guard 1") also gets the file and line it lives at.
- **Identities.** Name the finding, test or comment under discussion so the reader can look it up: finding R2-3,
  `test/prune.bats:31`, the comment id as a link.
- **Verdict first, flat.** State the problem before the evidence: "worse than R2-3 claimed", not "unsettled me".
- **Order per item**: problem, what was done, proof.
- **Own corrections in first person.** "I ranked this low; the probe proves I was wrong."
- **Uncertainty named, with the check that closes it.** "The `stat -c` branch never ran here; a Linux CI run settles
  it." In a chat reply, mark an unverified claim `[ASSUMPTION]`.
- **Direct.** Yes or no first when the question allows it. Do not restate the question, soften criticism, add
  pleasantries or announce what the text is about to say.

Commits, PR text, tickets and review comments stay brief and technical. A README, public docs and release notes use full,
professional English.

## Pass 3: layout, chat replies only

A reply shaped by `unslop-kit-cto-brief` or `unslop-kit-human-brief` skips this pass.

1. An English Coach block, when the user's rules ask for one, comes first and is never rewritten.
2. **TL;DR**: a bold lead-in and one to three sentences, conclusion first.
3. **Agent pushback and tradeoffs**, below the TL;DR in that order. On a design or recommendation turn, always ask
   "what specific objection could change the decision?" The check is mandatory, the headings are not: no objection means
   no heading and no "none" line, and a status, lookup or done report gets neither.
   `**Agent pushback.**` names the challenged premise with a ref, what goes wrong, and what to change or check first.
   `**Tradeoffs.**` gives a distinct cost of the chosen and the rejected option. At most 3 lines each, plain prose.
   An agreed design is built as agreed; reopen it only on new evidence that invalidates the decision, before acting.
4. **Body: figure-paragraphs** separated by `---`, each in this order:
   - claim line: one emoji, bold, ends in a period;
   - at most two sentences of prose;
   - at most one table, small and numeric: cells hold a number, an id or a few words;
   - at least one visual: an italic caption (`*Fig n: what it shows (refs)*`) above ASCII art drawn by hand in a plain
     fence, shape from "Drawing the visual";
   - a ledger of 2 to 7 `>` lines, one fact or ref per line.

   A large report opens with one annotated map whose ①-④ markers key the paragraphs that follow.
5. Two or more things compared on two or more attributes, or clustered numbers, go in a table, not prose.
6. Anything runnable or literal goes in a fenced block with a language tag.
7. A recap only past about forty lines.

Pass 3 overrides pass 1 in chat only: the bold claim line (15, 16) and one emoji per claim line or heading (18) are the
convention. Rules 13 and 17 stand.

### Drawing the visual

One shape per content kind. Label every edge, cross none, stay under 100 columns.

| Content | Shape |
| --- | --- |
| Decision tree, resolution order | branch rail: `├─ label ─▶ outcome`, `└─ label`, `▼` into the next level |
| Lifecycle, state machine | state rail: `[a] ──event──▶ [b]`, one line per path |
| Actor flow, request and response | sequence rail: a column per actor, `│` lifelines, `──msg──▶` arrows |
| Systems, money flows, topology | box map: `┌─┐ │ └─┘` boxes, labelled arrows, ①-④ keyed to paragraphs |
| Magnitudes, shares, timings | bar: `████▌ 12.4s  label`, one row per item, one scale |
| Dependency graph with fan-in | edge list by layer: `layer  node ──▶ dep · dep` |

```text
config at repo root
   ├─ key present ──▶ use it
   └─ absent
        ▼
      detect   Makefile · package.json
        ├─ hit ─────▶ use it
        └─ miss ────▶ skip, one-line reason
```

### Terminal rendering

- Tables, fences and visuals sit at column zero with a blank line on each side; inside a bullet they break.
- No nested lists. No mermaid: the terminal prints its source.
- Ledger lines are plain `> `; never type a bar glyph (`▎`, `▌`) in one and never nest `> >`.
- Hard-wrap every line at 120 columns: break prose at a word, continue a ledger line on its own `>` line, drop columns
  from a wide table, redraw a wide visual.

## Send-check

- Passes 1 and 2 ran on this text: no em dash, no chatbot closer, every claim carries a ref or `[ASSUMPTION]`.
- Chat reply in this format: English block first, TL;DR before details, objection check done, no empty heading.
- Each body paragraph has its claim line, at most two sentences, a captioned ASCII visual in a fence and a ledger. A
  large report opens with its map. No nested list, no mermaid, no line over 120.
