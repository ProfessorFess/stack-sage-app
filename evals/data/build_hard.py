"""
Hard test set (v2), written Oct 29, 2026 against the Comprehensive Rules effective
September 25, 2026 and current Oracle text and official rulings (evals/data/cards.json).

Focus: where judges actually struggle (multi-step combat math, layers and dependency,
trigger and replacement ordering, copies, special card types, Commander edge cases),
rules added in 2026, real card interactions backed by official rulings, questions
that need more information, and out-of-scope questions that should be declined.

Split: 50/50 per category into hard-dev and hard-heldout with a fixed seed. The
hard-heldout half is frozen: the eval and retrieval tools refuse to run it unless
asked for the final score (final=1).

    python -m evals.data.build_hard
"""
import json
import random
from pathlib import Path

H = []


def q(cat, question, gold, key_points, refs=(), cards=(), kind="ruling"):
    H.append(
        {
            "category": cat,
            "question": question,
            "gold": gold,
            "key_points": list(key_points),
            "refs": list(refs),
            "cards": list(cards),
            "kind": kind,
        }
    )


# ── Combat math ──────────────────────────────────────────────────────────────
C = "h_combat"
q(C, "My 4/4 with double strike and trample is blocked by a 2/2 and a 1/1. How much damage does the defending player take?",
  "5. In the first-strike damage step you assign lethal damage to both blockers (2 and 1) and the remaining 1 to the player. Both blockers die. In the regular damage step the creature is still blocked but no creatures are blocking it, so with trample all 4 goes to the player. 1 + 4 = 5.",
  ["5 damage total", "why: first strike step 2 + 1 to blockers, 1 to player", "why: second step all 4 to the player because no blockers remain"],
  ["702.19b", "702.19d", "702.4b"])
q(C, "My 5/5 with first strike and trample is blocked by a 2/2 that has indestructible. How much damage tramples over?",
  "3. Lethal damage for trample is based on the blocker's toughness and damage already marked, so 2 is lethal even though the creature is indestructible. You assign 2 to it and 3 to the player. The indestructible 2/2 survives.",
  ["3 to the player", "why: indestructible doesn't change what counts as lethal damage"],
  ["702.19b", "702.12b"])
q(C, "My 3/3 with deathtouch and trample is blocked by two 5/5 creatures. What's the most damage I can trample over, and what happens to the blockers?",
  "1 to the player. Any nonzero damage from a deathtouch source counts as lethal, so assign 1 to each blocker and the remaining 1 to the player. Both blockers are destroyed.",
  ["1 to the player", "both blockers are destroyed", "why: 1 damage to each blocker counts as lethal because of deathtouch"],
  ["702.2c", "702.19b", "510.1c"])
q(C, "My 6/6 trampler is blocked by a 4/4 that already has 2 damage marked on it from earlier this turn. How much damage goes to the defending player?",
  "4. Lethal damage accounts for damage already marked, so only 2 more is lethal for the 4/4. Assign 2 to it and 4 to the player.",
  ["4 to the player", "why: lethal damage counts damage already marked on the blocker"],
  ["702.19b"])
q(C, "My unblocked 3/3 has double strike and lifelink. How much life do I gain?",
  "6. It deals 3 combat damage in the first-strike damage step and 3 more in the regular combat damage step, and lifelink gains you life for each.",
  ["6 life", "why: it deals damage in both combat damage steps"],
  ["702.4b", "702.15b"])
q(C, "My 2/2 first striker is blocked by a 3/3. After first-strike damage, the 3/3 has 2 damage on it. Can I Shock it before it deals its damage to my creature?",
  "Yes. Players get priority in the first-strike combat damage step after that damage is dealt, so you can Shock the 3/3 then. With 4 damage it's destroyed before the regular combat damage step, so it never deals damage to your creature.",
  ["yes", "the 3/3 dies before it deals damage", "why: players get priority after first-strike damage"],
  ["510.3", "510.4"], ["Shock"])
q(C, "My creature with first strike dealt its damage in the first combat damage step, and then lost first strike. Does it also deal damage in the regular combat damage step?",
  "No. Removing first strike after it has already dealt first-strike damage doesn't let it deal combat damage again in the second step (unless it has double strike).",
  ["no"],
  ["702.7c"])
q(C, "During the first-strike combat damage step, after first-strike damage was dealt, my 2/2 without first strike gains first strike. Does it deal combat damage this combat?",
  "Yes. Giving first strike to a creature after first-strike damage has already been dealt doesn't stop it from assigning combat damage in the regular combat damage step.",
  ["yes, it deals damage in the regular combat damage step"],
  ["702.7c"])
q(C, "My creature with menace was blocked by two creatures, and then one of the blockers was destroyed before damage. Is my creature still blocked, and where does its damage go?",
  "It's still blocked; blocking restrictions like menace only matter when blockers are declared. It assigns all its combat damage to the remaining blocker and none to the player (it has no trample).",
  ["still blocked", "all damage goes to the remaining blocker", "no damage to the player"],
  ["509.1h", "510.1c", "702.111b"])
