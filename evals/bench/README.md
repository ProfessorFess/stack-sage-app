# Stack Sage Bench

Large-scale measurement of the rules judge: accuracy on independent and official questions, how far
those numbers can be trusted, speed, and cost. The latest results are in `evals/reports/bench.md`.

## The question sets

| Set | Size | Written by | Role |
|---|---|---|---|
| **RulesGuru** | 1,409 | The RulesGuru community, approved by its admins after grammar, card and rules review | Independent headline number. Levels 0–3 and Corner Case, 88 topic tags, cited CR rules. |
| **Official rulings** | 500 built, 250 scored | Questions written by a model from official Wizards rulings, each checked by a second pass | Covers rules RulesGuru never tests: 166 keyword rules and areas like Class, Case, day/night, the monarch, dungeons, emblems. The ruling is the gold answer and is hidden from the judge. |
| **In-house** | 212 + 53 frozen | Written for Stack Sage (v1 set and the hard v2 set) | Regression checks. The 53-question hard held-out set is scored once. |
| **Stack Exchange** | 750 (551 `se-dev` / 199 `se-test`) | Board & Card Games Stack Exchange askers; the accepted answer is the gold | The one large set we may **tune** on (CC BY-SA 4.0). Questions since 2020 with an accepted, upvoted answer; off-topic, image-only and RulesGuru near-copies removed. Tune on `se-dev`, report on `se-test`. |

Why all 1,409 RulesGuru questions: at the judge's accuracy, 400 questions give ±2–4 points, while
the full set gives about ±2; per-level numbers need every question (Corner Case has only 69); and
detecting a 2-point improvement between two judge versions takes roughly 1,000–1,600 questions,
because versions disagree on 5–8% of answers.

## Grading

A grader model (gpt-4.1-mini by default; `STACK_SAGE_GRADER` picks another, and a comma-separated
list makes a panel where every grader must agree) checks each answer against the gold answer's required conclusions
(extracted once per question and stored with it). Independently, citing a rule number that doesn't
exist in the Comprehensive Rules fails the answer.

## Trust checks

- **Miss review**: every wrong answer goes to a reviewer model with the current rules and card text,
  which decides whether the judge was wrong, the gold answer is outdated or wrong, the question is
  ambiguous, or the grader was too strict. **Don't use the adjusted number as the headline**: a hand
  audit of 160 answers (`reports/phase0-audit.md`) found the reviewer's "gold wrong" labels were
  mostly the judge's own mistakes. The grader itself held up (kappa 0.71 against the hand labels).
- **Second grader**: a different model re-grades 300 answers; agreement and Cohen's kappa.
- **Repeatability**: 200 questions run twice; how many answers change.
- **Card-swap consistency**: RulesGuru questions re-fetched with different but equivalent cards.
- **Comparisons** (paired, with McNemar tests and bootstrap intervals): the same model with no
  card data or rules lookup, and the previous agent's recorded score.
- **Confidence intervals** (Wilson, 95%) on every accuracy.

## Running it

```bash
make bench-data      # download RulesGuru, build all sets, warm the card cache (about $1.50)
make bench-smoke     # 251 questions covering every tag, cited rule and level (about $1.60)
make bench           # everything (about $17–19 on the flex tier; the Nov 10 run cost $18.91 including dataset building)
make bench-report    # write evals/reports/bench.md and bench.json
```

Every model call is metered into `.overnight/spend-v3.json` and runs stop before
`STACK_SAGE_CAP_USD`, which now defaults to **$0**: nothing paid runs until you set it. Accuracy runs use OpenAI's flex tier (half price, slower), so
their timings are not real latency; the `speed` run uses the standard tier, one question at a time.
Runs are resumable: rerunning a tag skips questions already answered.

## Free tools (no model calls)

```bash
python -m evals.bench.stackexchange fetch && python -m evals.bench.stackexchange build   # the Stack Exchange set
python -m evals.bench.exemplars          # worked-example store from se-dev + in-house dev
python -m evals.bench.recall set=rulesguru limit=400 chars=24000   # are the gold answers' rules in the context?
python -m evals.bench.sweep plan         # estimated cost of each model/effort config
```

## Accuracy-plan switches (all off by default)

| Setting | Phase | What it does |
|---|---|---|
| `JUDGE_SAMPLES=3` | 3 | Answer three times with the tier-1 model and take the majority verdict |
| `JUDGE_ESCALATE_MODEL=gpt-6.1-sol` | 3 | Send contested or hard questions (split vote, high risk, 4+ cards, long context, low confidence) to a stronger model |
| `JUDGE_SCRATCHPAD=true` | 3 | Make the judge write a timeline, the kind of each effect and the rejected alternatives before ruling |
| `JUDGE_PLAYBOOKS=true` | 4 | Add short rule checklists for the weak areas (layers, replacement, SBAs, casting, triggers, resolution, copies, face-down/DFC, combat) |
| `JUDGE_SECTION_HEADINGS=true` | 4 | Group retrieved rules under their section titles |
| `JUDGE_LOOKUP_TOOL=true` | 4 | Let the tier-2 model read or search any rule while it reasons |
| `JUDGE_CONTEXT_CHARS=24000` | 4 | Retrieved-rules budget |
| `JUDGE_EXEMPLARS_PATH=evals/data/external/exemplars.jsonl` | 5 | Show the two most similar solved questions |

Turn one on, run it against the baseline on the same questions, and keep it only if it helps:
see `reports/paid-runs.md` for the order and the cost of each run.

## Data and attribution

RulesGuru questions (rulesguru.org, by Isaac King) may be used non-commercially with attribution.
Its terms also restrict use "for the development of machine learning models" without permission,
so this project only measures with them, never tunes on them, and keeps the raw data and
everything derived from its text in `evals/data/external/`, which is not committed. Rebuild it
with `make bench-data`.

Stack Exchange posts are CC BY-SA 4.0: every item keeps its question link, answer link and both
authors' names. They stay in `evals/data/external/` too, so share-alike doesn't reach the repo.

Official rulings and card data come from Scryfall's bulk files (Wizards of the Coast content under
the Fan Content Policy).
