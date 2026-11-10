# Stack Sage Bench report (2026-11-10 02:31)

Judge: gpt-5.4-mini at low reasoning effort, planner gpt-4.1-mini, Comprehensive Rules effective September 25, 2026. Total benchmark spend: $18.91.

## Accuracy

| Set | Questions | Accuracy (95% CI) | Adjusted after review | Invented rule numbers |
|---|---|---|---|---|
| RulesGuru (independent) | 1406 | 67.6% (65.1–70.0) | 74.9% (72.6–77.1) | 0 |
| Official rulings, gap set | 250 | 89.2% (84.7–92.5) | 94.8% (91.3–96.9) | 0 |
| In-house v1 + hard dev | 212 | 94.8% (91.0–97.1) | — | 0 |
| In-house hard held-out (frozen) | 53 | 94.3% (84.6–98.1) | — | 0 |

### RulesGuru by difficulty

| Level | Questions | Accuracy (95% CI) |
|---|---|---|
| Level 0 | 207 | 78.3% (72.2–83.3) |
| Level 1 | 564 | 71.5% (67.6–75.0) |
| Level 2 | 406 | 64.5% (59.8–69.0) |
| Level 3 | 160 | 56.9% (49.1–64.3) |
| Corner case | 69 | 46.4% (35.1–58.0) |

### RulesGuru by topic (tags with 20+ questions, weakest first)

| Topic | Questions | Accuracy (95% CI) |
|---|---|---|
| Layers | 70 | 54.3% (42.7–65.4) |
| State-based actions | 77 | 55.8% (44.7–66.4) |
| Face-down objects | 37 | 56.8% (40.9–71.3) |
| Double-faced cards | 37 | 56.8% (40.9–71.3) |
| Replacement effects | 254 | 57.9% (51.7–63.8) |
| Multiplayer | 44 | 59.1% (44.4–72.3) |
| Continuous effects | 154 | 59.7% (51.8–67.2) |
| Counters | 53 | 60.4% (46.9–72.4) |
| Control-changing effects | 65 | 61.5% (49.4–72.4) |
| Drawing a card | 39 | 61.5% (45.9–75.1) |
| Auras | 58 | 62.1% (49.2–73.4) |
| Abilities | 132 | 62.1% (53.6–69.9) |
| Zone-changes | 276 | 62.7% (56.8–68.2) |
| The stack | 86 | 62.8% (52.2–72.2) |
| Triggered abilities | 325 | 63.7% (58.3–68.7) |
| Static abilities | 69 | 63.8% (52.0–74.1) |
| Copy effects | 101 | 64.4% (54.6–73.0) |
| Mana | 62 | 64.5% (52.1–75.3) |
| Turn structure | 61 | 65.6% (53.0–76.2) |
| Leaving the game | 51 | 66.7% (53.0–78.0) |
| Damage | 95 | 67.4% (57.4–76.0) |
| Combat | 92 | 67.4% (57.3–76.1) |
| Non-evergreen keywords | 208 | 67.8% (61.2–73.8) |
| Resolving objects | 230 | 67.8% (61.5–73.5) |
| Type-changing effects | 94 | 68.1% (58.1–76.6) |
| Tokens | 47 | 68.1% (53.8–79.6) |
| Card names | 22 | 68.2% (47.3–83.6) |
| Life | 26 | 69.2% (50.0–83.5) |
| Linked abilities | 20 | 70.0% (48.1–85.5) |
| Evergreen keywords | 108 | 70.4% (61.2–78.2) |
| Costs | 109 | 70.6% (61.5–78.4) |
| Timing and priority | 58 | 70.7% (58.0–80.8) |
| Special actions | 38 | 71.0% (55.2–83.0) |
| Casting spells | 188 | 71.3% (64.4–77.3) |
| Mana abilities | 63 | 71.4% (59.3–81.1) |
| Numbers and symbols | 42 | 71.4% (56.4–82.8) |
| Graveyard | 21 | 71.4% (50.0–86.2) |
| Activated abilities | 91 | 72.5% (62.6–80.6) |
| Last known information | 33 | 72.7% (55.8–84.9) |
| "Can't" effects | 37 | 73.0% (57.0–84.6) |
| Lands | 53 | 75.5% (62.4–85.1) |
| Targets | 93 | 76.3% (66.8–83.8) |
| Starting the game | 22 | 77.3% (56.6–89.9) |
| Alternative Costs | 37 | 78.4% (62.8–88.6) |
| Libraries | 24 | 83.3% (64.1–93.3) |
| Reading cards | 56 | 87.5% (76.4–93.8) |