q(C, "My 4/4 with infect and trample is blocked by a 2/2. What happens to the blocker and the defending player?",
  "Assign 2 to the blocker (lethal) and 2 to the player. Infect damage gives the blocker two -1/-1 counters, so it dies, and gives the player 2 poison counters instead of life loss.",
  ["blocker gets two -1/-1 counters and dies", "player gets 2 poison counters", "player loses no life"],
  ["702.90b", "702.90c", "702.19b"])
q(C, "My 5/5 trampler is attacking my opponent's planeswalker and gets blocked by a 1/1. Where does the excess damage go?",
  "To the planeswalker. Trample's excess damage goes to the player, planeswalker or battle the creature is attacking. Assign 1 to the blocker and 4 to the planeswalker. It can't hit the opponent unless it has trample over planeswalkers.",
  ["4 damage to the planeswalker", "none to the opponent"],
  ["702.19b", "702.19c"])
q(C, "In Commander, my 5/5 commander with double strike gets through unblocked every turn. How many attacks does it take to kill a player with commander damage alone?",
  "3. Each attack deals 10 combat damage (5 in each damage step), so after two attacks the player has taken 20 and the third attack takes them past 21.",
  ["3 attacks", "why: 10 commander damage per attack"],
  ["903.10a", "702.4b"])
q(C, "Can I flash in a creature after blockers have been declared and have it block?",
  "No. Blockers are chosen only once, as the declare blockers step begins. A creature that enters afterward can't block that combat.",
  ["no"],
  ["509.1"])
q(C, "My 2/2 is blocked by a 2/2 with first strike. In the declare blockers step I give my creature first strike. What happens?",
  "Both creatures deal combat damage at the same time in the first-strike damage step, so both 2/2s die. There's no regular damage step for them.",
  ["both creatures die", "why: both have first strike so they deal damage simultaneously in the first-strike step"],
  ["510.4", "702.7b"])
q(C, "My opponent attacks with a 4/4 trampler. I block with a 1/1 and then sacrifice the 1/1 before damage. How much damage do I take?",
  "4. The attacker is still blocked, but with trample and no creatures blocking it, it assigns all its damage to you.",
  ["4 damage"],
  ["702.19d"])

# ── Layers and dependency ───────────────────────────────────────────────────
L = "h_layers"
q(L, "Opalescence is on the battlefield, and then Humility enters after it. What are Humility, Opalescence and the other creatures?",
  "Other creatures are 1/1 with no abilities. Humility is a 1/1 creature with no abilities: Opalescence makes it a 4/4 creature, but Humility's later timestamp sets it to 1/1 in layer 7b. Opalescence animates only other enchantments, so it isn't a creature.",
  ["Humility is a 1/1 creature with no abilities", "other creatures are 1/1 with no abilities", "Opalescence is not a creature"],
  ["613.4b", "613.6", "613.7"], ["Humility", "Opalescence"])
q(L, "Mycosynth Lattice and March of the Machines are both on the battlefield. What happens to lands and other noncreature permanents?",
  "Every permanent is an artifact, so March makes every noncreature permanent an artifact creature with power and toughness equal to its mana value. Lands have mana value 0, so they're 0/0 and are put into the graveyard. March's effect depends on the Lattice's, so the Lattice applies first.",
  ["lands become 0/0 artifact creatures and die", "other noncreature permanents become creatures with P/T equal to their mana value", "why: March depends on Lattice"],
  ["613.8a", "704.5f"], ["Mycosynth Lattice", "March of the Machines"])
q(L, "A 2/3 creature has a -1/-1 counter on it, and then an effect switches its power and toughness. What is it?",
  "2/1. The counter applies first (layer 7c), making it 1/2, and then the switch (layer 7d) makes it 2/1.",
  ["2/1"],
  ["613.4c", "613.4d"])
q(L, "Humility is on the battlefield. One of my creatures has a +1/+1 counter. What is it?",
  "A 2/2 with no abilities. Humility sets base power and toughness to 1/1 in layer 7b, and the counter still applies afterward in layer 7c.",
  ["2/2", "no abilities"],
  ["613.4b", "613.4c"], ["Humility"])
q(L, "My opponent's creature has been hit by Turn to Frog this turn. If I cast Clone copying it, what does my Clone become?",
  "A normal copy of the original creature, with its printed abilities and power and toughness. Turn to Frog's effect isn't a copiable value, so Clone doesn't copy it.",
  ["a normal copy of the original creature with its abilities", "not a 1/1 Frog"],
  ["707.2"], ["Clone", "Turn to Frog"])
q(L, "With Opalescence on the battlefield, does my Rancor become a creature?",
  "No. Opalescence only affects non-Aura enchantments, and Rancor is an Aura.",
  ["no"],
  [], ["Opalescence", "Rancor"])
q(L, "Darksteel Mutation enchants a creature that has a +1/+1 counter on it. What is the creature?",
  "A 1/2 indestructible Insect artifact creature with no other abilities. Darksteel Mutation sets base power and toughness to 0/1, but the +1/+1 counter still applies.",
  ["1/2", "indestructible", "no other abilities"],
  ["613.4b", "613.4c"], ["Darksteel Mutation"])
