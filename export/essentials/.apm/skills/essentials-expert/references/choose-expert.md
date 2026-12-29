# Which expert, at which effort

Facts read on 2026-12-28. Full tables: `anthropic-benchmarks.md`, `openai-benchmarks.md`.

## Know what you are asking for

**If you are Opus 5.6, do not expect a stronger model.** In Anthropic's December comparison table, Opus 5.6 scores above Fable 5.2 and
GPT-6.3-Astra on most rows. An expert gives you more thinking on one question, a fresh reader who has not followed your reasoning, and
a model that may fail in other places than you do.

If you are Opus 5.5, Fable 5.2 and Astra score above you on most rows of the same table.

## Pick the model

- **The user named a model:** ask only that one. Ask another only if the user allowed alternatives.
- **Otherwise:** try `fable`, then `astra`, then `opus`.
- **The question is about the security of source code you are allowed to test:** try `mythos` before `fable`. It is the same model with
  looser safeguards, and only some accounts have access.

This order is a rule. The benchmarks help you choose the effort and judge the answer; a better score does not move a model up. If you
are Opus yourself, `opus` is a second pass by the same model and therefore the weakest challenge to your conclusion.

**Move to the next model only when the status of `expert-ask` is `unavailable`.** Try each model once. Every other status ends the
search:

- `answered`: use the advice, even if it declines the question or contains the word "unavailable".
- `withheld`: the model started, and the run failed, broke off or was refused. Tell the user.
- `off`, `busy`, `invalid`, `cancelled`: tell the user what the command printed.

When every model in the order is unavailable, tell the user that no expert could be reached.

## Pick the effort

| The question is | Effort, for every model |
| --- | --- |
| Code design, a bug that survived two fixes, or security | `xhigh` |
| One closed, hard question in maths or science | `max` |
| Anything else | `high` |

## What the scores do not show

- The benchmarks measure whole tasks solved with tools. None measures advice given on a written brief.
- CVE Rediscovery is a test on advisories published in October 2026, with cyber and biology safeguards off. It does not predict how much
  a review of real code would find.
- Astra sees only your brief. Its scores on terminal work, 67.3 on Terminal-Bench 4.1, and on code migration, 89.6, were earned with
  tools, so they say little about its advice here.
- Fable leads Opus 5.6 in the December table on judgement over many documents: GDPval-AA 1833 against 1766 and AA-Briefcase 1776
  against 1758, both at `max`. Opus 5.6 leads on coding and maths.

## What a step of effort buys

| Model | medium | high | xhigh | max | Benchmark |
| --- | --- | --- | --- | --- | --- |
| Fable 5.2 | 54 | 58 | 59 | 62 | AA Intelligence Index v5.1 |
| Fable 5.2 | 38.8 | 46.2 | 50.2 | 48.2 | FrontierCode 2.0 |
| Astra | 54 | 58 | 59 | 61 | AA Intelligence Index v5.1 |
| Astra | 35.3 | 39.3 | 43.9 | 44.1 | FrontierCode 2.0 |
| Astra | 62.4 | 65.5 | 64.8 | 67.3 | Terminal-Bench 4.1 |
| Mythos 5.2 | 73.3 | 83.2 | 88.1 | 89.6 | CVE Rediscovery, October advisories |
| Opus 5.6 | 59 | 61 | 62 | 65 | AA Intelligence Index v5.1 |
| Opus 5.6 | 56.0 | 55.7 | 57.6 | 56.0 | FrontierCode 2.0 |

- `high` is the starting point: in this table Fable, Mythos and Astra all gain from `medium` to `high`. Go lower for a simple question.
- `max` is not a general upgrade: Fable and Opus 5.6 score lower at `max` than at `xhigh` on
  FrontierCode, where small gaps may be noise and 31 of Opus's 660 `max` attempts were not graded.
- The same level name means different amounts of thinking on different models.

## What an expert cannot promise

Anthropic paired Opus 5.5 with a Fable 5.1 advisor and gained 1.7 points on a coding benchmark, "at the edge of run-to-run noise".
More effort for Opus itself gave about the same. We found no published test of Opus 5.6 asking Fable 5.2, Mythos 5.2 or Astra. Ask
about a specific blocker, check the answer yourself, and tell the user when a higher `/effort` for you is the better fix.

## Refresh

These numbers age with every model release. When a listed model is no longer the newest, save the vendor's launch page, run
`scripts/read-launch-charts.py` on it and update the tables together with the date at the top.
