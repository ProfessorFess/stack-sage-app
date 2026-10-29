# Overnight plan: Stack Sage Judge (Oct 29, 2026)

## Goal
Turn Stack Sage into a highly accurate Magic: The Gathering **rules and card-interaction judge**,
prove the accuracy with a real test set, and polish the frontend around it.
Meta, deck building and culture features are out of scope tonight; their code stays but is
hidden from the main experience.

Target: ~99% on rules and interaction questions. The number reported in the morning is the score on a
**held-out** set that was never used for tuning, so it is honest rather than overfit.

## Version control
- `main` is not touched. Branch `backup/pre-overnight` marks where it was.
- All work goes on branch `overnight/judge-v1`, in small commits, one change per commit.
- Every accuracy change is committed together with the eval score it produced.
- At the end, one pull request into `main` with the before/after numbers. Merging is your call.

## How the work runs
- Code is written and pushed from Claude's cloud workspace.
- A small job runner on the Mac (`.overnight/runner.sh`) pulls the branch and runs only whitelisted jobs
  (sync, tests, migrations, ingest, eval). The Mac is needed because it has OpenAI access, Docker and your `.env`.
- OpenAI spend is metered in the eval harness and hard-capped at **$5** for the night.

## Phases

### 0. Environment
Confirm Docker/Postgres, migrations, CR ingest and OpenAI access work. Fix the Scryfall seed
(`download_uri` error; send the required User-Agent/Accept headers, handle the new response shape)
so the judge has real Oracle text for every card.

### 1. Test set first (before changing the bot)
About 150-200 questions, each with a gold answer and the Comprehensive Rules sections that justify it,
checked against the CR text in `data/`. Categories:
- Core: priority and the stack, casting/timing, mana abilities, state-based actions
- Combat: first/double strike, trample, deathtouch, blocking requirements, damage assignment
- Continuous effects: layers, timestamps, dependency
- Replacement and prevention effects, "instead", self-replacement
- Triggered abilities: APNAP, intervening "if", leaves-the-battlefield look-back, delayed triggers
- Copies, tokens, face-down, double-faced and split cards
- Zones and zone changes ("new object" rule), commander rules
- Real card interactions using exact Oracle text (well-known judge-call combos and traps)
- Questions that should get a clarifying question or an "it depends" instead of a guess

Split: two thirds **dev** (used for tuning), one third **held-out** (only scored at milestones and at the end).
Grading: each answer is checked for the correct ruling against the gold answer, and every cited rule
number is checked to exist and to support the claim. A wrong citation counts as a failure.

### 2. Baseline
Run the current bot on the dev set to see where it fails and why (retrieval miss, wrong card text,
reasoning error, hallucinated rule).

### 3. Judge redesign
A dedicated rules/interaction pipeline instead of the general multi-agent router:
1. Parse the question: card names, game state, what is actually being asked.
2. Exact Oracle text and official rulings for every named card (local Scryfall data, live API fallback).
3. CR retrieval that does not miss: hybrid keyword + embedding search, rule-number lookup,
   glossary terms, and following cross-references ("see rule 613") so the full rule chain is in context.
4. Reasoning with the stronger model and a structured answer: ruling, step-by-step explanation,
   CR citations, confidence.
5. Verification pass: every citation must exist and say what is claimed; low confidence or a missing
   game-state detail turns into a clarifying question instead of a guess.

Then iterate on dev failures, one fix per commit, re-scoring each time.

### 4. Frontend
Judge mode as the main screen: clean chat, answer shown as ruling first, explanation second,
clickable CR citation chips that show the rule text, card-name hover previews with Oracle text,
loading and error states. Meta/deck tabs hidden behind a flag.

### 5. Morning report
Held-out accuracy before and after, per-category breakdown, remaining failures, cost and latency
per question, what changed, and the PR link.