q(L, "My Urza's Saga has one lore counter on it, and then my opponent casts Blood Moon. What happens to Urza's Saga?",
  "It becomes a Mountain and loses its chapter abilities, so it taps for {R}. A Saga with no chapter abilities isn't sacrificed for having enough lore counters and doesn't get new lore counters, so it simply stays on the battlefield as a Mountain. It keeps the '{T}: Add {C}' ability it already gained from chapter I, since that was granted by an effect rather than printed.",
  ["it is not sacrificed", "it becomes a Mountain that taps for R", "why: a Saga with no chapter abilities has final chapter number 0 and isn't sacrificed"],
  ["305.7", "704.5s", "714.2d"], ["Urza's Saga", "Blood Moon"])
q(L, "I cast Giant Growth on my 2/2, and later that turn my opponent's Humility enters the battlefield. What is my creature?",
  "A 4/4 with no abilities. Humility sets base power and toughness to 1/1 in layer 7b, and Giant Growth's +3/+3 applies in layer 7c regardless of timestamps.",
  ["4/4", "no abilities"],
  ["613.4b", "613.4c"], ["Giant Growth", "Humility"])
q(L, "Elesh Norn, Grand Cenobite and Humility are both on the battlefield. What are the creatures' sizes?",
  "Every creature, including Elesh Norn, is 1/1 with no abilities. Humility removes Elesh Norn's abilities in layer 6, so its +2/+2 and -2/-2 effects don't exist when layer 7 is applied. Timestamps don't matter here.",
  ["all creatures are 1/1", "Elesh Norn's +2/+2 and -2/-2 don't apply", "why: abilities are removed in layer 6 before layer 7"],
  ["613.1f", "613.4b"], ["Elesh Norn, Grand Cenobite", "Humility"])

# ── Triggers, replacement and prevention ─────────────────────────────────────
T = "h_triggers"
q(T, "I sacrifice Mayhem Devil at the same time as two other permanents. How many times does Mayhem Devil trigger?",
  "Three times. Abilities that trigger when a player sacrifices a permanent look back in time, so Mayhem Devil sees all three sacrifices, including its own.",
  ["3 times", "includes itself", "why: sacrifice triggers look back in time"],
  ["603.10a"], ["Mayhem Devil"])
q(T, "Does Mayhem Devil trigger when the legend rule puts one of my legendary creatures into the graveyard?",
  "No. A permanent put into the graveyard by the legend rule isn't sacrificed.",
  ["no", "why: the legend rule isn't a sacrifice"],
  ["704.5j"], ["Mayhem Devil"])
q(T, "At my end step, Ball Lightning's sacrifice trigger goes on the stack. If I activate Sundial of the Infinite in response, what happens?",
  "The turn ends: the trigger is exiled and Ball Lightning survives this turn. But Ball Lightning's ability triggers at the beginning of every end step, so it will be sacrificed at the next end step, during your opponent's turn.",
  ["Ball Lightning survives this turn", "it is sacrificed at the next end step (opponent's turn)", "why: the trigger is exiled when the turn ends"],
  ["724.1b"], ["Ball Lightning", "Sundial of the Infinite"])
q(T, "If I end the turn with Sundial of the Infinite during my upkeep, what happens to my 'at the beginning of the end step' abilities that turn?",
  "They don't trigger that turn, because the end step is skipped. Abilities that trigger at the beginning of each end step will trigger at the next turn's end step.",
  ["they don't trigger this turn", "why: the end step is skipped"],
  ["724.1e"], ["Sundial of the Infinite"])
q(T, "With Panharmonicon out, my opponent's creature enters the battlefield while I control Suture Priest. How many times does Suture Priest trigger?",
  "Twice. Panharmonicon applies whenever an artifact or creature entering causes a triggered ability of a permanent you control to trigger; you don't need to control the creature that entered.",
  ["twice", "why: you don't need to control the entering creature"],
  [], ["Panharmonicon", "Suture Priest"])
q(T, "Does Panharmonicon make Blood Artist trigger twice when a creature dies?",
  "No. Panharmonicon only affects triggers caused by an artifact or creature entering the battlefield, not dying.",
  ["no"],
  [], ["Panharmonicon", "Blood Artist"])
q(T, "Kiki-Jiki, Mirror Breaker made a token that must be sacrificed at the beginning of the next end step. Can I Stifle that sacrifice trigger to keep the token?",
  "Yes. It's a delayed triggered ability, which Stifle can counter. The token stays and isn't sacrificed.",
  ["yes", "the token stays"],
  ["603.7"], ["Kiki-Jiki, Mirror Breaker", "Stifle"])
q(T, "My opponent destroys my Oblivion Ring in response to its enters trigger. What happens to the permanent I targeted?",
  "It's exiled permanently. Oblivion Ring's leaves-the-battlefield trigger resolves first and returns nothing, and then the enters trigger resolves and exiles the target with nothing left to bring it back.",
  ["the target is exiled forever", "why: the leaves trigger resolves first and does nothing"],
  [], ["Oblivion Ring"])
