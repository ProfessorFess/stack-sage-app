# Rules engines (XMage, Forge, others) as an oracle/verifier for an AI MTG judge

Research date: 2026-11-16. Repo stats were pulled live with `gh api` on that date. Where a number comes from my own count of a repo tree or of the local RulesGuru snapshot, I say so.

## XMage (magefree/mage): architecture, coverage, test framework, license, headless use

### Takeaway
XMage is MIT-licensed, very active, and implements roughly every paper card (about 32.8k card classes). Its JUnit framework (`CardTestPlayerBase`) is effectively a ready-made scenario DSL: put named cards in zones, script casts, targets, choices and attacks at given turn/step points, run, then assert on the resulting state. It is the best fit for "LLM writes a scenario, engine runs it". The costs are a Java/Maven toolchain and a heavy first build. I found no published per-test run time.

### Cited Findings
- License is MIT. As of 2026-11-16 the repo had 2,406 stars, 1,802 open issues+PRs, and a last push of 2026-11-16. Latest release is `xmage_1.4.63V1` (2026-10-31). — [GitHub API: magefree/mage](https://github.com/magefree/mage), [releases](https://github.com/magefree/mage/releases)
- README claims: "supports over 32 000 unique cards and more than 91 000 reprints"; "~9000 unit tests, ~80% coverage"; client-server design where "all rules and hidden information are enforced server-side"; up to 10-player multiplayer; a local server "test mode" for setting up predefined game situations. — [magefree/mage README](https://github.com/magefree/mage)
- My count of the repo tree on 2026-11-16: 32,832 `.java` files under `Mage.Sets/src/mage/cards/`, one class per card, and 2,285 `.java` files under `Mage.Tests/` (2,221 named `*Test.java`; each holds several `@Test` methods, which fits the ~9,000-tests claim). — [magefree/mage tree](https://github.com/magefree/mage/tree/master/Mage.Sets/src/mage/cards)
- Denominator: Scryfall reports 32,755 unique paper, non-Un cards (`game:paper -is:funny`, `unique=cards`). XMage's count also includes digital-only and custom cards, so it is not a clean percentage, but coverage of paper cards is effectively near-complete. — [Scryfall API search](https://api.scryfall.com/cards/search?q=game:paper+-is:funny&unique=cards)
- Modules: Mage (core engine), Mage.Sets (cards), Mage.Server, Mage.Server.Console, Mage.Client, Mage.Tests, Mage.Verify, and others. — [magefree/mage](https://github.com/magefree/mage)
- Test API, from `Mage.Tests/.../base/impl/CardTestPlayerAPIImpl.java` (2,594 lines). Public methods include:
  - Setup: `addCard(Zone, player, name[, count])`, `setLife`, `addCounters`, `addEmblem`, `addPlane`, `removeAllCardsFromHand/Library`.
  - Actions: `castSpell(turn, PhaseStep, player, name[, target])`, `activateAbility`, `activateManaAbility`, `playLand`, `attack`, `block`, `attackSkip`/`blockSkip`, `concede`.
  - Choices: `setChoice`, `setChoiceAmount`, `setModeChoice`, `addTarget`, `addTargetAmount`, `setFlipCoinResult`, `setDieRollResult`.
  - Flow: `waitStackResolved`, `setStopAt(turn, PhaseStep)`, `setStopOnTurn`, `execute`, `rollbackTurns`, `runCode`, `aiPlayPriority`/`aiPlayStep`.
  - Mid-game checks: `checkPT`, `checkStackSize`, `checkStackObject`, `checkPlayableAbility`, `checkPermanentCount`, `checkLife`, `checkDamage`, `checkManaPool`, `checkAttackers`/`checkBlockers`, `checkPlayerInGame`, `checkMonarch`.
  - End assertions: `assertLife`, `assertPowerToughness`, `assertPermanentCount`, `assertGraveyardCount`, `assertExileCount`, `assertCounterCount`, `assertType`/`assertSubtype`, `assertColor`, `assertAbility`, `assertTapped`, `assertAttachedTo`, `assertManaPool`, `assertWonTheGame`/`assertLostTheGame`, `assertDamageReceived`, `assertTokenCount`.
  - Debug: `showBattlefield`, `showStack`, `showHand`, `showGraveyard`, `showExile`, `showAvailableAbilities`, `getGameView`.
  — [CardTestPlayerAPIImpl.java](https://github.com/magefree/mage/blob/master/Mage.Tests/src/test/java/org/mage/test/serverside/base/impl/CardTestPlayerAPIImpl.java)
- Typical test shape, from `AngelsTombTest`: `addCard(Zone.BATTLEFIELD, playerA, "Angel's Tomb"); ... castSpell(1, PhaseStep.POSTCOMBAT_MAIN, playerA, "Unsummon", "Angel's Tomb"); waitStackResolved(...); setStopAt(1, PhaseStep.END_TURN); execute(); assertPowerToughness(playerA, "Angel's Tomb", 0, 0);`. The same file has a commented-out test with "FIXME: this test can't be implemented so that AI casts unsummon in response", which shows the framework's limits for some response/priority patterns. — [AngelsTombTest.java](https://github.com/magefree/mage/blob/master/Mage.Tests/src/test/java/org/mage/test/cards/continuous/AngelsTombTest.java)
- Sibling base classes: `CardTestPlayerBaseAI` and `CardTestPlayerBaseWithAIHelps` (AI-driven players). This comes from a secondary repo-analysis trace and I did not verify it against source. — [traces.com analysis](https://traces.com/s/5eb0b0f1-08c6-4650-b490-c6548802b68f/full)
- Mintlify's mirror of the card-testing docs describes the same flow (`addCard` → `castSpell` → `setStopAt` → `execute` → asserts). The page returned 404 when I fetched it, so this is from a search snippet only. — [mintlify mirror](https://mintlify.wiki/magefree/mage/development/card-testing)
- An older issue title says "tests can only make assertions at one point in the game". The `check*` mid-game methods above now address this. — [lightrun mirror of magefree/mage issue](https://lightrun.com/answers/magefree-mage-tests-can-only-make-assertions-at-one-point-in-the-game)
- Headless use is proven in practice: mage-bench runs an essentially stock XMage server with headless Java bridge clients connecting over the normal client API (see the mage-bench section). — [mage-bench architecture.md](https://github.com/GregorStocks/mage-bench/blob/main/doc/architecture.md)

### Inferences
- The test DSL maps almost one-to-one onto RulesGuru phrasing ("Alex controls X… Natasha casts Z targeting Y… what happens?"). For example: `addCard(BATTLEFIELD, playerA, X)`; `castSpell(…, playerB, Z, Y)`; `setStopAt`; then dump state with `showBattlefield`/`getGameView`. Rather than asserting a fixed outcome, the integration would `execute()` and serialize the final state (life, P/T, zones, counters, controller) to JSON for the LLM to read.
- The JUnit route uses the test player's scripted-choice mechanism, so it can express "may" choices, modes, X values, targets, coin flips and die rolls. That covers much of what a judge question specifies.
- Speed: I found no published number. Each JUnit game starts in-process, but XMage must build its card database on first use, and the Maven build of Mage.Sets (about 32.8k classes) is heavy. A practical design is a long-lived JVM service (keep the card DB loaded, compile or interpret scenarios per request) rather than `mvn test` per question. Treat this as an engineering guess, not a measured fact.

### Gaps
- No measured per-scenario run time or cold-start time for `Mage.Tests` was found. It would need to be measured locally on the M4 Pro.
- No official XMage documentation of `setStopAt`/`execute` semantics was found beyond the source code.
- No independent audit of XMage rules accuracy (for example, a judge-run test suite) was found.

## Forge (Card-Forge/forge): architecture, scripting, coverage, puzzle/game-state files, headless simulation, license

### Takeaway
Forge is GPL-3.0, Java, also very active, and has about 34.5k card scripts in a declarative card-script language. Its most useful feature for this project is a plain-text game-state format (used by Puzzle Mode and the dev "Setup Game State") that can put arbitrary cards in any zone with attributes such as transformed, set, attached or imprinted. It also has a test harness (`gamesimulationtests`) that includes Comprehensive-Rules and priority test folders. GPL is fine for a server-side oracle you don't distribute, but it matters if you ship a combined binary.

### Cited Findings
- License GPL-3.0; 2,913 stars; 734 open issues+PRs; last push 2026-11-16; latest release `forge-2.0.16` (2026-11-11). — [GitHub API: Card-Forge/forge](https://github.com/Card-Forge/forge), [releases](https://github.com/Card-Forge/forge/releases)
- Describes itself as "An unofficial rules engine for the world's greatest card game". Modules are forge-core, forge-game, forge-ai, forge-gui, forge-gui-desktop, plus mobile/Android/iOS and adventure-editor. — [Card-Forge/forge README](https://github.com/Card-Forge/forge)
- My count of the repo tree on 2026-11-16: 34,484 files under `forge-gui/res/cardsfolder/` (card scripts; includes non-paper and Un-cards). — [Card-Forge/forge tree](https://github.com/Card-Forge/forge/tree/master/forge-gui/res/cardsfolder)
- Puzzle files: 377 files in `forge-gui/res/puzzle/`. Format is a `[metadata]` section (Name, Goal, Targets, Turns, Description) and a `[state]` section with keys `humanlife`, `ailife`, `activeplayer`, `activephase`, `humanhand`, `humanlibrary`, `humangraveyard`, `humanbattlefield`, `humanexile`, `humancommand`, and `ai*` equivalents. Card entries take modifiers, for example `Isochron Scepter|Id:9|Imprinting:8` and `Accumulated Knowledge|Id:8|ExiledWith:9`. — [INQ01.pzl](https://github.com/Card-Forge/forge/blob/master/forge-gui/res/puzzle/INQ01.pzl)
- Developer posts describe card modifiers `card_name|Transformed` and `card_name|Set:XXX`, and goals defined in two lines of the puzzle file. They also say some state "hacks" need manual editing and that "Save Game State" can't preserve them all. — [Slightly Magic: Puzzle Mode](https://www.slightlymagic.net/forum/viewtopic.php?p=215699), [Puzzle Mode (2)](https://www.slightlymagic.net/forum/viewtopic.php?p=214490)
- The Dev menu has "Setup Game State" (load a state file), and the game can serialize the current board into that format. — [Slightly Magic: Game State?](https://www.slightlymagic.net/forum/viewtopic.php?p=129516)
- Engine class `forge-game/src/main/java/forge/game/GameState.java` exists, and an AI `GameSimulator` (`forge-ai/.../simulation/GameSimulator.java`) can clone a game and simulate a spell ability, returning `getSimulatedGameState()`. Tests in `forge-gui-desktop/src/test/java/forge/ai/simulation/GameSimulationTest.java` use `addCard(name, player)`, `addCardToZone(name, p, ZoneType.Hand)`, then simulate and inspect the resulting state. — [Card-Forge/forge tree](https://github.com/Card-Forge/forge/tree/master/forge-gui-desktop/src/test/java/forge/ai/simulation)
- A dedicated test harness `forge-gui-desktop/src/test/java/forge/gamesimulationtests/` includes `comprehensiverules/ComprehensiveRulesSection103.java` and `...104.java`, a `priority/` folder (`CastDuringResolutionPriorityTest`, `CopyOrderOnStackTest`, `StateBasedActionCastPriorityTest`, `TurnBasedActionCastPriorityTest`, `ManaAbilityCastPriorityTest`, and others), `ReplacementHandlerTest`, and a builder DSL (`GameStateSpecificationBuilder`, `PlayerSpecificationBuilder`, `CardSpecificationBuilder`, `CastSpellFromHandAction`, `ActivateAbilityAction`, `DeclareAttackersAction`, `DeclareBlockersAction`, `AssertAction`). — [gamesimulationtests](https://github.com/Card-Forge/forge/tree/master/forge-gui-desktop/src/test/java/forge/gamesimulationtests)
- Headless CLI: `SimulateMatch` prints "Syntax: forge.exe sim -d <deck1[.dck]> ... <deckX[.dck]> -D [D] -n [N] -m [M] -t [T] -p [P] -f [F] -s [S] -a [A] -mc [on|off] -q". This is AI-vs-AI deck simulation, not scenario setup. — [SimulateMatch.java](https://github.com/Card-Forge/forge/blob/master/forge-gui-desktop/src/main/java/forge/view/SimulateMatch.java)

### Inferences
- Forge's `[state]` text format is the most LLM-friendly scenario language of any engine found. It is a flat key=value file with card names, so an LLM can write it reliably. However, it only sets up a state. Running a specific action sequence (cast Z targeting Y, then let it resolve) needs either the `gamesimulationtests` DSL (Java) or the `GameSimulator` API, and opponent decisions default to Forge's AI unless scripted.
- Forge's card scripts are declarative, so a wrong behaviour is usually a script or engine bug rather than a missing implementation. As with XMage, coverage is effectively complete for paper cards.

### Gaps
- Forge's README and wiki do not document the game-state format or the test DSL. Everything above comes from source files and old forum posts.
- No measured run times for Forge scenario simulation were found.
- I could not confirm a supported headless "load state file, apply actions, dump state" CLI. It would have to be built on `GameState` and `GameSimulator`.

## LLM-to-engine harnesses (mage-bench, MCP servers, others): interfaces and lessons

### Takeaway
mage-bench (Show HN, February 2026) is the only mature LLM-to-rules-engine harness found. It drives a near-stock XMage server through headless bridge clients exposing 8 MCP tools. Its main lessons: most "LLM blunders" were really harness bugs, models hallucinate card text unless Oracle text is injected, and the setup has notable nondeterminism and flakiness. It plays whole games; it does not set up judge scenarios. I found no Forge MCP server; the "forge-mcp" results are unrelated tools.

### Cited Findings
- mage-bench is a fork of XMage. The README states the "XMage server — upstream game engine, handles rules enforcement and game state. Unmodified from upstream". It cites "enforcement for 28,000+ unique cards", uses Java 21+, Maven and Python 3.11+, and has a "Sleepwalker" no-LLM MCP auto-player for testing. Repo had 70 stars and a last push of 2026-11-11. License field: NOASSERTION. — [GregorStocks/mage-bench README](https://github.com/GregorStocks/mage-bench)
- Architecture: each player is "a headless Java client (`BridgeCallbackHandler.java`) that connects to the XMage server using the standard client API". It exposes MCP over HTTP JSON-RPC at `127.0.0.1:{port}/mcp` with tools `pass_priority`, `get_action_choices`, `choose_action`, `get_game_state`, `get_game_log`, `get_oracle_text`, `send_chat_message`, `concede`. The bridge auto-taps lands, auto-passes (including loop detection at more than 25 interactions per turn), and filters unplayable actions. The server-side changes are only "around logging and error handling — not the actual game engine". — [mage-bench doc/architecture.md](https://github.com/GregorStocks/mage-bench/blob/main/doc/architecture.md)
- Orchestration timeouts: spectator ready 300 s, all players joined 600 s, LLM call 120 s. — [mage-bench doc/architecture.md](https://github.com/GregorStocks/mage-bench/blob/main/doc/architecture.md)
- The project spent significant effort on nondeterminism in its golden tests ("timing/order noise", "harness startup/ordering flakes"). — [golden-nondeterminism-investigation.md](https://github.com/GregorStocks/mage-bench/blob/main/doc/archive/golden-nondeterminism-investigation.md)
- Site stats: 214 games, 36 models, 5 formats. Season 2 Elo leaders: Claude Opus 4.6 1747, GPT-5.2 1737. Commander games last 41–58 turns. Blunder analysis is described as "best-effort and currently pretty unreliable". — [mage-bench.pages.dev/about](https://mage-bench.pages.dev/about), [docs/about](https://mage-bench.pages.dev/docs/about)
- From the Show HN thread (author GregorStocks): the author calls it buggy and says games cost about $1+ each. Early runs had models hallucinating card effects, so Oracle text is now injected. Most "interesting blunders" turned out to be harness bugs, and stack handling was "janky". Large MCP toolsets confuse models, so tool docs are kept short. XMage was chosen because it "has real rules enforcement". Commenter bhu8 proposed running XMage in parallel to simulate candidate actions and revert state. Commenter spullara said an LLM-as-judge in his mtgeval "is wrong a lot of the time". — [HN item 47049227 (mirror)](https://hn.svelte.dev/item/47049227)
- The "Forge MCP" search hits are an unrelated project-scaffolding tool. The MTG MCP servers found (j4th/mtg-mcp-server, ryan-rushton/mtg-mcp-server) do card search and deck help, not rules simulation. — [mtg-mcp-server (PyPI)](https://pypi.org/project/mtg-mcp-server), [forge-mcp (unrelated)](https://lobehub.com/en/mcp/believemanasseh-forge-mcp)
- "MageBench" (arXiv 2412.04531) is an unrelated multimodal-agent benchmark. — [arXiv 2412.04531](https://arxiv.org/pdf/2412.04531)
- Commander Bench is a sibling site. — [commander-bench.pages.dev](https://commander-bench.pages.dev/about)

### Inferences
- mage-bench's bridge shows that XMage can be driven headlessly from Python. But its interface is the game-client protocol (priority and choices in a full game started from decks), not "inject this board state". For a judge oracle, the JUnit test-player route, or XMage's local "test mode" or cheat commands, is more direct than mage-bench's MCP bridge.
- The harness-bug lesson applies directly: in an oracle setup, many wrong engine verdicts will come from scenario-translation or harness errors, not from the engine.

### Gaps
- I found no "ManaForge" project or other LLM-to-Forge harness, and no published "MTG Bench" separate from mage-bench and Commander Bench.
- Nobody was found using XMage or Forge specifically as a rules oracle for Q&A or judge answers. This appears to be unexplored.

## Known rules-correctness problems in XMage and Forge, and what they don't model

### Takeaway
Both engines are good on mainstream interactions. Both also carry long-lived open bugs in exactly the areas where Stack Sage is weakest: replacement effects, linked abilities, phasing, trigger removal, copies and control. XMage has 564 open bug-labeled issues. Neither engine models tournament policy or out-of-game actions, and "can I" or timing-permission questions only partly reduce to engine checks. I found no independent judge-run accuracy audit.

### Cited Findings
- XMage on 2026-11-16: 1,584 open issues, 564 labeled `bug`. Open issues with these words in the title: "copy" 48, "control" 24, "layer" 3, "replacement effect" 1, "state-based" 1. — [magefree/mage issues](https://github.com/magefree/mage/issues?q=is%3Aissue+is%3Aopen+label%3Abug)
- Open XMage `engine`-labeled issues (5) include: #14902 "Need to remove triggers from game state when removing an ability from a permanent" (2026-05-18); #13587 "Permanents with static battlefield replacement effects trigger during ETB" (2025-05-01); #12752 "Multiple copies of Linked Abilities incorrectly see each other" (2024-08-29); #12121 "Possible bugs with effects applying to phased out permanents" (2024-04-13); #10680 "Protection's prevention effect should be handled at the same time as other prevention/redirect" (2023-07-28). — [magefree/mage engine label](https://github.com/magefree/mage/issues?q=is%3Aissue+is%3Aopen+label%3Aengine)
- Forge on 2026-11-16: 493 open issues. Open issues with these words in the title: "trigger" 17, "copy" 10, "replacement" 6, "layer" 5. — [Card-Forge/forge issues](https://github.com/Card-Forge/forge/issues)
- Older anecdotal reports: Forge created 2 of each token instead of one of each with Ulamog, the Infinite Gyre; an XMage card "bugged for over 5 months" (2021); a 2020 note that the two engines are "completely separate" Java implementations of the same Comprehensive Rules. — [Slightly Magic: Xmage vs Forge](https://www.slightlymagic.net/forum/viewtopic.php?p=241191), [XMage bug reports](https://www.slightlymagic.net/forum/viewtopic.php?p=247174)
- A recent itch.io post describes a Forge rules-engine bug that crashed the game process. — [itch.io post](https://itch.io/post/17302669)
- XMage's own test file admits some response-timing scenarios "can't be implemented" in the test framework, and the bug "should be checked manually". — [AngelsTombTest.java](https://github.com/magefree/mage/blob/master/Mage.Tests/src/test/java/org/mage/test/cards/continuous/AngelsTombTest.java)

### Inferences
- The engines are a weak oracle precisely on the RulesGuru topics Stack Sage misses most: layers, replacement effects, copy and control. Engine output should therefore be treated as evidence, not ground truth. Running both XMage and Forge and acting only when they agree with each other, and the LLM disagrees, would reduce engine-bug risk, at roughly double the integration cost.
- Things the engines structurally can't answer or model well:
  - tournament policy (MTR/IPG)
  - out-of-game actions such as wishes, sideboard and conceding mid-effect, which are partial at best
  - hidden-information reasoning ("what can my opponent know")
  - shortcuts
  - questions about why a rule applies (the engine gives an outcome, not a CR citation)
  - illegal-action questions where the engine simply prevents the action rather than explaining it
  - hypotheticals with unspecified cards ("a creature with flying")
  - questions whose answer is "it depends on a choice", where the engine forces one branch unless every branch is enumerated

### Gaps
- No judge or L2+ commentary rating XMage or Forge accuracy was found. Reddit searches surfaced nothing usable.
- No per-topic bug rates exist. Open-issue title counts are a crude proxy.

## MTG Arena GRE and MTGO

### Takeaway
I found no public API or official accuracy statement for Arena's Game Rules Engine (GRE) or for MTGO. Arena's feedback forum shows ongoing user-reported rules bugs. Neither is usable as an oracle.

### Cited Findings
- Arena's public bug forum has a category for "incorrect rules interactions". User reports include +1/+1 and -1/-1 counters not annihilating, wrong trigger order (Manaform Hellkite with Elemental Expressionist), double strike persisting after equipment phased out, and ninjutsu issues. — [MTG Arena Bugs & Product Suggestions](https://feedback.wizards.com/forums/918667-mtg-arena-bugs-product-suggestions/category/352597-gameplay/filters/hot?page=275)
- A search for Wizards' developer articles on the GRE's internals returned nothing relevant. — (search; no source found)

### Inferences
- Arena and MTGO have no scenario-injection API, and their terms of service would forbid automation. They are out of scope.

### Gaps
- I could not retrieve the Wizards developer blog posts about how the GRE is built, so any claim about its architecture is unsourced here.

## Formal models, Turing completeness, DSL encodings, and card-text-to-code generation

### Takeaway
The game is provably non-computable in general (Churchill, Biderman and Herrick), so full automation is impossible in principle. In practice, though, RulesGuru questions are small, finite scenarios. I found no complete formal (Prolog/ASP/theorem-prover) encoding of the Comprehensive Rules, and no recent paper on LLMs generating Forge or XMage card code. Only a 2018 neural "ForgeScribe" attempt and an API-retrieval study on the XMage corpus turned up.

### Cited Findings
- "Magic: The Gathering is Turing Complete" (arXiv 1904.09828; FUN 2021) embeds a universal Turing machine in a two-player game so that "the first player is guaranteed to win the game if and only if the Turing machine halts", using tournament-legal decks and no hidden information. Determining the outcome is therefore non-computable. — [arXiv 1904.09828](https://arxiv.org/abs/1904.09828v1), [LIPIcs FUN 2021](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.FUN.2021.9), [MIT Technology Review](https://www.technologyreview.com/2019/05/07/135482/magic-the-gathering-is-officially-the-worlds-most-complex-game/)
- ForgeScribe (2018 forum project): a neural network trained on about 18,000 Forge-scripted cards to translate Oracle text into Forge script. Accuracy was not reported. — [Slightly Magic forum (ForgeScribe thread)](https://www.slightlymagic.net/forum/viewtopic.php?p=226283) (from a search summary; I did not fetch the page)
- A FLAIRS paper used the XMage corpus (card text mapped to Java) to predict which XMage API functions an implementation uses, and mentions prompting GPT-3 Codex. — [FLAIRS paper](https://journals.flvc.org/FLAIRS/article/download/133044/137860/246822)
- Small hobby engines and DSLs exist, such as "dovin" (Haskell) and "cardboard" (Python, with rules docs). Search surfaced them; I did not evaluate their coverage. — [dovin on Hackage](https://hackage.haskell.org/package/dovin-0.1.0.1/docs/src/Dovin.Actions.html), [cardboard docs](https://cardboard.readthedocs.io/en/latest/rules/spells_abilities_and_effects.html)
- A public agent trace titled "Identify and Fix Rust Engine Gaps vs Java" suggests someone is porting or re-implementing an MTG engine in Rust against the Java engines. Details are unverified. — [traces.com](https://actions.traces.com/v1/traces/19ef5b00-b82b-4ba1-82e8-66c29187ed13/download)

### Inferences
- Turing completeness doesn't block the oracle idea for judge questions, which are bounded. It does mean some loop and "infinite combo" questions need a step budget and a "did not terminate within N actions" result. That result should map to abstain or "LLM answer", not to a verdict.
- Generating card code with an LLM is unnecessary because both engines already implement nearly every card. The LLM only needs to write the scenario (a test or state file), which is a much easier and more checkable task.

### Gaps
- I found no Prolog, ASP or Lean formalization of a significant part of the Comprehensive Rules, and no academic paper on LLM-plus-rules-engine verification for MTG.

## What fraction of RulesGuru-style questions are representable as an engine scenario

### Takeaway
No published data exists. My own heuristic pass over the local RulesGuru snapshot (1,409 items) found that nearly all name concrete cards and players and ask about a concrete outcome. About 36% ask "what happens" or a quantity or state that an engine directly computes. About 45% are yes/no questions ("can/does/is…"), many of which reduce to a playability or state check. My honest estimate: 40–60% of questions could be translated into an executable scenario, and after translation errors and engine bugs, perhaps 25–40% would yield a trustworthy verdict.

### Cited Findings
- Local snapshot `evals/data/external/rulesguru_items.jsonl`, 1,409 items, classified by the form of the question's last sentence (regex heuristic, my own analysis):
  - yes/no ("can/could/is/does/will/must/may…"): 639 (45.4%)
  - "what happens": 272 (19.3%)
  - quantity or state (how much/many, life, P/T, mana, counters): 238 (16.9%)
  - other wh- questions: 131 (9.3%)
  - other: 129 (9.2%)
  - last sentence starting with "Can/Could": 311 (22.1%)
  - mentions of reveal, face-down, morph, manifest or top of library: 49 (3.5%)
  - multiplayer, Commander or "leaves the game": 46 (3.3%)
  - tournament-policy terms: 1 (0.1%)
  - complexity: 1,296 "Simple", 101 "Intermediate", 12 "Complicated"
  - level: 207 at 0, 565 at 1, 406 at 2, 162 at 3, 69 "Corner Case"
  - top tags: Triggered abilities 325, Zone-changes 277, Replacement effects 254, Resolving objects 230, Non-evergreen keywords 208, Casting spells 188, Continuous effects 154, Copy effects 101, Layers 70, State-based actions 77, Control-changing effects 65, Timing and priority 58
  — local file `/Users/professormyhre/stack-sage-app/evals/data/external/rulesguru_items.jsonl` (source questions from [RulesGuru](https://rulesguru.org/))
- Example item (rg-2): "Nathanael controls a Kruphix, God of Horizons and has 3 red mana and 2 colorless mana in their mana pool. Ashley casts a Drain Power, targeting Nathanael. After it resolves, what mana does each player have…". This maps directly onto `addCard` + mana-pool setup + `castSpell(…target)` + `assertManaPool`/`checkManaPool`. — same local file
- XMage provides `checkPlayableAbility` (is an ability or spell castable right now) and `checkStackObject`/`checkStackSize`, which partly cover "can X do Y now" and stack-order questions. — [CardTestPlayerAPIImpl.java](https://github.com/magefree/mage/blob/master/Mage.Tests/src/test/java/org/mage/test/serverside/base/impl/CardTestPlayerAPIImpl.java)
- Stack Sage's own bench shows accuracy falling from 78.3% at level 0 to 46.4% on corner cases. The weakest topics are layers, state-based actions and replacement effects. — commit `f2ed06b` message, `/Users/professormyhre/stack-sage-app` git log

### Inferences
- **Representable (roughly 50–65%):** "what happens", quantity/state, and many yes/no questions about outcomes ("does X die?", "does the trigger happen?"). Most "Simple" RulesGuru items fall here, since they use named cards and an explicit sequence.
- **Hard to represent (roughly 35–50%):**
  - "Can X…" legality questions where the engine just refuses the action, so you learn *no* but not why, and engines sometimes wrongly allow or forbid.
  - Questions turning on player choices that RulesGuru leaves open ("what are Natasha's options?").
  - Hidden information and library order (about 3.5%).
  - Multiplayer leave-the-game cases (about 3.3%), which are supported but higher-risk.
  - Explanation-only questions ("why…", "which rule…").
  - Unspecified tokens or copies, or "a creature with…".
  - Corner cases in exactly the buggy areas (copy, control, layers, phasing).
- **Expected pipeline yield.** Assume a ~70% scenario-compile-and-faithful rate on representable questions (an assumption; no data) and ~90–95% engine correctness on those. Then about 30–40% of all questions get a verdict that is about 85–90% trustworthy. Since Stack Sage already gets about 68% right, the gain comes from the disagreement cases. If the engine verdict is used only to trigger re-examination or abstention when it disagrees with the LLM, rather than to override it, a realistic gain is a few points (perhaps +3 to +8). That alone won't reach 90%, but it could make abstention much better targeted. This estimate is speculative and should be measured on a 50–100 question pilot.

### Gaps
- No external study measures the fraction of judge questions expressible as engine scenarios. The classification above is a regex heuristic, not a hand-labeled sample.
- The scenario-translation success rate for LLM-written XMage tests or Forge state files is unmeasured. It is the key unknown.

## Effort estimate and failure modes for a minimal integration

### Takeaway
A minimal XMage-based prototype is a few weeks of student effort, mostly Java and build plumbing plus a translation prompt. It costs no API money beyond one extra LLM call per question, and it runs locally. The main risks are silent scenario-translation errors, engine bugs in exactly the hard topics, and choice/priority scripting that the test framework can't express.

### Cited Findings
- Toolchain requirements as evidenced by mage-bench: Java 21+ and Maven for XMage. — [mage-bench README](https://github.com/GregorStocks/mage-bench)
- The XMage test API already covers zones, casting with targets, abilities, combat, modal and X choices, coin and die results, mid-game checks, and state dumps (`getGameView`, `show*`). — [CardTestPlayerAPIImpl.java](https://github.com/magefree/mage/blob/master/Mage.Tests/src/test/java/org/mage/test/serverside/base/impl/CardTestPlayerAPIImpl.java)
- Harness bugs dominated perceived LLM errors in the closest prior system. — [HN item 47049227 (mirror)](https://hn.svelte.dev/item/47049227)

### Inferences
- **Effort sketch** (my estimate, not sourced):
  - Days 1–3: clone and build XMage, run one existing test from the CLI, and time the cold start versus warm runs.
  - Week 1–2: write one generic test class that reads a JSON scenario (cards per zone and player, life, mana, ordered actions with turn/step, targets and choices, stop point). It interprets the JSON by calling `addCard`/`castSpell`/`setChoice`/…, then dumps final state to JSON. This avoids compiling Java per question. Wrap it in a small JVM HTTP service, or a subprocess, to amortize card-DB load.
  - Week 2–3: write a prompt that converts a RulesGuru question into that JSON, with Scryfall-verified card names (Stack Sage already resolves cards). Feed the engine state diff back to the judge model as extra evidence.
  - Week 3–4: run the pilot on about 100 held-out RulesGuru items, and hand-check translation fidelity and engine correctness separately.
- Forge alternative: write a `[state]` file (easier for an LLM) and drive actions through `GameSimulator` or the `gamesimulationtests` DSL. That needs similar Java work, and the GPL applies.
- **Failure modes to design for:**
  1. Unfaithful translation: wrong controller or owner, wrong step, a missing implicit card (lands for mana, a creature to target), or wrong choice. Mitigate by having the LLM read the engine log back and confirm it matches the question.
  2. Engine illegality: the scripted action is silently not performed because it was illegal or unpayable. Detect this with `assertActionsMustBeEmpty`/`assertActionsCount`, and surface "action not taken" as a "can't" signal.
  3. AI or default choices substituted for unspecified ones. Use strict choice mode so a missing choice fails rather than defaulting.
  4. Engine bugs in copy, control, layers or phasing (see open issues).
  5. Loops and non-termination. Use a step and time budget.
  6. Translating an outcome back into a natural-language verdict that matches the question's framing.
- **Decision rule suggestion:** use the engine only as a disagreement detector. When the LLM's predicted end state (also asked for as JSON) disagrees with the engine's, re-ask the LLM with the engine log, or abstain. Don't let the engine override when translation confidence is low.

### Gaps
- No timing data. Strict choice mode: XMage's `TestPlayer` has `public void setChooseStrictMode(boolean enable)` (line 4650 of [TestPlayer.java](https://github.com/magefree/mage/blob/master/Mage.Tests/src/test/java/org/mage/test/player/TestPlayer.java)). The exact wrapper name on the test base classes (often written `setStrictChooseMode(true)` in tests) was not confirmed in `CardTestPlayerAPIImpl.java`.
- No prior work measuring LLM accuracy at writing XMage tests or Forge state files.
