# Test-time compute, model choice, and answer aggregation for hard multi-step rule reasoning (with costs)

Context: Stack Sage reasons with gpt-5.4-mini at LOW effort and scores 67.6% on 1,406 RulesGuru questions (Corner Case 46%). Accuracy falls as more cards interact (77% with 1 card, 55% with 4 or more). 20% of answers changed on a repeat run. One run costs about $10 at about $0.007/question, with about 23k input tokens per question. Research date: November 2026. Results from older papers are labeled with their year. Older papers mostly test math or code benchmarks, not rules adjudication, so their numbers show direction and rough size, not a promise for MTG.

## 1. Reasoning effort and model size: accuracy scaling and current prices

### Takeaway
Most of the gain from reasoning effort comes in the first steps (none to low, then low to medium). Medium to high/xhigh adds little and costs many more tokens. On Artificial Analysis's index, the next model tier up (mini to full) is worth more than raising mini to xhigh (GPT-5.4 xhigh 51 vs GPT-5.4 mini xhigh 40). Prices dropped sharply in 2026. Both gpt-5.6-luna ($0.10/$0.60 flex) and gpt-5.6-terra ($1/$6 flex) are on flex. gpt-5.4-mini has been marked deprecated by Artificial Analysis.

### Cited Findings
**Effort-scaling evidence**
- At GPT-5's launch (Aug 2025), high effort used about 23x more tokens than minimal. Artificial Analysis found most of the intelligence gain arrives by medium, with "less of an uplift" from medium to high — [Artificial Analysis GPT-5 analysis](https://artificialanalysis.ai/articles/gpt-5-benchmarks-and-analysis); [AA on X](https://x.com/ArtificialAnlys/status/1953507703105757293)
- MCPMark (2025): gpt-5 pass@1 rose from 46.85% at low effort to 52.56% at medium. Gains were weaker for nano, which the authors attribute to a capacity limit — [MCPMark arXiv 2509.24002](https://arxiv.org/pdf/2509.24002)
- Spatial-intelligence study (2025): accuracy rose from minimal to medium but fell to 52.54% at high, mostly from timeouts and token-limit truncation (68.89% when those cases are excluded). The authors recommend medium as the best accuracy-to-cost trade-off — [arXiv 2508.13142](https://arxiv.org/pdf/2508.13142)
- RadLE radiology benchmark (2025): accuracy was flat across efforts (25% low, 25% medium, 26% high) while mean latency rose from about 10.5 s to about 65.6 s. Effort does not help when the bottleneck is capability or perception — [arXiv 2509.25559](https://arxiv.org/pdf/2509.25559)
- Maze planning study (2026, GPT-5.4): there was a large jump from no reasoning to low, and medium added only a few more solves ("clear diminishing returns") — [arXiv 2603.26839](https://arxiv.org/pdf/2603.26839)
- Artificial Analysis Intelligence Index: GPT-5.4 mini (medium) = 30, GPT-5.4 mini (xhigh) = 40–41 (pages disagree), GPT-5.4 (xhigh) = 51, GPT-5.4 mini non-reasoning = 17 — [AA gpt-5.4-mini-medium](https://artificialanalysis.ai/models/gpt-5-4-mini-medium); [AA mini xhigh vs 5.4 xhigh](https://artificialanalysis.ai/models/comparisons/gpt-5-4-mini-vs-gpt-5-4); [AA release page](https://artificialanalysis.ai/models/releases/gpt-5-4-mini)
- GPT-5.4 mini time to first answer token: 1.37 s non-reasoning, 5.30 s medium, 111.55 s xhigh. The AA page marks GPT-5.4 mini as deprecated and suggests GPT-5.6 Terra instead — [AA release page](https://artificialanalysis.ai/models/releases/gpt-5-4-mini)
- Snell et al. (2024): compute-optimal allocation of test-time compute is more than 4x more efficient than best-of-N. In a FLOPs-matched comparison, test-time compute beats a 14x larger model, but only on problems where the small model already has "somewhat non-trivial" success rates. On the hardest problems, a bigger model is better — [arXiv 2408.03314](https://arxiv.org/abs/2408.03314)
- OpenAI o1 (2024) on AIME: 74% with one sample, 83% with consensus over 64 samples, 93% when re-ranking 1,000 samples with a learned scorer. GPT-4o scored 12% — [OpenAI, Learning to reason with LLMs](https://openai.com/index/learning-to-reason-with-llms/)
- DeepSeek-R1 (2025): AIME 2024 pass@1 = 79.8 (o1-1217 = 79.2). For R1-Zero, majority voting raised AIME from 71.0% to 86.7% — [DeepSeek-R1 arXiv 2501.12948](https://arxiv.org/pdf/2501.12948); [ar5iv copy](https://ar5iv.labs.arxiv.org/html/2501.12948)

**Current prices (USD per 1M tokens; input / cached input / output). Reasoning tokens are billed as output.**

OpenAI (official pricing page) — [OpenAI API pricing](https://developers.openai.com/api/docs/pricing)

| Model | Standard | Flex (= Batch) |
|---|---|---|
| gpt-5.6-luna | 0.20 / 0.02 / 1.20 | 0.10 / 0.01 / 0.60 |
| gpt-5.4-nano | 0.20 / 0.02 / 1.25 | 0.10 / 0.01 / 0.625 |
| gpt-5.4-mini | 0.75 / 0.075 / 4.50 | 0.375 / 0.0375 / 2.25 |
| gpt-5.6-terra | 2.00 / 0.20 / 12.00 | 1.00 / 0.10 / 6.00 |
| gpt-5.4 | 2.50 / 0.25 / 15.00 | 1.25 / 0.13 / 7.50 |
| gpt-5.6-sol (promo until Nov 30, 2026) | 4.00 / 0.40 / 20.00 | 2.00 / 0.20 / 10.00 |
| gpt-5.5 | 5.00 / 0.50 / 30.00 | 2.50 / 0.25 / 15.00 |
| o3 | 2.00 / 0.50 / 8.00 | 1.00 / 0.25 / 4.00 |
| gpt-6-astra | 10.00 / 1.00 / 50.00 | 5.00 / 0.50 / 25.00 |
| gpt-5.4-pro / gpt-5.5-pro | 30 / — / 180 | 15 / — / 90 |

- The OpenAI pricing page lists Flex for gpt-5.4 (all sizes), gpt-5.5, gpt-5.6 Sol/Terra/Luna, o3 and gpt-6-astra. This conflicts with the project memory note that flex works on gpt-5.4 models only; test this on the account — [OpenAI API pricing](https://developers.openai.com/api/docs/pricing)
- Terra's price was reportedly cut on July 30, 2026, from $2.50/$15 to $2/$12. GPT-5.6 reportedly adds a "max" effort above high — [techjacksolutions](https://techjacksolutions.com/ai-tools/chatgpt/gpt-5-6-pricing/); [puter](https://developer.puter.com/tutorials/openai-api-pricing/) (secondary sources)

Anthropic (official) — [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- Haiku 5.5 (prompts up to 100k tokens): $0.10 in / $0.01 cache hit / $0.50 out. Batch: $0.05 / $0.25.
- Sonnet 5.5: $2 / $0.10 cache hit / $10. Batch: $1 / $5.
- Opus 5.5: $4 / $0.20 / $20. Batch: $2 / $10.
- Fable 5.2: $8 / $0.20 / $40. Batch: $4 / $20.
- Sonnet 4.6 and 4.5: $3/$15. Opus 4.5 to 4.8: $5/$25. Haiku 4.5: $1/$5.
- Batch is 50% off, and the cache multipliers "stack with … the Batch API discount".

Google (official) — [Gemini API pricing](https://aistudio.google.com/docs/pricing). Batch is 50% of standard.
- Gemini 3.5 Flash-Lite: $0.30 / $2.50 (batch $0.15 / $1.25).
- Gemini 3.8 Flash: $0.75 / $3.75 until Dec 31, 2026, then $1.50 / $7.50. Batch is half.
- Gemini 3.1 Pro Preview: $2 / $12 for prompts up to 200k tokens. Batch: $1 / $6.
- Gemini 4 Carbon: $2 / $10 until Nov 30, 2026, then $4 / $20. Batch and Flex are half.
- Output prices include thinking tokens.

### Inferences
- Approximate input cost per question, assuming 23k uncached input tokens at flex/batch rates (my arithmetic from the prices above):
  - Luna / nano: about $0.0023
  - Haiku 5.5 batch: about $0.0012
  - gpt-5.4-mini: about $0.0086
  - Gemini 3.8 Flash batch: about $0.0086
  - Terra: about $0.023
  - Sonnet 5.5 batch: about $0.023
  - gpt-5.4: about $0.029
  - Sol: about $0.046
  - Opus 5.5 batch: about $0.046
  - gpt-5.5: about $0.058

  Output adds per 1k tokens: Luna $0.0006, mini $0.00225, Terra $0.006, gpt-5.4 $0.0075, Sonnet 5.5 batch $0.005. At these rates, a full 1,406-question run of Terra at medium effort (say 3k output tokens per question) costs about 1,406 × ($0.023 + $0.018) ≈ $58. The same run on gpt-5.4-mini at medium costs about 1,406 × ($0.0086 + $0.007) ≈ $22.
- The current $0.007/question is below the pure-input estimate for gpt-5.4-mini ($0.0086), so prompt caching or token counting may already be helping. Putting the static Comprehensive Rules and instructions first in the prompt, so they become a cached prefix (cached input is 10x cheaper on OpenAI), is the biggest cost lever for multi-sample methods.
- The external evidence says LOW effort leaves a lot of accuracy on the table for multi-step reasoning. The first move should be a properly sized sweep, for example 150–300 stratified questions, over low/medium/high on gpt-5.4-mini plus Terra and Luna at medium. That replaces the 8–14-question test the current choice was based on.
- Snell's result predicts that more compute on the same small model helps mid-difficulty questions, but Corner Case questions (46%) may need a stronger base model rather than more samples.

### Gaps
- I found no published reasoning-effort curves for gpt-5.6 Sol/Terra/Luna, and no Artificial Analysis figure for gpt-5.4-mini at LOW effort.
- I found no rules-adjudication or legal-style benchmark with effort sweeps. The effort evidence comes from math, agentic, spatial and radiology tasks.
- I did not verify DeepSeek V3.x/R1 or Qwen3 current API prices this session.
- Several Artificial Analysis numbers conflict across its pages (40 vs 41).

## 2. Self-consistency / majority voting

### Takeaway
Voting gives large gains when single-sample accuracy is moderate and the answer is discrete: o1 went from 74% to 83% at 64 samples, R1-Zero from 71% to 86.7%. Gains are small when the model is already reliable (+0.4% to +1.6% for Gemini 2.5), and plateau early. Stack Sage sits at 46–77% per category with 20% answer churn, which is the regime where voting helps. For free-form answers, Universal Self-Consistency (an LLM picks the most consistent response) matches standard voting.

### Cited Findings
- Original self-consistency (Wang et al.) is the basis; modern evidence follows.
- "Self-Consistency Is Losing Its Edge" (Nov 2025, Gemini 2.5): gains were only +0.4% on HotpotQA with 20 samples and +1.6% on MATH-500. Performance "plateaued early" and sometimes declined at high sample counts. Token cost scales nearly linearly with sample count. The paper recommends multi-sampling only for problems that exceed single-pass reliability — [arXiv 2511.00751](https://arxiv.org/abs/2511.00751)
- Accuracy improves with more chains but plateaus, especially on easier datasets. The authors propose pruning redundant chains before voting — [arXiv 2509.13990](https://web3.arxiv.org/pdf/2509.13990)
- As pass@1 improves, the marginal gain from majority voting shrinks (Costello et al. 2025, as cited) — [arXiv 2505.24187](https://arxiv.org/pdf/2505.24187)
- COLM 2026 workshop paper ("When Self-Consistency Backfires"): on GPQA Diamond, majority voting lowered per-problem accuracy for most problems in two small instruction-tuned models. Reasoning models were not tested — [alphaxiv 2608.11403](https://www.alphaxiv.org/abs/2608.11403.md)
- o1 (2024) on AIME: 74% to 83% with consensus over 64 samples — [OpenAI](https://openai.com/index/learning-to-reason-with-llms/). DeepSeek R1-Zero (2025) on AIME 2024: 71.0% to 86.7% with majority voting — [ar5iv 2501.12948](https://ar5iv.labs.arxiv.org/html/2501.12948)
- Large Language Monkeys (2024): coverage (any sample correct) scales log-linearly over four orders of magnitude; on SWE-bench Lite it rose from 15.9% with 1 sample to 56% with 250. Without an automatic verifier, majority voting and reward-model selection plateau beyond several hundred samples — [arXiv 2407.21787](https://arxiv.org/abs/2407.21787)
- Universal Self-Consistency (Chen et al., Google DeepMind, 2023): sample several responses, then ask the LLM to pick the most consistent one. It matched standard self-consistency on math without answer extraction, and matched execution-based voting on code. Limitations include position bias and long-context handling — [arXiv 2311.17311](https://arxiv.org/pdf/2311.17311v1.pdf); [emergentmind](https://www.emergentmind.com/papers/2311.17311)
- One 2026 study found Claude broke about 23% of easy GSM8K problems under self-consistency. Self-consistency can harm reasoning faithfulness on some models — [arXiv 2601.06423](https://web3.arxiv.org/abs/2601.06423)

### Inferences
- Stack Sage's answers have a structured verdict (the JSON answer), so plain majority voting on a normalized verdict field (e.g., outcome / which permanent / yes-no) is possible. USC is the fallback for free-text parts.
- 20% answer churn between runs means about 1 in 5 questions sits near the model's decision boundary. These are exactly the questions voting can fix. The ones it cannot fix are the ones the model gets wrong consistently, so expect gains concentrated in that unstable fifth. A rough upper bound is several points of accuracy, not 20+.
- 3–5 samples is the cost-sensible range. Most published curves show the bulk of the gain by about 5–10 samples, and gains plateau thereafter. With cached context, 5 samples of gpt-5.4-mini cost much less than 5x, because 4 of the 5 input reads are cache hits at a tenth of the price.
- Voting cannot fix systematic misunderstandings (e.g., consistently wrong layer ordering). Those need better prompts or a stronger model.

### Gaps
- I found no voting study on a rules/legal reasoning dataset with modern reasoning models at low effort.
- I did not retrieve the exact Wang et al. (2022) gains or the per-sample-count curves for reasoning models from primary tables.

## 3. Verifiers, self-verification, LLM-as-judge, debate, self-refine

### Takeaway
At equal compute, plain self-consistency usually beats generative verifiers: GenRM needed up to 8x the compute to match it. Multi-agent debate mostly reduces to majority voting, and debate alone does not raise expected correctness. Intrinsic self-correction, without external feedback, often makes reasoning worse. Verification pays off when it checks something external and objective, such as citations, rule numbers, or card text.

### Cited Findings
- "When To Solve, When To Verify" (COLM 2025): self-consistency is more compute-efficient than generative reward models (GenRM) for most practical budgets. GenRM first matches SC after using up to 8x the inference compute, and overtakes it only at high budgets. For GenRM, it is better to scale the number of solutions than the number of verifications — [arXiv 2504.01005](https://arxiv.org/pdf/2504.01005); [ICML page](https://icml.cc/virtual/2025/52380)
- "Debate or Vote" (Choi, Zhu, Li; NeurIPS 2025): across 7 NLP benchmarks, majority voting alone accounts for most of the gains attributed to multi-agent debate. Debate alone forms a martingale, so expected correctness does not improve across rounds, and the empirical mean accuracy trajectories are flat. Variants biased toward the majority (MAD-Conformist, MAD-Follower) help somewhat — [arXiv 2508.17536](https://arxiv.org/abs/2508.17536v1); [NeurIPS poster](https://neurips.cc/virtual/2025/poster/116557)
- Huang et al. (ICLR 2024): LLMs "struggle to self-correct their responses without external feedback", and performance sometimes degrades. Models change correct answers to incorrect ones, and multi-agent debate and critique do not help much — [arXiv 2310.01798](https://arxiv.org/pdf/2310.01798)
- o1 (2024): re-ranking 1,000 samples with a learned scorer reached 93% on AIME, vs 83% for consensus over 64 samples. A trained verifier can beat voting, but at huge sample counts — [OpenAI](https://openai.com/index/learning-to-reason-with-llms/)
- Large Language Monkeys: reward-model selection plateaus like voting when there is no automatic verifier — [arXiv 2407.21787](https://arxiv.org/abs/2407.21787)

### Inferences
- Prompts like "check your answer" or a critic pass on the same model are unlikely to fix ordering and timing errors, and may flip correct answers.
- Better uses of a verifier for Stack Sage:
  - Deterministic checks: do the cited CR rules exist, and do they say what is claimed; does the card text match.
  - A targeted checklist verifier that asks specific questions (e.g., "Is this a replacement effect or a trigger? Cite CR 614 vs 603") and is used only to trigger escalation, not to overwrite answers.
- Spend the "verification" budget on additional independent samples first. Add a verifier only after measuring that voting has plateaued.

### Gaps
- I did not retrieve Huang et al.'s per-benchmark accuracy drops, or LLM-as-judge agreement rates on reasoning correctness.
- I found no study of debate or verifiers on rules-adjudication tasks.

## 4. Cascades, routing and escalation

### Takeaway
Agreement-based cascades are well supported. Yue et al. (ICLR 2024) escalated to the stronger model only when the weak model's samples disagreed, and matched the strong model's accuracy at 40% of its cost. FrugalGPT reports savings of up to 98% (80% in its case study) at matched or better accuracy. Savings depend on how good the escalation signal is.

### Cited Findings
- Yue et al., "LLM Cascades with Mixture of Thought Representations" (ICLR 2024): GPT-3.5-turbo answers first, sampling with both Chain-of-Thought and Program-of-Thought prompts. The cascade escalates to GPT-4 when those answers are inconsistent, using answer agreement as a proxy for question difficulty. Across six reasoning benchmarks it achieved performance comparable to GPT-4 at about 40% of GPT-4's cost. GPT-4 output was 30x the price of GPT-3.5 at the time — [arXiv 2310.03094](https://arxiv.org/abs/2310.03094); [ICLR proceedings](https://proceedings.iclr.cc/paper_files/paper/2024/hash/5de11e930c1bbfda5d4fc9d2b0924032-Abstract-Conference.html)
- FrugalGPT (Chen, Zaharia, Zou, 2023): a learned cascade saves "up to 98%" of the best single LLM's cost at matched performance. In its case study, cost fell 80% with 1.5% higher accuracy — [arXiv 2305.05176](https://arxiv.org/abs/2305.05176)
- Practitioner caveat (not peer-reviewed): a scoring function with about 70% precision "usually erodes most of the cost benefit", and sequential tiers add latency — [alpeshnakrani.com](https://alpeshnakrani.com/books/small-models/small-first-routing/); [generalcompute blog](https://www.generalcompute.com/blog/cascade-inference-using-small-models-to-route-to-big-ones?agent=true)

### Inferences
- A concrete Stack Sage design:
  1. Draw 3 cheap samples (gpt-5.4-mini or Luna at low/medium) on the cached context.
  2. If all agree, answer.
  3. If they disagree, escalate to Terra or gpt-5.4 at medium/high, or to 5+ more samples.
  4. If still split, abstain or answer with caveats.
- The existing "low confidence leads to one higher-effort retry" step uses verbalized confidence, which is the weakest signal (see section 5). Replacing it with sample disagreement is the evidence-backed change.
- Multi-card questions (4+ cards, 55%) could be routed straight to the stronger tier, since the planner already extracts card count, a cheap, deterministic difficulty feature.

### Gaps
- I found no published cascade results using 2026 model pairs (e.g., Luna to Terra). Savings must be measured locally.

## 5. Calibration and selective prediction (abstention)

### Takeaway
Verbalized confidence is overconfident and a weak predictor of failure. Agreement across samples is the most reliable correctness signal. A hybrid of the two is best when only a few samples are affordable. Reaching 95% accuracy on answered questions means abstaining on, or escalating, the disagreement bucket.

### Cited Findings
- Xiong et al. (2023/ICLR 2024): verbalized confidence is overconfident and predicts failures poorly. Failure-prediction AUROC improves with scale (about 22% from GPT-3 to GPT-4). The paper compares elicitation, sampling and aggregation strategies — [arXiv 2306.13063](https://arxiv.org/pdf/2306.13063)
- Lyu et al., "Calibrating LLMs with Sample Consistency" (AAAI 2025): consistency-based calibration beats post-hoc baselines on average across 9 datasets, and larger sample sizes improve calibration — [paper PDF](https://object.cloud.sdsc.edu/v1/AUTH_da4962d3368042ac8337e2dfdd3e7bf3/ml-papers/AAAI/2025/calibrating_large_language_models_with_sample_consistency__c93d278a.pdf)
- Long-form QA calibration benchmark (2026): verbalized approaches are "systematically biased and weakly correlated with correctness". Answer frequency across samples gives the most reliable calibration — [arXiv 2602.00279](https://arxiv.org/html/2602.00279v1)
- Reasoning-model calibration (2026): at low sample counts, self-consistency discriminates worse than verbalized confidence. A hybrid of the two gives the largest AUROC gains at small budgets. Verbalized confidence reached about 71.3 AUROC at K=1 in one setting — [arXiv 2603.19118](https://www.emergentmind.com/papers/2603.19118) (summary page, not full text)
- Comparison paper (2025): consistency signals are useful for both calibration and discrimination, compared with verbalized confidence, token probability and CoCoA — [arXiv 2510.20460](https://arxiv.org/pdf/2510.20460v1)

### Inferences
- Plot a risk-coverage curve on the bench: accuracy on answered questions vs share answered, bucketed by vote agreement (3/3, 2/3, split) and by verbalized confidence.
- If, as in the literature, unanimous answers are far more accurate than split ones, then "answer only when unanimous, otherwise escalate or abstain" is the practical route to 95% accuracy on answered questions. The cost is lower coverage.
- For a judge product, "I'm not certain — here are the possible outcomes depending on X" is a legitimate answer. It also fits the diagnosed failure of missing alternative outcomes when players have choices.

### Gaps
- I found no exact risk-coverage numbers, such as accuracy at 80% coverage, for current reasoning models on a comparable task. This must be measured locally.

## 6. Structured intermediate representations and chain-of-thought

### Takeaway
Explicit external working memory (writing intermediate states, as CoT or explicit state annotations) helps state tracking. Generic "think step by step" adds little to reasoning models, costs latency, and increases answer variability. The evidence points to task-specific structure (e.g., an explicit event timeline or stack/state table) rather than generic CoT.

### Cited Findings
- Wharton "Prompting Science Report 2" (June 2025, GPQA Diamond, 25 trials per condition, 8 models):
  - Non-reasoning models: CoT helped Gemini Flash 2.0 (+13.5%) and Sonnet 3.5 (+11.7%). GPT-4o-mini's +4.4% was not significant.
  - Reasoning models: o3-mini +2.9%, o4-mini +3.1%, Gemini Flash 2.5 −3.3%.
  - CoT requests took 20–80% longer, and CoT increases answer variability, causing errors on questions the model would otherwise get right.
  — [arXiv 2506.07142](https://arxiv.org/pdf/2506.07142); [Wharton GAIL report](https://gail.wharton.upenn.edu/research-and-insights/tech-report-chain-of-thought/)
- State-tracking study (Nov 2025): CoT improved state tracking for all models by using the context as working memory for intermediate states. The benefit was strongest for better models — [arXiv 2511.10457](https://arxiv.org/html/2511.10457v1)
- StateAct (2024): adding explicit "goal" and "state" annotations at each turn of an agent loop improves accuracy and efficiency without fine-tuning — [emergentmind 2410.02810](https://www.emergentmind.com/papers/2410.02810)
- Entity tracking (2023): code in pretraining data was the main driver of GPT-3.5's entity-tracking advantage over GPT-3 — [liner summary](https://liner.com/review/entity-tracking-in-language-models) (secondary)
- Yue et al. (2024) found that mixing CoT and Program-of-Thought samples gives more diverse, better-calibrated agreement signals than either alone — [arXiv 2310.03094](https://arxiv.org/abs/2310.03094)

### Inferences
- Stack Sage's errors are ordering and timing errors: casting steps (CR 601.2), when continuous effects apply (layers, 613), triggers vs replacements (603 vs 614), and costs vs effects. A required JSON "timeline" field (ordered events, with what is on the stack, which effects apply, and who has priority at each step) before the verdict is a direct analogue of the explicit-state results. It can also be machine-checked; for example, a trigger can't resolve before it is put on the stack.
- Adding an "alternatives" field (enumerate each player choice point and the outcome for each) targets the "missing alternative outcomes" failure directly.
- Because generic CoT increases variability in reasoning models, keep the structure (fields) but don't ask for long free-form reasoning on top of the model's internal reasoning.
- Varying the representation across samples (e.g., one timeline-style sample, one rule-citation-first sample) makes votes more independent, in the spirit of Yue et al.'s CoT+PoT mixture.

### Gaps
- I did not retrieve primary numbers for Program-of-Thought / PAL (2022) or Plan-and-Solve (2023) gains. I recall PoT reporting about a 12% average gain over CoT on math, but did not verify it this session.
- I found no study of structured state tables for rules or game-engine adjudication.

## 7. Run-to-run instability and how to reduce it

### Takeaway
Instability is normal even at temperature 0. It comes from batching and floating-point nondeterminism in hosted APIs, and is amplified in reasoning models because early token differences cascade. Accuracy swings of 9–15% across identical runs are reported. Benchmark conclusions drawn from 8–14 questions, or from a single run, are not reliable. Aggregating several samples is the main remedy.

### Cited Findings
- "Non-Determinism of 'Deterministic' LLM Settings" (2024–25): five LLMs on eight tasks showed accuracy variations of up to 15% across runs, and a best-vs-worst possible gap of up to 70%. The v2 preprint reported up to 10% across 5 identical runs. Parsed final answers are more stable than raw text, but rarely 100% stable — [arXiv 2408.04667v5](https://arxiv.org/html/2408.04667v5)
- Numerical nondeterminism (2025): under bf16 with greedy decoding, DeepSeek-R1-Distill-Qwen-7B shows up to 9% accuracy variation. The effect is "especially pronounced in reasoning models" because early rounding differences cascade into divergent chains of thought. The authors recommend multiple runs and non-zero temperature sampling — [arXiv 2506.09501](https://arxiv.org/pdf/2506.09501v2)
- An Eval4NLP 2025 workshop paper found that no API-hosted LLM consistently gives the same outputs or accuracies, and points to input batching as a likely cause — [Eval4NLP 2025](https://preview.aclanthology.org/ingest-ijcnlp-aacl/2025.eval4nlp-1.12.pdf)
- The Wharton report found CoT itself increases answer variability — [Wharton GAIL](https://gail.wharton.upenn.edu/research-and-insights/tech-report-chain-of-thought/)

### Inferences
- Stack Sage's 20% churn is consistent with a model working near its capability limit on many questions, plus API nondeterminism. Majority voting over 3–5 samples is the standard way to turn churn into stable, more accurate answers. Disagreement is a free difficulty signal.
- For model and effort selection, compare configurations on the same question set, with at least 2 repeats or k samples. With n = 1,406 questions, the 95% confidence interval on 67.6% is about ±2.4 points. With n = 14 it is about ±25 points, which is why the earlier choice was underpowered.
- Use paired comparisons (the same questions, counting which ones flip) to detect real 2–3 point differences cheaply on 200–400 questions.

### Gaps
- OpenAI reasoning models do not expose a seed or temperature control that guarantees determinism. I found no official OpenAI statement on determinism for gpt-5.x this session.