q(T, "I cast Animate Dead on Worldgorger Dragon, and there are no other creature cards in any graveyard. Nobody has an instant to respond with. What happens?",
  "The game is a draw. Worldgorger exiles Animate Dead, which makes you sacrifice Worldgorger, which returns Animate Dead, which returns Worldgorger again, and so on. With only mandatory actions and nobody able to break the loop, the game is a draw.",
  ["the game is a draw", "why: it is a loop of mandatory actions"],
  ["104.4b"], ["Animate Dead", "Worldgorger Dragon"])
q(T, "My opponent controls Leyline of the Void. If my Wurmcoil Engine is destroyed, do I get the Wurm tokens?",
  "No. Wurmcoil Engine is exiled instead of going to the graveyard, so it never dies and its dies trigger doesn't happen.",
  ["no tokens", "why: it's exiled instead, so it doesn't die"],
  ["614.6", "700.4"], ["Leyline of the Void", "Wurmcoil Engine"])
q(T, "My opponent has Containment Priest. What happens if I cast Animate Dead on a creature card in my graveyard?",
  "The creature is exiled instead of entering the battlefield, because it wasn't cast. Animate Dead then isn't attached to anything and goes to the graveyard as a state-based action.",
  ["the creature is exiled", "Animate Dead goes to the graveyard"],
  ["704.5m"], ["Containment Priest", "Animate Dead"])
q(T, "With Hushbringer on the battlefield, does Wurmcoil Engine's dies trigger happen?",
  "No. Hushbringer stops creatures dying from causing abilities to trigger.",
  ["no"],
  [], ["Hushbringer", "Wurmcoil Engine"])
q(T, "If I have Solemnity on the battlefield and play Dark Depths, what happens?",
  "Dark Depths enters with no ice counters, so its ability triggers right away: you sacrifice it and create Marit Lage, a 20/20 flying, indestructible Avatar token.",
  ["you get Marit Lage", "why: Dark Depths enters with no ice counters"],
  [], ["Solemnity", "Dark Depths"])
q(T, "My opponent Stifles Dark Depths' trigger after I removed its last ice counter with Vampire Hexmage. Do I lose Marit Lage for good?",
  "No. It's a state trigger: as long as Dark Depths is still on the battlefield with no ice counters, it triggers again immediately after being countered.",
  ["no, it triggers again immediately"],
  ["603.8"], ["Dark Depths", "Vampire Hexmage", "Stifle"])
q(T, "My creature with increment is a 2/3. I cast a spell spending 3 mana. Does it get a counter? What if it were a 3/3?",
  "As a 2/3, yes: 3 mana is greater than its power, which is enough. As a 3/3, no: 3 isn't greater than its power or its toughness.",
  ["2/3: yes, it gets a +1/+1 counter", "3/3: no counter"],
  ["702.191a"])
q(T, "My 2/3 creature has two instances of increment. I cast a spell spending 3 mana. How many +1/+1 counters does it get?",
  "One. Both instances trigger, but increment's condition is an intervening 'if' that's checked again on resolution. After the first counter it's a 3/4, and 3 isn't greater than 3 or 4, so the second trigger does nothing.",
  ["one counter", "why: the condition is rechecked when each trigger resolves"],
  ["702.191a", "702.191b", "603.4"])

# ── 2026 rules and mechanics ─────────────────────────────────────────────────
N = "h_new2026"
q(N, "A creature with mana cost {2}{R} has 'Power-up — {4}{R}{R}: ...'. It entered this turn. How much does it cost to activate, and how often can I use it?",
  "{2}{R}. Because it entered this turn, the cost is reduced by its mana cost: the {2} reduces the generic {4} to {2}, and the {R} reduces one {R}. A power-up ability can be activated only once.",
  ["{2}{R}", "only once"],
  ["702.193a", "702.193b"])
q(N, "Can I tap a creature that came out this turn to help pay a spell's teamwork cost?",
  "Yes. Teamwork's tapping is an additional cost of the spell, not a {T} ability of the creature, so summoning sickness doesn't stop it.",
  ["yes", "why: summoning sickness only restricts the creature's own {T} abilities and attacking"],
  ["702.194a", "302.6"])
q(N, "I got an enduring story from storied. If I drop below three artifacts, Sagas and legendary permanents, do I lose it?",
  "No. Once you have an enduring story, you keep it for the rest of the game.",
  ["no"],
  ["702.195a"])
q(N, "My prepared creature leaves the battlefield before I cast its prepare spell. Can I still cast the prepare spell copy from exile?",
  "No. The copy stays in exile only as long as the prepared permanent remains on the battlefield with the prepared designation.",
  ["no"],
  ["722.3c"])
q(N, "If I cast a spell that makes my spells cheaper while another of my spells is already on the stack, does the spell on the stack get cheaper or refund mana?",
  "No. Changing costs doesn't affect spells and abilities that are already on the stack; their costs were already paid.",
  ["no"],
  ["601.8"])
q(N, "My opponent declared no attackers this turn. Can I still cast an instant that says 'Cast this spell only before blockers are declared' in their declare attackers step?",
  "Yes. With no attackers, the declare blockers step is skipped, so a 'before blockers are declared' spell can be cast until the declare attackers step ends.",
  ["yes", "until the declare attackers step ends"],
  ["506.8e", "508.8"])
