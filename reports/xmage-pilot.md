# Phase 6 pilot: can a rules engine catch the judge's mistakes?

*December 16, 2026. Cost: $0. Everything ran locally: the XMage source at commit `e81090b8`, built with OpenJDK 17 and Maven.*

## What was tried

[XMage](https://github.com/magefree/mage) is an open-source (MIT) Magic engine. It implements almost every card. It also ships a test harness: put cards in zones, script the attacks, blocks, spells and choices, then check life totals, counters, zones and power/toughness.

We took four questions from the hand audit (`reports/phase0-audit.md`) that the LLM judge answered wrongly and wrote each as an XMage test. The tests are in `research/xmage/StackSagePilotTest.java`, and `research/xmage/run_pilot.sh` reruns them.

| Audit item | The judge said | Gold answer | XMage |
|---|---|---|---|
| #40 Warclamp Mastiff (first strike) blocked by Vizkopa Vampire (lifelink) | The Vampire deals 3 in the second step; its controller gains 3 | The Vampire dies after first-strike damage; no life gained | ✅ matches gold |
| #99 Slum Reaper with no other creatures | Nobody sacrifices anything | Its controller sacrifices Slum Reaper itself | ✅ matches gold |
| #90 Vorinclex + two Necropedes deal combat damage | 0 poison (halved) | 4 poison (doubled) | ✅ matches gold |
| #51 Duplicant exiles Skullbriar with three +1/+1 counters | 4/4 | 1/1 (the layer 7b set ignores counters) | ✅ matches gold |

As a check, the same four scenarios were also run with the judge's answers as the expected results. All four failed, so the tests really do tell right from wrong.

## What it shows

- **Feasible and cheap to run.** The build takes about 2 minutes and the four scenarios run in about 15 seconds on the M4 Pro. Nothing is paid.
- **It catches exactly the errors the LLM makes.** These four cover combat damage steps, a sacrifice with no other choice, replacement effects on counters, and layers. They are the reasoning mistakes, not retrieval gaps, that the audit found most often.
- **The hard part is translation, not the engine.** Each scenario took a few minutes to write by hand: pick zones, phases, targets and choices. To use this in the product, an LLM would have to turn the player's question into a scenario. That step costs money and can itself be wrong.
- **Coverage limits.** It only works for questions that can be checked on a game state (who wins, how much damage, which zone, P/T, counters). Questions about legality ("Can I...?"), multiplayer politics, or rules text with no game state are out of reach. RulesGuru Corner Case questions often hit engine edge cases where XMage itself may be wrong.

## Recommendation

Don't put XMage in the live answer path yet. Use it next where it is free and strong: as an **offline checker for test data and for disputed answers**.

1. When a benchmark run disagrees with the gold answer on a scenario-style question, hand-write (or later, LLM-write) an XMage scenario to settle who is right. This would have replaced the unreliable reviewer verdicts the audit found.
2. Build a small regression suite of XMage-verified questions for the topics where the judge is weakest: layers, replacement effects, combat steps, and face-down cards.

Revisit live verification only after the Phase 2–4 runs. If accuracy stalls in the low 80s with mostly reasoning errors left, an LLM-to-scenario translator (budget about $0.002 per question on gpt-6-luna) checked by XMage is the strongest remaining lever.