### What the misses were

456 of 456 misses reviewed: judge wrong 331, gold wrong 69, grader error 40, ambiguous 11, gold outdated 5.

Adjusted accuracy drops ambiguous questions and counts misses the reviewer found correct under current rules (grader errors, outdated or wrong gold answers). Treat it as an upper estimate: the reviewer is gpt-5.4-mini, the same model as the judge, and may favor its answers. A 30-item spot-check sample is in evals/data/external/spot_check.md.

## Can the numbers be trusted?

- **Second grader** (gpt-5.4-mini) on 300 answers: agrees 82.3% of the time, Cohen's kappa 0.63. It is stricter: it failed 50 answers the main grader passed and passed 3 the main grader failed, so on this sample it scores the judge 55.3% against 71.0%. Accuracy depends on how strictly 'reaches every required conclusion' is read.
- **Repeatability**: the same 200 questions run twice: 73.0% vs 69.0%; 40 answers changed correctness (20.0%). The judge is not deterministic on hard questions, so a difference of a few points between two single runs is noise; compare versions on the full set with a paired test.
- **Card-swap consistency**: 104 questions asked with different but equivalent cards (2.95 versions each): the judge was equally right or wrong on every version for 60.6% of them; accuracy 61.5% on the original cards and 68.0% on swapped ones. Given the run-to-run changes above, most of this inconsistency is randomness rather than sensitivity to which card is named.

## Comparisons (same questions, paired)

| Comparison | Questions | Judge | Other | Difference (95% CI) | p (McNemar) |
|---|---|---|---|---|---|
| judge vs the same model with no card data or rules lookup | 300 | 67.7% | 42.0% | +25.7 pts (+18.7 to +32.3) | 0.0 |

The previous general-purpose agent scored 86.5% on the 104-question in-house v1 dev set (not re-run).

## Speed and cost (standard tier, one question at a time)

60 questions: median 9.16 s, 90th percentile 15.25 s, 95th percentile 16.56 s, slowest 17.7 s.

| Stage | Median | 95th percentile |
|---|---|---|
| plan | 1.33 s | 1.78 s |
| gather | 0.35 s | 0.65 s |
| reason | 7.13 s | 14.69 s |

Cost per question: $0.0117 at standard prices; $0.0068 on the half-price flex tier used for the accuracy runs.

## Coverage of the Comprehensive Rules

Across all sets, questions exercise 109 of 147 sections, 566 of 1175 numbered rules and 233 of 264 keyword rules.

Sections with no question: 123 Stickers, 200 General, 203 Illustration, 206 Expansion Symbol, 207 Text Box, 209 Loyalty, 210 Defense, 211 Hand Modifier, 212 Life Modifier, 213 Information Below the Text Box, 311 Planes, 312 Phenomena, 313 Vanguards, 314 Schemes, 315 Conspiracies, 403 Battlefield, 407 Ante, 408 Command, 507 Beginning of Combat Step, 512 Ending Phase, 600 General, 713 Substitute Cards, 717 Attraction Cards, 721 Station Cards, 732 Taking Shortcuts, 733 Handling Illegal Actions, 802 Attack Multiple Players Option, 803 Attack Left and Attack Right Options, 804 Deploy Creatures Option, 806 Free-for-All Variant, 807 Grand Melee Variant, 808 Team vs. Team Variant, 811 Alternating Teams Variant, 900 General, 901 Planechase, 902 Vanguard, 904 Archenemy, 905 Conspiracy Draft.

---
RulesGuru questions are used for non-commercial measurement with attribution (rulesguru.org, by Isaac King). Official rulings are from Wizards of the Coast via Scryfall.