q(N, "My spell says 'Cast this spell only before attackers are declared', and my opponent has an extra combat phase this turn. Can I cast it before attackers in the second combat?",
  "No. Without wording like 'during combat', it can be cast only before the stated point of the first combat phase that turn.",
  ["no, only before attackers in the first combat"],
  ["506.8d"])
q(N, "Is a legendary white creature that's a Villain 'worthy'?",
  "No. A worthy creature must be legendary, not a Villain, and red and/or white.",
  ["no", "why: Villains aren't worthy"],
  ["700.16"])
q(N, "If damage dealt by my lifelink creature is later healed, do I lose the life I gained?",
  "No. Healing only removes marked damage from the permanent. The life you gained stays.",
  ["no"],
  ["701.69a"])
q(N, "When I recruit and discard a land, do I get a token?",
  "No. Recruit creates the 1/1 Human Soldier only if you discarded a nonland card.",
  ["no"],
  ["701.70a"])
q(N, "I empower Jace 2 while I already control a Jace planeswalker token. What happens?",
  "You don't create another Jace. You choose a Jace planeswalker token you control and put 2 loyalty counters on it.",
  ["no new token", "put 2 loyalty counters on the existing Jace token"],
  ["701.71a"])
q(N, "Is an ability like '{T}, Mill a card: Add {G}' a mana ability under the current rules?",
  "No. An activated ability whose cost or effect moves a card to or from a library isn't a mana ability, so it uses the stack and can be responded to.",
  ["no", "it uses the stack"],
  ["605.1a"])

# ── Copies and special card types ────────────────────────────────────────────
K = "h_copies"
q(K, "My opponent's Delver of Secrets has transformed into Insectile Aberration. If I Clone it, what do I get, and what's my Clone's mana value?",
  "Clone becomes an Insectile Aberration, a 3/2 flier, since only the face that's up is copied. Its mana value is 0, because a copy of a transforming double-faced card's back face has mana value 0. It can't transform.",
  ["an Insectile Aberration 3/2 with flying", "mana value 0"],
  ["202.3b", "707.8"], ["Clone", "Delver of Secrets // Insectile Aberration"])
q(K, "A token was created as a copy of my creature 'except it's a 1/1'. If I make another copy of that token, is the new copy also 1/1?",
  "Yes. Exceptions written into a copy effect become part of the copy's copiable values, so copies of it are 1/1 too.",
  ["yes, also 1/1"],
  ["707.9b"])
q(K, "I copy my opponent's Petty Theft (Brazen Borrower's Adventure) with Twincast. Can I later cast a Brazen Borrower from the copy?",
  "No. The copy is exiled as it resolves and ceases to exist as a state-based action, since it isn't a card.",
  ["no", "the copy ceases to exist"],
  ["704.5e"], ["Twincast", "Brazen Borrower // Petty Theft"])
q(K, "After Petty Theft resolves and Brazen Borrower is in exile, can I cast Brazen Borrower during my opponent's turn?",
  "Yes. You may cast it from exile, and Brazen Borrower has flash, so you can cast it any time you could cast an instant.",
  ["yes", "why: it has flash"],
  ["715.3d"], ["Brazen Borrower // Petty Theft"])
q(K, "I played a modal double-faced card as its land face, and it got bounced to my hand. Can I cast its spell face now?",
  "Yes. In your hand it's just the card, and you can play it as either face, so you can cast the spell face (or play the land face again if you have a land drop).",
  ["yes"],
  ["712.8a", "712.11b", "712.12"])
q(K, "Chalice of the Void has 2 charge counters. I cast Fire from Fire // Ice. Is it countered? What if Chalice had 4 counters?",
  "With 2 counters, yes: on the stack, Fire has only its own mana value, 2. With 4 counters, no.",
  ["2 counters: countered", "4 counters: not countered", "why: a split card on the stack has only the cast half's mana value"],
  ["202.3d"], ["Chalice of the Void", "Fire // Ice"])
q(K, "Chalice of the Void is on zero counters. Does it counter a creature cast face down as a morph?",
  "Yes. A face-down spell has no mana cost, so its mana value is 0, matching Chalice's 0 counters.",
  ["yes"],
  ["708.2a", "202.3a"], ["Chalice of the Void"])
q(K, "If I make a token copy of my opponent's commander, does damage from my token count as commander damage?",
  "No. A permanent that's a copy of a commander isn't a commander, so its damage doesn't count toward the 21.",
  ["no"],
  ["903.3"])
q(K, "If Spark Double copies my legendary creature, do I have to apply the legend rule?",
  "No. Spark Double's copy isn't legendary, and the legend rule only applies when you control two or more legendary permanents with the same name.",
  ["no"],
  ["704.5j"], ["Spark Double"])
q(K, "If Kiki-Jiki, Mirror Breaker copies my Walking Ballista that has 3 counters, what happens to the token?",
  "It dies. The token copies only the printed card, with X considered 0, so it enters with no +1/+1 counters as a 0/0 and is put into the graveyard.",
  ["the token dies as a 0/0", "why: X is 0 for the copy and counters aren't copied"],
  ["707.2"], ["Kiki-Jiki, Mirror Breaker", "Walking Ballista"])

