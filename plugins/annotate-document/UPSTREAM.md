# Upstream

Vendored from https://github.com/umputun/agterm/tree/0d7c250c66cfd52952b05da7004c1019102a3f43/cookbook/annotate-document (MIT, Umputun). The bundled markdown-it and
highlight.js keep their own license files in `skills/webrev/assets/`.

| local file | upstream file | how | sha256 |
| --- | --- | --- | --- |
| skills/webrev/scripts/webrev.py | scripts/webrev.py | verbatim | b88bf429c17f5e6a0e082139914cd3134cc5637674667f61c49f4cf39f9095bf |
| skills/webrev/assets/highlight-11.11.1.LICENSE | assets/highlight-11.11.1.LICENSE | verbatim | 6c081431591d9df696c82dc598fe1423765b8a299b200ed00b281afd0f64c490 |
| skills/webrev/assets/highlight-11.11.1.min.js | assets/highlight-11.11.1.min.js | verbatim | c4a399dd6f488bc97a3546e3476747b3e714c99c57b9473154c6fb8d259b9381 |
| skills/webrev/assets/markdown-it-14.1.0.LICENSE | assets/markdown-it-14.1.0.LICENSE | verbatim | 792c48c5a849a15fdf9e37e8bcf9e6d1dd13b32b46c642a748a0a46a9919d473 |
| skills/webrev/assets/markdown-it-14.1.0.min.js | assets/markdown-it-14.1.0.min.js | verbatim | 38c70a1e7ca91ab40e2d9e6e60129851a717ed1c7d4acbbdd41bf9503791cf68 |
| skills/webrev/assets/page.html | assets/page.html | verbatim | e691e930aac1363be6f00253711f54d0c31a563d727ef44d56ce6ef8e15e08a5 |
| skills/webrev/assets/render.html | assets/render.html | verbatim | 9907443b5f0203f02e6181d52c50b74785fa393862f03964136c33d1d586860c |
| skills/webrev/assets/shared.js | assets/shared.js | verbatim | a7342e1900f3c5706f1353513ba6af541783e8da93e835489af23290994ec043 |
| skills/webrev/assets/webrev.css | assets/webrev.css | verbatim | a5758a03a70a8b4ec431d595cca57ae5ad18a74c89916bf2198c54ff99d8283d |
| skills/webrev/LICENSE.agterm | LICENSE (agterm root) | verbatim | 155d97114b2d9b7f66181d0ba258aca57f97b8b957dd1662745bf57218c41ef3 |
| tests/fixtures/annotate-document/test_webrev.py (repo root) | test_webrev.py | verbatim | 3c54cf2f5d196df6d8d4e86b6ba017481540a30964cb878d66426e970c8d6b65 |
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
