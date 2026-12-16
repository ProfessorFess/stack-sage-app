# High-accuracy QA in rule-heavy domains, and retrieval design for long hierarchical rulebooks

Scope note: research done November 2026 in about 16 search/fetch calls. Results from older, weaker models (GPT-3/GPT-4/PaLM era, 2023) are flagged. Several numbers come from search-result summaries rather than full papers; these are marked "(summary only)". Topics that were not reached are listed under Gaps rather than filled in from memory.

## 1. What rule-application benchmarks (RuleArena, SARA, LegalBench, BoardgameQA) show about LLM accuracy and what helps

### Takeaway
In every rule-application benchmark found, models recall rules better than they apply them. The big gains came from three things: using a reasoning model instead of a chat model, adding even one worked example, and keeping distractor rules out of the context. RuleArena's error analysis splits failures into three kinds: missed conditional ("non-essential") rules, confusion between similar rules, and errors in computing or composing intermediate results. These map closely onto Stack Sage's sequencing errors.

### Cited Findings
**RuleArena** (Zhou et al., arXiv 2412.08972, v1 Dec 2024, v2 May 2025):
- RuleArena has 95 rules and 816 test problems in three domains: American Airlines baggage fees, NBA trades under the 2023 CBA, and US income tax (IRS). Ground truth for Airline and Tax comes from rule-based scripts. — [RuleArena arXiv](https://arxiv.org/html/2412.08972v2)
- Accuracy at Level 1/2/3 (Table 3):
  - Airline, GPT-4o: 0-shot 0.02/0.00/0.00, 1-shot 0.32/0.16/0.05.
  - Airline, Claude-3.5 Sonnet: 1-shot 0.29/0.30/0.11.
  - Airline, o1-preview: 0-shot 0.54/0.37/0.21, 1-shot 0.63/0.55/0.46.
  - Tax, GPT-4o: 0-shot 0.42/0.07/0.00, 1-shot 0.57/0.07/0.00.
  - Tax, Claude-3.5 Sonnet: 1-shot 0.64/0.16/0.00.
  - Tax, o1-preview: 0-shot 0.72/0.28/0.19, 1-shot 0.68/0.33/0.24.
  - NBA, o1-preview: 0-shot 0.44/0.47/0.24. NBA scores for all models fall between 0.10 and 0.58.
  - — [RuleArena arXiv](https://arxiv.org/html/2412.08972v2)
- The only reasoning model tested (o1-preview) led most cells by a wide margin. All models tested are now 2024-generation and superseded. — [RuleArena arXiv](https://arxiv.org/html/2412.08972v2)
- Failure modes (described qualitatively, with partial metrics):
  - Rule recall failures: models skip "non-essential" rules that apply only under specific conditions, such as overweight or oversize fees. Average rule recall was 0.721 (Airline), 0.308 (NBA) and 0.900 (Tax).
  - Confusion between similar rules: mainly in NBA, for example Mid-Level Exception vs Bird Rights.
  - Rule application and computation errors: mean application correctness was 0.798 (Airline) and 0.828 (Tax), and compositional rules that aggregate intermediate results scored notably lower.
  - Models had high precision (they rarely invoked irrelevant rules) but low recall.
  - — [RuleArena arXiv](https://arxiv.org/html/2412.08972v2)
- Interventions:
  - 1-shot examples improved accuracy on Airline, Tax and easy NBA problems. On harder NBA problems they raised precision and recall but lowered accuracy.
  - Rewriting tabular rules as if-then text improved recall but barely changed accuracy.
  - Irrelevant distractor rules "significantly degrade" performance; the figures are in Appendix D.2.4, which was not read.
  - A Python interpreter tool gave a "significant performance boost"; figures are in Appendix D.2.5, not read.
  - — [RuleArena arXiv](https://arxiv.org/html/2412.08972v2)

**SARA tax statutes** (JHU):
- SARA is nine sections of the US tax code. A hand-written Prolog translation of the statutes gets 100% accuracy. GPT-3 did poorly (2023, old model). — [Blair-Stanek et al., "Can GPT-3 Perform Statutory Reasoning?"](https://arxiv.org/pdf/2302.06100)
- GPT-4 (2023) answered 186 of 276 true/false SARA cases correctly, which is 67%. — [Tax Notes, Aug 2023](https://www.taxnotes.com/featured-analysis/openai-cribbed-our-tax-example-can-gpt-4-really-do-tax/2023/08/11/7h0hc)
- 2025 results on 100 SARA tax-calculation cases, direct solving with no symbolic solver (correct/wrong):

  | Model | Correct | Wrong |
  |---|---|---|
  | GPT-5 | 76 | 24 |
  | DeepSeek-R1 | 74 | 26 |
  | o3 | 56 | 44 |
  | GPT-4.1 | 48 | 52 |
  | DeepSeek-V3 | 22 | 78 |

  Reasoning models beat chat models at direct solving. — [Jurayj, Holzenberger, Van Durme, "Language Models and Logic Programs for Trustworthy Tax Reasoning", arXiv 2508.21051 v3](https://arxiv.org/html/2508.21051v3)

**LegalBench** (Guha et al., 2023):
- LegalBench has 162 tasks organised by IRAC stage. Of 20 models, GPT-4 was best. Rule-application was the hardest category. Claude-1 nearly matched GPT-4 on rule-recall. These are 2023-era models. — [LegalBench arXiv 2308.11462](https://arxiv.org/pdf/2308.11462v1.pdf) (summary only)
- Chain of Logic (2024): existing prompting methods can resolve each rule element correctly and still reach the wrong final answer. The paper proposes decomposing a rule into its elements and then recombining them with explicit logic. — [Chain of Logic, arXiv 2402.10400](https://arxiv.org/html/2402.10400v2)
- An ICML 2026 paper on "condition trees" reports GPT-4o at 76.4% baseline on 14 LegalBench rule-application tasks. It finds that models can recall legal rules but consistently misapply them on multi-condition fact patterns. — [ICML 2026, "When Condition Trees Help LLMs Apply Legal Rules"](https://icml.cc/virtual/2026/80604) (summary only; the size of the effect of condition trees was not verified)

**BoardgameQA** (Kazemi et al., Google, 2023):
- Each example has facts, contradictory rules and preferences over those rules, so answering requires defeasible reasoning to resolve conflicts. The authors found that preference understanding and defeasible reasoning "do not appear out of the box" in pretrained LMs, few-shot did worst, and accuracy fell sharply at reasoning depths 2–3. These are PaLM-era models. Exact figures (about 33% few-shot for PaLM 540B) come from an aggregator and were not verified. — [BoardgameQA arXiv 2306.07934](https://arxiv.org/abs/2306.07934); [ICML 2023](https://icml.cc/virtual/2023/27229)

### Inferences
- The RuleArena pattern matches Stack Sage's own analysis: models skip conditional rules that only apply in special circumstances and fail at composition. In MTG terms, the conditional rules are things like state-based actions, replacement-effect application order and "can't beats can". Composition failures correspond to multi-step casting procedures and layer ordering.
- The large jump from non-reasoning to reasoning models on rule tasks (GPT-4o 0.02 vs o1-preview 0.54 on Airline L1; GPT-4.1 48 vs GPT-5 76 on SARA) suggests testing higher reasoning effort on gpt-5.4-mini, or a larger reasoning model on hard questions only. Stack Sage currently runs at low effort, which may give up much of this gain. This is cheap to measure.
- 1-shot gains in RuleArena were often 10–30 points for non-reasoning models. Worked examples are among the highest-value additions (see section 4).
- BoardgameQA's conflict-resolution-with-preferences structure resembles MTG precedence questions: timestamps, dependency in layers, "can't" overriding "can", and controller choice for replacement effects. The literature says this does not come for free and degrades with depth.
- MTG has a specific risk because of distractor rules. A 23k-token context with a fixed core-rules block plus BM25/vector hits likely contains many near-miss rules. RuleArena and Chroma (section 3) both find that semantically similar distractors hurt.

### Gaps
- RuleArena's appendix numbers were not read: distractor-rule ablation (D.2.4), Python-tool ablation (D.2.5), and relevant-rules-only vs all-rules.
- Not researched in this pass: RuLES (Mu et al.), RuleBench, LogicBench, CUAD and BAR exam figures, and GameQA or other board-game rulebook QA benchmarks. No published academic MTG rules QA benchmark was found (see section 2).
- No benchmark result was found for 2026-generation models (GPT-5.x, Claude 4.x) on RuleArena itself.

## 2. Neuro-symbolic and formalization approaches, including MTG formalizations

### Takeaway
Formalization works best on clean, closed-world synthetic rules. Examples: LINC with GPT-4 reached 98% on ProofWriter, and hand-written Prolog gets 100% on SARA. On realistic text the gains shrink or reverse; on FOLIO, LINC was no better than chain-of-thought. In the best 2025 tax study, symbolic parsing mostly turned wrong answers into abstentions rather than adding correct answers, and it depended on hand-built gold formalizations of the statutes. For a 300-page Comprehensive Rules (CR) plus tens of thousands of cards, full formalization is not realistic for a student project. Its most transferable use is as a verifier or abstention signal.

### Cited Findings
- **LINC** (Olausson et al., EMNLP 2023): the LLM translates premises into first-order logic, Prover9 does the deduction, and the system takes a majority vote over K=10 translations.
  - On ProofWriter, GPT-3.5 reached 96.4% and GPT-4 98.3% with LINC. An overview reports 72.2% for GPT-4 with chain-of-thought (summary only).
  - On FOLIO, GPT-4 with LINC was "comparable to CoT, with no statistically significant difference".
  - LINC and chain-of-thought have "distinct and complementary failure modes". Most LINC errors were syntax errors or improper representations.
  - — [LINC arXiv 2310.15164](https://arxiv.org/pdf/2310.15164)
- A 2026 re-verification study reported that about 39% of FOLIO instances contain annotation errors; another estimate puts it at about 11%. Benchmark noise complicates comparisons between symbolic methods and chain-of-thought. — [LINC search results / follow-up](https://arxiv.org/pdf/2511.11816) (summary only; conflicting estimates)
- **LLM to Prolog for tax** (Jurayj et al., arXiv 2508.21051, 2025), 100 SARA cases, correct/wrong/abstain, without gold statutes:

  | Model | Direct | Parsed to Prolog |
  |---|---|---|
  | o3 | 56/44/0 | 75/15/10 |
  | GPT-5 | 76/24/0 | 53/13/34 |
  | GPT-4.1 | 48/52/0 | 39/31/30 |
  | DeepSeek-R1 | 74/26/0 | 38/10/52 |

  Abstention means the Prolog failed to execute or timed out. — [arXiv 2508.21051 v3](https://arxiv.org/html/2508.21051v3)
- Same paper, with gold (hand-translated) statutes and retrieved exemplar cases: the best result was GPT-5 few-shot at 86/9/5. Chat models did better at few-shot parsing than reasoning models, possibly because "long reasoning chains distract from simpler translation". Requiring two independent methods to agree improved selectivity; for example, DeepSeek-R1 Direct+Direct gave 66/12/22. The authors note that gold results "require manual translation of the statutes and a set of representative cases". — [arXiv 2508.21051 v3](https://arxiv.org/html/2508.21051v3)
- **Catala** (a programming language for law): GPT-4.1 with few-shot prompting produced syntactically valid Catala for French tax law 88.8% of the time. This measures compilation, not logical correctness. Related 2025 NLLP work finds that LLMs still struggle with the contextual meaning of tax law. — [NLLP 2025 "Translating Tax Law to Code with LLMs"](https://aclanthology.org/2025.nllp-1.4/); [SPLASH/ProLaLa 2024](https://2024.splashcon.org/details/prolala-2024-papers/4/Large-Language-Models-for-Executable-Tax-Code-Generation) (summary only)
- **MTG formalization:** Churchill, Biderman and Herrick showed that MTG is Turing complete. They embed a Turing machine in a tournament-legal game, so determining the winning strategy is non-computable in general. Published at FUN 2021, preprint 2019. — [arXiv 1904.09828](https://arxiv.org/abs/1904.09828v1); [LIPIcs FUN 2021](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.FUN.2021.9)
- **Existing hobby and open-source MTG judges** (not peer-reviewed; numbers not comparable to each other):
  - VM-Judge answers with a deterministic rules engine that cites a rule for each step, and reports answered/refused/wrong counts.
  - aleiruiz/MTGRulesLawyer scored 79% on 45 graded questions, using an LLM grader.
  - dblodorn/mtg-judge scored 73% on 38 hard rulings using local qwen3:8b.
  - — [VM-Judge](https://github.com/Maxalon/VM-Judge); [MTGRulesLawyer PR #68](https://github.com/aleiruiz/MTGRulesLawyer/pull/68); [dblodorn/mtg-judge](https://github.com/dblodorn/mtg-judge)

### Inferences
- The tax result is the most relevant evidence. With frontier reasoning models, translating to a symbolic solver sharply cut wrong answers (o3: 44 to 15; GPT-5: 24 to 13), but GPT-5 lost correct answers (76 to 53). Formalization therefore acts mainly as a trust and abstention mechanism, not an accuracy booster, unless hand-built gold formalizations exist.
- For MTG, a full symbolic engine already exists in open-source game simulators such as Forge and XMage. But Turing completeness, about 30k cards and per-card scripting make "LLM translates the question into an engine scenario" a large project with translation risk at every step.
- A narrower formalization is more plausible. One option is to have the LLM fill a structured template, such as the casting-procedure steps of rule 601.2a–i or a layer-assignment table for each continuous effect, and check it deterministically.
- The finding that two independent methods agreeing improves selectivity supports a cheap self-consistency or abstain policy. For example: answer twice with different prompts or exemplars, and flag or escalate when the answers disagree.
- LINC's "complementary failure modes" finding suggests that ensembling symbolic and chain-of-thought answers helps more than replacing one with the other.

### Gaps
- Logic-LM, SatLM, PAL and program-of-thought numbers were not retrieved in this pass. Logic-LM's own figures did not surface.
- No source was found on the accuracy of Forge or XMage as rules oracles, or on using them as an LLM tool.
- No formal specification of the MTG CR (Lean, ASP or similar) was found beyond the Turing-completeness construction.

## 3. Retrieval over long hierarchical rulebooks: long context vs RAG, structure-aware and agentic retrieval

### Takeaway
At about 250k tokens, the full CR is above the roughly 200k-token threshold Anthropic suggests for "just put it all in the prompt". Long-context studies (NoLiMa, Chroma's "context rot") show accuracy falling well before the advertised window, especially when the question and the needed text share little vocabulary. That is exactly the case for MTG interaction questions.

The one MTG-specific retrieval experiment found (graphrag-mtg-rules on RulesGuru questions) shows that the governing CR rule was reached for only 2 of 22 multi-hop interaction questions, by both graph and vector retrieval. This supports measuring rule recall in context before redesigning. Agentic retrieval, where the model calls a lookup tool, beats fixed retrieval in recent legal studies, at higher token cost. RAG alone does not remove hallucination: commercial legal RAG tools were accurate only 42–65% of the time.

### Cited Findings
- **Anthropic Contextual Retrieval** (Sep 19, 2024):
  - If the knowledge base is under about 200k tokens (about 500 pages), include all of it and use prompt caching.
  - Measured as top-20 retrieval failure (1 − recall@20), averaged across domains: embeddings alone 5.7%; contextual embeddings 3.7% (−35%); plus contextual BM25 2.9% (−49%); plus a Cohere reranker (top-150 reranked to top-20) 1.9% (−67%).
  - Of 5, 10 and 20 chunks, 20 worked best.
  - — [Anthropic, "Introducing Contextual Retrieval"](https://www.anthropic.com/news/contextual-retrieval)
  - Caveat: the metric is "did the single golden chunk appear in the top-k", which is narrow. — [Almond AI response](https://medium.com/almond-ai/responding-to-anthropics-contextual-retrieval-for-rag-apps-why-context-is-not-all-you-need-af503985aa55)
- **NoLiMa** (Modarressi et al., ICML 2025): in this needle-in-a-haystack variant, the question and the needle share minimal word overlap. Of 12 models claiming at least 128k context, 10 fell below 50% of their short-context baseline by 32k tokens. GPT-4o went from 99.3% to 69.7%. GPT-4.1 improves but still "declin[es] rapidly on contexts that are relatively short compared to their claimed context length". Reasoning models and chain-of-thought do not fix this. Distracting literal matches "severely impair" accuracy. — [NoLiMa arXiv 2502.05167](https://arxiv.org/html/2502.05167v3); [ICML 2025](https://icml.cc/virtual/2025/poster/46685)
- **Chroma "Context Rot"** (Hong, Troynikov, Huber, Jul 14, 2025): tested 18 LLMs including GPT-4.1, Claude 4, Gemini 2.5 and Qwen3. Performance varies significantly with input length even on simple tasks, and semantically similar distractors hurt more as input grows. — [Chroma Research](https://research.trychroma.com/context-rot) (summary only; per-model numbers not verified)
- **Long context vs RAG:**
  - Li et al. (EMNLP 2024 industry track): long context beat RAG on average when sufficiently resourced; RAG was much cheaper. Their Self-Route method lets the model decide between RAG and full context, and nearly matched long-context quality at much lower cost. — [arXiv 2407.16833](https://arxiv.org/abs/2407.16833)
  - Li, Cao, Ma, Sun (Dec 2024) revisit the question and find RAG has advantages on some query types. ChatQA2 and OP-RAG argue that RAG with enough top-k chunks can beat long context. — [arXiv 2501.01880](https://arxiv.org/pdf/2501.01880)
- **graphrag-mtg-rules** (open-source; 57 RulesGuru questions; models unnamed): judge-scored correctness, vector / graph / hybrid:

  | Stratum | Vector | Graph | Hybrid |
  |---|---|---|---|
  | All 57 | 0.60 | 0.61 | 0.65 |
  | definition_1hop | 0.73 | 0.91 | 0.91 |
  | legality_1hop | 0.80 | 0.93 | 0.93 |
  | interaction_multihop | 0.41 | 0.27 | 0.36 |

  - The graph reached the governing rule on only 2 of 22 interaction questions; the vector arm reached the same 2.
  - The vector arm drew mostly on card rulings, with a median of zero CR rules in context.
  - The graph used 744 tokens on average, versus 3,892 for vector.
  - At n=57, the minimum detectable effect was about 0.20, so all results were "inconclusive".
  - — [graphrag-mtg-rules](https://github.com/brunoramosmartins/graphrag-mtg-rules)
- **Agentic or planned retrieval in law:**
  - Legal-R1 reports that active retrieval planning beats a fixed retriever on LexEval and LawBench. — [Legal-R1 arXiv](https://arxiv.org/html/2610.18611v1)
  - An agentic RAG system with statute and case lookup tools reported 95.33% (286/300) on 2025–26 Korean bar civil-law questions. It cost more tokens and tool calls. — [ResearchGate](https://www.researchgate.net/publication/412158191_Agentic_RAG_for_Legal_Question_Answering_in_Civil_Law_Evidence_from_the_Korean_Bar_Examination) (summary only; text was garbled in extraction, so verify)
  - BM25 and dense retrievers recognize gold passages poorly on legal benchmarks such as Bar Exam QA and Housing Statute QA. — [LRAGE arXiv 2504.01840](https://arxiv.org/html/2504.01840v1); [Reasoning-focused legal retrieval benchmark arXiv 2505.03970](https://arxiv.org/html/2505.03970)
  - On a French tax benchmark, plain RAG barely beat no retrieval (2.7% vs 3.0% strict accuracy) because it surfaced the wrong version of each provision. A date-conditioned retriever reached 98.3%. This shows retrieval failure can be structural rather than a matter of ranking. — [arXiv 2608.09393](https://arxiv.org/html/2608.09393v1) (summary only)
- **Stanford RegLab/HAI legal RAG study** ("Hallucination-Free?", preregistered, 200+ queries, updated May 30 2024, published in the Journal of Empirical Legal Studies 2025):
  - Lexis+ AI was accurate 65% of the time and hallucinated about 17%.
  - Westlaw AI-Assisted Research was accurate 42% and hallucinated about 33%.
  - Conclusion: RAG does not eliminate hallucinations. Vendors dispute the methodology.
  - — [Law.com](https://law.com/legaltechnews/2024/06/04/updated-stanford-report-finds-high-hallucination-rates-on-westlaw-ai); [Law360](https://www.law360.com/articles/1840796/nearly-1-in-5-queries-cause-legal-ai-tools-to-falsify-info)

### Inferences
- **Stuffing the whole CR is not recommended.** At about 250k tokens it exceeds the 200k rule of thumb, and NoLiMa/context-rot show degradation by 32k when the question and the rule text don't share words. "Does the stack resolve before damage?" rarely shares words with 608.2 or 117.3. It is also costly per question.
- A middle path is a curated "always include" core of perhaps 30–60k tokens: priority (117), casting (601), resolution (608), SBAs (704), replacement (614), triggers (603), layers (613), combat skeleton. Pair it with prompt caching and test whether quality drops. The current fixed core block is already a version of this; the question is size and selection.
- **Measure before redesigning.** Stack Sage's 73% vs 58% split by "cites a gold rule" matches the graphrag-mtg-rules finding that interaction questions rarely surfaced the governing rule. A cheap diagnostic: for each RulesGuru question with gold rule numbers, check whether those rules (or their parents) were in the 23k context, then split accuracy by in-context vs not. This separates retrieval failures from reasoning failures.
- **Agentic lookup tool.** The legal evidence (Legal-R1, Korean bar) favours letting a reasoning model call a "look up rule X / search CR / show subrules / glossary term" tool over static retrieval for multi-hop questions, at higher token cost. The CR's numbered hierarchy makes such a tool easy to build deterministically. A reasoning model can follow cross-references ("see rule 613") the way a judge does.
- **Reranker or contextualized chunks.** A reranker and context-prefixed chunks (each CR subrule prefixed with its parent section titles) are low-cost improvements to the BM25+pgvector stage, but their measured gain (5.7% to 1.9% failure) is on retrieval recall, not end-to-end accuracy.
- **Self-Route-style triage.** Let a cheap step decide when to escalate to a bigger context or tool-using pass. This mirrors the budget-tiering already in place.

### Gaps
- Not covered in this pass:
  - Fiction.LiveBench numbers
  - "Lost in the Middle" (Liu et al.) specifics
  - LongBench v2 RAG-vs-long-context figures
  - ColBERT/late-interaction results on legal or rulebook text
  - Harvey and CoCounsel engineering blogs
- No head-to-head study was found of "reasoning model + rule-lookup tool" vs static retrieval on a game rulebook specifically.
- RuleArena's distractor ablation numbers were not retrieved.

## 4. Worked-example retrieval (dynamic few-shot / case-based reasoning)

### Takeaway
The evidence consistently says that retrieved, similar worked examples beat random or no examples for rule application. In RuleArena (1-shot), Airline accuracy for GPT-4o went from 0.02 to 0.32. In the tax-to-Prolog study, retrieved exemplars plus gold statutes gave the best result (86/100 for GPT-5). Clean effect sizes that isolate "retrieved vs random" are scarce.

### Cited Findings
- RuleArena 1-shot vs 0-shot (Airline L1): GPT-4o 0.02 to 0.32, Claude-3.5 Sonnet 0.04 to 0.29, o1-preview 0.54 to 0.63. Tax L1: Claude-3.5 Sonnet 0.32 to 0.64. On hard NBA problems, 1-shot sometimes lowered accuracy. — [RuleArena arXiv](https://arxiv.org/html/2412.08972v2)
- Tax/Prolog study: few-shot with exemplar cases gave the best configurations. GPT-5 few-shot scored 86 correct, 9 wrong, 5 abstain. GPT-4.1 few-shot (with gold statutes) was reported at 87 correct, versus 48 for direct solving. The exact table cell for that figure was not verified, and gold-statute results "are not directly comparable" to non-gold ones. — [arXiv 2508.21051 v3](https://arxiv.org/html/2508.21051v3)
- Legal2LogicICL (ICAIL 2026): retrieving legal cases as exemplars, balancing semantic similarity with structural diversity, "significantly improves accuracy, stability, and generalization" across open and proprietary LLMs. — [arXiv 2604.11699](https://arxiv.org/abs/2604.11699) (summary only; effect sizes not extracted)
- At SemEval 2024 Task 5 (civil procedure, GPT-4), retrieving the most relevant examples per test item was used because in-context learning is "sensitive to the actual choice of examples". — [UTSA-NLP arXiv 2404.01961](https://arxiv.org/html/2404.01961v1)

### Inferences
- MTG has a large corpus of solved, explained questions, which makes it well suited to dynamic few-shot. Sources include RulesGuru, judge Q&A, Scryfall rulings (which are mini-precedents) and Stack Sage's own verified answers.
- **Contamination risk.** RulesGuru is the evaluation set, and memory notes the RulesGuru licence is measure-only. Exemplars must come from a separate source, or from a held-out split with permission. Otherwise benchmark gains will be inflated.
- **Retrieve by structure, not just topic.** Retrieving exemplars by error type (casting sequence, layer interaction, trigger vs replacement) directly targets the sequencing errors. Legal2LogicICL's "similar + structurally diverse" selection is a reasonable recipe.

### Gaps
- No study was found that isolates the gain from retrieved vs random exemplars in technical rules QA with 2025–26 reasoning models. Some evidence (the tax paper) suggests reasoning models benefit less from few-shot parsing than chat models.

## 5. Structured state representations for event-sequencing reasoning

### Takeaway
Making state explicit consistently helps LLMs track state, by writing the state out as chain-of-thought scratchpads, per-step state annotations or explicit situation indices. No study was found that tests state tables specifically for rule-governed event ordering like a game's stack and priority. The evidence is indirect but points the same way.

### Cited Findings
- Chain-of-thought markedly boosted state tracking across models, with the written context acting as "explicit memory for tracking intermediate states". Model scale also mattered. — [Exploring State Tracking Capabilities of LLMs (review)](https://www.themoonlight.io/review/exploring-state-tracking-capabilities-of-large-language-models) (secondary summary)
- StateAct adds explicit goal, state, thought and action annotations each turn. The authors report that explicit self-prompted state tracking gives near-maximal agent efficiency and accuracy on interactive benchmarks. — [StateAct, arXiv 2410.02810](https://www.emergentmind.com/papers/2410.02810) (summary only)
- PDDL-MIND argues that failures on theory-of-mind narratives come mainly from unreliable implicit state tracking rather than high-level reasoning, and fixes them by translating to explicit states and actions. — [PDDL-MIND](https://www.alphaxiv.org/abs/2604.17819.md) (summary only)
- An ACL 2026 paper reports that explicit situation-index prompting raised accuracy by 20.8 percentage points for GPT-3.5 and 8.3 points for another model. Task details were truncated in the snippet. — [ACL 2026 long.1499](https://aclanthology.org/2026.acl-long.1499.pdf) (summary only; task not confirmed)
- In RuleArena, compositional rules that aggregate intermediate results had the lowest application correctness. — [RuleArena arXiv](https://arxiv.org/html/2412.08972v2)

### Inferences
- Several of Stack Sage's error classes are state-tracking failures:
  - Casting steps 601.2a–i, including when costs are locked in vs when effects apply
  - Priority passes
  - Trigger timing vs replacement
  - Layer and timestamp ordering
- A required structured scratchpad in the reasoning JSON could target these. For example:
  - an ordered event list (action, then triggers put on stack, then SBAs, then priority)
  - a table of the stack contents after each step
  - a layer table listing each continuous effect with its layer, timestamp and dependencies
- Such a scratchpad is also checkable. Deterministic validators can confirm that each step cites a rule from the right section (for example, layer assignments cite 613.1x), giving the "verify" stage something substantive to check beyond quote matching.
- This is the cheapest "neuro-symbolic lite" option, and it fits the existing pipeline.

### Gaps
- No direct evidence was found on state tables for stack or priority-style sequencing, or for legal timeline reasoning. Effect sizes above are mostly from older models or agent tasks.

## 6. Pre-LLM expert systems and hybrid LLM + rules-engine designs in production

### Takeaway
Rules engines give exact answers wherever someone has hand-encoded the rules: tax software, SARA in Prolog at 100%, and game engines. Hybrid LLM-front-end plus symbolic-back-end designs are an active research direction in tax and law. No production accuracy figures were found for insurance or tax hybrids.

### Cited Findings
- A hand-encoded Prolog version of SARA solves 100% of cases. The problem is the translation of each new case, not the reasoning. — [Can GPT-3 Perform Statutory Reasoning?](https://arxiv.org/pdf/2302.06100)
- In hybrid research designs, the LLM translates statute text and taxpayer facts into logic programs run by a trusted engine. Reported benefits are fewer wrong answers and principled abstention, with gold statute encodings required for the best results. — [arXiv 2508.21051 v3](https://arxiv.org/html/2508.21051v3)
- A 2025 preprint uses LLM-assisted formalization to deterministically detect inconsistencies in the Internal Revenue Code, i.e., formalization used as a verification tool. — [arXiv 2511.11954](https://arxiv.org/pdf/2511.11954) (title and summary only)
- A 2026 preprint treats autoformalization as "a stochastic map" and adds a separate verification layer, using formally verified law as a reward signal. — [arXiv 2606.23913](https://arxiv.org/pdf/2606.23913) (summary only)
- MTG-specific: VM-Judge answers with a deterministic rules engine that cites the rule behind each step, and reports answered, refused and wrong counts separately. — [VM-Judge GitHub](https://github.com/Maxalon/VM-Judge)

### Inferences
- The hybrid pattern that recurs is: LLM to structured representation, deterministic checker or engine, abstain or escalate on failure.
- For Stack Sage, the practical version is to make the checker validate structure, not just quotes. Examples:
  - Every step in a casting sequence follows 601.2 order.
  - Layer assignments are consistent with 613.
  - A claimed "replacement effect" actually uses "instead" or "skip" wording per 614.1.
- The answered/refused/wrong reporting used by VM-Judge and the tax paper is a useful evaluation framing for a trust-focused judge.

### Gaps
- No published production accuracy was found for LLM + rules-engine systems in insurance claims or consumer tax (e.g., Intuit, TurboTax AI). Vendor blogs (Harvey, CoCounsel) were not reached in this pass.
- No data was found on Forge or XMage rules correctness used as an oracle.
