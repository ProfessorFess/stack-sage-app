# Escalate hard rulings to reach ninety percent

Stack Sage can plausibly get to about 90% *adjudicated* accuracy on RulesGuru. It cannot get to 90% *raw*, and it will not get there by tuning the current low-effort gpt-5.4-mini pipeline. Wrong gold answers, grader errors, ambiguous items and outdated items already account for 8.9% of the 1,406 questions, so the raw ceiling is about 91%. The honest gap is from about 75% adjudicated to 90%. Closing it means cutting genuine judge errors from 331 to about 132, roughly 60% fewer. The evidence points to one main lever: more reasoning, applied only where it is needed. That means a stronger model or higher effort, triggered when three cheap samples disagree, plus a structured scratchpad (timeline and choice branches) aimed at the sequencing and "several outcomes" errors that dominate the misses. Retrieval fixes, a case-law exemplar store and prompt optimization on a *legal* dev set add smaller, less certain gains. A rules-engine oracle (XMage) is a later pilot, not a foundation. My estimate, not a measurement, is that the full design lands at **82–88% adjudicated, with 90% reachable only if model upgrades pay off at the top of their range**. Reaching ≥90% on the questions it chooses to answer, at roughly 80–90% coverage, is more attainable. No public MTG system has shown 90% on independent judge-written questions. Stack Sage's 67.6% on 1,406 RulesGuru items is already the largest independent measurement found, and on par with the best comparable result (0.65 on 57 items). Two things are urgent and come before any accuracy work: gpt-4.1-mini, the current planner and grader, shuts down on January 14, 2027, and RulesGuru's licence keeps the benchmark measure-only.

## Ninety percent raw is a mirage; ninety adjudicated means cutting judge errors by 60%

The ceiling arithmetic sets the target. The miss review of 456 misses found 331 judge errors, 69 wrong gold answers, 40 grader errors, 11 ambiguous items and 5 outdated ones. The 125 non-judge misses are 8.9% of 1,406, so even a perfect judge would score about **91.1% raw** if those items kept failing. Reaching 90% raw would mean cutting judge errors to about 16, a 95% reduction that no evidence supports. Counting grader errors as correct and excluding the 85 wrong-gold, ambiguous and outdated items gives today's adjudicated accuracy: (950 + 40) / 1,321 = **74.9%**. That figure is an upper estimate, because the reviewer is the same model family as the judge. This matches the general finding that curated benchmarks carry real label noise: about 6.5% of MMLU questions are wrong, and correcting them reorders model rankings ([Gema et al.](https://arxiv.org/abs/2406.04127v3)).

| Target definition | What it requires | Feasibility (estimate) |
|---|---|---|
| 90% raw on 1,406 | Judge errors cut from 331 to ~16 | Not credible |
| 90% adjudicated (corrected set of ~1,321) | Judge errors ≤ ~132; equals roughly **82% raw** under today's grader | Stretch goal, upper end of the plan |
| ≥90% on answered questions (selective) | Abstain or caveat on the disagreement bucket, ~80–90% coverage | Plausible after Phase 3 |
| Isaac King's Manifold bar: ≥18/20 unreleased questions | True accuracy of 90% passes only 68% of the time; 95% passes 92% | Needs low-to-mid 90s true accuracy |

The Manifold row comes from the market's stated criteria: 18 of 20 random unreleased RulesGuru questions correct, and at least half the explanations not "blatantly wrong" ([Manifold](https://manifold.markets/IsaacKing/will-ai-be-able-to-accurately-answe)). The pass probabilities are my binomial arithmetic: 21% at 80% true accuracy, 41% at 85%, 68% at 90%, 92% at 95%.