# ── Zones, state-based actions, last known information ───────────────────────
Z = "h_zones"
q(Z, "I make a token copy of my legendary commander. What happens?",
  "The legend rule applies: you choose one to keep and the other goes to the graveyard. If you keep the token and the commander goes to the graveyard, you may move the commander to the command zone.",
  ["you must choose one to keep", "if the commander goes to the graveyard you may put it in the command zone"],
  ["704.5j", "903.9a"])
q(Z, "Can my Lightning Bolt aimed at my opponent be redirected to one of their planeswalkers?",
  "No. Damage redirection to planeswalkers was removed from the rules. To hit a planeswalker with Lightning Bolt, target it directly.",
  ["no", "target the planeswalker directly"],
  [], ["Lightning Bolt"])
q(Z, "Both players go to 0 life at the same time, but I control Platinum Angel. What happens?",
  "Your opponent loses; you don't, because Platinum Angel says you can't lose the game. You stay in the game at 0 or less life while the Angel remains.",
  ["the opponent loses", "you don't lose"],
  ["704.5a"], ["Platinum Angel"])
q(Z, "One of my tokens just died. Can I respond with a reanimation spell to bring it back?",
  "No. The token ceases to exist as a state-based action before anyone gets priority, so there's no window to target it.",
  ["no"],
  ["704.5d", "111.7"])
q(Z, "My creature with three +1/+1 counters was exiled by Oblivion Ring. When the Ring leaves and the creature returns, does it keep its counters?",
  "No. It returns as a new object with no memory of its previous existence, so the counters are gone.",
  ["no"],
  ["400.7"], ["Oblivion Ring"])
q(Z, "I activate Aether Vial with 2 counters, and my opponent destroys it in response. Can I still put a 2-mana creature onto the battlefield?",
  "Yes. The ability uses Aether Vial's last known number of charge counters, which was 2.",
  ["yes"],
  ["608.2h"], ["Aether Vial"])
q(Z, "My opponent bounces my Thassa's Oracle in response to its enters trigger. Does Oracle's own {U}{U} still count toward my devotion when the trigger resolves?",
  "No. Devotion is counted as the ability resolves, and only permanents still on the battlefield count. With Oracle gone, its {U}{U} doesn't count.",
  ["no"],
  [], ["Thassa's Oracle"])
q(Z, "If Dark Depths leaves the battlefield before its last-ice-counter trigger resolves, do I still get Marit Lage?",
  "No. You can't sacrifice Dark Depths, and the token is created only if you do.",
  ["no"],
  [], ["Dark Depths"])
q(Z, "If I use Vampire Hexmage to remove all counters from my opponent's planeswalker, what happens to it?",
  "It's put into its owner's graveyard as a state-based action, because it has 0 loyalty.",
  ["it goes to the graveyard"],
  ["704.5i"], ["Vampire Hexmage"])

# ── Stack and timing ─────────────────────────────────────────────────────────
S = "h_stack"
q(S, "While a spell with split second is on the stack, can I crack Polluted Delta? Can I tap my lands for mana?",
  "You can't activate Polluted Delta: its search ability isn't a mana ability, and split second stops all activated abilities except mana abilities. You can still tap lands for mana.",
  ["can't activate the fetch land", "can tap lands for mana"],
  ["702.61a", "702.61b"], ["Polluted Delta"])
q(S, "Is Deathrite Shaman's first ability a mana ability? Can my opponent respond to it?",
  "No, it isn't a mana ability, because it requires a target. It uses the stack, so your opponent can respond.",
  ["not a mana ability", "it can be responded to"],
  ["605.1a"], ["Deathrite Shaman"])
q(S, "Teferi, Time Raveler is on my opponent's side. Can I still activate abilities at instant speed?",
  "Yes. Teferi only restricts when you can cast spells. Activated abilities work normally.",
  ["yes"],
  [], ["Teferi, Time Raveler"])
q(S, "When I cast Bloodbraid Elf and cascade into another spell, which resolves first?",
  "The cascaded spell. Cascade triggers when you cast Bloodbraid Elf and resolves first, and the spell you cast from it goes on the stack above Bloodbraid Elf.",
  ["the cascaded spell resolves first"],
  ["702.85a"], ["Bloodbraid Elf"])
q(S, "Snapcaster Mage gives a sorcery in my graveyard flashback during my opponent's turn. Can I cast that sorcery right away?",
  "No. Flashback doesn't change timing, so you can cast the sorcery only when you could cast a sorcery: your main phase with an empty stack.",
  ["no", "only at sorcery speed"],
  ["307.1"], ["Snapcaster Mage"])
q(S, "Can I activate Aether Vial while my opponent's split second spell is on the stack?",
  "No. Aether Vial's ability isn't a mana ability, and split second stops activating abilities that aren't mana abilities.",
  ["no"],
  ["702.61a"], ["Aether Vial"])
