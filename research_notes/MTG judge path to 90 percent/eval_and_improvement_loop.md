# Data-driven improvement loop for Stack Sage (MTG rules judge): data, optimization, fine-tuning, evaluation

Research date: 2026-11-16. Baseline facts about Stack Sage (67.6% on 1,406 RulesGuru questions; 89% on Scryfall-ruling questions; 94% on in-house questions; grader agreement 82% / kappa 0.63; 20% answer flips between runs; miss review 331 judge / 69 gold wrong / 40 grader / 11 ambiguous / 5 outdated) come from the assignment brief, not from external sources.

## 1. Where can tuning/dev data with gold answers come from legally (counts, quality, licenses)?

### Takeaway
There is no large, clearly licensed, judge-quality MTG Q&A set that can be tuned on freely. The best legal options are: (a) Board & Card Games Stack Exchange (5,240 MTG-tagged questions, 3,632 with an accepted answer as of today, CC BY-SA with attribution, but the site's newer policies push back on AI training); (b) synthetic questions built from official rulings/release notes (Fan Content Policy, free, with a disclaimer); (c) permission-based sources, namely Cranial Insertion (no stated license, so all rights reserved by default, but contactable) and RulesGuru itself (explicit permission needed for ML development). Reddit and official judge exams are effectively off-limits.

### Cited Findings
**RulesGuru (the benchmark)**
- License text: "Any individual or organization may freely utilize questions from RulesGuru for any non-commercial purpose so long as proper attribution is provided", and "We reserve the right to withdraw this permission at any time." — [RulesGuru About](https://rulesguru.org/about)
- ML clause: "RulesGuru data may not be used for the development of machine learning models without first obtaining explicit permission." — [RulesGuru About](https://rulesguru.org/about)
- Quality process: community-submitted questions "will be reviewed for accuracy by our team of admins and then approved into the site database"; there is no stated question count ("ever-expanding and constantly-updated"); Isaac King is named as creator, with no direct email on the page; the listed channels are a Twitter account and a Discord server (the page also has a blank "currently maintained by" field). — [RulesGuru About](https://rulesguru.org/about)
- A programmatic API is documented at /api/documentation. — [RulesGuru About](https://rulesguru.org/about)

**Board & Card Games Stack Exchange (magic-the-gathering tag)**
- Live counts from the Stack Exchange API (queried 2026-11-16): 5,240 questions tagged `magic-the-gathering`; 3,632 of them have an accepted answer. — [Stack Exchange API /search/advanced?site=boardgames&tagged=magic-the-gathering](https://api.stackexchange.com/2.3/search/advanced?site=boardgames&tagged=magic-the-gathering&filter=total) and [with accepted=True](https://api.stackexchange.com/2.3/search/advanced?site=boardgames&tagged=magic-the-gathering&accepted=True&filter=total). An older unofficial mirror of the tags page showed 5,210 (consistent). — [tags mirror](https://letscooking.netlify.app/host-https-boardgames.stackexchange.com/tags)
- Content is CC BY-SA (the dump mirror lists "various versions of CC-By-SA"). — [Academic Torrents, Stack Exchange Data Dump 2024-12-31](https://academictorrents.com/details/9132fa0997b430e863d3e053509a263c54ce12f3)
- In 2024 Stack Exchange changed the data dump process. The Archive Team wiki says the dump license was changed to exclude commercial use, distribution and LLM training, and that these restrictions are not compatible with CC BY-SA. Critics said the same. — [DevClass, Jul 2024](https://www.devclass.com/development/2024/07/30/stack-exchange-restricts-access-to-dump-of-user-contributed-data-critics-complain-this-contradicts-license/1625192); [Archive Team wiki](https://wiki.archiveteam.org/index.php/Stack_Overflow); [heise](https://heise.de/-9823083)
- Stack Overflow's 2023 stance: AI partners "must comply with the CC BY-SA attribution requirements". — [DevClass 2023](https://devclass.com/2023/06/12/stack-overflow-strives-to-protect-community-content-from-ai-firms-striking-mods-say-re-enable-the-data-dumps/)

**Cranial Insertion**
- Weekly rules column published "every single Monday" since 2005; not affiliated with Wizards. The FAQ gives no reuse, reproduction or license terms: it links to a Privacy Policy and a Member Agreement, and its footer copyright covers only Wizards' card images, symbols and text. Contact: moko@cranial-insertion.com, Contact Us or Live Help. On verification: "we may contact an official source to get answers from time to time"; "Errors caught within a few hours of an article being published will be fixed"; older articles "may contain outdated answers." — [Cranial Insertion FAQ](http://www.cranial-insertion.com/info/faq)
- A July 2025 announcement says the team is on a break from new articles for an unknown length of time and the site stays up as an archive. Older articles carry notices that information may be out of date because of later Oracle or rules changes. — [Cranial Insertion article 4422, 07/14/2025](https://www.cranial-insertion.com/article/4422); [article 10 (2005)](https://www.cranial-insertion.com/article/10)
- The archive is browsable by year from 2005 to 2025. — [Cranial Archives](https://cranial-insertion.com/archive)

**Official judge exams and practice tests**
- JudgeApps Rules Practice and Policy Practice quizzes are 5 questions each and need a free JudgeApps account. The L1 exam is 25 questions (17 rules, 8 policy) with a 70% pass mark. Official test questions are confidential: candidates are "prohibited from discussing that material with anyone other than your certifying judge." — [Magic Judges blog: JudgeApps](https://blogs.magicjudges.org/judgeapps/?p=627); [Purpose of the L1 test](https://blogs.magicjudges.org/o/?p=465); [L2 exam](https://blogs.magicjudges.org/o/?p=468)
- Judge Academy has "MTG: L1 Practice Exams" (Rules practice test of 20 questions plus a Policy section of 5). — [Judge Academy course category](https://judgeacademy.com/course-category/magic-the-gathering/page/2/)
- The Magic Judges "Name the Rule" blog publishes per-set rules quizzes (e.g., Secrets of Strixhaven, TMNT) in the format used on judge update/certification tests. — [Rules quiz: Secrets of Strixhaven](https://blogs.magicjudges.org/nametherule/?p=2318); [Rules quiz: TMNT](https://blogs.magicjudges.org/nametherule/?p=2195)

**Reddit (r/mtgrules etc.)**
- Since April 2023 the Reddit Data API terms exclude ML training "without the express permission of rightsholders in the applicable User Content". Commercial use, or research beyond rate limits, needs a separate agreement. Reddit has sued Anthropic and licensed data to Google. These quotes are mostly secondary and forum-sourced. — [The Register 2023](https://www.theregister.com/2023/04/18/reddit_charging_ai_api/); [r/MachineLearning thread](https://redlib.hbubli.cc/r/MachineLearning/comments/12r7qi7/d_new_reddit_api_terms_effectively_bans_all_use); [r/redditdev thread](https://lr.ggtyler.dev/r/redditdev/comments/1ehgp6f/question_on_reddit_data_usage_with_llms); [Reddit v Anthropic](https://rightstech.substack.com/p/reddit-v-anthropic-is-one-to-watch)

**Wizards material (Scryfall rulings, release notes, Comprehensive Rules) under the Fan Content Policy**
- Fan Content must be free ("Free means FREE"), cannot be sold or licensed, and must carry the disclaimer "Not approved/endorsed by Wizards. Portions of the materials used are property of Wizards of the Coast." "Fan Content does not include the verbatim copying and reposting of Wizards' IP." Wizards can stop use "for any reason or no reason." The policy does not mention AI, machine learning or datasets. — [Wizards Fan Content Policy](https://company.wizards.com/en/legal/fancontentpolicy)

**Hugging Face datasets**
- jakeboggs/MTG-Eval: 80,032 examples stated (26,702 card descriptions, 27,104 rules questions, 26,226 card interactions); metadata splits are 76,011 train and 4,001 test (sum 80,012). Rules questions are "reformatted rulings from the MTG Rules Committee"; the sources are MTGJSON and Commander Spellbook. No license field, no validation or human review described, interaction questions are synthetic. Card states "All generated data is unofficial Fan Content permitted under the Fan Content Policy." — [MTG-Eval README](https://huggingface.co/datasets/jakeboggs/MTG-Eval/blob/main/README.md)
- nelsntk/mtg-data mixes official rulings as responses with GPT-3.5-generated questions, web-scraped Q&A, glossary terms (654) and rules Q/A (about 2,840). — [nelsntk/mtg-data](https://huggingface.co/datasets/nelsntk/mtg-data/blob/main/README.md)
- RiverTest/Testmtg appears to be synthetic, with some invented mechanics (e.g., a "Basic Backup" mechanic). — [RiverTest/Testmtg viewer](https://huggingface.co/datasets/RiverTest/Testmtg/viewer/default/train?p=21)

### Inferences
- **Stack Exchange is the only sizeable, independent, human-answered MTG Q&A pool with a known open license.** About 3,600 accepted-answer questions is enough for a dev set (e.g., 500–1,000 hard rules questions after filtering) and a GEPA/MIPRO train set. Caveats: (1) an accepted answer is chosen by the asker, not a judge, so gold quality needs filtering (e.g., score ≥ 2, answers that cite CR numbers, a second-opinion pass); (2) many questions predate rules changes (combat damage on the stack, mana burn, the 2017 legend rule, companion, etc.), so filter by date or rules version; (3) CC BY-SA requires attribution, and share-alike may apply to a redistributed derived dataset, so keep it internal or release it under CC BY-SA; (4) use the live API or site pages rather than the post-2024 restricted dump, and do not train a model weights on it without re-checking SE's current acceptable-use terms. Using it to tune a prompt is lower-risk than fine-tuning weights, but this is not legal advice.
- **Cranial Insertion is the highest-quality judge-written archive, but there's no license, so default copyright applies.** Scraping it for tuning without permission is not clearly allowed. The practical path is a short permission email to moko@cranial-insertion.com saying it is a non-commercial student project, internal dev use only, no redistribution, attribution given. Size estimate (inference, not verified): about 20 years of weekly columns is roughly 1,000+ English columns at about 10 questions each, so on the order of 10,000 Q&A. Article IDs reach 4,422 by July 2025, but IDs probably include translations and other pages. Many older answers are outdated, so filter by year (e.g., 2015+ or 2020+).
- **Official judge exam banks are confidential.** Do not scrape or use them. Judge Academy and JudgeApps practice items are small and need an account.
- **Synthetic data from Wizards text fits the Fan Content Policy** as long as it is free and disclaimed. It is the clearest legal route for training data, but the Scryfall-ruling bench (89%) shows it is easier and differently distributed than RulesGuru (67.6%).
- **Reddit should be excluded from training/tuning.**
- **HF datasets are mostly reformatted rulings** (the same source as the existing Scryfall bench), so they add little new signal and risk duplicating it.

### Gaps
- Exact total number of Cranial Insertion questions (needs a crawl of archive index pages).
- Scryfall API terms (not fetched in this pass). The existing project already uses Scryfall; check its API docs for data-use and attribution terms.
- Number of Q&A-style notes per set in the official Release Notes (not checked; Release Notes are Wizards IP under the Fan Content Policy).
- Whether Stack Exchange's current (2026) acceptable-use policy explicitly bans using content for prompt optimization or fine-tuning by individuals; sources found were from 2023–2024 and partly secondary.
- RulesGuru's total question count and the current maintainer's contact.

## 2. Synthetic question generation from rulings/release notes, with verification; contamination

### Takeaway
Synthetic questions are legal and cheap but already saturate (89% Scryfall, 94% in-house) and are produced by the same model family, so they measure the wrong distribution. Use them only as training/exemplar data, generate harder multi-card and multi-step scenarios, verify them with a different model plus a rules-citation check, and never use them as the headline metric.

### Cited Findings
- MTG-Eval built 27,104 "rules questions" just by reformatting official rulings, with no reported validation. That is the cheap end of synthetic generation. — [MTG-Eval README](https://huggingface.co/datasets/jakeboggs/MTG-Eval/blob/main/README.md)
- Dataset label errors are common even in curated benchmarks: about 6.49% of MMLU questions contain errors (14 annotators re-labeled 5,700 questions across 57 subjects in v3). Some subjects exceed 20%, and Virology is about 57%. Re-evaluating on corrected data changed model rankings. — [Gema et al., "Are We Done with MMLU?" arXiv 2406.04127](https://arxiv.org/abs/2406.04127v3)

### Inferences
- The gap between the in-house set (94%) and RulesGuru (67.6%) shows that generator–judge self-similarity inflates scores. For synthetic data: (1) generate with a different family than the judge, (2) verify gold answers with a second, stronger model that must cite CR rule numbers and official rulings, and drop anything where the verifiers disagree, (3) bias generation toward the categories where RulesGuru misses cluster (layers, replacement effects, copy effects, state-based actions, triggered-ability timing, multiplayer/Commander), and (4) hand-check about 50 items for a quality estimate.
- Contamination risk: if synthetic questions or exemplars are paraphrases of RulesGuru items (e.g., because a generator saw RulesGuru online in pretraining), the held-out score is inflated. Run an n-gram or embedding near-duplicate check of every train/exemplar item against the RulesGuru test set (e.g., cosine > 0.9 means drop it) and log the check.

### Gaps
- No published study found on synthetic-QA quality for MTG specifically, or on how much synthetic-trained gains transfer to human-written rules questions.

## 3. Automated prompt/program optimization (DSPy MIPROv2, GEPA, TextGrad, OPRO, APE): gains, data needs, cost, overfitting

### Takeaway
GEPA (ICLR 2026) is the strongest current evidence. Reflective prompt evolution beats MIPROv2 by more than 10pp on some tasks and beats GRPO reinforcement learning by about 6pp on average with up to 35x fewer rollouts. It works well with small train sets (tens to a few hundred examples), and it needs textual feedback, which Stack Sage's reviewer labels already provide. MIPROv2 needs about 50–500 examples, and unofficial guides put a run at about $5–50. Both overfit small validation sets, so a strictly held-out test (RulesGuru) is required.

### Cited Findings
- GEPA (Agrawal et al.; ICLR 2026 oral): average gain of about 6pp over GRPO across six tasks (up to 19pp) "while using up to 35x fewer rollouts"; outperforms MIPROv2 "by over 10 percentage points (e.g., +12pp on AIME-2025)". The v1 preprint framed this as +14% aggregate for GEPA vs +7% for MIPROv2 and reported about 10% average (up to 20%) over GRPO on four tasks, so the figures shifted between versions. Code is at github.com/gepa-ai/gepa. — [ICLR 2026 proceedings](https://proceedings.iclr.cc/paper_files/paper/2026/hash/0e9e708b6f48e14fd0ac29e167413f76-Abstract-Conference.html); [arXiv 2507.19457 v1](https://arxiv.org/html/2507.19457v1); [ICLR oral page](https://iclr.cc/virtual/2026/oral/10009494)
- GEPA's instruction-only optimization outperformed MIPROv2's joint instruction-plus-few-shot optimization (secondary summary). — [arxiviq summary](https://arxiviq.substack.com/p/gepa-reflective-prompt-evolution)
- DSPy MIPROv2 docs suggest 50–500 examples; the default validation set is 80% of the trainset. Community guides put the floor at about 30 (skip it under 20, use BootstrapFewShot under 50). The "heavy" setting makes about 5–10x more calls than "light". Unofficial cost estimates are $5–50 per run, or about $15–30 for heavy. — [dspy.ai MIPROv2](https://dspy.ai/deep-dive/optimizers/miprov2); [community skill guide](https://skillselion.com/skills/lebsral/dspy-programming-not-prompting-lms-skills/dspy-miprov2); [sieves.ai guide](https://sieves.ai/guides/optimization/)

### Inferences
- **The ML-development clause matters here.** Running GEPA or MIPROv2 with RulesGuru as the train/val set almost certainly counts as "development of machine learning models" in spirit (it fits a system's parameters, here its prompts, to the data). Without Isaac King's permission, the optimizer's train/val data must come from Stack Exchange, synthetic items, or permissioned Cranial Insertion. RulesGuru stays as the final test set only.
- **Fit to Stack Sage:** GEPA's reflective step uses natural-language feedback on failures. Stack Sage already produces per-miss reviewer explanations (judge error vs gold wrong vs grader error), which suit GEPA's feedback function well, as long as that feedback comes from non-RulesGuru dev items.
- **Budget sketch (inference):** with gpt-5.4-mini at low effort as the student and a stronger model as the reflection LM, a GEPA run of a few hundred to a few thousand rollouts on a 200–300-item train set plus a 100–200-item val set is plausibly within $20. Verify against the current gpt-5.4 pricing and flex tier the project already uses.
- **Overfitting controls:** keep (1) the optimizer train set, (2) a separate optimizer val set for candidate selection, (3) a frozen dev-test set (e.g., 300 SE items never shown to the optimizer), and (4) RulesGuru as the final, rarely-run test (e.g., once per milestone, not per iteration). Expect some of a val-set gain to vanish on held-out data, so judge success on (3) and (4).
- TextGrad, OPRO and APE were not separately researched in this pass. GEPA reports beating MIPROv2, which in turn was designed to improve on earlier instruction-search methods, so GEPA (with MIPROv2 as a comparison) is the practical starting point.

### Gaps
- GEPA cost in dollars for a specific setup like this; the paper reports rollouts, not dollars.
- Whether `dspy.GEPA` is in the DSPy release the project would use (believed integrated in DSPy 3.x, but not verified in this pass).
- No direct head-to-head numbers found for TextGrad, OPRO or APE on legal/rules QA.

## 4. Error-driven prompt engineering vs dynamic few-shot exemplar retrieval

### Takeaway
Retrieving similar solved examples (kNN in-context examples) reliably beats random exemplars, and gains grow with pool size and a task-tuned encoder. For Stack Sage this means a "case-law" store of verified solved questions (with explanations citing CR rules) retrieved per query, built from SE, synthetic and permissioned items, never from RulesGuru.

### Cited Findings
- Liu et al. (2021), KATE: the choice of in-context examples causes large variance. Retrieving examples semantically nearest to the test input beats random sampling. Performance rises with the retrieval pool size, and task-fine-tuned sentence encoders retrieve better examples. Reported gains include 41.9% on ToTTo table-to-text and 45.5% on open-domain QA (NQ). Check the paper for the exact metric definitions. — [arXiv 2101.06804](https://arxiv.org/abs/2101.06804)
- GEPA reports that instruction-only optimization can beat optimizing instructions plus few-shot examples jointly (MIPROv2). — [arxiviq summary of GEPA](https://arxiviq.substack.com/p/gepa-reflective-prompt-evolution)

### Inferences
- The two are complementary. Error-driven or GEPA-evolved instructions fix systematic reasoning habits (e.g., "check layer 7 sublayers in order", "APNAP ordering", "replacement effect applies once"). Retrieved exemplars supply worked patterns for specific interactions. Of the 456 misses, 331 are judge errors; cluster them by rules topic to decide which topics need instructions and which need exemplars.
- Leakage risk: an exemplar store built from RulesGuru misses would directly inflate the RulesGuru score and breach the ML clause. The store must come from other sources and pass the near-duplicate check against RulesGuru.
- The retriever can reuse the project's existing retrieval stack: embed question text plus card names, and filter by shared card names or mechanics.

### Gaps
- No MTG- or legal-rules-specific study on dynamic few-shot found; evidence is from general NLP tasks (2021, GPT-3 era) and may give smaller gains with modern reasoning models.

## 5. Fine-tuning / RFT / distillation feasibility on a student budget (Nov 2026)

### Takeaway
OpenAI fine-tuning (SFT, DPO, RFT) is effectively unavailable to Stack Sage. OpenAI has been winding the platform down since 7 May 2026: new organizations are blocked, orgs without fine-tuned inference in the past 60 days have been blocked since 2 July 2026, all job creation ends 6 Jan 2027, and o4-mini (the only RFT model) shut down 23 Oct 2026. The only fine-tuning route left is open weights: LoRA on Qwen3-class models via Tinker (about $0.44 per 1M training tokens for Qwen3-8B), Together or Fireworks, or locally on the M4 Pro. Training is cheap, but a small open model is unlikely to beat gpt-5.4-mini on hard rules reasoning, so fine-tuning is a low-priority experiment, not the main path to 90%.

### Cited Findings
- OpenAI deprecations page: customers notified May 7, 2026. "Creating fine-tuning jobs or training is not available to organizations that have not previously run fine-tuning" (from May 7, 2026). From July 2, 2026, not available "to organizations that have not run inference on a fine-tuned model in the past 60 days". On Jan 6, 2027, "Active existing customers will no longer be able to create new fine-tuning jobs." Status: "Restricted access". "Inference on fine-tuned models will continue to be available until the base models are deprecated." — [OpenAI API deprecations](https://developers.openai.com/api/docs/deprecations)
- Same page: `o4-mini-2025-04-16` and `ft-o4-mini-2025-04-16` shutdown Oct 23, 2026 (recommended replacement `gpt-5.6-terra`); `gpt-4.1-nano` shutdown Oct 23, 2026; `gpt-4.1` and `gpt-4.1-mini` shutdown Jan 14, 2027 (notice Oct 14, 2026; replacement `gpt-6-luna`). Evals graders become "Read-only" from Nov 30, 2026. — [OpenAI API deprecations](https://developers.openai.com/api/docs/deprecations)
- **Relevant to the current grader:** Stack Sage's grader, gpt-4.1-mini, shuts down Jan 14, 2027. — [OpenAI API deprecations](https://developers.openai.com/api/docs/deprecations)
- Third-party trackers: RFT was "Closed to new users" and limited to o4-mini-2025-04-16, billed at $100/hour of training, with model-grader tokens billed separately. Secondary sources. — [developersdigest OpenAI fine-tuning (search snippet)](https://www.developersdigest.tech/models/fine-tuning/openai); [guptadeepak 2026 platforms](https://guptadeepak.com/tools/top-8-fine-tuning-model-customization-platforms-2026/)
- The stated reason (secondary): newer base models "follow instructions and formats well enough to make much of the process unnecessary." — [guptadeepak 2026](https://guptadeepak.com/tools/top-8-fine-tuning-model-customization-platforms-2026/)
- The OpenAI RFT API reference still lists graders (StringCheck, TextSimilarity, Python, ScoreModel, Multi) and hyperparameters (batch_size 1–256, n_epochs 1–50, reasoning_effort). — [OpenAI RFT API reference](https://developers.openai.com/api/docs/guides/reinforcement-fine-tuning)
- Open-weight pricing (checked 2026-09-18 by the article): Together AI SFT per 1M training tokens: Qwen3.5 9B $0.34, Gemma 4 31B $1.05, Llama 3.3 70B $2.03; per-job minimums $4–$100. Fireworks LoRA SFT per 1M tokens: ≤16B $0.50, 16–80B $3.00; fine-tuned models served at base-model rates. — [guptadeepak 2026](https://guptadeepak.com/tools/top-8-fine-tuning-model-customization-platforms-2026/) (cites [together.ai/pricing](https://www.together.ai/pricing), [fireworks.ai/pricing](https://fireworks.ai/pricing))
- Tinker (Thinking Machines) Qwen3-8B: $0.44/1M training tokens, $0.60 sample, $0.195 prefill, after a July 17, 2026 increase (from $0.40/$0.40/$0.13). New users have reportedly received $150 in credits. These are third-party sources, unconfirmed against the official page. — [Beam blog](https://www.beam.cloud/blog/tinker-model-pricing); [OMR pricing](https://omr.com/en/reviews/product/tinker/pricing); [DataCamp Tinker tutorial](https://www.datacamp.com/tutorial/tinker-tutorial)

### Inferences
- **Cost of a distillation experiment (computed):** 2,000 distilled examples × about 2,000 tokens × 3 epochs = 12M training tokens, about $5 on Tinker Qwen3-8B, or about $6 at Fireworks ≤16B LoRA. Generating teacher traces with a strong model costs more than training. This fits a $20 cycle, but serving the model (or running it on the M4 Pro via Ollama/MLX) adds engineering work and latency.
- **Expected value is low for the 90% target.** The binding constraint is reasoning quality on hard multi-step interactions. An 8B distilled student would likely land below gpt-5.4-mini plus retrieval. Fine-tuning makes more sense later, to cut cost or latency for a local or offline model, than to lift accuracy.
- **RFT-style gains** (training against a grader) are now reachable only through open-weight RL (e.g., Tinker supports RL loops). That is more complex and the gold-label noise (see section 6) would leak into the reward. Not recommended under this budget.
- **Licensing:** any fine-tuning on RulesGuru-derived data is plainly "development of machine learning models". Stack Exchange data for weight training is in a contested zone (see section 1). Synthetic data from Wizards text is the cleanest training source.
- **Grader migration is urgent:** gpt-4.1-mini shuts down Jan 14, 2027. Pick and validate a replacement grader now, and re-score the baseline with it so comparisons stay paired.

### Gaps
- Official Thinking Machines/Tinker pricing page not fetched; the Tinker figures are third-party.
- No source found reporting LoRA or distillation gains specifically on rules-adjudication QA.
- MLX/Unsloth LoRA throughput on an M4 Pro for an 8B model was not researched in this pass.
- Whether gpt-5.x models (e.g., gpt-5.4-mini) ever had fine-tuning: no evidence found, and the wind-down makes it moot.

## 6. Trustworthy evaluation: grader reliability, statistics, label-noise ceiling, adjudication, permission and split policy

### Takeaway
With 4.9% wrong gold answers plus 2.8% grader errors, Stack Sage's raw RulesGuru score has a practical ceiling around 91%, so "90% raw" is nearly unreachable and would mostly measure noise. A credible claim needs:
- an adjudicated, corrected test set, reported as both raw and adjudicated accuracy;
- a validated multi-grader panel from a different model family than the judge;
- several runs per question to average out the 20% flip rate;
- paired comparisons (McNemar or paired bootstrap) with 95% confidence intervals.

### Cited Findings
- LLM-as-judge: in Zheng et al. (2023), GPT-4 as judge agreed with humans more than 80% of the time, about the level humans agree with each other (3K expert votes, 3K crowd votes), after mitigating position, verbosity and self-enhancement biases. — [arXiv 2306.05685](https://arxiv.org/abs/2306.05685)
- Self-preference is a separate measurable bias. Some judges favour certain models, and a 2025 EMNLP paper ("Beyond the Surface: Measuring Self-Preference in LLM Judgments") argues that some of a model's preference for its own outputs reflects real quality differences. Mentioned in a secondary source. — [Adaline blog, Apr 2026](https://www.adaline.ai/blog/llm-as-a-judge-reliability-bias); [arXiv 2306.05685 v4](https://arxiv.org/html/2306.05685v4)
- Statistics: Miller (2024) recommends computing CLT standard errors, clustered standard errors when questions come in groups (the cluster adjustment was about 3x on DROP), and inference on per-question paired differences when comparing two models, because models find the same items easy or hard, which shrinks the standard error. — [Miller, "Adding Error Bars to Evals", arXiv 2411.00640](https://arxiv.org/abs/2411.00640v1)
- A 2025 position paper (Bowyer, Aitchison, Ivanova) argues CLT error bars are too small below a few hundred data points and favours Bayesian methods in clustered settings. Reported via search summary. — [search summary referencing arXiv 2503.01747](https://web3.arxiv.org/pdf/2503.01747)
- Label noise: about 6.49% of MMLU questions are erroneous, and correcting them changes model rankings. — [arXiv 2406.04127](https://arxiv.org/abs/2406.04127v3)
- The RulesGuru licence can be withdrawn at any time, and ML use needs "explicit permission". Contact routes are Twitter and Discord. — [RulesGuru About](https://rulesguru.org/about)

### Inferences (computed from the brief's numbers; formulas shown)
**Label-noise ceiling**
- Non-judge misses are 69 + 40 + 11 + 5 = 125, which is 8.9% of 1,406. Even a perfect judge would score at most about 1 − 125/1406 = 91.1% raw, assuming those items keep failing. To reach 90% raw, the judge's genuine errors must fall from 331 to about 16 (1406 × 0.10 − 125 = 15.6). That is roughly a 95% cut and not credible.
- Adjudicated accuracy today: if the 40 grader errors count as correct and the 85 wrong-gold, ambiguous or outdated items are excluded, accuracy is (950 + 40)/(1406 − 85) = 990/1321 = 74.9%. If all 125 count as correct, it is 1075/1406 = 76.5%. **The honest gap to 90% is about 15pp of real judge errors, not 22pp.**
- The reviewer that labelled the 456 misses was presumably an LLM. Its labels need their own human spot-check; see the sample sizes below.

**Confidence intervals (binomial, 95%)**
- n = 1,406 at p = 0.676: ±1.96·√(p(1−p)/n) = ±2.4pp. At p = 0.90: ±1.6pp. A 300-item dev set at p = 0.75: ±4.9pp.

**Power for paired comparisons (McNemar or paired difference)**
- The SE of the accuracy difference is about √(d/n), where d is the discordant-pair rate.
- If about 20% of answers flip between runs, d is at least about 0.2 even for identical systems. Then n = 1,406 gives SE ≈ 1.2pp (95% CI ±2.3pp; a minimum detectable effect at 80% power of about 3.3pp), and n = 300 gives SE ≈ 2.6pp (MDE about 7pp).
- So small dev sets cannot detect the 1–3pp steps that prompt changes usually give. Averaging k runs per question (majority or mean score) cuts flip variance, and k = 3 is a reasonable budget compromise.

**Human adjudication sample sizes**
- To estimate a grader's error rate near 5% to within ±3pp (95%): n ≈ 1.96²·0.05·0.95/0.03² ≈ 203 items.
- To confirm a headline 90% to within ±3pp: n ≈ 1.96²·0.09/0.03² ≈ 384 items.
- Stratify by grader verdict, oversampling disagreements. For the miss review, hand-check at least 50–100 of the 456 classifications, weighted toward "gold wrong" and "grader error", the labels that raise the score.

**Grader panel**
- The kappa of 0.63 (82% agreement) is "substantial", but too low for a headline metric.
- Use two or three graders from different families, none from the judge's own family, so self-preference cannot inflate the score. Grade against short, explicit key conclusions. Send grader disagreements to a human or to the strongest model with a CR-citation requirement.
- Freeze the grader prompt, model version and temperature, and re-validate when the grader model changes (gpt-4.1-mini shuts down 14 Jan 2027).

**Reporting**
- For every milestone, report:
  - raw accuracy with a 95% CI;
  - adjudicated accuracy with a 95% CI, plus the list of corrected items;
  - the paired difference against the previous version, with McNemar p or a paired-bootstrap CI;
  - the number of runs averaged;
  - grader agreement (kappa);
  - cost per question.
- Also report results by topic cluster, and on a separate never-tuned set (e.g., new RulesGuru questions added after a cutoff date) to show the gain is not overfitting.

**Contamination checks**
- Near-duplicate filtering of every train, exemplar and synthetic item against the RulesGuru test set.
- Do not put RulesGuru items or misses into prompts, retrieval stores or GEPA feedback.
- Log the RulesGuru item IDs and the date of each run.
- A "post-cutoff" RulesGuru slice (questions created after the judge's prompt was frozen) is the strongest guard.

**Permission request and split policy**
- Email or DM Isaac King via the RulesGuru Discord or Twitter (the only channels listed). Ask for permission to:
  - (a) use a fixed, documented subset (e.g., 30–40%) as a dev/tuning set for prompt optimization and exemplar retrieval in a non-commercial student project;
  - (b) keep the rest as a sealed test set, run rarely;
  - (c) not redistribute questions and give attribution.
- Offer to send the list of suspected wrong gold answers (69 items), which is useful to the RulesGuru admins and gives a reason to agree.
- If permission is granted, split by question ID with a fixed seed, stratified by difficulty and topic, and never move items between splits.
- Until then, treat all 1,406 as test-only.
- Apply the same approach (a permission email offering error reports) to Cranial Insertion.

### Gaps
- No MTG-specific study of LLM-grader reliability.
- Landis–Koch thresholds for kappa are used from general knowledge, not fetched.
- Exact current pricing of the gpt-5.4 models used for grading or judging was not researched here; see the project's budget notes.
- The 2025 Bayesian error-bar paper (arXiv 2503.01747) was seen only via a search summary, not read directly.
