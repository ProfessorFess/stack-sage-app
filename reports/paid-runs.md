# What still needs paid runs

*December 16, 2026.* Everything in the accuracy plan that could be done for free is built, tested and committed on `accuracy/v3`. Every new judge feature is **off by default**, so the app behaves and costs exactly as before.

The steps below need OpenAI calls. The bench refuses to spend anything until `STACK_SAGE_CAP_USD` is raised. Costs are estimates on the flex tier (half price), based on the tokens the full RulesGuru run actually used.

Run them in this order. Each step decides what the next one tests.

| # | Run | Why | Command | Est. cost |
|---|---|---|---|---|
| 1 | **Replace the grader and planner** | gpt-4.1-mini (grader and planner) shuts down **January 14, 2027**. Grade the 160 hand-labelled audit answers with each candidate and keep the one closest to the hand labels. Check the planner swap on the in-house set. | `STACK_SAGE_GRADER=gpt-6-luna …` on the audit sample; `JUDGE_PLANNER_MODEL=gpt-6-luna` on `set=inhouse` | **~$1** |
| 2 | **Phase 2 sweep** (short list) | Find the best tier-1 and tier-2 models. Recommended configs: `54mini-low` (baseline), `6luna-med`, `56luna-med`, `61terra-low`, `61sol-med`. Each runs on 150 se-dev + 150 RulesGuru questions. | `STACK_SAGE_CAP_USD=15 python -m evals.bench.sweep run only=54mini-low,6luna-med,56luna-med,61terra-low,61sol-med` | **~$14** (all nine configs: ~$27) |
| 3 | **Phase 3 ablations** | Test voting (3 samples), escalation, and the scratchpad. Add one at a time on the same 300 questions as the baseline. | `JUDGE_SAMPLES=3`, then `+JUDGE_ESCALATE_MODEL=…`, then `+JUDGE_SCRATCHPAD=true` | **~$6–10** |
| 4 | **Phase 4–5 ablations** | Test playbooks, section headings, the lookup tool, and worked examples, one at a time. Score exemplar runs on se-test and RulesGuru, never on se-dev. | the `JUDGE_*` switches in the bench README | **~$6–10** |
| 5 | **M1: full RulesGuru run** with the best combination | The headline number after the changes, on all 1,406 questions | `make bench` subset or `set=rulesguru` | **~$10–18** |
| 6 | **M2: final run** | Final run: RulesGuru, se-test, and the frozen in-house held-out set (scored once) | as above | **~$20** |

**Total for the recommended path: about $57–73.** Steps 1–2 alone (~$15) answer the biggest open question: how much a newer model gains with no other changes.

## Free results that change the plan

- **True accuracy today is about 70%, not 74.9%** (`reports/phase0-audit.md`). The reviewer's "gold is wrong" excuses mostly didn't hold up. The grader is reliable (kappa 0.71).
- **Retrieval shows the judge only about half of the rules the gold answers cite** (52% of gold rules without the planner's hints). Raising the context from 24k to 40k characters adds under 1 point, so a bigger context won't fix this. Better ranking and the lookup tool should. The weakest areas are activated abilities (7%), "can't" effects (22%) and casting spells (35%).
- **Six of 160 audited answers asked a needless question** (player names, asking for card text). The Phase 0 fix already in this branch targets them. Its effect will show in run 2.

## Not done, and why

- **GEPA prompt optimization (Phase 5):** every step of the search calls the model. Run it after step 4 if a few points are still missing.
- **Sending the message to Isaac King** (the RulesGuru author). A draft is in `reports/isaac-king-draft.md`. Sending it is up to you.
- **The XMage pilot (Phase 6)** is free but needs Java. Its results are in `reports/xmage-pilot.md`.