Grading is as large a source of uncertainty as the judge. Stack Sage's second, stricter grader scored the same answers 55% where the primary scored 71%, with only 82% agreement (kappa 0.63). A 16-point swing from grading strictness means "90%" has no meaning until the rubric is pinned down. That should be a short list of key conclusions per item, graded by a panel from model families other than the judge's, because LLM judges show self-preference ([Zheng et al.](https://arxiv.org/abs/2306.05685); [Adaline summary](https://www.adaline.ai/blog/llm-as-a-judge-reliability-bias)). This is also the moment to do it: the grader has to be replaced anyway before gpt-4.1-mini shuts down ([OpenAI deprecations](https://developers.openai.com/api/docs/deprecations)).

The flip rate shows which errors are cheap to fix. Twenty percent of answers changed between identical runs. If about half of those are wrong in any one run, roughly **10 points of the 23.5% judge-error rate are "unstable" errors** near the model's decision boundary. The other ~13.5 points are errors the model makes consistently. This split is my estimate from the measured flip rate, not a measurement. It matters because the two kinds of error need different remedies. Voting can only recover part of the unstable share. The stable share needs a stronger reasoner, better structure, or better evidence in context.

## No one has published 90% on judge-written questions, and the field's lessons point to reasoning

The field is crowded with near-identical "Comprehensive Rules + Scryfall + LLM + citations" builds. Every ~90% claim comes from a small set the author wrote or graded with an AI.

| System | Eval set | n | Reported result | Independence |
|---|---|---|---|---|
| graphrag-mtg-rules (hybrid) | RulesGuru-derived | 57 | 0.65 overall; 0.27–0.41 on multi-hop interactions | Judge-written; LLM grader, 0.73 agreement with a human |
| dblodorn/mtg-judge (qwen3:8b) | Hard rulings | 38–39 | 73% | Grader not stated |
| D-Couch "Priority" | Author held-out | 32 | 29/32 (~91%) | Author-written, AI-assisted review |
| Gutierrez agent | Author holdout | 10 | 9/10 | Mostly legality and wording, not interactions |
| Krempl / MTG Agents | Mixed categories | 45 | "~90%" best setup | Includes guardrail and card-search items |
| Stack Sage | RulesGuru | 1,406 | 67.6% (65.1–70.0) | Judge-written, largest found |

Sources: [graphrag-mtg-rules](https://github.com/brunoramosmartins/graphrag-mtg-rules), [dblodorn](https://github.com/dblodorn/mtg-judge), [D-Couch](https://github.com/D-Couch/mtg-judge), [Gutierrez](https://dev.to/joshua_gutierrez/i-built-a-magic-rules-agent-then-tried-to-prove-it-wasnt-guessing-d4n), [Krempl](https://medium.com/@fkrempl/evaluating-a-multi-agent-system-for-magic-the-gathering-rules-questions-d206044deef1). With n = 10–45, each of those confidence intervals spans ±10–20 points. Stack Sage's own pattern (94% in-house, 89% on ruling-derived questions, 67.6% on RulesGuru) shows the same inflation seen across the field. The only frontier-model hint is an unverified comment that Gemini 3 Pro got 10/10 RulesGuru questions, from someone who says they don't know MTG well ([Manifold](https://manifold.markets/IsaacKing/will-ai-be-able-to-accurately-answe)).

The design lessons from these projects are more useful than their scores:

- **More context did not help.** dblodorn capped retrieval at k=4 after finding more context did not score better.
- **The governing rule usually never arrived.** In graphrag-mtg-rules, it reached the context in only **2 of 22** interaction questions, under both graph and vector retrieval. The arm that did best on interactions drew mostly on card rulings. The author blames the vocabulary gap between how players phrase questions and how the rules are written.
- **Mechanic-specific retrieval priorities helped.** In D-Couch they raised mechanics accuracy from 13–14/20 to 18/20 and evidence recall from 48% to 78%.
- **A stronger "ask for clarification" instruction did not help** (D-Couch).
- **A verified citation is not a verified interpretation.** As D-Couch puts it, a matching citation shows the source exists, not that the answer read it correctly.

Rule-heavy domains outside games tell the same story. In RuleArena (airline fees, NBA trades, tax), the reasoning model beat chat models by wide margins: Airline Level 1 went from 0.02 for GPT-4o to 0.54 for o1-preview. Its failures were missed conditional rules, confusion between similar rules, and errors composing intermediate results ([RuleArena](https://arxiv.org/html/2412.08972v2)). On SARA tax cases, GPT-5 solved 76/100 directly against 48 for GPT-4.1 ([Jurayj et al.](https://arxiv.org/html/2508.21051v3)). Legal studies find models recall rules better than they apply them ([LegalBench](https://arxiv.org/pdf/2308.11462v1.pdf); [condition trees, ICML 2026](https://icml.cc/virtual/2026/80604)). These failure types are Stack Sage's in other clothes: state-based actions and replacement ordering are the conditional rules, and the casting procedure and layers are the composition steps.

## Compute and structure target the largest error class; retrieval is unproven until context is logged

### Reasoning strength is the biggest lever, and it was chosen on 14 questions

The current model and effort were picked from tests of 8–14 questions. At n = 14 the 95% interval is about ±25 points, so that choice carried almost no information. External evidence consistently says low effort leaves accuracy on the table for multi-step reasoning:

- gpt-5 rose from 46.9% to 52.6% going from low to medium effort on MCPMark ([MCPMark](https://arxiv.org/pdf/2509.24002)).
- Most of GPT-5's gain arrives by medium effort ([Artificial Analysis](https://artificialanalysis.ai/articles/gpt-5-benchmarks-and-analysis)).
- On the Artificial Analysis index, the next model tier beats maxing out the small one: GPT-5.4 xhigh scores 51 against 40–41 for GPT-5.4 mini xhigh. GPT-5.4 mini at medium scores 30 ([AA comparison](https://artificialanalysis.ai/models/comparisons/gpt-5-4-mini-vs-gpt-5-4)).
- Snell et al. found extra test-time compute on a small model helps mid-difficulty problems, but on the hardest problems a bigger model wins ([Snell et al.](https://arxiv.org/abs/2408.03314)).

That maps onto Stack Sage directly. Higher effort should lift L1–L2, while Corner Case (46%) and 4+-card questions (55%) likely need a stronger base model. The no-retrieval result (42%) shows the model's built-in MTG knowledge is weak, but with retrieval present the bottleneck is applying the rules, which is what reasoning strength buys.

There are limits. Effort gains flatten past medium, and high effort can hurt through truncation ([spatial study](https://arxiv.org/pdf/2508.13142)) or do nothing when the model simply lacks the capability ([RadLE](https://arxiv.org/pdf/2509.25559)). Prices now make a tier-2 model affordable for a minority of questions: gpt-5.6-terra is $1/$6 per million tokens on flex, and Claude Sonnet 5.5 is $1/$5 on batch ([OpenAI pricing](https://developers.openai.com/api/docs/pricing); [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing)). Artificial Analysis already marks gpt-5.4-mini as deprecated and points to Terra ([AA release page](https://artificialanalysis.ai/models/releases/gpt-5-4-mini)), so the sweep doubles as migration planning.

### Voting fixes part of the unstable fifth, and disagreement is the escalation signal

Majority voting pays off most where single-sample accuracy is moderate and answers are discrete. o1 went from 74% to 83% on AIME with 64-sample consensus ([OpenAI](https://openai.com/index/learning-to-reason-with-llms/)), and DeepSeek-R1-Zero from 71.0% to 86.7% ([DeepSeek-R1](https://arxiv.org/pdf/2501.12948)). Gains shrink to +0.4–1.6 points when a model is already reliable ([arXiv 2511.00751](https://arxiv.org/abs/2511.00751)). Stack Sage, with 20% churn, is in the regime where voting helps.

The bigger payoff is the signal. Agreement across samples predicts correctness far better than the model's stated confidence, which is overconfident and weakly predictive ([Xiong et al.](https://arxiv.org/pdf/2306.13063); [long-form calibration](https://arxiv.org/html/2602.00279v1)). Cascades that escalate to a stronger model only when cheap samples disagree matched the strong model's accuracy at about 40% of its cost ([Yue et al., ICLR 2024](https://arxiv.org/abs/2310.03094)). Stack Sage's current low-confidence retry gates on the weakest available signal. Replacing it with three-sample disagreement, plus the cheap features already measured (planner high-risk flag 62% vs 72%, 4+ cards 55%, context over 25k tokens 43%), is the best-supported single design change.

One caution: voting cannot touch the ~13.5 points of stable errors. A rough illustration using only measured numbers: if the ~28% of questions where samples disagree run near 45% accuracy, the unanimous remainder of the current system would only be about 76% accurate. Abstaining alone cannot reach 90%. It works only on top of a stronger base.

### Verification should check facts, not re-argue the answer

At matched compute, plain self-consistency beats generative verifiers. GenRM needed up to 8x the compute to match it ([When To Solve, When To Verify](https://arxiv.org/pdf/2504.01005)). Multi-agent debate adds little beyond the majority vote it implicitly contains ([Debate or Vote](https://arxiv.org/abs/2508.17536v1)). Self-correction without external feedback often turns right answers wrong ([Huang et al.](https://arxiv.org/pdf/2310.01798)). Stack Sage's existing checks (do cited rules exist, do the quotes match) are the right kind and should stay. The useful extensions are structural and deterministic:

- does each timeline step cite the right CR section;
- does a claimed replacement effect actually use "instead" or "skip" wording (CR 614.1);
- do layer assignments cite 613.

Same-model "check your answer" passes should not be added.

### Timelines and choice branches target the errors actually observed

The miss patterns are sequencing failures (the order of casting steps, when continuous effects begin, priority, triggers vs replacements, costs vs effects, layers) plus giving one outcome when player choices allow several. Writing out state explicitly reliably helps LLMs track it ([state-tracking study](https://arxiv.org/html/2511.10457v1); [StateAct](https://www.emergentmind.com/papers/2410.02810)). Generic chain-of-thought adds little for reasoning models and increases answer variability ([Wharton report](https://arxiv.org/pdf/2506.07142)).

The targeted version is a required JSON scratchpad before the verdict, with three fields:

- an ordered **timeline**: each event, what is on the stack, which effects apply, who has priority;
- an **effect classification**: trigger, replacement or static, each with its CR section;
- an **alternatives** field that enumerates every player choice point and the outcome for each.

The same alternatives field fixes the clarification failure, where 36 questions asked a question and only 42% were scored correct. On fully specified scenarios, "answer every branch" should replace "ask which order". Separately, deterministic entity linking should stop treating player possessives ("Nico's Sworn Guardian") or types ("Gate") as card names. The evidence for this comes from adjacent tasks, not MTG, so confidence is low-to-medium, but it is cheap and checkable.

### Retrieval: shrink and target before adding more

The 73% vs 58% split by whether an answer cites a gold rule is correlational. Without logged context, Stack Sage cannot tell whether the right rule was missing or present and misapplied. Two facts argue against simply adding more:

- Accuracy falls to 43% above 25k tokens. That is confounded with question complexity, but consistent with distractor findings.
- Similar but irrelevant rules "significantly degrade" rule application ([RuleArena](https://arxiv.org/html/2412.08972v2)), and long-context accuracy drops well before the advertised window when the question and the needed text share few words ([NoLiMa](https://arxiv.org/html/2502.05167v3); [Chroma context rot](https://research.trychroma.com/context-rot)).

Putting the whole ~250k-token CR in context exceeds Anthropic's ~200k "just include it" threshold ([Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval)) and runs straight into those effects. The promising moves are:

- **Topic playbooks.** Curated blocks for layers, SBAs, replacement/616, triggers, 601.2 casting and priority, included when the planner flags the topic. This echoes D-Couch's per-mechanic priorities.
- **A tighter context budget**, using a reranker and chunks prefixed with their parent-section headings. Contextual chunks plus BM25 plus reranking cut retrieval failure from 5.7% to 1.9% in Anthropic's test, though that measures recall, not answer accuracy.
- **A rule-lookup tool for the tier-2 model**, so it can follow cross-references the way a judge does. Agentic lookup beat fixed retrieval in legal QA ([Legal-R1](https://arxiv.org/html/2610.18611v1)), and Gutierrez's tool-using agent went from 1/10 to 9/10 against a BM25 pass.

The repository's own retrieval check (97.1%, commit b709853) used an in-house set, so it says little about RulesGuru recall.

### Data and optimization need a legal dev set first

RulesGuru's terms bar use "for the development of machine learning models" without explicit permission ([RulesGuru About](https://rulesguru.org/about)). GEPA, few-shot exemplars and even model selection on RulesGuru are therefore off-limits for now. The best legal pool is Board & Card Games Stack Exchange: 5,240 MTG questions, 3,632 with accepted answers, under CC BY-SA ([SE API](https://api.stackexchange.com/2.3/search/advanced?site=boardgames&tagged=magic-the-gathering&accepted=True&filter=total)). Accepted answers are chosen by the asker and many predate rules changes, so they need filtering and verification. Synthetic hard multi-card questions built from Wizards rulings are permitted under the Fan Content Policy ([Wizards](https://company.wizards.com/en/legal/fancontentpolicy)), but they must be harder than the existing 89% rulings set, generated by a different model family, and checked for near-duplicates against RulesGuru. Cranial Insertion is the best judge-written archive, but it has no licence, so it needs a permission email.

On that dev set, two methods are worth running:

- **A case-law exemplar store**, retrieved by interaction structure. Retrieved examples beat random ones ([KATE](https://arxiv.org/abs/2101.06804)), and one-shot gains in RuleArena were 10–30 points for chat models, smaller for reasoning models.
- **GEPA reflective prompt evolution.** It beats MIPROv2 by over 10 points on some tasks and works with tens to hundreds of examples ([GEPA, ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/0e9e708b6f48e14fd0ac29e167413f76-Abstract-Conference.html)).

Both overfit small validation sets, so their gains must be confirmed on a frozen split and then on RulesGuru.

### Rules engines are a pilot, not a pillar

XMage is MIT-licensed, implements about 32.8k card classes, and its JUnit test API (`addCard`, `castSpell`, `setChoice`, `execute`, state dumps) is close to a ready-made scenario language ([XMage](https://github.com/magefree/mage); [test API](https://github.com/magefree/mage/blob/master/Mage.Tests/src/test/java/org/mage/test/serverside/base/impl/CardTestPlayerAPIImpl.java)). Forge offers a plain-text game-state format but is GPL-3.0 ([Forge](https://github.com/Card-Forge/forge)). Two things limit their value. Both engines carry long-open bugs in exactly Stack Sage's weak areas: XMage has 564 open bug issues, including engine-level ones on replacement effects, linked abilities and phasing ([XMage engine issues](https://github.com/magefree/mage/issues?q=is%3Aissue+is%3Aopen+label%3Aengine)). And in the closest prior LLM-plus-engine harness, most apparent model blunders turned out to be harness bugs ([mage-bench HN](https://hn.svelte.dev/item/47049227)). My heuristic pass over the RulesGuru snapshot suggests 40–60% of questions could be translated into scenarios and 25–40% would yield a trustworthy verdict. Used only as a disagreement detector, the engine might add +3 to +8 points. That figure is speculative, and the work takes weeks.

### Fine-tuning and full formalization are off the table

OpenAI is winding down fine-tuning. New organizations have been blocked since May 7, 2026, organizations without recent fine-tuned inference since July 2, and all job creation ends January 6, 2027 ([OpenAI deprecations](https://developers.openai.com/api/docs/deprecations)). Open-weight LoRA is cheap; Qwen3-8B on Tinker runs about $0.44 per million training tokens ([Beam](https://www.beam.cloud/blog/tinker-model-pricing)). But an 8B student is unlikely to beat a frontier reasoner on hard interactions, and MTG-Llama's fine-tune moved a 1–5 judge score only from 1.62 to 1.79 ([MTG-Eval](https://github.com/JakeBoggs/Large-Language-Models-for-Magic-the-Gathering)). Formal translation mainly turns wrong answers into abstentions rather than adding correct ones: GPT-5 on SARA went from 76/24/0 to 53/13/34 correct/wrong/abstain when parsed to Prolog ([Jurayj et al.](https://arxiv.org/html/2508.21051v3)). And MTG is provably Turing complete ([Churchill et al.](https://arxiv.org/abs/1904.09828v1)).

### Expected contribution of each technique

Gains are estimates in adjudicated points over the current 74.9%. They overlap and are **not additive**.

| Technique | Strongest evidence | Est. gain | Confidence | Marginal cost/question (est.) |
|---|---|---|---|---|
| Stronger model on escalated questions | AA index tiers; SARA 76 vs 48; RuleArena | +5 to +12 | Medium-low (no MTG data) | +$0.01–0.02 at 30% escalation |
| Effort low → medium on tier 1 | MCPMark; AA; Snell | +3 to +8 | Medium | +$0.005 |
| 3-sample vote + disagreement cascade | o1/R1 voting; Yue cascades; calibration studies | +2 to +5, plus a reliable abstention signal | Medium | +$0.003–0.015 with cached context |
| Timeline / effect-type / alternatives scratchpad | State-tracking studies; matches miss patterns | +2 to +6 | Low-medium | ~+$0.002 output |
| Clarification and entity-linking fixes | Measured: 36 asks at 42% correct | +0.5 to +1.5 | High that it helps, small | ~0 |
| Topic playbooks, context cap, reranker, lookup tool | D-Couch; graphrag; NoLiMa; Legal-R1 | +2 to +6 if retrieval misses are common | Low until context is logged | Neutral to negative (smaller context) |
| Case-law exemplars + GEPA on legal dev set | KATE; RuleArena 1-shot; GEPA | +1 to +5 | Low (transfer to RulesGuru unknown) | ~+$0.002 |
| XMage disagreement detector | Representability heuristic; engine bug lists | +3 to +8 | Speculative | ~$0.003 plus local compute |
| Fine-tuning, full formalization, full-CR context, debate | OpenAI wind-down; SARA; NoLiMa; Debate-or-Vote | ~0 or negative | Medium | — |

## Target design: a disagreement-gated two-tier judge

The recommended architecture keeps Stack Sage's plan → gather → reason → verify skeleton and changes how compute is spent.

**Plan.** Planning moves off gpt-4.1-mini to a deterministic Scryfall entity linker plus a small current model (gpt-5.4-nano or gpt-5.6-luna, chosen on the dev set). The linker rejects player possessives and recognizes type words. The planner keeps its risk flag and adds topic tags.

**Gather.** Gathering stays deterministic, but now logs every context it builds. It adds topic playbooks for the six weak areas and enforces a context budget of perhaps 12–15k tokens through reranking, with each chunk prefixed by its parent-section headings. Static instructions and the core block go first so they cache.

**Reason, tier 1.** Three parallel samples from the cheapest configuration that wins the sweep, on the same cached context. Candidates are gpt-5.4-mini at medium, gpt-5.6-luna, Claude Haiku 5.5 and Gemini 3.8 Flash. Each sample fills the timeline, effect-type and alternatives schema and emits a normalized verdict field. If all three agree and no hard-question feature fires, the answer goes out.

**Reason, tier 2.** Escalation fires on any split vote, a high-risk flag, 4+ cards, or context over the budget. Tier 2 is a stronger model (Terra, gpt-5.4, or Sonnet 5.5, whichever wins on the hard dev slice) at medium effort, with a rule-lookup tool, and it sees the tier-1 votes. If tier 2 and the tier-1 majority still conflict, the product answers with explicit conditional outcomes and a visible "uncertain" flag. The bench scores it but also reports it in the risk-coverage curve.

**Verify.** Verification stays deterministic and becomes structural: citations exist, quotes match, and timeline steps and effect types are consistent with the sections they cite. It can trigger escalation but never rewrites an answer on its own judgment.

**Cost.** Rough estimates from list prices and ~23k input tokens: gpt-5.4-mini at medium is about $0.015 per sample, cached repeat samples cost mostly output, and Terra at medium is about $0.04 per escalated question. At 25–35% escalation the full system lands near **$0.03–0.05 per question at list-price assumptions**. The measured $0.007 baseline is about 35% below my matching estimate, so the real figure is probably $0.02–0.035. Cutting context to ~12k tokens would roughly halve the input share. A full 1,406-question RulesGuru run of the final system therefore costs about $25–45, which is more than one $20 cycle.

**Latency.** Tier 1 runs in parallel and should stay near today's 9-second median. Tier 2 adds one medium-effort call. xhigh effort is unsuitable for the product: GPT-5.4 mini at xhigh took 111 seconds to the first answer token ([AA](https://artificialanalysis.ai/models/releases/gpt-5-4-mini)).

## A phased plan keeps RulesGuru sealed and each $20 cycle decisive

Each phase changes one family of things and is validated on the legal dev set with paired comparisons. RulesGuru runs only at milestones.

The statistics rule throughout: the standard error of a paired difference is about √(d/n), where d is the share of questions on which the two systems disagree ([Miller, Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640v1)). With today's 20% churn, a 300-item comparison can only detect gaps of about **7 points** at 80% power, a 400-item one about 6, and the full 1,406 about 3.3. Voting lowers churn: at d ≈ 0.12, 1,406 items detect about 2.6 points. Dev-set experiments can therefore pick between model tiers but cannot confirm 1–3 point prompt tweaks. Those wait for a milestone run.

| Phase (timing) | Work | API spend (est.) | Validating experiment and power | Decision gate |
|---|---|---|---|---|
| **0. Measurement repair** (weeks 1–2, before Jan 14, 2027) | Replace the grader with a cross-family panel (e.g., Claude Haiku 5.5 batch + Gemini Flash-Lite batch) and the planner (linker + small model); log retrieved context; hand-audit 100 of the 456 miss labels, weighted to "gold wrong"/"grader error"; email Isaac King with the 69 suspected wrong answers, asking for a documented dev split | ~$3–5 plus ~12 hours of human grading | Hand-grade 200 stratified items: ±3 points on a ~5% grader error rate (n ≈ 203). Re-grade the existing baseline answers with no new judge calls | Panel κ ≥ 0.8 against human; restated baseline under the new grader |
| **1. Legal dev set** (weeks 2–3) | Filter SE accepted answers (post-2020 rules, score ≥ 2, CR-cited) and verify gold with a cross-family model; add ~150 hard synthetic multi-card items from rulings, with the tested ruling hidden; near-duplicate check against RulesGuru (cosine > 0.9 dropped); target ~800 items, split 500 tune / 300 frozen | ~$8–10 | Run the current baseline on the frozen split: must score in the RulesGuru-like 60–75% band with layers/SBA/replacement weakest | If above ~85%, enrich with harder items before continuing |
| **2. Model and effort sweep** (two cycles) | 300 tune items, paired: mini low/medium/high, Luna, Haiku 5.5, Terra medium, Sonnet 5.5 batch; two runs of the cheap configurations to measure flips and agreement buckets | ~$30 | MDE ≈ 7 points detects tier jumps; configurations within 3 points are treated as ties and the cheaper wins | Pick tier 1 (cheapest within ~3 points of best cheap) and tier 2 (best on the hard slice per dollar) |
| **3. Voting, cascade, scratchpad, clarification fix** (one cycle) | 3-sample votes, escalation rules, timeline/alternatives schema A/B, answer-all-branches policy | ~$15 | 400 dev items, paired; plot the risk-coverage curve by agreement bucket | Cascade ≥ tier-2-alone accuracy at ≤ 60% of its cost |
| **M1. RulesGuru milestone** (one cycle) | Full 1,406 run; re-adjudicate new misses with the cross-family reviewer plus a 100-item human check | ~$25–40 | McNemar against baseline answers, MDE ~3 points; report raw and adjudicated with 95% CIs, κ, cost, latency | Expect ~80–85% adjudicated (estimate); below 78% means revisiting Phase 2 |
| **4. Retrieval** (one cycle) | Gold-rule-in-context recall from logs (tuned on dev, measured only on RulesGuru); playbooks, context cap, reranker, tier-2 lookup tool | ~$10 | Offline recall first (near free), then 400-item paired end-to-end | Proceed only if misses show recall below ~80% |
| **5. Data loop** (one to two cycles) | Case-law exemplar store from SE, synthetic and verified own answers; GEPA on the tune split with grader rationales as feedback | ~$15–20 | Frozen 300-item dev-test (MDE ~5–6 points with voting); confirm at M2 | Keep only changes that survive the frozen split |
| **6. XMage pilot** (optional, mostly time) | JSON-scenario harness on a warm JVM; 100 dev items | ~$2 | Hand-score translation fidelity and engine correctness separately; measure the precision of engine–LLM disagreement as an error flag | Wire in as an escalation trigger only if precision ≥ ~50% |
| **M2. Final milestone** | Full RulesGuru run, plus a Manifold-style 20-question check on questions added after the prompt freeze | ~$25–40 | As M1; the post-cutoff slice is the strongest leakage guard | Claim only what the adjudicated CI supports |

Total API spend is roughly $130–170 over about eight cycles and 10–12 weeks. Phase 0 is non-negotiable because the grader and planner stop working on January 14. If Isaac King grants permission, replace the Stack Exchange proxy with a fixed, seed-stratified ~35% RulesGuru dev split and keep the remaining ~65% sealed. Never move items between the splits. Until then, two cautions apply. The error patterns above were read from RulesGuru misses, so the test set is already slightly unsealed. And computing retrieval recall on RulesGuru is defensible only as reporting, not as a tuning target. From now on, error analysis should come from dev-set misses, and RulesGuru misses should go only to adjudication.

### What to avoid

- **Anything that uses RulesGuru to develop the system.** No tuning, exemplars, prompt optimization or model selection on it, and no RulesGuru as a retrieval source. MTG Agents' rules agent searches RulesGuru.org, which would contaminate any RulesGuru-based score ([MTG Agents FAQ](https://mtg-agents.com/rules-faq)).
- **The whole Comprehensive Rules in context.**
- **Same-model critics or debate.**
- **Verbalized confidence as the escalation gate.**
- **Fine-tuning and full formalization.**
- **Underpowered decisions.** Any decision drawn from fewer than ~200 paired questions, or from a single run.
- **Author- or AI-written sets as the headline number.**
- **A reviewer or grader from the judge's own model family.**
- **Clarifying questions on fully specified scenarios.**
- **Letting an engine override the LLM when scenario translation is uncertain.**

### Open risks

- **Model churn.** gpt-4.1-mini (planner and grader) ends January 14, 2027, and gpt-5.4-mini is already marked deprecated by Artificial Analysis. Flex availability for the gpt-5.6 models is listed on OpenAI's pricing page but untested on this account; earlier tests found flex works on gpt-5.4 models and fails on gpt-4.1-mini.
- **The ceiling itself is uncertain.** The 74.9% adjudicated figure and the 125 non-judge misses come from a same-family reviewer. The human audit in Phase 0 could move both by several points.
- **Dev-set proxy validity.** Stack Exchange questions differ in style from RulesGuru, so a dev win may shrink on RulesGuru. Milestones exist to catch that.
- **The estimated gains overlap heavily.** A stronger model may absorb most of what voting, scratchpads and exemplars would have added.
- **The milestone runs strain the budget.** A cheaper tier 1 (Haiku 5.5 or Luna) is the main mitigation, if it survives the sweep.
- **Licence permanence.** RulesGuru reserves the right to withdraw its licence at any time.
- **Engine bugs in the weakest topics.** The engines are least reliable in exactly the topics where an oracle would help most.

## Conclusion

The most useful change in understanding is that Stack Sage's problem is mostly how it spends compute, not missing knowledge or architecture. It runs a small model at low effort, chosen on 14 questions, gated by the least reliable confidence signal, on every question alike. Meanwhile three cheap features it already computes (sample disagreement, planner risk, card count) separate easy questions from hard ones. Spending heavily only on the hard third is both the evidence-backed accuracy lever and the only way a student budget can afford a frontier reasoner. Everything else (scratchpads, playbooks, exemplars, an engine) works at the margins of that decision and should be justified by paired measurements, not intuition.

The second change is what "90%" should mean. A raw 90% on RulesGuru would mostly measure label noise and grader strictness. A defensible claim is 90% *adjudicated*, under a cross-family grader panel validated against human grades, with a risk-coverage curve showing how accurate the system is when it commits and how often it says "it depends". That is a higher standard than any public MTG system meets today. It also matches what a judge product owes its users: be right when confident, and say plainly when a ruling turns on choices the question leaves open.