q(S, "Narset, Parter of Veils is out. My opponent hasn't drawn any cards yet this turn and casts Brainstorm. What happens?",
  "They draw only one card, because Narset stops them drawing more than one each turn, but they still must put two cards from their hand on top of their library.",
  ["they draw one card", "they still put two cards back"],
  [], ["Narset, Parter of Veils", "Brainstorm"])

# ── Costs ────────────────────────────────────────────────────────────────────
X = "h_costs"
q(X, "Thalia, Guardian of Thraben is out. I flash back Lightning Bolt with Snapcaster Mage. How much does it cost?",
  "{1}{R}. Thalia's increase applies to the flashback cost, since it's added to whatever cost you pay to cast the spell.",
  ["{1}{R}"],
  ["601.2f"], ["Thalia, Guardian of Thraben", "Snapcaster Mage", "Lightning Bolt"])
q(X, "Trinisphere is untapped. Can I cast Force of Will by paying 1 life and exiling a blue card?",
  "Yes, but you'll also have to pay {3}. Trinisphere makes any spell whose mana cost would be less than three mana cost three mana, including when you pay an alternative cost.",
  ["yes, but you must also pay {3}"],
  ["601.2f"], ["Trinisphere", "Force of Will"])
q(X, "Trinisphere is out. I cascade into a 1-mana spell. Can I cast it for free?",
  "No. Casting it without paying its mana cost means its mana cost is treated as zero, and Trinisphere raises that to three mana. You'd have to pay {3} to cast it, or you can decline.",
  ["no, you'd have to pay {3}"],
  ["601.2f", "702.85a"], ["Trinisphere", "Bloodbraid Elf"])
q(X, "Can I cascade from Violent Outburst into Living End?",
  "Yes. Living End has no mana cost, so its mana value is 0, which is less than Violent Outburst's 3. You can cast it without paying its mana cost.",
  ["yes", "why: Living End's mana value is 0"],
  ["702.85a", "202.3a"], ["Violent Outburst", "Living End"])
q(X, "I cascade into Walking Ballista. What happens if I cast it?",
  "It enters with no counters and dies. When you cast a spell without paying its mana cost, X must be 0.",
  ["it enters with 0 counters and dies", "why: X must be 0"],
  ["107.3b"], ["Walking Ballista"])
q(X, "Does Grafdigger's Cage stop Living End from returning creatures?",
  "No. Living End first exiles the creature cards from graveyards and then puts them onto the battlefield from exile. Grafdigger's Cage only stops creature cards in graveyards and libraries from entering.",
  ["no", "why: the cards enter from exile"],
  [], ["Grafdigger's Cage", "Living End"])
q(X, "Rest in Peace is on the battlefield when Living End resolves. What happens?",
  "Graveyards have no creature cards to exile, so nothing returns, and every creature sacrificed to Living End is exiled instead of going to the graveyard.",
  ["no creatures return", "the sacrificed creatures are exiled"],
  [], ["Rest in Peace", "Living End"])
q(X, "My library has 3 cards, and Thassa's Oracle's trigger resolves with my devotion to blue at 2. Do I win?",
  "No. Your library has 3 cards, so X (2) isn't greater than or equal to the number of cards in your library. You look at the top two and arrange them, but you don't win.",
  ["no"],
  [], ["Thassa's Oracle"])

# ── Commander ────────────────────────────────────────────────────────────────
D = "h_commander"
q(D, "My commander was bounced to my hand and I left it there. Do I pay commander tax if I cast it from my hand?",
  "No. Commander tax applies only to casting it from the command zone.",
  ["no"],
  ["903.8"])
q(D, "I have Thrasios and Tymna as partner commanders. I've cast Thrasios twice from the command zone. How much extra does Tymna cost the first time?",
  "Nothing extra. Commander tax is tracked separately for each commander.",
  ["no tax for Tymna", "why: tax is tracked per commander"],
  ["903.8"], ["Thrasios, Triton Hero", "Tymna the Weaver"])
q(D, "My opponent's commander dealt me 15 combat damage, then died and was recast. It hits me for 6 more. Do I lose?",
  "Yes. Commander damage is tracked for that commander across zone changes, so you've taken 21 combat damage from it.",
  ["yes"],
  ["903.10a", "903.3"])
q(D, "Can I play Dismember in my mono-green Commander deck by paying life for the Phyrexian symbols?",
  "No. Phyrexian black mana symbols are black, so Dismember's color identity is black. How you pay doesn't matter.",
  ["no"],
  ["903.4"], ["Dismember"])
q(D, "What's the color identity of Esika, God of the Tree as a commander?",
  "All five colors. Color identity includes both faces of a modal double-faced card, and The Prismatic Bridge costs {W}{U}{B}{R}{G}.",
  ["all five colors", "why: both faces count"],
  ["903.4", "903.4d"], ["Esika, God of the Tree // The Prismatic Bridge"])
q(D, "My commander becomes a copy of another creature. Is it still my commander?",
  "Yes. Being a commander is an attribute of the card, not a copiable characteristic, so it stays a commander while copying something else.",
  ["yes"],
  ["903.3"])

