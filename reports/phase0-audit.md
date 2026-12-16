# Phase 0 audit: how much can we trust the grader and the reviewer?

*December 16, 2026. This audit cost $0: Claude read and labelled the answers inside the coding session, and no API calls were made.*

## What was checked

We took 160 answers from the full RulesGuru run (1,406 questions), using seed 20261216:

- **80 answers the grader passed.** These were drawn at random.
- **80 answers the grader failed.** These were split by the label the automatic reviewer had given each miss:
  - judge_wrong: 40
  - gold_wrong: 20
  - grader_error: 12
  - ambiguous: 5
  - gold_outdated: 3

Claude labelled each answer blind, without seeing the grader's or the reviewer's verdict:

- **C:** the answer reaches the right outcome.
- **W:** the answer is wrong.
- **A:** the question or gold answer is unclear.

When the verdict was right but the reasoning was weak, the answer got a C. That happened 8 times.

The per-item labels hold RulesGuru text, so they stay in the gitignored `evals/data/external/audit/`. Only the totals are published here.

A caveat: Claude is one labeller, not a certified judge. These numbers are an estimate, not ground truth.

## Results

| Group (count in the full run) | Sampled | Claude: correct | Claude: wrong | Unclear |
|---|---|---|---|---|
| Grader passed (950) | 80 | 75 | 5 | 0 |
| Fail, reviewer said judge_wrong (331) | 40 | 5 | 35 | 0 |
| Fail, reviewer said gold_wrong (69) | 20 | 2 | 17 | 1 |
| Fail, reviewer said grader_error (40) | 12 | 11 | 0 | 1 |
| Fail, reviewer said ambiguous (11) | 5 | 0 | 5 | 0 |
| Fail, reviewer said gold_outdated (5) | 3 | 0 | 3 | 0 |

- **The grader is trustworthy enough to keep using.**
  - Claude agreed with it on 85% of answers (Cohen's kappa 0.71, n = 158).
  - Of the answers it passed, 94% really were right.
  - It is a little strict: about 12% of its "judge_wrong" misses were actually fine.
- **The reviewer was too generous to the judge.**
  - It blamed the gold answer ("gold_wrong", "gold_outdated", "ambiguous") on 85 misses.
  - Claude found that the judge was simply wrong on 25 of the 28 sampled from that group.
  - The "grader_error" label, on the other hand, was reliable (11 of 12 correct).
- **True accuracy on RulesGuru is about 70%** (95% CI 65–74%).
  - This weights each group's sample result by its size in the full run.
  - The grader reported 67.6%.
  - The earlier "adjudicated 74.9%" figure was too high, because it trusted the reviewer's gold_wrong labels.
- **Six of the 160 answers asked a needless clarifying question.** Examples: "I couldn't find a card called 'Aspen'", or asking for a card's text. The Phase 0 name fix (commit `ce3531d`) targets exactly these.

## What this changes in the plan

1. **Report raw grader accuracy as the headline number.** Do not report a reviewer-adjusted number again unless a sample of the reviewer's verdicts has been checked by hand first.
2. **The gap to 90% is about 20 points, not 15.** The report's realistic target of 82–88% (as measured by the grader) still stands. It now needs the full Phase 3 + 4 stack to get there, not just part of it.
3. **The main errors are rules reasoning, not retrieval.** The recurring wrong patterns were:
   - layer and dependency order;
   - last-known information and "look back" triggers;
   - face-down and double-faced card rules;
   - replacement-effect ordering choices;
   - copy and linked abilities;
   - "may" choices made on resolution;
   - cascade or casting with no priority window.

   These match the topic playbooks planned for Phase 4.
