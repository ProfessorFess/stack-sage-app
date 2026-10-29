# Judge v2 plan: accuracy and efficiency

This plan implements the nine improvements from the Oct 29 comparison with other Magic rules bots. It also adds a way to keep the Comprehensive Rules current with one command and a weekly automatic check.

## Goals

- **Accuracy:** at least 98% on a new, harder held-out set that is frozen before any tuning. The current judge scores 96.1% on the old held-out set, which was easier.
- **Retrieval:** at least 97% of the rules each gold answer depends on show up in the judge's context (87% today).
- **Efficiency:** median answer time of 3.5 s or less, and no more than $0.008 per answer on average. Today it's 4.0 s and $0.0063.
- **Freshness:** rules text never more than a week behind Wizards, with one command to update.

## Ground rules

- **Branches:** work branches from `main`, with one pull request per phase so each can be reviewed and merged on its own.
- **Measurement:** every accuracy change is measured on the dev set and the retrieval check before it's kept. A change that lowers either is reverted.
- **Held-out set:** the new held-out set is written and frozen in Phase 2, and only scored at the end of Phase 5. The old held-out set has been partly seen (I looked at its two misses), so from now on it's only a regression check.
- **Budget:** every OpenAI call stays metered, with a spend cap set by you (see the questions at the end).

---

## Phase 1: Keep the rules current

The judge reads `data/comprehensive_rules.txt` (effective Feb 27, 2026). Wizards' current version is effective Sep 25, 2026, published at a predictable address (`media.wizards.com/<year>/downloads/MagicCompRules <yyyymmdd>.txt`) linked from magic.wizards.com/en/rules.

### 1a. `make update-rules`: one command that does everything

New script `stack_sage/services/rules_update.py`:

