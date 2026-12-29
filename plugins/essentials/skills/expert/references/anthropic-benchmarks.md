# Anthropic's published results: Opus 5.6, Fable 5.2, Mythos 5.2

Read on 2026-12-28 from Anthropic's own pages. Look up a row here after `choose-expert.md` has narrowed the choice.

| Source | Published | Used for |
| --- | --- | --- |
| [Opus 5.6 and Sonnet 5.6 launch](https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6) | 2026-12-21 | newest comparison, effort charts |
| [Opus 5.6 and Sonnet 5.6 system card](https://www.anthropic.com/document/claude-opus-5-6-sonnet-5-6-system-card), section 8 | 2026-12-21 | newest comparison, all results |
| [Fable 5.2 and Mythos 5.2 launch](https://www.anthropic.com/claude-fable-and-mythos-5-2) | 2026-11-09 | effort charts not repeated in December |
| [Fable 5.2 and Mythos 5.2 system card](https://www.anthropic.com/document/claude-fable-5-2-mythos-5-2-system-card), section 8 | 2026-11-09 | Fable and Mythos results not repeated in December |
| [Effort](https://platform.claude.com/docs/en/build-with-claude/effort) and [cost and intelligence](https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence) docs | read 2026-12-28 | recommended effort, advisor measurements |

How to read the numbers:

- Scores are at `max` effort unless a cell says otherwise. Anthropic warns that the same effort name does not mean the same
  amount of thinking on two models.
- Compare inside one table only. A benchmark with another version number, grader or harness is another benchmark.
- Where November and December disagree, December wins: FrontierCode was rescored, so Fable's 49.1 became 50.2.
- Most runs are Anthropic's own. Artificial Analysis, Cognition, Cursor, Harvey, Zapier, Scale AI and the ARC Prize Foundation
  ran theirs independently.
- A dash means the source gives no number.

## Every model side by side, December 2026

| Benchmark | Opus 5.6 | Fable 5.2 | GPT-6.3 Astra | Opus 5.5 | Sonnet 5.6 | Gemini 4 Neon |
| --- | --- | --- | --- | --- | --- | --- |
| AA Intelligence Index v5.1 | 65 | 62 | 61 | 55 | 59 | 59 |
| FrontierCode 2.0, mergeable patches | 57.6 xhigh | 50.2 xhigh | 44.1 | 47.3 | 52.1 xhigh | 46.2 high |
| Terminal-Bench 4.1 | 73.0 | 68.0 | 67.3 | 69.2 | 67.9 | 65.2 |
| Terminal-Bench-Science 0.1 | 79.3 | 74.6 | 78.9 | 58.7 | 74.9 | 70.5 |
| ArXivMath, no tools | 92.9 | 81.1 | – | 74.0 | 86.7 | – |
| ArXivMath, with tools | 96.4 | 84.2 | – | 81.6 | 93.9 | – |
| STEM Professor Bench | 76.6, or 65.2 with the launch cryptanalysis filter | 44.4 | – | 38.9 | 65.5, or 59.8 with the filter | – |
| HLE-Diamond, no tools | 78.5 | 79.3 | 73.9 other harness | 66.5 | 69.3 | 71.3 other harness |
| HLE-Diamond, with tools | 90.2 | 88.3 | – | 83.4 | 84.3 | – |
| BenchCAD 2.1, with tools | 91.4 | 83.5 | – | 65.3 | 82.0 | – |
| OSWorld 2.1 offline, partial | 89.9 | 89.6 | 87.4 | 87.2 | 89.1 | 87.8 |
| RoboDojo Sim | 82.2 | 64.9 | 75.5 | 39.4 | 59.6 | 44.2 |
| Harvey LAB 2.0, Elo | 2219 | 2132 | 1996 | 2031 | 2109 | 1719 |
| GDPval-AA v2.1, Elo | 1766 | 1833 | – | 1866 | 1801 | – |
| AA-Briefcase v1.1, Elo | 1758 | 1776 | 1751 | 1789 | 1733 | 1692 |
| AutomationBench 1.5 | 63 | 45 | 45 | 27 | 50 | 71 |
| HealthBench Professional, raw (adjusted) | 76.7 (73.9) | 71.1 (67.7) | 72.0 (62.6) | 71.4 (59.9) | 76.1 (73.6) | 75.1 (64.1) |
| CVE Rediscovery, November advisories, safeguards off | 91.2 | 91.0 as Mythos 5.2 | – | 81.2 | 85.6 | – |
| Computational materials science | 56.6 | 54.1 | – | 46.3 | 45.5 | – |

### Where Fable 5.2 leads Opus 5.6

| Benchmark | Fable 5.2 | Opus 5.6 | What it measures |
| --- | --- | --- | --- |
| GDPval-AA v2.1, Elo | 1833 | 1766 (1717 at xhigh) | professional documents, slides and spreadsheets |
| AA-Briefcase v1.1, Elo | 1776 | 1758 (1702 at xhigh) | long projects with thousands of input files |
| PhysicianBench | 7.6 points ahead | 57.8 | physician tasks in a health record |
| HLE-Diamond, no tools | 79.3 | 78.5 | expert knowledge questions |
| GMMLU, 42 languages | 96.0 | 95.1 | multilingual knowledge |
| ProgramBench, context left not shown | 85.6 | 78.6 | rebuild a program inside one context window |

The ProgramBench order reverses when the harness shows how much context remains: Opus 5.6 95.4, Fable 5.2 91.6.

### More December results

| Benchmark | Results |
| --- | --- |
| CursorBench 4.1 | Opus 5.6 63.9, and 58.6 to 61.0 at the other efforts; Fable 5.2 61.3; Opus 5.5 58.1; Sonnet 5.6 58.9 |
| ARC-AGI-3, Standard harness | Opus 5.6 81.4 max, 86.6 xhigh; Fable 5.2 65.7 max, 81.2 xhigh, 79.3 high; Astra 83.0 max, 73.4 xhigh |
| ARC-AGI-3, Provider Adapter harness | Opus 5.6 100.0 max and xhigh; Fable 5.2 94.9 max, 97.3 xhigh, 97.7 high; Astra 100.0 max and xhigh |
| Remote Labor Index | Opus 5.6 52.9 max; Fable 5.2 41.3 high; Opus 5.5 21.3 high |
| Chartography, no tools / with tools | Opus 5.6 77.8 / 92.0; Fable 5.2 73.4 / 91.6; Sonnet 5.6 78.2 / 89.4; Opus 5.5 64.4 / 89.0 |
| BenchCAD 2.1, no tools | Opus 5.6 89.5; Fable 5.2 75.4; Sonnet 5.6 64.5; Opus 5.5 49.0 |
| OSWorld 2.1 offline, strict pass | Opus 5.6 57.6; Fable 5.2 56.3; Sonnet 5.6 56.1; Opus 5.5 54.1 |
| ERQA | Opus 5.6 89.3; Sonnet 5.6 84.8; Fable 5.2 83.5; Opus 5.5 80.5 |
| MILU, 11 languages | Opus 5.6 94.1; Fable 5.2 94.1; Sonnet 5.6 93.2; Opus 5.5 93.1 |
| HealthBench, raw (adjusted) | Opus 5.6 64.0 (64.1); Sonnet 5.6 61.5 (62.7) |
| Harvey LAB 2.0, cost per test | Opus 5.6 $53.46; Fable 5.2 $64.88; Sonnet 5.6 $26.01; Opus 5.5 $24.05; Astra $12.75 |
| Teams of agents, 18 hours | 10 Opus 5.6 agents beat 100 Fable 5.2 agents on the classifier task, 0.63 against 0.52 |

Caveats Anthropic prints with these: Opus 5.6's FrontierCode score at `max` leaves out 31 of 660 attempts, and small gaps
between its efforts may mean nothing. On Terminal-Bench 4.1 a fallback model answered in 13.5% of Opus 5.6's trials. Full
solutions to 12 of the 66 Terminal-Bench tasks were in its training data.

## Score and cost at each effort, December 2026

Score, then estimated cost per task.

**FrontierCode 2.0** (percent)

| Model | low | medium | high | xhigh | max |
| --- | --- | --- | --- | --- | --- |
| Opus 5.6 | 56.2% $1.28 | 56.0% $1.35 | 55.7% $1.82 | 57.6% $3.12 | 56.0% $12.68 |
| Sonnet 5.6 | 42.1% $0.48 | 46.6% $0.59 | 49.5% $0.96 | 52.1% $1.61 | 52.0% $3.79 |
| Opus 5.5 | 14.8% $0.75 | 31.4% $1.70 | 36.3% $2.42 | 44.7% $5.18 | 47.3% $12.87 |
| Sonnet 5.5 | 9.7% $0.28 | 15.0% $0.37 | 22.9% $0.78 | 36.5% $2.31 | 42.2% $14.51 |
| Fable 5.2 | 35.3% $2.10 | 38.8% $2.48 | 46.2% $6.72 | 50.2% $14.19 | 48.2% $44.70 |
| GPT-6.3 Astra | 18.3% $0.74 | 35.3% $1.34 | 39.3% $2.22 | 43.9% $2.89 | 44.1% $4.56 |
| GPT-6.2 Sol | 33.1% $0.40 | 38.3% $0.69 | 39.7% $0.88 | 39.8% $0.98 | 43.8% $1.29 |
| Gemini 4 Neon | 27.4% $0.96 | 38.2% $2.17 | 46.2% $4.38 | 44.8% $7.67 | – |
| Gemini Helium | 7.9% $0.27 | 22.3% $0.63 | 32.9% $1.11 | 37.0% $1.24 | – |

**Artificial Analysis Intelligence Index v5.1** (index points)

| Model | low | medium | high | xhigh | max |
| --- | --- | --- | --- | --- | --- |
| Opus 5.6 | 59 $1.69 | 59 $1.91 | 61 $2.54 | 62 $3.95 | 65 $12.39 |
| Sonnet 5.6 | 46 $0.63 | 49 $0.85 | 54 $1.61 | 57 $3.11 | 59 $8.16 |
| Opus 5.5 | 32 $1.16 | 45 $2.91 | 48 $4.17 | 54 $7.40 | 55 $12.22 |
| Sonnet 5.5 | 23 $0.63 | 28 $0.94 | 38 $1.98 | 46 $4.96 | 52 $12.25 |
| Fable 5.2 | 51 $3.74 | 54 $4.61 | 58 $11 | 59 $18.26 | 62 $32.63 |
| GPT-6.3 Astra | 39 $0.41 | 54 $1.20 | 58 $2.39 | 59 $3.37 | 61 $8.06 |
| GPT-6.2 Sol | 36 $0.22 | 48 $0.47 | 51 $0.65 | 52 $0.73 | 54 $1.14 |
| Gemini 4 Neon | 39 $1.02 | 51 $2.18 | 57 $4.39 | 59 $7.52 | – |
| Gemini Helium | 25 $0.21 | 40 $0.91 | 50 $2.28 | 55 $3.80 | – |

**Computational materials science** (internal, percent)

| Model | low | medium | high | xhigh | max |
| --- | --- | --- | --- | --- | --- |
| Opus 5.6 | 45.9 $0.15 | 46.0 $0.16 | 47.8 $0.20 | 49.8 $0.30 | 56.6 $3.58 |
| Sonnet 5.6 | 35.6 $0.09 | 37.2 $0.11 | 39.0 $0.17 | 41.7 $0.26 | 45.5 $0.81 |
| Opus 5.5 | 31.3 $0.19 | 33.3 $0.25 | 35.3 $0.30 | 37.9 $0.63 | 46.3 $3.72 |
| Sonnet 5.5 | 28.3 $0.07 | 29.2 $0.07 | 30.0 $0.11 | 33.0 $0.23 | 41.2 $3.31 |
| Fable 5.2 | 36.2 $0.34 | 37.3 $0.43 | 42.1 $0.77 | 49.0 $2.25 | 54.1 $10.16 |

## Score and cost at each effort, November 2026

These charts predate Opus 5.6.

**CVE Rediscovery** (percent, cyber and biology safeguards off; 1,829 advisories from October 2026, so not comparable with the
December results, which use 2,198 advisories from November)

| Model | low | medium | high | xhigh | max |
| --- | --- | --- | --- | --- | --- |
| Mythos 5.2 | 72.4% $0.34 | 73.3% $0.40 | 83.2% $1.01 | 88.1% $2.40 | 89.6% $9.13 |
| Opus 5.5 | 59.4% $0.11 | 66.1% $0.28 | 70.0% $0.43 | 76.4% $1.05 | 81.3% $2.98 |
| Mythos 5.1 | 65.9% $0.59 | 69.8% $0.89 | 73.8% $1.39 | 77.8% $2.81 | 78.3% $4.14 |

**WANDR, wide web research** (relaxed score, percent)

| Model | low | medium | high | xhigh | max |
| --- | --- | --- | --- | --- | --- |
| Fable 5.2 | 71.4% $12.66 | 73.6% $15.71 | 79.3% $29.20 | 80.6% $39.84 | 82.1% $53.11 |
| Opus 5.5 | 31.2% $1.25 | 62.8% $11.40 | 67.3% $17.31 | 71.3% $29.25 | 72.3% $38.68 |
| Fable 5.1 | 63.3% $24.41 | 64.5% $28.78 | 66.7% $37.60 | 67.7% $44.50 | 68.7% $51.10 |

**BenchCAD 2.1, with tools** (percent)

| Model | low | medium | high | xhigh | max |
| --- | --- | --- | --- | --- | --- |
| Fable 5.2 | 26.9 $1.89 | 32.4 $2.66 | 61.0 $9.99 | 74.1 $23.23 | 83.5 $50.77 |
| Opus 5.5 | 6.3 $0.03 | 19.1 $1.11 | 29.7 $2.57 | 54.5 $8.91 | 65.3 $19.86 |
| Fable 5.1 | 12.1 $2.95 | 15.7 $5.70 | 25.8 $12.44 | 40.5 $27.38 | 44.4 $34.69 |

**Humanity's Last Exam, with tools** (percent; the older set, not HLE-Diamond)

| Model | low | medium | high | xhigh | max |
| --- | --- | --- | --- | --- | --- |
| Fable 5.2 | 68.4% $0.19 | 68.6% $0.21 | 71.5% $0.63 | 73.4% $1.48 | 74.2% $4.51 |
| Opus 5.5 | 57.4% $0.08 | 63.0% $0.17 | 63.9% $0.29 | 66.4% $0.69 | 67.7% $2.18 |
| Fable 5.1 | 60.2% $0.59 | 62.4% $0.85 | 63.1% $1.37 | 65.2% $2.70 | 65.6% $3.77 |

**Chartography, no tools** (percent)

| Model | low | medium | high | xhigh | max |
| --- | --- | --- | --- | --- | --- |
| Fable 5.2 | 64.2% $0.03 | 66.4% $0.03 | 69.8% $0.07 | 71.4% $0.15 | 73.4% $0.75 |
| Opus 5.5 | 57.0% $0.02 | 59.0% $0.03 | 59.2% $0.03 | 62.4% $0.08 | 64.4% $0.49 |
| Fable 5.1 | 36.6% $0.03 | 42.2% $0.05 | 46.0% $0.08 | 47.0% $0.38 | 44.8% $0.87 |

## More Fable 5.2 results, November 2026

| Benchmark | Fable 5.2 | Compared with |
| --- | --- | --- |
| SWE-bench Pro | 93.0 | Opus 5.5 89.9 |
| SWE-bench Multilingual | 96.6 | Opus 5.5 93.9 |
| SWE-bench Multimodal | 74.1 | Opus 5.5 61.4 |
| DeepSWE v1.1 | 74.3 | – |
| FrontierSWE v2 | 69.9 | GPT-6 Astra 65.5, Opus 5.5 62.3 |
| Terminal-Bench 4.0 | 67.6 | Mythos 5.2 without safeguards 70.5, Opus 5.5 66.4 |
| CursorBench 4.0, low to max | 53.2, 54.8, 56.9, 56.3, 60.0 | Opus 5.5 57.8 at max |
| AutomationBench | 39.7 low, 51.4 max | Opus 5.5 42.5 |
| OfficeQA / OfficeQA Pro | 83.4 / 72.9 | Opus 5.5 78.9 / 67.7 |
| Legal Agent Benchmark, gated all-pass | 7.2 | GPT-6 Astra 8.6, Opus 5.5 4.2 |
| Real-World Finance v2, Elo | 1637 | Opus 5.5 1571 |
| GDPval-AA v2.1, Elo | 1751 xhigh, 1831 max | Opus 5.5 1866 |
| AA-Briefcase v1.1, Elo | 1738 xhigh, 1785 max | Opus 5.5 1800 |
| AA-Briefcase v1.1, rubric | 66.1 | Opus 5.5 61.2 |
| PhysicianBench | 55.0 low, 61.8 high, 64.6 xhigh, 64.4 max | Opus 5.5 68.4 |
| HealthBench, raw (adjusted) | 60.1 (60.4) low, 58.8 (59.6) max | Opus 5.5 64.3 (57.0) |
| ProgramBench | 85.6, or 91.6 with context left shown | Opus 5.5 91.2, or 91.1 |

Anthropic retired SWE-bench and DeepSWE in December because of contamination and memorization, so give those rows no weight.
Fable's FrontierCode score at `max` includes 22 attempts of 660 that timed out.

| Docs measurement | low | medium | high |
| --- | --- | --- | --- |
| Internal defect search, F1: Fable 5.2 | 0.866 | 0.877 | 0.909 |
| Internal defect search, F1: Opus 5.5 | 0.489 | 0.827 | 0.850 |
| DeepResearch Bench II, rubric: Fable 5.2 | 54.5% | 55.0% | 57.7% |
| Internal agentic coding: Fable 5.2 | 88.9% | 88.9% | 93.5% |

## Mythos 5.2 and security

Mythos 5.2 is the same model as Fable 5.2 with looser cyber and biology safeguards, open to verified organizations.

| Benchmark, without safeguards | Mythos 5.2 | Compared with |
| --- | --- | --- |
| CVE Rediscovery, October advisories | 89.6 | Opus 5.5 81.3, Mythos 5.1 78.3 |
| Terminal-Bench 4.0 | 70.5 | Fable 5.2 67.6 |
| Terminal-Bench-Science 0.1 | 75.3 | Fable 5.2 74.6 |

| Published in December, safeguards off | Mythos 5.2 | Opus 5.6 |
| --- | --- | --- |
| CVE Rediscovery, November advisories | 91.0 | 91.2 |
| SpatialBench Verified | 73.7 | 77.9 |
| SingleCellBench | 65.6 | 62.3 |
| Morphology-to-molecule matching | 35.2 | 43.8 |
| ADME property prediction | 68.8 | 69.0 |
| Protein sequence generation | 65.1 | 72.5 |
| De novo binder design | 85.8 | 88.9 |
| Biomedical image analysis | 80.7 | 85.1 |
| Protocol troubleshooting | 72.3 | 67.0 |
| Protocol understanding V2 | 66.4 | 77.6 |
| Protein domain identification | 91.8 | 97.1 |
| Protein mutation attribution | 51.5 | 55.1 |
| Reaction outcomes and mechanisms | 34.5 | 32.7 |
| Arrow pushing | 62.4 | 58.4 |
| Total synthesis | 53.9 | 54.0 |
| Molecular cloning | 40.2 | 55.5 |

Opus 5.6 and Mythos 5.2 tie on finding known vulnerabilities, but only with safeguards off. The public Opus 5.6 and Fable 5.2
keep them on. Their policy allows vulnerability discovery in source code and blocks it in compiled binaries. A blocked Opus 5.6
request goes to Opus 4.8 on most interfaces, so its answer can come from a weaker model.

## Resisting instructions hidden in files and pages

Attack success after 1, 10 and 15 tries, lower is better: Opus 5.6 0.51%, 3.18%, 4.09%. Opus 5.5 0.35%, 3.00%, 4.13%.
Fable 5.2 0.90%, 5.56%, 7.20%.

## What Anthropic recommends for effort

| Model | Start at | Anthropic's words |
| --- | --- | --- |
| Fable 5.2, Mythos 5.2 | `high` | "Most of the gain in capability is already present at `high`, and above it, gains are uneven and depend on the task." |
| Fable 5.2, Mythos 5.2 | `xhigh` | "for your hardest long-running coding and agentic work, where you've measured a gain" |
| Fable 5.2, Mythos 5.2 | `max` | "slower and costs more than at `xhigh`, often for only a small gain" |
| Opus 5.6 | `medium` | "Use a higher level where the gain in quality is worth the cost." |

## Does asking a stronger model help?

Anthropic measured this setup once with models close to ours. On its internal coding benchmark, Opus 5.5 at `high` with a
Fable 5.1 advisor scored 90.1%. That is 1.7 points above Opus 5.5 alone, "at the edge of run-to-run noise", for about 2.1 times
the cost. Anthropic concludes that "the advisor bought about what more effort does" and that "an advisor can help only when the
executor consults it." It has published no measurement with Opus 5.6 as the one asking or with Fable 5.2 as the advisor.

## Published only as pictures

No numbers were available as text for these, so none are given here: effort curves for HLE-Diamond, WANDR and AutomationBench 1.5
in December; DRACO, OSWorld 2.1 and HLE without tools in November; the November STEM Professor Bench bars.