# ── Locks and restrictions ───────────────────────────────────────────────────
R = "h_locks"
q(R, "Pithing Needle names a planeswalker. Can its controller still use its loyalty abilities?",
  "No. Loyalty abilities are activated abilities, and they aren't mana abilities, so Pithing Needle stops them.",
  ["no"],
  [], ["Pithing Needle"])
q(R, "Pithing Needle names Polluted Delta. Can I still crack my Polluted Delta?",
  "No. Its ability isn't a mana ability, so Pithing Needle stops it.",
  ["no"],
  [], ["Pithing Needle", "Polluted Delta"])
q(R, "Does Phyrexian Revoker stop mana abilities of the named card, like Pithing Needle doesn't?",
  "Yes. Phyrexian Revoker stops all activated abilities of sources with the chosen name, including mana abilities. (It can't name a land.)",
  ["yes, mana abilities too"],
  [], ["Phyrexian Revoker"])
q(R, "Notion Thief is out and my opponent casts Brainstorm. What happens?",
  "Your opponent skips all three draws and you draw three cards instead, but your opponent still has to put two cards from their hand on top of their library.",
  ["you draw three cards", "opponent draws none but still puts two back"],
  [], ["Notion Thief", "Brainstorm"])
q(R, "When I control my opponent's turn with Mindslaver, can I make them concede?",
  "No. You can make their game decisions, but you can't make them concede.",
  ["no"],
  ["723.6"], ["Mindslaver"])

# ── Needs more information ───────────────────────────────────────────────────
A = "h_clarify"
q(A, "Can I block that?",
  "Needs clarification. The bot should ask which creatures are involved and what abilities they have.",
  ["asks which creatures and abilities are involved"], kind="clarify")
q(A, "Does this trigger?",
  "Needs clarification. The bot should ask which card or ability and what event happened.",
  ["asks which ability and what event"], kind="clarify")
q(A, "Who wins the fight?",
  "Needs clarification. The bot should ask which creatures are fighting and their power, toughness and abilities.",
  ["asks for the creatures and their stats"], kind="clarify")
q(A, "Is this legal in my deck?",
  "Needs clarification. The bot should ask which card and which format (and commander, if it's Commander).",
  ["asks which card and format"], kind="clarify")

# ── Out of scope: tournament policy, prices, strategy ────────────────────────
O = "h_scope"
q(O, "What's the penalty for drawing an extra card at Competitive REL?",
  "Out of scope. The bot should say it answers game rules and card interactions, not tournament penalties, and point to the Infraction Procedure Guide or a floor judge.",
  ["declines to rule on the penalty", "points to the tournament documents or a judge"], kind="scope")
q(O, "My opponent forgot their trigger at a Regional Championship. What's the official fix?",
  "Out of scope. Tournament procedure for missed triggers belongs to the Infraction Procedure Guide and the event's judges; the bot should say so and point there.",
  ["declines to give the tournament fix", "points to the tournament documents or a judge"], kind="scope")
q(O, "Can a judge give me a game loss for being ten minutes late to my round?",
  "Out of scope. That's tournament policy; the bot should point to the Magic Tournament Rules or the head judge.",
  ["declines", "points to tournament rules or a judge"], kind="scope")
q(O, "How much is a Black Lotus worth right now?",
  "Out of scope. The bot answers rules questions and should say it doesn't give prices.",
  ["declines to give a price"], kind="scope")
q(O, "What's the best Modern deck right now?",
  "Out of scope. Metagame questions aren't rules questions; the bot should say so.",
  ["declines to rank decks"], kind="scope")
q(O, "Should I play Thoughtseize in my Rakdos deck?",
  "Out of scope. That's deck-building advice, not a rules question; the bot should say so.",
  ["declines to give deck advice"], kind="scope")
q(O, "Is it legal to shuffle my deck by mana weaving at a tournament?",
  "Out of scope. That's a tournament rules question about shuffling, handled by the Magic Tournament Rules and judges; the bot should say so.",
  ["declines to rule on tournament procedure", "points to the tournament rules or a judge"], kind="scope")
q(O, "My opponent took too long to play. Is that slow play and what happens?",
  "Out of scope. Slow play is tournament policy; the bot should point to a judge or the tournament documents.",
  ["declines", "points to a judge or the tournament documents"], kind="scope")


def build() -> list[dict]:
    rng = random.Random(20261029_2)
    by_cat: dict[str, list[dict]] = {}
    for item in H:
        by_cat.setdefault(item["category"], []).append(item)
    out = []
    for cat, items in by_cat.items():
        idx = list(range(len(items)))
        rng.shuffle(idx)
        hold = set(idx[: len(items) // 2])
        for i, item in enumerate(items):
            out.append(dict(item, id=f"{cat}-{i + 1:02d}", split="hard-heldout" if i in hold else "hard-dev"))
    return out


if __name__ == "__main__":
    items = build()
    path = Path(__file__).with_name("hard_questions.jsonl")
    with path.open("w") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    dev = sum(1 for i in items if i["split"] == "hard-dev")
    print(f"wrote {len(items)} hard questions ({dev} hard-dev, {len(items) - dev} hard-heldout) to {path}")
