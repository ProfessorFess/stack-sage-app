# Existing MTG rules-answering AI systems: inventory, accuracy, architectures, lessons

Research date: 2026-11-16. Pages fetched live on that date unless noted. Many GitHub READMEs show no commit dates (only a "© 2026" footer); where that is the case it is flagged as "undated (2026 page)". Every accuracy figure below is self-reported by the project author unless stated otherwise; none of them has been independently verified.

## 1. Which MTG rules AI projects exist?

### Takeaway
There are many hobby, open-source and small commercial MTG rules assistants, mostly from 2024 to 2026. Nearly all use the same pattern: Comprehensive Rules (CR) retrieval plus Scryfall Oracle text and rulings plus an LLM that cites its sources. No academic (arXiv) paper benchmarks LLMs on MTG rules QA. Only a handful of projects publish any accuracy number.

### Cited Findings
**Projects that publish an evaluation**
- **dblodorn/mtg-judge**: a voice judge that runs locally on Ollama, targeting a Raspberry Pi. Status snapshot October 2026, using the 2026-09-25 CR. Pipeline: Moonshine STT → query router (rule numbers, MTR/IPG/JAR terms, card names) → hybrid dense (nomic-embed-text in ChromaDB) + BM25 search fused with RRF → `qwen3:8b` with reasoning → structured `{answer, confidence, citations}`. The corpus is about 113k chunks (CR + glossary, MTR, IPG, JAR, Scryfall cards with rulings). — [GitHub dblodorn/mtg-judge](https://github.com/dblodorn/mtg-judge)
- **D-Couch/mtg-judge ("Priority")**: a local React + LM Studio assistant. Default model `qwen/qwen3.8-27b` at low reasoning effort. Retrieval uses SQLite FTS5, topic expansion, exact card matching and related rule definitions, with no embeddings. Data: the 2026-09-25 CR and Scryfall data from 2026-10-11. Has four frozen benchmark suites with 92 development scenarios. — [GitHub D-Couch/mtg-judge](https://github.com/D-Couch/mtg-judge)
- **brunoramosmartins/graphrag-mtg-rules**: GraphRAG in Neo4j compared with vector RAG and a hybrid, evaluated on 57 RulesGuru-derived questions. The evaluation split was opened 2026-09-12. — [GitHub graphrag-mtg-rules](https://github.com/brunoramosmartins/graphrag-mtg-rules)
- **Joshua Gutierrez, "I built a Magic rules agent, then tried to prove it wasn't guessing"** (DEV Community, evaluation tagged 2026-09-22). Compares a DeepSeek ("deepseek-flash") agent using GROQ queries over a Sanity dataset with a BM25 top-12 baseline, on 30 questions. — [DEV Community](https://dev.to/joshua_gutierrez/i-built-a-magic-rules-agent-then-tried-to-prove-it-wasnt-guessing-d4n)
- **F. Krempl, "Evaluating a Multi Agent System for Magic the Gathering Rules Questions"** (Medium, about 529 days old per search metadata, so roughly mid-2025). An orchestrator classifies intent and routes to agents. The rules agent "Nissa" searches the CR, MTG Wikipedia pages, Stack Exchange and RulesGuru.org. Evaluated on 45 questions. — [Medium (search snippet only; page returned 403)](https://medium.com/@fkrempl/evaluating-a-multi-agent-system-for-magic-the-gathering-rules-questions-d206044deef1)
- **JakeBoggs, MTG-Eval / MTG-Llama**: over 80,000 synthetic QA pairs (card descriptions, rules, interactions) built from MTGJSON and Commander Spellbook and reformatted by GPT-3.5. The rules questions are derived from official rulings. Llama-3-8B-Instruct was QLoRA fine-tuned for 75 steps. Hugging Face dataset `jakeboggs/MTG-Eval`. Undated (2026 page; likely 2024 given Llama 3). — [GitHub JakeBoggs](https://github.com/JakeBoggs/Large-Language-Models-for-Magic-the-Gathering)

**Projects with no published accuracy**
- **Delta-43/mtg-rules-agent**: self-hosted FastAPI + LangChain/LangGraph tool-calling agent with `rules-mcp`, `scryfall-mcp` and SearXNG web search. Runs on Ollama or OpenRouter (models unnamed). The citation block is "verified against the real tool results it just fetched". Has no evals. Undated (2026 page). — [GitHub Delta-43](https://github.com/Delta-43/mtg-rules-agent)
- **psi-mon/juuudge**: CLI/TUI. Pipeline: card extraction (RapidFuzz) → hybrid FTS5/BM25 + LanceDB (bge-small-en-v1.5) → "bounded agentic loop" → verdict. Defaults to Claude 3.7 Sonnet, with Llama 3.3 on Ollama as an alternative. Uses hierarchical CR expansion (siblings and examples). Has no evals. — [GitHub juuudge](https://github.com/psi-mon/juuudge)
- **simonboudreault/mtg-rules-judge**: a Claude plugin/skill that bundles the full CR text and a Scryfall card JSON. Every claim must be quoted from the CR, Oracle text or a ruling, and a "quick" mode returns a confidence level. Data updates daily through GitHub Actions. There is an `evals` directory but no published numbers. Versions are like 2026.1005.0. — [GitHub simonboudreault](https://github.com/simonboudreault/mtg-rules-judge)
- **Maxalon/VM-Judge**: a deterministic Kotlin rules engine with "No language-model API in the loop". It has a template Oracle parser that marks unknown text rather than guessing, a stack/trigger/SBA engine with rule-cited traces, and a hand-written natural-language front end. Tests check every cited rule number against the real CR. `bench` reports answered/refused/wrong, but no numbers are published. — [GitHub VM-Judge](https://github.com/Maxalon/VM-Judge)
- **Poppo9/rag-mtg**: ScryfallAPI + ChromaDB + LlamaIndex + OpenAI. The README says the RAG paradigm may be the wrong approach and that full rules in context still needs testing. — [GitHub rag-mtg (via search)](https://github.com/Poppo9/rag-mtg)
- **Smaller GitHub projects**: nahumsa/magic-rules-qa (CR QA, July 2024); tecnomancy/magic (semantic RAG over CR, IPG, MTR, JAR and rulings); aamedina/mtg (CR in Qdrant with OpenAI embeddings, versioned by rules release); codyclark2119/MTG-LLM; gregario/mtg-oracle (an MCP server with a `lookup_rule` tool); lunakv/academyruins-api (a rules API, not AI). — [search results](https://awesome.ecosyste.ms/projects/github.com%2Fnahumsa%2Fmagic-rules-qa), [identichosting tecnomancy](https://identichosting.duckdns.org/tecnomancy/magic), [glama mtg-oracle](https://glama.ai/mcp/servers/gregario/mtg-oracle/tools/lookup_rule), [GitHub codyclark2119](https://github.com/codyclark2119/MTG-LLM)

**Commercial or hosted products (none publish accuracy)**
- **MTG Judge (mtg-judge.com / app.mtg-judge.com)**: grounded in the CR and Scryfall. The page says it "is not always correct" and offers a dispute button that flags answers for review. It is free, the model is unnamed, and it is possibly linked to Joemocode consulting. — [mtg-judge.com](https://mtg-judge.com/), [landing](https://mtg-judge-landing.pages.dev/)
- **MTJudge (mtjudge.app)**: identifies cards, fetches Oracle text, and searches the CR including keyword abilities, SBAs and cross-referenced rules. Runs on a shared daily budget. Says "AI can make mistakes". — [mtjudge.app](https://mtjudge.app/)
- **MTG Agents (mtg-agents.com, © Stack Tech GesbR)**: a multi-agent system. Its rules FAQ (last updated 2026-08-25) names the rules agent "Trisha", with sources CR, RulesGuru, MTG Stack Exchange and Scryfall. A blog page refers to the Nissa (rules) and Karn (deck builder) agents and claims "21,000 questions answered". This appears to be the productized version of the Krempl Medium system: same agent naming and same source list, though the rules agent name differs between pages. — [mtg-agents rules FAQ](https://mtg-agents.com/rules-faq), [mtg-agents blog via search](https://mtg-agents.com/blog/community-and-discord)
- **Arcane Arbiter**: listed on an AI directory, with no details found. — [theresanaiforthat](https://theresanaiforthat.com/ai/arcane-arbiter/)

### Inferences
- The field is crowded with near-identical "CR + Scryfall + LLM + citations" builds, and Stack Sage's architecture is already more elaborate than most of them (planned expected rules, cross-reference hops, quote verification, confidence-gated second pass).
- The MTJudge feature list (keyword abilities, SBAs, cross-referenced rules) closely mirrors Stack Sage's gather stage.

### Gaps
- "MTGRulesLawyer" could not be found under that name.
- The Medium article body was blocked (HTTP 403), so the exact models and per-configuration numbers are unknown beyond the search snippet.
- I found no relevant Reddit threads (r/magicTCG, r/mtgrules, r/MTGJudge) with measured results. Search did not surface them.

## 2. What accuracy did each report, on what questions, how graded, and how independent?

### Takeaway
No public system has shown about 90% or better on independent, judge-written, RulesGuru-style questions. The reported results that look like 90%+ come from small (20 to 45 question), author-written or development-set evaluations, often AI-graded. The only RulesGuru-derived academic-style evaluation (graphrag-mtg-rules, n=57) reached 0.60 to 0.65 overall and 0.27 to 0.41 on multi-hop interaction questions. That makes Stack Sage's 67.6% on 1,406 RulesGuru questions, to my knowledge, the largest and most independent public-style measurement found. It is roughly on par with the best comparable figure (0.65).

### Cited Findings
- **graphrag-mtg-rules** (2026-09), 57 RulesGuru judge-curated questions, scored by an LLM judge (model unnamed) whose agreement with one human was 0.727. All-57 correctness: vector 0.60 [95% CI 0.47–0.71], graph 0.61 [0.48–0.73], hybrid 0.65 [0.52–0.76]. By category: definition_1hop (n=11) 0.73 / 0.91 / 0.91; legality_1hop (n=15) 0.80 / 0.93 / 0.93; interaction_multihop (n=22) 0.41 / 0.27 / 0.36. McNemar tests with Holm correction were all inconclusive. The minimum detectable effect at n=57 is about 0.20. — [GitHub graphrag-mtg-rules](https://github.com/brunoramosmartins/graphrag-mtg-rules)
- **dblodorn/mtg-judge** (October 2026): `qwen3:8b` with reasoning scored 73% on its hard-ruling set. The README gives both 38 and 39 cases, an internal inconsistency. Grading is on the answer and checked against the current CR or an official ruling; who graded is not stated. About 85–90% "cite the correct rule" on a 20-question basic set. `gemma2:9b` without reasoning scored 69% on the hard set. 14 local models were compared in `docs/benchmarks.md`. Self-reported. — [GitHub dblodorn/mtg-judge](https://github.com/dblodorn/mtg-judge)
- **D-Couch/mtg-judge** (2026): uses author-written frozen rubrics with "AI-assisted" reviews that are not human-validated. Results:
  - Gameplay suite: 12/20 → 20/20.
  - Mechanics suite: 14 and 13 of 20 → 18/20 on both seeds, after targeted retrieval priorities. Expected-evidence recall rose from 48.3% to 78.3%.
  - Novel suite: first reported as 20/20, revised to 17/20 on stricter re-review.
  - Held-out suite: 29/32 (about 91%).
  - The author says development results "are not accuracy claims for unseen questions". — [GitHub D-Couch/mtg-judge](https://github.com/D-Couch/mtg-judge)
- **Gutierrez DEV article** (2026-09-22): 30 author-written questions on printed vs. Oracle wording, format legality and historical rules, so mostly not gameplay interactions. 10 were held out. Graded blind by GPT-5.6 Sol (ChatGPT, a different vendor from the answering model), with the author also grading.

  | Metric | Lexical BM25 baseline | Structured agent |
  |---|---|---|
  | Holdout verdict correct | 1/10 | 9/10 |
  | Required rules cited (full suite) | 19/30 | 30/30 |
  | Unsupported citations | 6 | 0 |

  The blind judge agreed with the author on all 10 holdout verdicts. — [DEV Community](https://dev.to/joshua_gutierrez/i-built-a-magic-rules-agent-then-tried-to-prove-it-wasnt-guessing-d4n)
- **Krempl multi-agent (Medium, about mid-2025)**: 45 questions across categories Rules / Guardrail / Card Search, with rules questions graded by difficulty. "The best setup correctly answered ~90% of the questions". The 45 include guardrail and card-search items, so this is not a pure rules accuracy. The author notes 45 questions don't cover all edge cases. Grader and models unknown. — [Medium (search snippet)](https://medium.com/@fkrempl/evaluating-a-multi-agent-system-for-magic-the-gathering-rules-questions-d206044deef1)
- **MTG-Eval / MTG-Llama**: a GPT-4 judge on a 1–5 scale gave the base Llama-3-8B 1.62 and the fine-tuned model 1.79 (+10.5%), on a test subset of rules and interaction questions. Synthetic data, no human validation. — [GitHub JakeBoggs](https://github.com/JakeBoggs/Large-Language-Models-for-Magic-the-Gathering)
- **graphrag-mtg-rules on judge reliability**: pairwise head-to-head grading was withdrawn because the LLM judge reversed its verdict too often when answer positions were swapped (0.333 and 0.368, against a 0.20 limit). — [GitHub graphrag-mtg-rules](https://github.com/brunoramosmartins/graphrag-mtg-rules)
- A search summary attributed to one evaluation project the finding that "swapping the judge reversed two of the three gates on byte-identical answers". I could not confirm which project; the Gutierrez article does not describe a judge-swap test. — [search result summary; unverified]

### Inferences
- Comparing like for like, the evidence suggests interaction and multi-hop questions (RulesGuru L2/L3/Corner Case style) are where every system collapses to about 30–60%. Stack Sage's 57% L3 and 46% Corner Case look normal, not anomalous.
- The ~90% claims (D-Couch 29/32 held-out, Krempl ~90%, Gutierrez 9/10) all come from small author-built sets. With n=10–45, the 95% CIs are ±10–20 points, so none is evidence of 90% on judge-written questions.
- Stack Sage's own gap (94% in-house, 89% ruling-derived, 67.6% RulesGuru) mirrors the pattern across the field: author-written and ruling-derived sets overstate accuracy on independent judge-written questions.

### Gaps
- No project other than Stack Sage reports results on hundreds or more independent RulesGuru questions.
- The Krempl per-difficulty numbers and models are unknown because the page was blocked.
- The dblodorn hard-set grader is not stated.

## 3. What architectures did they use, and what did authors find helped or hurt?

### Takeaway
The dominant architecture is hybrid retrieval (BM25 + dense) over the CR plus exact card and ruling lookup, with an LLM that must cite. Agentic tool use, structured data and citation verification improved grounding in the small studies. Several findings stand out:
- More context did not help in one project.
- Knowledge-graph traversal did not beat vector retrieval.
- Surfacing official rulings mattered more than surfacing CR text for interaction questions.
- Vocabulary mismatch between player phrasing and CR wording is a key retrieval failure.

### Cited Findings
- **graphrag-mtg-rules**: the governing CR rule reached the context only 2/22 times on interaction questions for both vector and graph retrieval. The vector arm's context held a median of 25 rulings and zero CR rules, yet it answered interaction questions best (0.41). The author blames "vocabulary mismatch between question phrasing and rule text". Graph context was much smaller (744 vs. 3,892 tokens) with similar correctness, so provenance was "a usability gain, not a correctness gain". In MetaQA calibration, 39 of 82 failures were refusals and 19 were unparseable output. — [GitHub graphrag-mtg-rules](https://github.com/brunoramosmartins/graphrag-mtg-rules)
- **dblodorn**: "More retrieved context did not score better", so the budget was capped at k=4 and 3,000 characters. The search also runs a second query with card names replaced by their Oracle text. It uses parent-section expansion and MMR deduplication. Citations not found in the retrieved context are dropped and lower the confidence. If the reasoning budget runs out, it re-answers without reasoning. A remaining open failure (Blood Moon + Urza's Saga) is attributed to retrieval. Reasoning `qwen3:8b` (73%) beat non-reasoning `gemma2:9b` (69%). — [GitHub dblodorn/mtg-judge](https://github.com/dblodorn/mtg-judge)
- **D-Couch**:
  - Targeted retrieval priorities for specific mechanics (mana value, initiative, spell copies) raised mechanics accuracy from 13–14/20 to 18/20 and evidence recall from 48% to 78%. Keeping related rules available had to be balanced so niche mechanics like casualty were not crowded out.
  - Prioritizes Oracle text and related rule clauses over dated rulings.
  - Low reasoning effort was kept after repeated 20/20 runs; an experimental adaptive mode uses higher effort for "risky interaction types".
  - A stronger "ask for clarification" instruction did not help (29/32 vs. 30/32) and was reverted.
  - "A matching citation shows the source exists, but not that the answer interpreted it correctly." — [GitHub D-Couch/mtg-judge](https://github.com/D-Couch/mtg-judge)
- **Gutierrez**: moving from a single BM25 pass to a structured tool-using agent (up to 10 steps, following references between documents) took holdout verdicts from 1/10 to 9/10. Missing definitions caused errors ("restricted" was misread as "banned"). A jump in card retrieval from 1/20 to 20/20 came mostly from fixing a parser bug, not the model. A Qwen3 configuration failed tool calls across three runs. A holdout used to debug the evaluator is no longer a holdout. — [DEV Community](https://dev.to/joshua_gutierrez/i-built-a-magic-rules-agent-then-tried-to-prove-it-wasnt-guessing-d4n)
- **Krempl / MTG Agents**: an orchestrator with specialist agents. The rules agent searches the CR, Wikipedia, Stack Exchange and RulesGuru.org. Note that RulesGuru as a retrieval source would contaminate any RulesGuru-based evaluation. — [Medium snippet](https://medium.com/@fkrempl/evaluating-a-multi-agent-system-for-magic-the-gathering-rules-questions-d206044deef1), [mtg-agents rules FAQ](https://mtg-agents.com/rules-faq)
- **Poppo9/rag-mtg**: the author doubts RAG is the right paradigm and lists "full rules context" testing as a TODO. — [GitHub rag-mtg](https://github.com/Poppo9/rag-mtg)
- **simonboudreault plugin**: bundles the entire CR text as a skill reference, so Claude reads it directly, closer to a long-context or file-tool approach. No evals were published. — [GitHub simonboudreault](https://github.com/simonboudreault/mtg-rules-judge)
- **VM-Judge**: takes the opposite approach, a fully deterministic engine with no LLM. It refuses rather than guesses on unparsed Oracle text. — [GitHub VM-Judge](https://github.com/Maxalon/VM-Judge)
- **MTG-Llama**: fine-tuning a small model on synthetic QA gave only a marginal gain (1.62 → 1.79 out of 5). — [GitHub JakeBoggs](https://github.com/JakeBoggs/Large-Language-Models-for-Magic-the-Gathering)
- **Isaac King** (undated Manifold comment): GPT-3 "cited rules that don't exist" even with example Q&As in the prompt. Prompt variants were not significantly better. — [Manifold](https://manifold.markets/IsaacKing/will-ai-be-able-to-accurately-answe)

### Inferences
- No public project combined Stack Sage's strongest ingredients (expected-rule planning, cross-reference hops, quote verification) with a frontier reasoning model at high effort and measured it on RulesGuru. The best-attested accuracy lever in these sources is model and reasoning strength plus retrieval of the right rulings or rules, not graph structure or longer context.
- Two findings apply directly to Stack Sage's weak topics (layers, SBAs, replacement effects): rulings were more useful than CR text for interactions (graphrag), and per-mechanic retrieval priorities helped (D-Couch). Candidates are topic-specific retrieval or "playbooks" for those topics, plus rewriting the query into CR vocabulary.
- No project reported a controlled comparison of full CR in long context against RAG. That remains an open question worth testing for Stack Sage.

### Gaps
- No public ablation was found that compares frontier models (GPT-5.x, Claude Opus/Sonnet 4.x, Gemini 3.x) at high reasoning effort on MTG rules.
- No source quantified the effect of a confidence-gated second pass or self-consistency voting on MTG rules accuracy.

## 4. Has anyone evaluated LLMs on RulesGuru questions? Manifold markets and frontier-model tests

### Takeaway
Isaac King, the RulesGuru creator, runs a Manifold market whose YES bar is ≥90% correct answers on 20 random unreleased RulesGuru questions, plus ≥50% good explanations. It traded at 93% on 2026-11-16 for "before 2030" and has not resolved. King's documented tests are on GPT-3 and ChatGPT and were poor. The only recent public check in the comments is an informal claim that Gemini 3 Pro got 10/10 RulesGuru questions, from a commenter who admits not knowing MTG well. Outside Stack Sage, the only systematic RulesGuru-based evaluation found is graphrag-mtg-rules (n=57).

### Cited Findings
- **Market**: "Will AI be passable at answering Magic: The Gathering rules questions before 2030?" by Isaac King, 93% on 2026-11-16; an earlier search snippet showed 89%. — [Manifold](https://manifold.markets/IsaacKing/will-ai-be-able-to-accurately-answe)
- **Criteria**: resolves YES if by the start of 2030 King has access to a system giving correct answers and explanations in natural English.
  - The test is 20 random unreleased RulesGuru questions, with card text supplied if needed.
  - At least 90% of answers must be correct.
  - At least 50% of explanations must clearly and correctly explain the answer. They must not be "blatantly wrong" (e.g., citing irrelevant or nonexistent rules); small omissions are OK.
  - The questions are unreleased so the AI cannot read answers off RulesGuru.
  - A 2025-02-21 update (per Manifold's AI summary of a creator comment) made the criteria stricter and points to a linked page that replaces them. I could not see that page. — [Manifold](https://manifold.markets/IsaacKing/will-ai-be-able-to-accurately-answe)
- **Tests reported in the comments** (comment dates not visible):
  - GPT-3 (King): nonsensical answers and nonexistent rules.
  - ChatGPT, version unspecified (Mikhail Doroshenko), 5 questions. King's grading: Q1 "Completely wrong" (misidentified the Emrakul trigger's controller, reasoning contradicted the answer), Q2 correct, Q3 correct with an "iffy but correct" explanation, Q4 wrong (likely bad card text supplied), Q5 correct. King: the questions were easy, ChatGPT "got lucky", and it was "obviously not remotely capable of handling even intro level questions". Mikhail had graded the Q2 and Q3 explanations as wrong, so even the human graders disagreed.
  - Gemini 3 Pro (Lee Bousfield), 10 RulesGuru questions, "seemed to get all of them right", with the caveat that he doesn't know MTG well. Not verified by King.
  - King later said: "Doesn't seem to be getting better." — [Manifold](https://manifold.markets/IsaacKing/will-ai-be-able-to-accurately-answe)
- **Companion market**: "Will AI be superhuman at MTG rules by the end of 2030?", 86% on 2026-11-16. It resolves YES if AI is "consistently better than me and any other human across all rules-related tasks". King, undated: "I know a few people who are trying this, but no luck thus far". He would sell a working rules AI for about $50k, i.e. it has low economic value. — [Manifold](https://manifold.markets/IsaacKing/will-ai-be-superhuman-at-mtg-rules)
- King has called nissa.planeswalkercompanion.com (non-AI) the "current state of the art". He also noted that Arena's engine is simpler than the full rules and that finding legal blocker declarations is NP-hard. — [Manifold](https://manifold.markets/IsaacKing/will-ai-be-able-to-accurately-answe)
- The "How will this market's AI clarifications cause it to resolve?" markets are about Manifold's AI-generated clarifications, not MTG. — [Manifold](https://manifold.markets/IsaacKing/how-will-this-markets-ai-clarificat)
- The Krempl / MTG Agents system uses RulesGuru.org as a retrieval source, not as an evaluation set. — [mtg-agents rules FAQ](https://mtg-agents.com/rules-faq)
- A targeted search for "RulesGuru" with GPT, Claude, Gemini or o3 accuracy returned nothing relevant. — [search, 2026-11-16]

### Inferences
- King's bar (18/20 correct, about 90%) is effectively the Stack Sage goal. With n=20, a system with a true accuracy of about 80% passes roughly 21% of the time. A true accuracy of about 90% passes only about 68% of the time (the binomial chance of at least 18/20). Reliably clearing the market would need true accuracy in the low-to-mid 90s on RulesGuru-difficulty questions.
- The Gemini 3 Pro anecdote is the only hint that a frontier reasoning model alone might do well, but it is n=10, unverified, and on questions possibly visible online.

### Gaps
- The updated criteria page linked on 2025-02-21 was not visible, so exact current details are uncertain (e.g., difficulty mix, explanation rules, tool access).
- Comment dates were not visible.
- I found no published systematic test of GPT-5.x, Claude 4.x or o-series on RulesGuru.

## 5. Wizards of the Coast's patent on an AI rules assistant

### Takeaway
WotC filed a US application for a "virtual artificial intelligence-based gameplay assistant". A player asks a rules question, the chatbot computes an answer with a confidence score, and depending on that score it either gives a ruling or asks for more details. This is essentially confidence-gated clarification.

### Cited Findings
- Application US-20260045140-A1, filed 2025-10-07 and published 2026-02-12, applicant Wizards of the Coast. Figure 6 shows a smartphone chatbot answering a Tom Bombadil + Elspeth Conquers Death interaction. — [Draftsim, A.L. Walser, 2026-04-28](https://draftsim.com/mtg-ai-assistant-wotc/)
- The article does not describe an LLM, knowledge base or game-state tracking as claimed components. Deployment ideas (Companion app, paper play; unlikely for Arena or MTGO, which already have engines) are the author's speculation, and there is no official WotC statement. — [Draftsim](https://draftsim.com/mtg-ai-assistant-wotc/)

### Inferences
- The patent's confidence → clarify-or-answer loop matches Stack Sage's confidence-gated second pass. One difference: WotC routes low confidence to asking the user, while Stack Sage re-reasons. For benchmark questions where the scenario is fully specified, asking cannot help. D-Couch's experiment found a stronger clarification prompt did not improve accuracy.

### Gaps
- The patent's full claims, inventors and details were not read directly (only the Draftsim summary), and Google Patents was not fetched.

## 6. How do MTG Arena / MTGO engines and judge tools relate? Any LLM + engine work?

### Takeaway
LLM–engine combinations so far are for play, not rules QA. mage-bench lets LLMs play through the XMage engine, and a Yu-Gi-Oh MCP server exposes EDOPro's engine. The one MTG rules-QA project using an engine (VM-Judge) uses no LLM. Engines are imperfect oracles: Arena simplifies the rules, and community engine scripts can be buggy.

### Cited Findings
- **mage-bench** (Show HN, around 2026-02): LLMs play MTG via MCP tools, with the open-source XMage engine enforcing the rules. Models include Haiku, GPT-5.2, Opus and Gemini. Opus does post-game "blunder review". The author said models "historically" hallucinated card effects until Oracle text was added. Commenters:
  - "The 3rd LLM acting as judge helps but even it is wrong a lot of the time" (spullara).
  - Older models had weak card recall (jeffwadsworth).
  - The author: LLMs are probably not good enough to beat "very basic decision-tree AIs". — [HN](https://news.ycombinator.com/item?id=47049227)
- **VM-Judge**: a deterministic engine (stack, triggers, targets, SBAs) with rule-cited traces and verified CR numbers. It refuses on unknown Oracle text and has no LLM. — [GitHub VM-Judge](https://github.com/Maxalon/VM-Judge)
- **Isaac King**: Arena's rules engine is simpler than the full rules and not perfect, and legal blocker search is NP-hard. — [Manifold](https://manifold.markets/IsaacKing/will-ai-be-able-to-accurately-answe)
- **YGO analog**: the ygo-judge MCP lets Claude use EDOPro's engine. Its docs say Project Ignis scripts follow OCG rulings, TCG rulings sometimes differ, and scripts can have bugs, especially for new cards. — [glama ygo-judge](https://glama.ai/mcp/servers/lukaznj/ygo-judge)
- The Draftsim author considers a WotC assistant unlikely for Arena or MTGO because those platforms already have engines. — [Draftsim](https://draftsim.com/mtg-ai-assistant-wotc/)

### Inferences
- An engine-as-tool (e.g., Forge or XMage simulation of a described board state) is unexplored for MTG rules QA. It could in principle check layer, SBA and replacement outcomes, but translating natural language into game state is the hard part, and engines have gaps.

### Gaps
- Nothing was found combining LLMs with Cranial Insertion archives, judge apps, or the Arena/MTGO engines for QA.
- Cranial Insertion was not investigated as a dataset in this pass.

## 7. Analogous game-rules QA benchmarks for other games

### Takeaway
No real rulebook-QA benchmark for Yu-Gi-Oh!, Pokémon TCG or board games was found with published LLM accuracy. The closest analogs are synthetic or real-world rule-following benchmarks: BoardgameQA (defeasible reasoning) and RuleArena (816 problems). Both show frontier LLMs failing at multi-rule application, with tools helping substantially.

### Cited Findings
- **BoardgameQA** (arXiv 2306.07934, 2023): synthetic board-game scenarios with conflicting rules resolved by preferences, labeled proved / disproved / unknown. LMs "perform poorly" with conflicting information even after fine-tuning. It is not real rulebook QA. — [arXiv](https://arxiv.org/html/2306.07934)
- **RuleArena** (arXiv 2412.08972, ACL 2025): 95 rules, 816 problems across airline baggage fees, NBA transactions and taxes. GPT-4o and Claude-3.5 Sonnet "mostly fail". Failures are choosing the wrong one of similar rules and arithmetic slips. Tools for math and logic raise performance significantly. — [arXiv](https://arxiv.org/html/2412.08972v2)
- **Play-focused game benchmarks**: GAMEBoT (eight games, assesses intermediate reasoning), Codenames as a benchmark, Qi Town (LLM vs. LLM Elo). These concern play, not rules QA. — [GAMEBoT](https://arxiv.org/pdf/2412.13602), [Codenames](https://arxiv.org/html/2412.11373v1), [Qi Town](https://arxiv.org/pdf/2508.04720)
- **Pokémon**: PTCG-Bench (LLM agents playing Pokémon TCG). Gemini 3.1 Pro had a Glicko-2 rating of 1854 vs. GPT-5.4 Nano at 1237. The Pokémon Company runs a Kaggle AI battle challenge about play, not rulings. — [themoonlight review](https://www.themoonlight.io/es/review/ptcg-bench-can-llm-agents-master-pokmon-trading-card-game), [letsdatascience](https://letsdatascience.com/news/pokemon-co-launches-tcg-ai-battle-challenge-5815ece4)
- **Yu-Gi-Oh**: OmniJudge claims a "deterministic logic kernel" AI judge in internal alpha (unverified). A community "fusion-helper-tool" judge site publishes rulings and an RC-1 exam. No accuracy benchmarks were found. — [OmniJudge](https://solitary-pine-e686.pages.dev/), [fusion-helper-tool](https://fusion-helper-tool.onrender.com/judge/rc-1-exam/)
- **Other MTG LLM papers on arXiv** are about drafting or play, not rules: UrzaGPT (2508.08382), DraftFM (2608.19568), MTG Causal RL benchmark (2605.06066). — [UrzaGPT](https://arxiv.org/pdf/2508.08382), [Causal RL](https://arxiv.org/html/2605.06066v1)

### Inferences
- RuleArena's failure taxonomy (wrong but similar rule selected; correct rule misapplied) matches the likely error modes in Stack Sage's weakest topics: layers, SBAs and replacement effects, where similar rules compete. Its finding that deterministic tools help suggests explicit procedural scaffolds (e.g., a layer-ordering checklist, an SBA checklist, replacement-effect ordering per CR 616) could be the MTG equivalent.

### Gaps
- No Yu-Gi-Oh!, Pokémon or board-game rulebook QA benchmark with LLM accuracy numbers was found. Updated RuleArena results for 2025–2026 frontier or reasoning models were not checked.
