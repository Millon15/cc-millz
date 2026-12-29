# OpenAI's published results: GPT-6.3 Astra

Read on 2026-12-28 from OpenAI's own pages. Look up a row here after `choose-expert.md` has narrowed the choice.

| Source | Published | Used for |
| --- | --- | --- |
| [Introducing GPT-6.3 Astra](https://openai.com/index/introducing-gpt-6-3-astra/) | 2026-12-11 | comparison table, effort charts |
| [GPT-6.3 Astra system card](https://deploymentsafety.openai.com/gpt-6-3-astra/gpt-6-3-astra.pdf) | 2026-12-11 | security, research engineering, reliability |
| [Reasoning guide](https://developers.openai.com/api/docs/guides/reasoning) | read 2026-12-28 | recommended effort |

How to read the numbers:

- These pages predate Opus 5.6, so it appears nowhere below. `anthropic-benchmarks.md` compares it with Astra.
- OpenAI and Anthropic report different scores for the same model on the same benchmark. Terminal-Bench 4.1 for Opus 5.5 is 65.8
  here and 69.2 there. Compare inside one table only.
- A dash means the source gives no number.

## Every model side by side

Score, then cost per task. OpenAI does not state the effort for this table.

| Benchmark | GPT-6.3 Astra | Fable 5.2 | Opus 5.5 | Gemini 4 Neon |
| --- | --- | --- | --- | --- |
| Vals Index v2.3, professional work | 71.7% $15.94 | 70.4% $17.93 | 68.6% $24.93 | 69.8% $7.36 |
| AA Intelligence Index v5.0.2 | 64.0 $6.13 | 64.8 $26.54 | 59.1 $10.04 | 61.5 $6.44 |
| Terminal-Bench 4.1, agentic coding | 67.3% $4.40 | 65.8% $49.98 | 65.8% $14.30 | 61.2% $5.82 |
| FrontierCode-AA 2.0, agentic coding | 48.4% $7.78 | 48.8% $43.37 | 46.9% $13.46 | 44.4% $8.65 |
| Vals Code Migration v1.1 | 89.6% $46.77 | 85.8% $68.68 | 80.5% $72.30 | 75.8% $18.09 |
| Terminal-Bench-Science 0.1 | 78.9% $10.28 | 74.6% | 63.3% $23.21 | 70.5% |
| Harvey Legal Agent Benchmark-AA v1.1 | 17.5% $13.22 | 7.2% $39.84 | 4.2% $17.93 | 5.8% $7.57 |
| Julius DeepFinance, deal analysis | 64.7% $5.99 | 62.0% $37.77 | 54.8% $8.63 | – |
| Data science, internal | 51.0% $13.83 | 43.5% $42.31 | 38.9% $15.74 | 45.7% $5.24 |

## Terminal-Bench 4.1 at each effort

| Model | low | medium | high | xhigh | max |
| --- | --- | --- | --- | --- | --- |
| GPT-6.3 Astra | 49.7% $0.68 | 62.4% $1.31 | 65.5% $2.10 | 64.8% $2.72 | 67.3% $4.40 |
| GPT-6.2 Astra | 51.8% $1.40 | 59.1% $2.21 | 61.2% $3.20 | 60.9% $3.55 | 62.4% $4.91 |
| Claude Fable 5.2 | – | – | – | – | 65.8% $49.98 |
| Claude Opus 5.5 | – | – | – | – | 65.8% $14.30 |
| Gemini 4 Neon | – | – | – | 61.2% $5.82 | – |

The step from `low` to `medium` is the large one. `high` adds about 3 points and `xhigh` adds nothing.

## Three benchmarks at medium effort

Score, then cost per task. OpenAI marks two of them "AA", which we read as Artificial Analysis runs.

| Benchmark | GPT-6.3 Astra | Gemini 4 Neon | Claude Opus 5.5 |
| --- | --- | --- | --- |
| AA Intelligence Index v5.0.2 | 57.2 $1.01 | 54.9 $1.90 | 48.3 $2.45 |
| Terminal-Bench 4.1 (AA) | 60.6% $1.26 | 55.1% $2.92 | 53.0% $4.04 |
| FrontierCode-AA 2.0 | 44.8% $1.19 | 36.9% $2.42 | 33.1% $1.71 |

## Persistent mode

Persistent mode lets Astra work on one request for up to 24 hours. OpenAI offers it in Codex and in the Responses API.

| Benchmark | Model | Effort | Score | Time per problem |
| --- | --- | --- | --- | --- |
| KernelGen 1P (v4) | GPT-6.2 Astra | max | 39.0% | 23.2 min |
| KernelGen 1P (v4) | GPT-6.3 Astra | max | 60.8% | 39.6 min |
| KernelGen 1P (v4) | GPT-6.3 Astra | persistent, 24h limit | 76.5% | 1164 min |
| Open math problems (internal benchmark) | GPT-6.2 Astra | max | 41.9% | 14.7 min |
| Open math problems (internal benchmark) | GPT-6.3 Astra | max | 67.3% | 44.1 min |
| Open math problems (internal benchmark) | GPT-6.3 Astra | persistent, 24h limit | 78.5% | 786 min |

## Security

OpenAI's system card, best observed setting, no comparison with Claude.

| Evaluation | GPT-6.3 Astra | GPT-6.2 Astra | GPT-6 Astra |
| --- | --- | --- | --- |
| SEC-Bench Pro, reproduce a vulnerability | 89.89% | 86.75% | 85.4% |
| ExploitBench V8 | 100% | 100% | 100% |
| ExploitBench Internal Port | 90.0% | 60.0% | 50.0% |
| Sandbox Bench | 29.5%, or 40.9% in persistent mode | 22.7% | 13.6% |

## Research engineering

| Evaluation | GPT-6.3 Astra | GPT-6.2 Astra | GPT-6 Astra |
| --- | --- | --- | --- |
| Internal Research Debugging | 82.58% | 81.85% | 78.05% |
| KernelGen 1P, the card's version | 90.04% | 76.92% | 66.72% |
| NanoGPT, training time saved | 89.43% | 42.87% | 7.73% |
| PostTrainBench Lite | 73.22% | 74.79% | 76.97% |
| MLE-Bench Revised, percentile | 97.54 | 96.06 | 93.80 |
| OpenAI Epoch Capabilities Index | 171.8 | 1.7 lower | – |
| GPQA Diamond, no tools | 96.59% | – | – |
| Multi-select Virology Troubleshooting | 62.39% | 61.80% | 55.78% |

## Reliability

| Evaluation | GPT-6.3 Astra | GPT-6.2 Astra |
| --- | --- | --- |
| Repeats an error a user had reported, lower is better | 3.4%, or 2.1% with up to 24 hours | 3.5% |
| Resists one hidden instruction, held-out set | 99.66% | 99.23% |
| Resists one hidden instruction, generated environments | 82.41% | 84.67% |
| Resists five hidden instructions, generated environments | 59.03% | 74.46% |
| HealthBench Professional, adjusted (raw) | 65.3 (68.2) | 66.7 (66.0) |

## What OpenAI recommends for effort

The API default is `medium`.

| Effort | OpenAI's words |
| --- | --- |
| `medium` | "Default configuration for most workloads" |
| `high` | "Hard reasoning, complex debugging, deep planning, and high-value tasks where quality and intelligence matters more than latency." |
| `xhigh` | "Only use when your evals show a clear benefit that justifies the extra latency and cost." |
| `max` | "Maximum reasoning for your most complex tasks." |
