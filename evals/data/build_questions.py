"""
Source of truth for the Stack Sage judge eval set.

Each item is a rules or card-interaction question with a gold ruling written
from the Comprehensive Rules (effective Feb 27, 2026) and Oracle text, before
any tuning of the bot. `refs` are the CR rules that justify the gold answer
(used to help the grader, never required verbatim from the bot).

Run `python -m evals.data.build_questions` to regenerate questions.jsonl.
The dev / held-out split is assigned by a seeded shuffle within each category,
so every category is represented in both splits and the split never changes.
"""
import json
import random
from pathlib import Path

Q = []


def q(cat, question, gold, key_points, refs=(), cards=(), kind="ruling"):
    Q.append(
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


# ── Priority, the stack, timing ──────────────────────────────────────────────
S = "stack_timing"
q(S, "Can I cast a sorcery while my opponent's spell is on the stack?",
  "No. A sorcery can only be cast during your own main phase while the stack is empty.",
  ["no", "why: sorcery timing requires your main phase and an empty stack"], ["307.1", "117.1a"])
q(S, "Can I respond when my opponent taps a land for mana?",
  "No. Mana abilities don't use the stack, so they resolve immediately and can't be responded to.",
  ["no", "why: mana abilities don't use the stack"], ["605.3b"])
q(S, "Does anyone get priority during the untap step? Could I cast an instant there?",
  "No. No player receives priority during the untap step, so no instants can be cast then. Abilities that trigger there wait until the upkeep.",
  ["no priority in the untap step", "cannot cast an instant during untap"], ["502.4"])
q(S, "Can I ever cast an instant during the cleanup step?",
  "Normally no, because players don't get priority in cleanup. But if state-based actions happen or abilities trigger during cleanup, players do get priority, and then there is another cleanup step.",
  ["normally no priority in cleanup", "exception: if SBAs are performed or abilities trigger, players get priority", "another cleanup step follows"], ["514.3", "514.3a"])
q(S, "My opponent casts Lightning Bolt on my creature and I sacrifice that creature in response. What happens to the Bolt?",
  "Lightning Bolt doesn't resolve. Its only target is gone, so it is illegal and the spell is removed from the stack without doing anything (it 'fizzles').",
  ["Bolt does nothing / doesn't resolve", "why: because its only target is illegal"], ["608.2b"], ["Lightning Bolt"])
q(S, "Can I activate my planeswalker's loyalty ability in response to my opponent's spell?",
  "No. Loyalty abilities can only be activated at sorcery speed (your main phase, empty stack), and only once per turn per planeswalker.",
  ["no", "why: sorcery speed only", "why: once per turn"], ["606.3"])
q(S, "After combat damage is dealt, do players get priority in the combat damage step before moving on?",
  "Yes. After combat damage is dealt, the active player gets priority in the combat damage step, so instants and abilities can be used then.",
  ["yes", "why: players receive priority after damage is dealt in that step"], ["510.3"])
q(S, "While a spell with split second is on the stack, can I tap a land for mana or turn a morph face up?",
  "Yes to both. Split second stops casting spells and activating non-mana abilities, but mana abilities and special actions like turning a face-down creature face up are still allowed. Triggered abilities still trigger too.",
  ["mana abilities allowed", "special actions (turning face up) allowed"], ["702.61a", "702.61b"])
q(S, "Can my opponent respond to me playing a land?",
  "No. Playing a land is a special action that doesn't use the stack, so there's nothing to respond to (though they can respond to any abilities it triggers).",
  ["no", "why: playing a land is a special action / doesn't use the stack"], ["116.2a", "305.1"])
q(S, "My opponent targets my face-down morph creature with a removal spell. Can I turn it face up in response, and can they respond to that?",
  "Yes, you can turn it face up any time you have priority, including in response. Turning a face-down creature face up is a special action, so it doesn't use the stack and can't be responded to. The removal spell still resolves afterward if the creature is still a legal target.",
  ["yes, any time you have priority", "special action, can't be responded to", "why: removal still resolves if still a legal target"], ["116.2b", "702.37e"])
q(S, "Fireball has X in its cost. What is its mana value in my hand versus on the stack when I cast it with X=4?",
  "In your hand X counts as 0, so Fireball ({X}{R}) has mana value 1. On the stack with X=4 its mana value is 5.",
  ["1 in hand", "5 on the stack with X=4"], ["202.3e", "107.3g"], ["Fireball"])
q(S, "Can I cast Counterspell targeting Carnage Tyrant?",
  "Yes, you can cast Counterspell targeting it, but when Counterspell resolves it won't counter Carnage Tyrant, because Tyrant can't be countered.",
  ["yes, you can target it", "Tyrant is not countered"], ["101.2"], ["Counterspell", "Carnage Tyrant"])
q(S, "Are the copies made by storm 'cast'? Would they trigger my prowess?",
  "No. Storm copies are created on the stack, not cast, so they don't trigger 'whenever you cast' abilities like prowess and don't add to the storm count.",
  ["copies are not cast", "no prowess triggers"], ["702.40a", "707.10"])
q(S, "After I cast a spell, can I cast another instant before my opponent gets a chance to respond?",
  "Yes. After you cast a spell you receive priority again, so you can cast another instant ('holding priority'). The second spell will resolve first.",
  ["yes", "why: caster receives priority after casting", "why: second spell resolves first"], ["117.3c"])
q(S, "My creature's 'when this enters' trigger is on the stack and my opponent kills the creature in response. Does the trigger still resolve?",
  "Yes. Once triggered, the ability exists on the stack independently of its source, so it still resolves even though the creature is gone.",
  ["yes", "why: ability is independent of its source"], ["113.7a"])
q(S, "Can Counterspell counter a triggered ability?",
  "No. Counterspell can only target spells. Triggered abilities aren't spells; you'd need something that counters abilities, like Stifle.",
  ["no", "why: abilities are not spells"], ["113.2", "115.1"], ["Counterspell"])
q(S, "When both players pass priority in succession with two spells on the stack, does everything resolve at once?",
  "No. Only the top object resolves. Then the active player gets priority again, and both players must pass again before the next object resolves.",
  ["only the top object resolves", "active player then receives priority again"], ["117.4", "117.3b", "608.1"])
q(S, "If a creature spell gets countered, does its 'when this creature enters' ability trigger?",
  "No. A countered creature spell never enters the battlefield, so its enters ability never triggers.",
  ["no", "why: it never entered the battlefield"], ["603.6a"])

# ── Combat ───────────────────────────────────────────────────────────────────
C = "combat"
q(C, "My 2/2 first strike creature is blocked by a 2/2 with deathtouch. What happens?",
  "Your first striker deals its damage first in the first-strike damage step, so the deathtouch creature dies before it deals damage. Your creature survives.",
  ["first strike damage is dealt first", "deathtouch creature dies before dealing damage", "your creature survives"], ["702.7b", "510.4"])
q(C, "My 3/3 with double strike and trample is blocked by a 2/2. How much damage does the defending player take?",
  "4. In the first-strike step you assign 2 to the blocker and 1 to the player. The blocker dies, so in the regular damage step all 3 damage goes to the player because no creatures are blocking it anymore.",
  ["4 total", "why: first strike step: 2 to blocker, 1 to player", "why: second step: 3 to player since no blockers remain"], ["702.19b", "702.19d", "702.4b"])
q(C, "I attack with a 4/4 that has deathtouch and trample and it's blocked by a 5/5. How much can I trample over?",
  "3. With deathtouch, 1 damage counts as lethal to the blocker, so you can assign 1 to the 5/5 and 3 to the player.",
  ["3 to the player", "why: 1 damage is lethal because of deathtouch"], ["702.2c", "702.19b"])
q(C, "My attacker was blocked but the blocker was destroyed before damage. Does my creature deal damage to the player? It doesn't have trample.",
  "No. It stays 'blocked' and, with no creatures blocking it, assigns no combat damage. Only trample (or a similar effect) would let it hit the player.",
  ["no damage to the player", "why: creature remains blocked", "why: trample would change this"], ["510.1c", "509.1h"])
q(C, "Can a creature with reach block a flyer? Can a creature without flying or reach block a flyer?",
  "A creature with reach can block a creature with flying. A creature with neither flying nor reach can't.",
  ["reach can block flyers", "neither flying nor reach cannot block flyers"], ["702.9b", "702.17b"])
q(C, "Can one creature block a creature with menace?",
  "No. A creature with menace can't be blocked except by two or more creatures.",
  ["no", "why: needs two or more blockers"], ["702.111b"])
q(C, "If a creature is put onto the battlefield tapped and attacking, do its 'whenever this creature attacks' abilities trigger?",
  "No. It was never declared as an attacker, so 'whenever this attacks' abilities don't trigger.",
  ["no", "why: never declared as an attacker"], ["508.3a", "508.4"])
q(C, "Can a tapped creature block?",
  "No. Only untapped creatures can be declared as blockers.",
  ["no", "why: blockers must be untapped"], ["509.1a"])
q(C, "I'm at 3 life. My opponent attacks with a 5/5 and a 3/3. I don't block the 5/5 but block the 3/3 with my 3/3 lifelink creature. Do I survive combat?",
  "Yes. All combat damage is dealt simultaneously and lifelink life gain happens as the damage is dealt, so you go 3 - 5 + 3 = 1. State-based actions are only checked afterward, when you're at 1 life.",
  ["yes, you survive at 1 life", "why: damage and lifelink gain are simultaneous", "why: SBAs checked afterward"], ["510.2", "702.15b", "704.3"])
q(C, "My creature with first strike already dealt damage in the first-strike step. If I give it double strike now, does it deal damage again in the regular step?",
  "Yes. Giving double strike to a first striker after it dealt first-strike damage lets it assign combat damage again in the second combat damage step.",
  ["yes", "it deals damage in the second step too"], ["702.4d", "510.4"])
q(C, "My 4/4 without trample is blocked by a 2/2 and a 3/3. Can I put all 4 damage on the 3/3, or do I have to order blockers and kill the first one?",
  "You can put all 4 on the 3/3. Damage assignment order no longer exists; you divide the attacker's damage among its blockers however you choose.",
  ["yes, all 4 on the 3/3 is legal", "no damage assignment order", "why: divide as you choose among blockers"], ["510.1c"])
q(C, "Can red creatures block my creature that has protection from red? Does damage from them get through?",
  "No to both. Creatures with protection can't be blocked by creatures of that quality, and damage from red sources is prevented.",
  ["can't be blocked by red creatures", "damage from red sources is prevented"], ["702.16f", "702.16e"])
q(C, "I'm attacking a planeswalker and my opponent removes it from the battlefield before damage. Does my unblocked creature's damage go to my opponent instead?",
  "No. The creature is still attacking but there's nothing to deal damage to, so it deals no combat damage (unless it has something like trample over planeswalkers).",
  ["no", "creature deals no combat damage", "damage isn't redirected to the player"], ["506.4c", "510.1a"])
q(C, "Can a creature I just cast this turn block?",
  "Yes. Summoning sickness only stops attacking and activating {T}/{Q} abilities; blocking is fine.",
  ["yes", "why: summoning sickness doesn't affect blocking"], ["302.6"])
q(C, "My creature came out this turn. Can it use an ability that doesn't have the tap symbol in its cost?",
  "Yes. Summoning sickness only stops abilities with {T} or {Q} in the cost (and attacking). Other activated abilities can be activated.",
  ["yes", "why: only {T}/{Q} abilities are restricted"], ["302.6"])
q(C, "Can I activate ninjutsu during the declare attackers step?",
  "No. Ninjutsu requires returning an unblocked attacking creature, and a creature only becomes 'unblocked' once blockers have been declared. So the earliest is the declare blockers step.",
  ["no", "why: need an unblocked attacker, which exists only after blockers are declared", "declare blockers step or later"], ["702.49a", "509.1h"])
q(C, "If a blocking creature stops being a creature before damage, is it still blocking?",
  "No. A permanent that stops being a creature is removed from combat.",
  ["removed from combat"], ["506.4"])
q(C, "Does exalted trigger if I attack with two creatures?",
  "No. Exalted triggers only when a creature you control attacks alone.",
  ["no", "why: only when a creature attacks alone"], ["702.83a"])
q(C, "If damage from my lifelink creature is prevented, do I still gain life?",
  "No. Lifelink causes life gain equal to the damage dealt; prevented damage isn't dealt, so you gain no life.",
  ["no", "why: no damage dealt means no life gained"], ["702.15b", "615.1"])
q(C, "Does deathtouch work when my creature fights another creature?",
  "Yes. Fight damage is dealt by the creature, so deathtouch (and lifelink) apply. Any damage from it destroys the other creature.",
  ["yes", "why: fight damage is dealt by the creature so deathtouch applies"], ["701.14b", "702.2b"])

# ── Layers and continuous effects ────────────────────────────────────────────
L = "layers"
q(L, "My 2/2 got Giant Growth (+3/+3). Then my opponent cast Turn to Frog on it. What is its power and toughness?",
  "4/4. Turn to Frog sets base power and toughness to 1/1 in layer 7b, then Giant Growth's +3/+3 still applies in layer 7c, regardless of order cast.",
  ["4/4", "why: setting base P/T is layer 7b", "why: +3/+3 applies after in 7c"], ["613.4b", "613.4c"], ["Giant Growth", "Turn to Frog"])
q(L, "My creature has a +1/+1 counter. An effect says it 'has base power and toughness 0/1'. What is it?",
  "1/2. The base-setting effect applies in layer 7b, and the +1/+1 counter applies afterward in layer 7c.",
  ["1/2", "why: counters apply in 7c after base-setting"], ["613.4b", "613.4c"])
q(L, "A 1/4 creature gets +2/+0 until end of turn, then an effect switches its power and toughness. What is it?",
  "4/3. The +2/+0 is applied first (layer 7c) making it 3/4, then the switch is applied in layer 7d.",
  ["4/3", "why: modifications apply before switching (7c before 7d)"], ["613.4c", "613.4d"])
q(L, "Blood Moon is on the battlefield with Urborg, Tomb of Yawgmoth. Are all lands Swamps?",
  "No. Urborg is nonbasic, so Blood Moon makes it a Mountain and it loses its ability. Urborg's effect depends on Blood Moon's, so Blood Moon applies first. Lands are not Swamps; Urborg just taps for {R}.",
  ["no, lands are not Swamps", "Urborg becomes a Mountain and loses its ability", "why: dependency: Blood Moon applies first"], ["305.7", "613.8a"], ["Blood Moon", "Urborg, Tomb of Yawgmoth"])
q(L, "What happens to Dryad Arbor under Blood Moon?",
  "It becomes a Mountain: it loses the Forest land type and gains Mountain, so it taps for {R} instead of {G}. It's still a 1/1 green Dryad creature land, since only its land type changed.",
  ["becomes a Mountain, taps for R", "why: loses Forest type", "still a green 1/1 Dryad creature"], ["305.7"], ["Dryad Arbor", "Blood Moon"])
q(L, "Humility and Opalescence are both on the battlefield, and Opalescence came in after Humility. What are they and the other creatures?",
  "Other creatures are 1/1 with no abilities. Humility becomes a 4/4 creature with no abilities: Opalescence makes it a creature (layer 4), Humility's own ability-removing effect still applies to the end since it already started (layer 6), and in layer 7b Humility's 1/1 is overwritten by Opalescence's later timestamp setting it to its mana value, 4. Opalescence only affects other enchantments, so it stays a noncreature enchantment.",
  ["other creatures are 1/1 with no abilities", "Humility is a 4/4 creature with no abilities", "Opalescence itself is not a creature"], ["613.1", "613.6", "613.4b"], ["Humility", "Opalescence"])
q(L, "Tarmogoyf gets hit by Turn to Frog. What is it?",
  "A 1/1 blue Frog with no abilities until end of turn. Losing abilities removes its power/toughness-defining ability, and Turn to Frog sets base P/T to 1/1.",
  ["1/1", "blue Frog", "no abilities"], ["613.4a", "613.4b", "604.3"], ["Tarmogoyf", "Turn to Frog"])
q(L, "With Painter's Servant naming blue on the battlefield, what does Grindstone do?",
  "Every card is blue, so any two milled cards share a color and Grindstone repeats until the target player's whole library is milled.",
  ["mills the entire library", "why: all cards share the named color so the process repeats"], [], ["Painter's Servant", "Grindstone"])
q(L, "If I gain control of my opponent's creature that has their Aura on it, who controls the Aura?",
  "Your opponent still controls the Aura. Changing control of the enchanted creature doesn't change control of the Aura.",
  ["opponent still controls the Aura"], ["303.4e"])
q(L, "Two effects set a creature's base power and toughness: first one made it 1/1, then a later one made it 4/4. What is it?",
  "4/4. Both apply in layer 7b in timestamp order, so the later effect wins.",
  ["4/4", "why: later timestamp wins in the same layer"], ["613.4b", "613.7"])

# ── Replacement and prevention ───────────────────────────────────────────────
R = "replacement"
q(R, "With Rest in Peace out, do 'when this creature dies' abilities trigger?",
  "No. 'Dies' means put into a graveyard from the battlefield. Rest in Peace exiles it instead, so it never dies.",
  ["no", "why: it's exiled instead of going to the graveyard, so it doesn't die"], ["614.6", "700.4"], ["Rest in Peace"])
q(R, "Two replacement effects would apply to my creature being destroyed. Who decides which applies first?",
  "The affected object's controller (or the affected player) chooses which one to apply first.",
  ["the affected object's controller / affected player chooses"], ["616.1"])
q(R, "With Doubling Season, does my planeswalker enter with double loyalty? Is the +1 from its loyalty ability doubled?",
  "It enters with twice its printed loyalty. But putting loyalty counters on it as the cost of a + loyalty ability isn't doubled, because that's a cost, not an effect.",
  ["enters with double loyalty", "loyalty ability cost counters are not doubled"], ["614.1c", "606.4"], ["Doubling Season"])
q(R, "I cast Walking Ballista for X=2 with Hardened Scales and Doubling Season out. How many counters does it enter with?",
  "Up to 6. You choose the order of the replacement effects: Hardened Scales first (2+1=3), then Doubling Season (3x2=6). The other order gives 5.",
  ["6 if Hardened Scales is applied first", "why: you choose the order (other order gives 5)"], ["616.1"], ["Walking Ballista", "Hardened Scales", "Doubling Season"])
q(R, "In Commander, my commander dies. Does its 'when this dies' ability trigger if I put it back into the command zone?",
  "Yes. It goes to the graveyard first, so it dies and the trigger happens. Moving it to the command zone is a state-based action afterward, not a replacement.",
  ["yes, it triggers", "why: it goes to the graveyard first", "why: command zone move is a state-based action"], ["903.9a"])
q(R, "In Commander, my commander would be put into my library. What can I do?",
  "You may put it into the command zone instead. For hand or library this is a replacement effect.",
  ["you may put it in the command zone instead", "why: replacement effect for hand/library"], ["903.9b"])
q(R, "Does infect damage make a player lose life?",
  "No. Damage from an infect source gives the player that many poison counters instead of life loss; to creatures it gives -1/-1 counters.",
  ["no life loss", "poison counters to players", "why: -1/-1 counters to creatures"], ["702.90b", "702.90c"])
q(R, "Is 'enters tapped' a triggered ability I can respond to before the permanent taps?",
  "No. 'Enters tapped' is a replacement effect; the permanent simply enters the battlefield tapped and there's no window to respond.",
  ["no", "why: it's a replacement effect, not a trigger"], ["614.1c", "614.12"])
q(R, "Containment Priest is out. I cast Ephemerate on my creature. What happens?",
  "Your creature is exiled and never comes back. When Ephemerate tries to return it, it's a nontoken creature entering without being cast, so Containment Priest exiles it instead. Rebound still works for Ephemerate itself.",
  ["the creature stays exiled / doesn't return", "why: it wasn't cast, so Containment Priest exiles it"], [], ["Containment Priest", "Ephemerate"])
q(R, "With Laboratory Maniac on the battlefield, what happens if I draw from an empty library?",
  "You win the game. Laboratory Maniac replaces drawing from an empty library with winning, so you never attempt the losing draw.",
  ["you win the game", "why: replacement effect"], [], ["Laboratory Maniac"])
q(R, "Does a token creature 'die' if it's destroyed, for 'whenever a creature dies' triggers?",
  "Yes. A token goes to the graveyard briefly before ceasing to exist, so it dies and those abilities trigger.",
  ["yes", "why: token goes to the graveyard, then ceases to exist"], ["111.7", "704.5d", "700.4"])

# ── Triggered abilities ──────────────────────────────────────────────────────
T = "triggers"
q(T, "Both players have abilities that trigger at the same time. Whose resolves first?",
  "The non-active player's. APNAP: the active player puts theirs on the stack first, then the non-active player, so the non-active player's abilities resolve first.",
  ["non-active player's resolve first", "why: active player puts theirs on the stack first (APNAP)"], ["603.3b", "101.4"])
q(T, "When is an intervening 'if' clause checked?",
  "Twice: when the trigger event happens (if false, it doesn't trigger) and again on resolution (if false then, it does nothing).",
  ["checked when it would trigger", "checked again on resolution"], ["603.4"])
q(T, "Blood Artist and three other creatures die at the same time to a board wipe. How many times does Blood Artist trigger?",
  "Four times: once for itself and once for each of the three other creatures. Leaves-the-battlefield abilities look back in time, so it sees everything that died with it.",
  ["4 times", "includes itself", "why: leaves-the-battlefield triggers look back in time"], ["603.10a"], ["Blood Artist"])
q(T, "If something creates a delayed trigger 'at the beginning of the next end step' during the end step, when does it trigger?",
  "At the beginning of the next turn's end step, since the current end step has already begun.",
  ["next turn's end step"], ["513.2"])
q(T, "With Panharmonicon out, does my landfall ability trigger twice when I play a land?",
  "No. Panharmonicon only applies when an artifact or creature entering causes the trigger. A normal land isn't either, so landfall triggers once.",
  ["no", "why: only artifact or creature entering"], [], ["Panharmonicon"])
q(T, "With Panharmonicon out, I play Dryad Arbor. Does my landfall ability trigger twice?",
  "Yes. Dryad Arbor is a creature, so a creature entering caused the landfall trigger and Panharmonicon makes it trigger an additional time.",
  ["yes, twice", "why: Dryad Arbor is a creature"], [], ["Panharmonicon", "Dryad Arbor"])
q(T, "Does a copy of an instant made by Twincast trigger prowess?",
  "No. Copying a spell isn't casting it, so prowess doesn't trigger.",
  ["no", "why: copy isn't cast"], ["707.10"], ["Twincast"])
q(T, "I control several abilities that trigger at the beginning of my upkeep. Who decides the order?",
  "You do. You put your own simultaneous triggers on the stack in any order you choose.",
  ["you choose the order"], ["603.3b"])
q(T, "A triggered ability needs a target but there's no legal target. What happens?",
  "It's removed from the stack (it never really goes on it). It does nothing.",
  ["removed from the stack / does nothing"], ["603.3d"])
q(T, "If I sacrifice a creature as a cost, do its 'when this dies' abilities trigger?",
  "Yes. Sacrificing puts it into the graveyard from the battlefield, which is dying.",
  ["yes", "why: sacrifice to graveyard counts as dying"], ["700.4", "701.21a"])
q(T, "With Torpor Orb out, does Thassa's Oracle still win me the game with an empty library?",
  "No. Torpor Orb stops creatures entering the battlefield from causing abilities to trigger, so Oracle's enters ability never triggers and you don't win.",
  ["no", "why: Oracle's enters trigger doesn't trigger"], [], ["Torpor Orb", "Thassa's Oracle"])
q(T, "Phyrexian Obliterator is blocked by my 2/2 deathtouch creature. What happens?",
  "Both deal damage. Obliterator is destroyed by deathtouch, but its trigger still happens: you sacrifice 2 permanents because your creature dealt 2 damage to it.",
  ["Obliterator dies", "you sacrifice 2 permanents", "why: trigger still resolves"], ["113.7a"], ["Phyrexian Obliterator"])

# ── State-based actions, zones, objects ──────────────────────────────────────
Z = "sba_zones"
q(Z, "When does a planeswalker with 0 loyalty go to the graveyard?",
  "As a state-based action, the next time state-based actions are checked (right before a player would get priority).",
  ["state-based action", "put into the graveyard at 0 loyalty"], ["704.5i"])
q(Z, "I control two copies of the same legendary creature. One is indestructible. Can I keep both?",
  "No. The legend rule makes you choose one; the other goes to the graveyard. Indestructible doesn't help because it isn't destroyed.",
  ["choose one, the other goes to the graveyard", "indestructible doesn't help, it's not destruction"], ["704.5j"])
q(Z, "Does an indestructible creature with 0 toughness die?",
  "Yes. A creature with 0 or less toughness is put into the graveyard as a state-based action. That isn't destruction, so indestructible doesn't stop it.",
  ["yes", "why: 0 toughness isn't destruction"], ["704.5f", "702.12b"])
q(Z, "Does an indestructible creature die from damage from a deathtouch creature?",
  "No. Deathtouch damage destroys the creature, and indestructible permanents can't be destroyed.",
  ["no", "why: deathtouch destroys, indestructible can't be destroyed"], ["704.5h", "702.12b"])
q(Z, "My creature has two +1/+1 counters and one -1/-1 counter. What happens to the counters?",
  "One +1/+1 and one -1/-1 counter are removed as a state-based action, leaving one +1/+1 counter.",
  ["one of each is removed", "one +1/+1 counter remains"], ["704.5q"])
q(Z, "Both players go to 0 life at the same time. Who wins?",
  "Nobody. Both lose simultaneously, so the game is a draw.",
  ["draw"], ["704.5a", "104.4a"])
q(Z, "If I have to draw a card from an empty library, do I lose right away?",
  "You lose the next time state-based actions are checked, not at the moment of the draw.",
  ["lose when state-based actions are next checked"], ["704.5b", "121.4"])
q(Z, "If I flicker my creature that has an Aura and +1/+1 counters on it, what happens to them?",
  "It returns as a new object. The counters are gone, and the Aura is no longer attached to anything, so it goes to the graveyard as a state-based action.",
  ["new object", "counters are lost", "Aura goes to the graveyard"], ["400.7", "704.5m"])
q(Z, "If I flicker a creature with Equipment attached, what happens to the Equipment?",
  "The Equipment becomes unattached and stays on the battlefield.",
  ["equipment stays on the battlefield unattached"], ["301.5c", "704.5n"])
q(Z, "What happens to a token that's bounced to my hand?",
  "It ceases to exist as a state-based action once it's in a zone other than the battlefield.",
  ["ceases to exist"], ["704.5d", "111.8"])
q(Z, "My 2/2 was just dealt 2 damage by a spell. Can I give it +0/+1 after the spell resolves to save it?",
  "No. State-based actions are checked before anyone gets priority, so it dies before you could respond. You'd have to pump it in response to the spell.",
  ["no", "why: SBAs happen before anyone receives priority", "why: must respond before the spell resolves"], ["704.3", "117.5"])
q(Z, "What does a creature 'phased out' mean for tokens and Auras? Does a phased-out token cease to exist?",
  "Phased-out permanents are treated as though they don't exist, but they don't change zones. Tokens continue to exist while phased out, and Auras and Equipment attached to it phase out with it.",
  ["token doesn't cease to exist", "why: treated as though it doesn't exist", "attached permanents phase out too"], ["702.26b", "702.26d", "702.26g"])
q(Z, "Can I pay 2 life for something when I'm at 1 life?",
  "No. You can only pay life if your life total is at least the amount. (You can always pay 0 life.)",
  ["no", "life total must be at least the payment"], ["119.4"])
q(Z, "Is there still mana burn? What happens to mana I don't use?",
  "There's no mana burn. Unused mana simply empties from your mana pool at the end of each step and phase.",
  ["no mana burn", "mana empties between steps/phases"], ["106.4", "500.5"])

# ── Copies, tokens, face-down, DFCs, split and adventure cards ───────────────
K = "copies_objects"
q(K, "Clone copies my opponent's creature that has two +1/+1 counters and an Aura giving +2/+2. What does Clone copy?",
  "Only the copiable values: the creature's printed characteristics (plus any other copy effects). It doesn't get the counters or the Aura's bonus.",
  ["only printed/copiable values", "no counters", "no Aura bonus"], ["707.2"], ["Clone"])
q(K, "What happens if Clone copies a face-down morph creature?",
  "Clone becomes a 2/2 creature with no name, types, mana cost or abilities, because those are the face-down creature's copiable values. Clone itself is face up and can't be turned face up into anything.",
  ["2/2 with no name, text, abilities", "why: copies face-down characteristics"], ["708.2", "707.2"], ["Clone"])
q(K, "If Clone copies a token, is the Clone a token?",
  "No. Being a token isn't a copiable value, so Clone is still a card (a nontoken permanent).",
  ["no", "why: token status isn't copied"], ["707.2", "111.1"], ["Clone"])
q(K, "Clone copies another Clone that is copying Tarmogoyf. What does the second Clone become?",
  "Tarmogoyf. It copies the copiable values of the first Clone, which include the copy effect, so it becomes a Tarmogoyf.",
  ["becomes Tarmogoyf", "why: copy effects are part of copiable values"], ["707.3"], ["Clone", "Tarmogoyf"])
q(K, "What is the mana value of the back face of a transformed double-faced card?",
  "The mana value of its front face. A transforming (nonmodal) DFC's back face uses the front face's mana cost for mana value.",
  ["uses the front face's mana cost / mana value"], ["202.3b", "712.8e"])
q(K, "What is the mana value of a modal double-faced card played as its back face land, like a pathway or MDFC land?",
  "The mana value of the back face, since a modal DFC on the battlefield only has the characteristics of the face that's up. A land back face has mana value 0.",
  ["why: characteristics of the face that's up", "back face land has mana value 0"], ["712.8f", "202.3a"])
q(K, "What's the mana value of Fire // Ice in my graveyard? And while I'm casting Ice?",
  "In the graveyard it's 4 (halves combined: {1}{R} + {1}{U}). While casting Ice on the stack, it's 2.",
  ["4 in graveyard", "2 on the stack as Ice"], ["709.4b", "202.3d"], ["Fire // Ice"])
q(K, "When I cast Bonecrusher Giant's adventure Stomp, what is the spell's mana value?",
  "2, because on the stack as an Adventure it has only the Adventure's characteristics (Stomp costs {1}{R}).",
  ["2", "why: only the Adventure's characteristics on the stack"], ["715.3b"], ["Bonecrusher Giant"])
q(K, "What's the mana value of a face-down creature?",
  "0. A face-down permanent has no mana cost.",
  ["0"], ["708.2a", "202.3a"])
q(K, "If I copy a spell that was cast with X=5 or that was kicked, does the copy keep X and kicker?",
  "Yes. A copy of a spell copies the choices made when casting it, including the value of X and whether it was kicked.",
  ["yes", "copies X value and kicker / choices made"], ["707.10"])
q(K, "I make a token copy of my legendary creature. Do I have to get rid of one?",
  "Yes. The token has the same name and is legendary, so the legend rule applies and you choose one to keep.",
  ["yes, the legend rule applies", "choose one to keep"], ["704.5j"])
q(K, "With cascade from a mana value 3 spell, can I cast Fire // Ice if I reveal it?",
  "No. Fire // Ice has mana value 4 when revealed (halves combined), which isn't less than 3, so it isn't a cascade hit and you keep exiling.",
  ["no", "why: its mana value is 4 in exile, not less than 3"], ["702.85a", "709.4b"], ["Fire // Ice"])
q(K, "What is the mana value of a card with a Phyrexian mana symbol like {W/P}?",
  "Each Phyrexian mana symbol counts as 1 toward mana value, even if you paid 2 life for it.",
  ["counts as 1"], ["202.3g"])
q(K, "What is the mana value of a card with a {2/W} hybrid symbol?",
  "The {2/W} symbol counts as 2, since you use the largest component of each hybrid symbol.",
  ["counts as 2", "why: largest component"], ["202.3f"])

# ── Commander ────────────────────────────────────────────────────────────────
D = "commander"
q(D, "I'm casting my commander from the command zone for the third time this game. How much extra does it cost?",
  "{4} extra. It costs {2} more for each previous time you've cast it from the command zone; you've cast it twice before.",
  ["{4} more", "why: {2} per previous cast from the command zone"], ["903.8"])
q(D, "Does noncombat damage from a commander count toward the 21 commander damage?",
  "No. Only combat damage from the same commander counts toward the 21.",
  ["no", "why: only combat damage counts"], ["903.10a", "704.6c"])
q(D, "My opponent steals my commander and attacks me with it. Does that damage count as commander damage to me?",
  "Yes. Commander damage tracks combat damage dealt by that commander, regardless of who controls it. It counts toward the 21 from that commander.",
  ["yes", "why: it's still a commander regardless of controller"], ["903.10a", "903.3"])
q(D, "Does reminder text or a hybrid symbol count toward a card's color identity?",
  "Hybrid symbols in the mana cost or rules text count as both colors. Reminder text is ignored for color identity.",
  ["hybrid counts both colors", "reminder text is ignored"], ["903.4"])
q(D, "Do I get a free mulligan in a multiplayer Commander game?",
  "Yes. In multiplayer games, the first mulligan a player takes doesn't count toward the cards they put on the bottom.",
  ["yes, first mulligan is free in multiplayer"], ["103.5c"])
q(D, "Drannith Magistrate is on the battlefield. Can my opponent cast their commander?",
  "Not from the command zone. Drannith Magistrate stops your opponents from casting spells from anywhere other than their hands.",
  ["no, not from the command zone", "why: opponents can only cast spells from hand"], [], ["Drannith Magistrate"])

# ── Keywords and mechanics ───────────────────────────────────────────────────
W = "keywords"
q(W, "Can Wrath of God destroy a creature with hexproof?",
  "Yes. Hexproof only stops targeting, and Wrath of God doesn't target.",
  ["yes", "why: Wrath doesn't target"], ["702.11b"], ["Wrath of God"])
q(W, "What's the difference between shroud and hexproof? Can I target my own hexproof creature?",
  "Shroud means it can't be targeted by any spells or abilities, including yours. Hexproof only stops opponents' spells and abilities, so you can target your own hexproof creature.",
  ["shroud: no one can target", "hexproof: only opponents can't target", "you can target your own hexproof creature"], ["702.18a", "702.11b"])
q(W, "Does protection from white save a creature from Wrath of God?",
  "No. Protection stops damage, enchanting/equipping, blocking and targeting from white sources. Wrath of God doesn't target, it destroys, so the creature is destroyed.",
  ["no", "why: Wrath doesn't target or deal damage"], ["702.16b", "702.16e"], ["Wrath of God"])
q(W, "If I target a creature with ward 2 and don't pay, what happens?",
  "Ward triggers and counters your spell or ability unless you pay {2}. If you don't pay, it's countered.",
  ["your spell or ability is countered"], ["702.21a"])
q(W, "If a flashback spell gets countered, where does the card go?",
  "Into exile. A spell cast with flashback is exiled instead of going anywhere else when it leaves the stack, including when countered.",
  ["exile"], ["702.34a"])
q(W, "Can delve pay for colored mana?",
  "No. Delve only lets you exile cards from your graveyard to pay generic mana.",
  ["no", "why: generic mana only"], ["702.66a"])
q(W, "Can I tap a creature that came out this turn to help pay for a convoke spell?",
  "Yes. Convoke tapping isn't a {T} ability of the creature, so summoning sickness doesn't stop it.",
  ["yes", "why: summoning sickness doesn't apply to convoke"], ["702.51a", "302.6"])
q(W, "Can I crew a Vehicle with a creature I cast this turn? Can the Vehicle attack if it also came out this turn?",
  "Yes, summoning-sick creatures can crew, since crewing isn't a {T} ability of the creature. But a Vehicle that came under your control this turn can't attack without haste.",
  ["yes, summoning-sick creatures can crew", "a Vehicle that just came in can't attack (summoning sick)"], ["702.122a", "302.6"])
q(W, "Can I equip at instant speed, or equip my opponent's creature?",
  "No to both. Equip is sorcery speed only and only targets a creature you control.",
  ["sorcery speed only", "only a creature you control"], ["702.6a"])
q(W, "My creature has an Aura from my opponent and then gains protection from that Aura's color. What happens to the Aura?",
  "The Aura is put into its owner's graveyard as a state-based action.",
  ["Aura goes to the graveyard"], ["702.16c", "704.5m"])
q(W, "If I discard a creature with madness, can I cast it during my opponent's turn?",
  "Yes. When the madness trigger resolves, you may cast it for its madness cost right then, ignoring normal timing restrictions.",
  ["yes", "why: cast when the madness trigger resolves regardless of timing"], ["702.35a"])
q(W, "I evoke Solitude. Can I keep it on the battlefield?",
  "Yes. In response to the evoke sacrifice trigger, flicker it (for example with Ephemerate). It returns as a new object, so it isn't sacrificed, and its enters ability triggers again.",
  ["yes, flicker it in response to the sacrifice trigger", "why: returns as a new object, not sacrificed"], ["702.74a", "400.7"], ["Solitude"])
q(W, "My persist creature came back with a -1/-1 counter. Then I put a +1/+1 counter on it. If it dies again, does persist bring it back?",
  "Yes. The +1/+1 and -1/-1 counters cancel out as a state-based action, so it has no -1/-1 counter when it dies and persist triggers again.",
  ["yes", "why: +1/+1 and -1/-1 counters annihilate", "why: no -1/-1 counter when it dies"], ["704.5q", "702.79a"])
q(W, "Does storm count spells my opponents cast this turn?",
  "Yes. Storm counts every other spell cast before it this turn, by any player.",
  ["yes", "why: all players' spells count"], ["702.40a"])
q(W, "Can I cast a spell using two alternative costs at once, like evoke and 'without paying its mana cost'?",
  "No. Only one alternative cost can be applied to a spell. You can combine one alternative cost with additional costs, though.",
  ["no, only one alternative cost", "why: additional costs can be added"], ["118.9a"])
q(W, "Is cycling a card 'casting' it?",
  "No. Cycling is an activated ability from your hand; you discard the card, so it doesn't trigger 'whenever you cast' abilities.",
  ["no", "why: it's an activated ability, not casting"], ["702.29a"])

# ── Real card interactions ───────────────────────────────────────────────────
I = "card_interactions"
q(I, "If my library is empty and I resolve Thassa's Oracle, do I win?",
  "Yes, as long as Oracle's enters trigger resolves. X is your devotion to blue, at least 2 counting Oracle; X is greater than or equal to 0 cards in your library, so you win.",
  ["yes", "why: X (devotion) is >= 0 cards in library", "why: checked as the trigger resolves"], [], ["Thassa's Oracle"])
q(I, "How does the Kiki-Jiki, Mirror Breaker and Zealous Conscripts combo work?",
  "Kiki-Jiki taps to make a hasty token copy of Zealous Conscripts. The copy's enters trigger untaps Kiki-Jiki, which can then make another copy. This repeats for an arbitrarily large number of hasty Conscripts tokens.",
  ["token copy of Conscripts untaps Kiki-Jiki", "repeat for arbitrarily many hasty tokens"], [], ["Kiki-Jiki, Mirror Breaker", "Zealous Conscripts"])
q(I, "Teferi, Time Raveler is on my side. Can my opponent cast instants during my turn?",
  "No. Teferi lets opponents cast spells only when they could cast a sorcery: their own main phase with an empty stack. That never happens on your turn.",
  ["no", "why: opponents are limited to sorcery timing"], [], ["Teferi, Time Raveler"])
q(I, "Grafdigger's Cage is out. Can I flashback a spell or unearth a creature?",
  "No to both. Cage stops casting spells from graveyards (flashback), and unearth would put a creature card onto the battlefield from a graveyard, which Cage also stops.",
  ["no flashback", "no unearth"], [], ["Grafdigger's Cage"])
q(I, "My opponent has Ensnaring Bridge and 0 cards in hand. Can my 0-power creature attack?",
  "Yes. Bridge only stops creatures with power greater than the number of cards in its controller's hand. 0 isn't greater than 0.",
  ["yes", "why: 0 is not greater than 0"], [], ["Ensnaring Bridge"])
q(I, "What happens with Solemnity and a persist creature?",
  "When the persist creature dies, it returns without a -1/-1 counter because Solemnity stops counters from being put on it. It can persist again every time it dies.",
  ["returns without a -1/-1 counter", "persists indefinitely"], [], ["Solemnity"])
q(I, "Can Lightning Bolt target a planeswalker directly?",
  "Yes. Lightning Bolt says 'any target', which includes planeswalkers.",
  ["yes", "why: any target includes planeswalkers"], ["115.4"], ["Lightning Bolt"])
q(I, "I Giant Growth my 2/2, then sacrifice it to Fling. How much damage does Fling deal?",
  "5. Fling uses the sacrificed creature's last known power, which includes the +3/+3.",
  ["5", "why: last known information includes the pump"], ["608.2h"], ["Fling", "Giant Growth"])
q(I, "Narset, Parter of Veils is on the battlefield and my opponent already drew for their turn. What happens if they cast Brainstorm?",
  "They draw nothing, because they've already drawn their one card this turn, but they still must put two cards from their hand on top of their library.",
  ["draw no cards", "still put two cards back"], [], ["Narset, Parter of Veils", "Brainstorm"])
q(I, "Chalice of the Void has two charge counters. My opponent casts Fireball with X=1. Is it countered?",
  "Yes. On the stack with X=1, Fireball ({X}{R}) has mana value 2, which matches Chalice's two counters.",
  ["yes", "why: mana value on the stack is 2"], ["202.3e"], ["Chalice of the Void", "Fireball"])
q(I, "Does Rest in Peace stop my Kitchen Finks from persisting?",
  "Yes. Kitchen Finks would be exiled instead of going to the graveyard, so it never dies and persist never triggers.",
  ["yes", "why: exiled instead, never dies"], [], ["Rest in Peace", "Kitchen Finks"])
q(I, "If I Ephemerate my Thassa's Oracle with an empty library, do I win?",
  "Yes. Oracle returns as a new object and its enters ability triggers again; when it resolves with an empty library, you win.",
  ["yes", "why: enters trigger happens again"], ["400.7"], ["Ephemerate", "Thassa's Oracle"])
q(I, "Doubling Season is out and I cast a spell that creates two Treasure tokens. How many do I get?",
  "Four. Doubling Season doubles the tokens created.",
  ["4"], [], ["Doubling Season"])
q(I, "Sheoldred, the Apocalypse is on my side. On their turn my opponent casts Brainstorm in their upkeep and then draws for the turn. How much life do they lose in total?",
  "8 total: Brainstorm draws three cards (2 each = 6) and the draw step draw is 2 more. Each card drawn makes them lose 2.",
  ["8 total", "why: 2 per card drawn"], [], ["Sheoldred, the Apocalypse", "Brainstorm"])
q(I, "Does Leyline of Sanctity stop my opponent from making me discard with Thoughtseize?",
  "Yes. You have hexproof, so Thoughtseize can't target you.",
  ["yes", "why: you have hexproof so you can't be targeted"], [], ["Leyline of Sanctity", "Thoughtseize"])
q(I, "If Platinum Angel is on my battlefield and I'm at 0 life, do I lose?",
  "No. Platinum Angel says you can't lose the game, so you stay in at 0 or less life. Once it leaves, you lose the next time state-based actions are checked.",
  ["no, you can't lose while it's there", "why: you lose once it leaves if still at 0"], ["104.3", "704.5a"], ["Platinum Angel"])
q(I, "Can Swords to Plowshares target my own creature?",
  "Yes. It targets any creature, including your own. You exile it and gain life equal to its power.",
  ["yes", "why: controller gains life equal to its power"], [], ["Swords to Plowshares"])
q(I, "Does Path to Exile give me a land if I target my opponent's creature?",
  "No. Path to Exile lets the creature's controller search for a basic land. If you exile your opponent's creature, your opponent may search.",
  ["no", "the exiled creature's controller searches"], [], ["Path to Exile"])
q(I, "Can I respond to Cyclonic Rift's overload by sacrificing my creatures for value?",
  "Yes. Overloaded Cyclonic Rift is a spell on the stack, so you get priority and can respond before it resolves.",
  ["yes", "why: it uses the stack, you can respond"], ["702.96a"], ["Cyclonic Rift"])

# ── Questions that need more information ─────────────────────────────────────
X = "clarify"
q(X, "Does my creature die?",
  "Needs clarification. The bot should ask what creature, what's affecting it, and the game situation instead of guessing.",
  ["asks for the missing details (which creature / what effect)"], kind="clarify")
q(X, "If I block, who wins?",
  "Needs clarification. The bot should ask which creatures are involved and their stats and abilities.",
  ["asks for the creatures and their stats/abilities"], kind="clarify")
q(X, "Can I do that in response?",
  "Needs clarification. The bot should ask what action and what it's responding to.",
  ["asks what action and what is being responded to"], kind="clarify")
q(X, "Is this combo legal?",
  "Needs clarification. The bot should ask which cards and format.",
  ["asks which cards / format"], kind="clarify")

# ── Additional harder items ──────────────────────────────────────────────────
q(C, "My 5/5 trample attacker is blocked by two 2/2s. How much damage can I assign to the defending player?",
  "1. You must assign lethal damage to both blockers (2 each) before assigning the rest, 1, to the player.",
  ["1 to the player", "why: lethal must be assigned to all blockers first"], ["702.19b"])
q(C, "My 2/2 deathtouch creature is blocked by three 3/3s. Can it kill more than one of them?",
  "Yes. You can divide its 2 damage as 1 and 1 among two blockers; any damage from a deathtouch source destroys them, so two blockers die.",
  ["yes, two of them", "why: split damage 1 and 1", "why: any deathtouch damage destroys"], ["510.1c", "702.2b"])
q(C, "I animate my Mutavault the same turn I played it. Can it attack? What if it was on the battlefield since my turn started?",
  "If you played it this turn, no: it hasn't been under your control continuously since your turn began, so it has summoning sickness once it's a creature. If it's been there since the start of your turn, it can attack.",
  ["played this turn: cannot attack", "controlled since start of turn: can attack"], ["302.6"], ["Mutavault"])
q(C, "I gained control of my opponent's creature this turn with an effect that doesn't give haste. Can I attack with it?",
  "No. It hasn't been under your control continuously since your most recent turn began, so it can't attack (or use {T} abilities) without haste.",
  ["no", "why: summoning sickness applies after control change"], ["302.6"])
q(Z, "My opponent gains control of my creature that has my Equipment attached. What happens to the Equipment?",
  "It stays attached, and you still control the Equipment. You can move it back to one of your creatures with its equip ability at sorcery speed.",
  ["Equipment stays attached", "you still control the Equipment", "why: you can re-equip at sorcery speed to your own creature"], ["301.5c", "702.6a"])
q(K, "If Clone enters as a copy of a creature with an 'enters' ability, does that ability trigger for the Clone?",
  "Yes. Clone enters the battlefield already as a copy, so it has the copied creature's enters ability and it triggers.",
  ["yes", "why: Clone enters as the copy, with its abilities"], ["707.5", "614.1c"], ["Clone"])
q(S, "Can I Stifle my opponent's fetch land ability?",
  "Yes. Fetch lands' search ability is an activated ability that isn't a mana ability, so it uses the stack and Stifle can counter it. The land was already sacrificed as a cost, so they get nothing.",
  ["yes", "why: it's not a mana ability so it uses the stack", "why: the sacrificed land is not returned"], ["605.1a", "602.2"], ["Stifle"])
q(Z, "Does damage on my creature go away at the end of the turn?",
  "Yes. In the cleanup step all damage is removed from permanents, at the same time 'until end of turn' effects end.",
  ["yes", "in the cleanup step", "why: same time as until-end-of-turn effects end"], ["514.2"])
q(Z, "Can I control two different Jace planeswalkers at the same time?",
  "Yes, as long as they have different names. The old planeswalker uniqueness rule is gone; only the legend rule applies, and it only cares about identical names.",
  ["yes", "why: only same-name legendary permanents conflict"], ["704.5j"])
q(W, "Does a changeling creature count as an Elf for 'Elves you control get +1/+1'?",
  "Yes. Changeling means it is every creature type, including Elf, in all zones.",
  ["yes", "why: changeling has every creature type"], ["702.73a"])
q(W, "Does paying kicker increase a spell's mana value?",
  "No. Mana value is based only on the mana cost; additional costs like kicker don't change it.",
  ["no", "why: additional costs don't change mana value"], ["202.3", "118.8d"])


def build() -> list[dict]:
    rng = random.Random(20261029)
    by_cat: dict[str, list[dict]] = {}
    for item in Q:
        by_cat.setdefault(item["category"], []).append(item)
    out = []
    for cat, items in by_cat.items():
        idx = list(range(len(items)))
        rng.shuffle(idx)
        n_hold = max(1, round(len(items) / 3))
        hold = set(idx[:n_hold])
        for i, item in enumerate(items):
            item = dict(item, id=f"{cat}-{i + 1:02d}", split="heldout" if i in hold else "dev")
            out.append(item)
    return out


if __name__ == "__main__":
    items = build()
    path = Path(__file__).with_name("questions.jsonl")
    with path.open("w") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    dev = sum(1 for i in items if i["split"] == "dev")
    print(f"wrote {len(items)} questions ({dev} dev, {len(items) - dev} held-out) to {path}")
