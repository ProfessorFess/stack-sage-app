# Overnight report: Stack Sage judge (Oct 29, 2026)

## Result

Stack Sage is now a dedicated rules and card-interaction judge, measured on a test set built before any tuning.

| | Previous bot | New judge |
|---|---|---|
| Accuracy, dev set (104 questions, used for tuning) | 86.5% | 98.1% |
| **Accuracy, held-out set (51 questions, scored once)** | — | **96.1% (49/51)** |
| Answers citing a rule number that doesn't exist | 4 of 104 | 0 |
| Average response time | 7.2 s (two runs hit 73 s tool loops) | 4.0 s |
| OpenAI cost per question | $0.0125 | $0.0063 |

The held-out score is the honest number: those 51 questions were never looked at while tuning, and the judge was frozen before they were run. The previous bot wasn't run on the held-out set, to stay inside the $5 budget; its dev-set score is an unbiased estimate, since nothing was tuned for it.

The 99% target was not reached on held-out. Both misses are reasoning errors, not missing information:
- **Double strike + trample** (3/3 blocked by a 2/2): the judge said all 3 first-strike damage had to go to the blocker. Only lethal (2) is required, so the right answer is 4 total, not 3.
- **Humility + Opalescence**: it missed that Opalescence's later timestamp makes Humility 4/4 in layer 7b. A notoriously hard layers case.

Both were answered correctly when rerun at medium reasoning effort (after scoring, so the held-out number is unchanged). The obvious next step is routing hard questions (layers, multi-step combat math, low confidence) to medium effort and measuring that on dev.

OpenAI spend for the night: about $4.32 of the $5 cap.

## What changed

**Judge pipeline** (`stack_sage/judge/`): a fixed plan → gather → reason → verify pipeline replaces the free-roaming tool agent for rules questions.
- Every answer is built from the exact Oracle text and official rulings of each card (Scryfall, cached) and the actual CR text: keyword ability blocks, concept anchor rules, the planner's expected rules with subrules and cross-references, the most relevant rules in each CR section the planner picks from the table of contents, and fused keyword and embedding search.
- The reasoning model is gpt-5.4-mini at low effort. gpt-5-mini at medium effort scored similarly but took 24 s per answer.
- Every cited rule is checked against the CR. An invented number or low confidence triggers a second, high-effort pass, and any remaining invented numbers are removed.
- Output length is capped, after one run produced 32k tokens of broken JSON.

**Evaluation** (`evals/`): 155 questions in 11 categories, each with a gold ruling, required conclusions and the justifying CR rules. Card text was verified against Scryfall and the trickiest golds against official rulings. A grader model compares answers to the gold; invented rule numbers fail independently. All OpenAI calls are metered with a hard spend cap. Every run's per-question results are in `evals/results/`.

**API**: `POST /judge/ask` streams progress stages and then the structured ruling. Judge conversations are stored (migration `0003`), so past rulings reload. Before, the chat page showed nothing when you opened an old conversation. `GET /judge/rules/{n}` serves rule text.

**Frontend**: the Judge page is the home screen. Each answer leads with the verdict, then the reasoning, then "Rules applied". Every rule number is clickable and unfolds the exact CR text in place. Card names show their image on hover. It has a history sidebar (a drawer on phones), one-line progress, clarifying questions, errors with a retry button, and a Stop button. The chrome is quieter: sentence-case navigation, Spectral and Inter type, and a lifted slate background. Decks and the old assistant are hidden behind `VITE_SHOW_EXTRAS=true`.

**Fixes along the way**
- `make seed-cards`: Scryfall replaced `download_uri` with a gzipped JSON Lines `jsonl_download_uri`. The seed now handles it, and loaded 39,160 cards tonight.
- `pyproject.toml` declared only one dependency, so `uv sync` (and `uv run`) could strip the environment. All dependencies are now declared and locked, including the missing `email-validator`.
- Tests: removed a test importing a module deleted in April (it broke collection), and fixed an event-loop setup that made all 23 database API tests fail. **50/50 tests pass**, including 16 new offline judge tests.
- The CR text is now tracked in git, so the judge works from a fresh clone.

## Safety and version control

- `main` is untouched. A copy of it from before tonight is on branch `backup/pre-overnight`.
- All work is on `overnight/judge-v1`, one change per commit, and is open as a pull request into `main`. Merging is your call.
- Your Mac's `~/stack-sage-app` is now checked out on `overnight/judge-v1`, and migration `0003` has been applied to your local database. To go back: `git checkout main && make migrate-downgrade`.

## When you're up

1. Stop the overnight runner in Terminal with Ctrl+C. `.overnight/` (the runner and its logs) is gitignored and can be deleted.
2. Try it: `make dev` and `make fe`, then open http://localhost:5173.
3. Review and merge the pull request.

## Ideas for next

- Route hard questions to medium reasoning effort (fixed both held-out misses in a spot check).
- Grow the test set with harder multi-step questions, especially layers and combat math, since the current set is now near its ceiling.
- Stream the ruling text as it's generated (currently it arrives whole after about 4 s, with progress shown).
- Bring card search and decks back into the judge, for example "explain this card" from the card search page.
