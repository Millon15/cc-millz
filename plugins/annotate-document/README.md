# 📝 annotate-document

    /plugin install annotate-document@cc-millz

Review any plan, document, HTML page or draft as a rendered page over your agterm session. Click a line, leave a note, submit, and the agent gets every note with its file and line. The agent can also pin its own questions to lines, with options you click.

The page is the [annotate-document](https://github.com/umputun/agterm/tree/master/cookbook/annotate-document) recipe from umputun's agterm cookbook (MIT), with its original script and assets pinned by SHA-256. The launcher adds figures to the generated page.

When the `hub` CLI is available in agterm, the launcher registers the open page and its questions.
The original page stays in the terminal. A failed registration leaves the review open.

## Components

| Component | Trigger | Description |
|-----------|---------|-------------|
| skill | `/annotate-document:webrev <file>` | 📝 Opens the page, waits for you, then applies the notes and shows what changed |
| script | `scripts/webrev.py` | 📊 Review Markdown with figures or write an offline page with `render FILE OUT` |
| script | `skills/webrev/scripts/webrev.py` | 🖥 umputun's script: `review`, `wait`, `result`, `render` |
| script | `scripts/sync-upstream.sh` | 🔄 For maintainers: copies a newer version and rewrites `UPSTREAM.md` |

## What you can review

- 📄 **Markdown and text.** Notes attach to paragraphs, list items, table rows and single code lines.
- 📊 **Figures.** Use `mermaid` fences for diagrams and `chart` fences for JSON data. Note a figure on its opening line or open Source to note individual rows. Mermaid adds about 3.5 MB only to pages with Mermaid diagrams. Use `WEBREV_GRAPHICS=off` for the original page. Short drafts with `--fit` keep the original layout.
- 🌐 **HTML as it looks.** `--render` shows the page as a static preview, and a click notes the element.
- ✉️ **A draft before it goes out.** A commit message is committed after a clean review if you had asked for the commit. Anything posted to a forge still needs your word.
- ❓ **Questions from the agent.** Cards with options, or your own answer.

## Keys

| Key | Does |
| --- | --- |
| `j` / `k` | next and previous block |
| `a` or `Enter` | note on the current block |
| `f` | note on the whole file |
| `m` | list of notes |
| `u` | next open question |
| `q` | submit |
| `Q` or `Esc` | cancel |

## Good to know

- **Submit before you change the theme.** A theme change reloads the page and drops unsent notes.
- **If the waiting command is killed,** the page stays open and `webrev.py wait <page-id>` picks it up. agterm keeps only the last 32 answers and drops them, with any open page, when it restarts.
- **Codex** must run with `codex --no-daemon`. With the shared server, the page could open over another session, so the script refuses.
- **Not for diffs.** Use a diff reviewer such as `revdiff`.
- **Remote images** in a reviewed markdown document load from the network.
- The recipe's optional hook, which reminds a resumed Claude session about open pages, is not included.

`peer-chat` carries its own copy of the page for `/peer-chat:design`, so neither plugin needs the other.

## Requirements

- agterm 0.38.1 or later (macOS)
- Python 3.9 or later, standard library only
- In Codex: a session started with `codex --no-daemon`, and the `codex queue` command