1. **Find** the latest TXT link on magic.wizards.com/en/rules. If the page layout changes, fall back to a URL passed by hand: `make update-rules URL=...`.
2. **Download** the file and handle encoding (Wizards' TXT has shipped with a BOM, Windows line endings and non-UTF-8 characters before).
3. **Validate** before replacing anything: the effective date parses and is newer than the current one, the rule count is close to the old one, the glossary is present, and a set of anchor rules exists (100.1, 117.3, 613.4, 704.5, 702.19…). If any check fails, stop and leave the current file in place.
4. **Diff** against the current version: added, removed, renumbered and changed rules, written to `data/rules_changes/<date>.md`. It also lists any test question whose gold rules changed, so those answers get rechecked by hand.
5. **Replace** the file and record the version in `data/rules_version.json` (effective date, source URL, sha256, download time).
6. **Re-embed only what changed**, and delete embeddings for rules that no longer exist. Today `make ingest-cr` re-embeds every rule each time and never removes old ones, so stale rule numbers would keep taking up search results.
7. **Confirm**: run the free retrieval check (2a) and the dataset check, and print a short summary.

Running it a second time when nothing is new changes nothing.

### 1b. One parser for the rules

Replace the old ingestor's separate parser with the judge's `cr.py` parser, so search embeddings and the judge use the same rule list. The two currently disagree: 2,913 rules embedded versus 3,120 parsed. Also embed glossary entries, which only keyword search covers today.

### 1c. Weekly automatic check (GitHub Actions)

`.github/workflows/rules-update.yml` runs every Monday:

1. Steps 1–5 above, which need no database or OpenAI key.
2. If there's a newer version, it opens a pull request titled "Update Comprehensive Rules to <date>" with the change summary.
3. After you merge it, the next `make update-rules` or app start re-embeds the changed rules (1d).

This needs one repo setting turned on: Settings → Actions → "Allow GitHub Actions to create pull requests". The job takes about a minute a week.

### 1d. The app knows its rules version

- `/health` and the Judge page footer show the rules version in use.
- At startup, if the embeddings are from an older version than the file, the app logs a warning and runs the incremental re-embed in the background (about $0.01 for a typical update). Keyword search keeps working meanwhile, since it reads the file directly.

### 1e. Card data

- `make update-data` runs `update-rules` plus `seed-cards`.
- The judge's 7-day card cache stays as is.
- The weekly workflow does not refresh card data, because Scryfall data changes constantly and is fetched live anyway.

**Done when:** the judge runs on the Sep 25, 2026 rules, the dev set has been rechecked against them, and a test run of the workflow has opened a pull request.

---

## Phase 2: Better measurement

### 2a. Free retrieval check (`evals/recall.py`)

- Runs only the plan and gather steps and reports, per question and per category, what fraction of the gold rules ended up in context.
- Planner outputs are cached to a file, so reruns after a retrieval change cost nothing. Only changing the planner costs money, about $0.0003 per question.
- This becomes the gate for every retrieval change.

### 2b. A harder test set, plus a new frozen held-out set

About 150 new questions focused on where judges actually struggle:

- multi-step combat math
- layers and dependency
- simultaneous triggers and replacement ordering
- copies of copies
- double-faced and split cards
- Commander edge cases
- mechanics from the four 2026 rules updates
- out-of-scope questions (tournament penalties, prices) that should be declined

Sources:
- **Scryfall's official rulings:** each ruling is effectively an official question and answer, and they cover thousands of cards.
- **RulesGuru (1,487 questions):** only if its terms allow reuse.
- **r/mtgrules:** used only for ideas, since its answers are community-voted.

Every gold answer is checked against the Sep 25 rules. The new questions split 50/50 into hard-dev and hard-held-out, and hard-held-out is not run or opened until the end of Phase 5.

**Done when:** the current judge has been scored on hard-dev, which becomes the v2 baseline.

---

## Phase 3: Accuracy

Each item is one or two commits, measured on dev, hard-dev and the retrieval check.

### 3a. Catch confidently wrong answers

Both held-out misses had the deciding rule in context, and the model was confident, so the retry never ran. It ran on 0 of 51 held-out questions. Two options, tested on hard-dev:

1. **Risk-based routing.** The planner tags risky question types (layers, damage math, multiple triggers or replacements, copies, anything with numbers), and those go to medium reasoning effort.
2. **Self-check pass.** A short second call re-derives the answer from the same context and flags disagreement. A disagreement triggers one high-effort pass.

Keep whichever combination gives the most accuracy without pushing the average past the cost and time goals.

### 3b. Close the retrieval gaps

- Add an always-included **core rules block** with the rules that matter in most questions and were missed last night: 400.7, 700.4, 603.10a, 608.2b, 613.1, 704.3, and similar.
- Grow the concept-to-rule map (CR sections per topic, like sloshy's category map).
- Tune using the retrieval check until it reaches 97%.

### 3c. Every citation must quote its rule

- Each citation carries a short word-for-word quote from the rule.
- The verify step checks that the quote appears in that rule and that the rule was in the retrieved context.
- If a check fails, the judge retries once with the error listed; if it fails again, that citation is dropped.
- The eval gains a citation-precision score.

### 3d. Sturdier card names

- **Lookup order:** alias table (`data/aliases.yaml`: nicknames like Bolt, Goyf, Finks), then exact name, face names of split and double-faced cards, short names ("Urborg"), and earlier printed names using the 39k-card local table, then fuzzy matching.
- **No silent guessing:** when the match is fuzzy or ambiguous, the judge asks "Did you mean X or Y?" and the frontend shows the options as buttons.
- **Search by what cards do:** queries also get a version with card names replaced by their rules text, so retrieval finds rules about what the card does.
- Unit tests cover nicknames, misspellings, faces and similarly named cards.

### 3e. Scope: tournament rules

- The planner labels each question as rules, tournament policy, or out of scope (prices, metagame, deck advice).
- Tournament and other out-of-scope questions get a short, clear "I answer game rules, not tournament penalties" reply that points to the right document, instead of a guess.
- Out-of-scope questions in the hard set check this behavior.
- (Answering tournament questions from the tournament documents is the alternative; see the questions at the end.)

### 3f. Report a wrong ruling

- A "Report this ruling" link under each answer, with an optional note.
- Reports are stored in a new `judge_feedback` table (migration 0004), with the question, ruling and context.
- `python -m evals.tasks feedback_export` turns reports into draft test questions. A draft only joins the test set after its gold answer has been checked.

**Done when:** each item is merged with its measured effect recorded in its commit message.

---

## Phase 4: Efficiency

### 4a. Prompt caching

Only 3.8% of input tokens were billed at the cached rate last night. OpenAI only caches when a long opening stretch of the prompt is identical between requests. So the fixed parts go first: instructions, then the core rules block from 3b, then the per-question context. Measure the cached share and the cost per answer before and after.

### 4b. Faster planning

Planning takes 1.2 of the 4 seconds.
- Start keyword and embedding search on the raw question while the planner runs, then merge the results.
- Try a smaller planner model, gated by the retrieval check: keep it only if retrieval doesn't drop.

**Done when:** the median answer time is 3.5 s or less on dev, with no accuracy loss.

---

## Phase 5: Final scoring and report

1. Freeze the judge.
2. Score hard-held-out once, plus the old held-out set and both dev sets.
3. Rerun all tests.
4. Write `JUDGE_V2_REPORT.md`: before/after accuracy per category, citation precision, retrieval, cost and latency, remaining failures, and spend.
5. Open the final pull request.

---

## Order and rough cost

| Phase | Depends on | OpenAI spend (estimate) |
|---|---|---|
| 1. Rules current | — | ~$0.10 (initial re-embed) |
| 2. Measurement | 1 | ~$1.50 (hard-dev baseline) |
| 3. Accuracy | 2 | ~$4–6 (repeated dev and hard-dev runs) |
| 4. Efficiency | 3 | ~$1 |
| 5. Final scoring | 4 | ~$1.50 |
| **Total** | | **about $8–10** |

## Decisions needed before starting

1. **Budget:** is a $10 cap for this round OK?
2. **Tournament questions:** decline politely (planned), or add the tournament rules and penalty guide so the judge can answer them? Answering them is a bigger job and needs its own test questions.
3. **Weekly rules check:** OK to add the GitHub Actions workflow? It needs the one repo setting above turned on.
