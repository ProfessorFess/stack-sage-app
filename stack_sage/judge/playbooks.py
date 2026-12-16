"""
Phase 4: topic playbooks. Short checklists, written from the Comprehensive Rules, for the
rule areas where the judge goes wrong most often (see reports/phase0-audit.md).

When JUDGE_PLAYBOOKS is on, the judge's context gets the playbooks whose rule sections
appear in the retrieved rules or whose trigger words appear in the question. They are
procedure reminders, not answers: every point names the rule it comes from, and the rule
text itself is still in the excerpts.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Playbook:
    key: str
    title: str
    sections: tuple[str, ...]  # rule-number prefixes that pull this playbook in ("613", "608.2h")
    words: str  # regex on the question text
    text: str

    def matches(self, question: str, rule_ids: list[str]) -> bool:
        if any(r.startswith(self.sections) for r in rule_ids if not r.startswith("glossary:")):
            return True
        return bool(re.search(self.words, question, re.I))

    def rules(self) -> list[str]:
        return re.findall(r"\b(\d{3}\.\d+[a-z]?)\b", self.text)


PLAYBOOKS: tuple[Playbook, ...] = (
    Playbook(
        "layers",
        "Continuous effects and layers",
        ("613",),
        r"\b(loses? all abilities|becomes? a copy|is a \d+/\d+|base power|switch|gets? [+-]\d|blood moon|layer)",
        """- Sort every continuous effect into its layer (613.1) and sublayer (613.4 for power/toughness). One effect can apply in several layers; each part goes in its own layer (613.6).
- An effect that started applying in an earlier layer keeps applying in later layers even if a later layer removes the ability that created it (613.6).
- Within a layer, use timestamp order (613.7) unless one effect depends on another (613.8). A dependent effect waits for the one it depends on. If two effects depend on each other (a loop), ignore the dependency and use timestamps.
- Characteristic-defining abilities apply first within their layer (613.3).
- Counters change power and toughness in layer 7c, after effects that set base power/toughness (7b). Anything reading a "power" from a characteristic-defining or setting effect does not see counters.""",
    ),
    Playbook(
        "replacement",
        "Replacement and prevention effects",
        ("614", "615", "616"),
        r"\b(instead|enters? (the battlefield )?(tapped|with)|as .* enters|if .* would|prevent|rest in peace|skip)",
        """- A replacement effect must exist before the event to change it; it doesn't use the stack and never "responds" (614.1, 614.6).
- When several replacement or prevention effects could apply to one event, the affected player (or the controller of the affected object) picks one, applies it, then checks again (616.1). Answer for each order that changes the result.
- Each replacement effect applies at most once to a given event (614.5). After one effect turns "put into a graveyard" into "exile", another graveyard replacement no longer applies.
- "Enters tapped", "enters with counters" and "As this enters, choose" are replacement effects; the game looks at the permanent as it would exist on the battlefield (614.1c, 614.12). Choices for them are made before it enters (614.12a).""",
    ),
    Playbook(
        "sba",
        "State-based actions",
        ("704",),
        r"\b(dies?|lethal|0 toughness|toughness 0|legend rule|attached to|0 life|loses the game|poison)",
        """- State-based actions are checked only when a player would get priority, never in the middle of a spell or ability resolving (704.3, 117.5).
- All applicable state-based actions happen at the same time, then the game checks again (704.3). Simultaneous deaths see each other leave.
- 0 or less toughness puts a creature into the graveyard even through indestructible or regeneration (704.5f); lethal damage destroys it (704.5g).
- An Aura attached to an illegal object, or not attached, goes to the graveyard (704.5m).""",
    ),
    Playbook(
        "casting",
        "Casting spells, activating abilities, and costs",
        ("601", "602", "118"),
        r"\b(cast|activat|pay|cost|additional cost|alternative cost|without paying|flash|sacrific)",
        """- Casting is one process with no priority in the middle: announce, choose modes and targets, determine total cost, activate mana abilities, pay (601.2, 601.2f, 601.2h). Nobody can respond until it's cast.
- Costs are paid while casting or activating, so countering the spell or ability never undoes them (118.1, 602.2).
- "Without paying its mana cost" is an alternative cost; additional costs and cost increases still apply on top of it (118.9, 118.9d). Only one alternative cost can be used.
- A player can begin to cast a spell only if a rule or effect allows it at that time (601.3); timing permission and cost permission are separate questions.""",
    ),
    Playbook(
        "triggers",
        "Triggered abilities, priority and the stack",
        ("603", "117", "113.7"),
        r"\b(whenever|when |at the beginning|trigger|in response|respond|priority|stack)",
        """- A triggered ability triggers when the event happens but is put on the stack only the next time a player would get priority, after state-based actions (603.2, 603.3). Its controller is whoever controlled the source when it triggered.
- If several abilities trigger, each player puts theirs on the stack in an order of their choice, active player first (603.3b). Answer for each order if it matters.
- An "if" right after the trigger condition is checked both when it triggers and when it resolves (603.4); an "if" later in the text is checked only on resolution.
- Once on the stack, the ability exists independently of its source (113.7a); removing the source doesn't stop it.
- Leaves-the-battlefield and similar triggers "look back in time" at the game just before the event (603.10a). Other triggers look at the game just after it (603.10).""",
    ),
    Playbook(
        "resolution",
        "Resolving spells and abilities",
        ("608",),
        r"\b(resolv|fizzle|illegal target|last known|you may|choose)",
        """- On resolution, check targets first; a spell with all targets illegal doesn't resolve (608.2b). With some targets illegal, it does what it can to the legal ones.
- Follow the instructions in the order written (608.2c). Choices the text leaves open ("you may", "choose") are made on resolution, not when the spell or ability was put on the stack (608.2d).
- If an object the effect needs has left its zone, use its last known information (608.2h). A card that changed zones is a new object (400.7).
- Effects that look back in time use the earlier game state (608.2i).""",
    ),
    Playbook(
        "copies",
        "Copies, linked abilities and new objects",
        ("707", "607", "400.7"),
        r"\b(copy|copies|clone|token that's a copy|imprint|exiled with|linked)",
        """- A copy takes only the copiable values: printed characteristics plus other copy effects and the copy's own exceptions (707.2, 707.9). It doesn't copy counters, Auras, or other effects that changed the original.
- Copying a spell or ability puts a copy on the stack; the copy isn't cast or activated, so costs and "when you cast" don't apply (707.10).
- Linked abilities only refer to what their own partner ability did (607.1, 607.2a). A new object, or a second copy of the card, has its own links.
- An object that changes zones becomes a new object with no memory of its previous existence (400.7).""",
    ),
    Playbook(
        "faces",
        "Face-down, double-faced and split cards",
        ("708", "709", "712", "701.27", "701.28"),
        r"\b(face[- ]down|manifest|morph|disguise|cloak|double-faced|transform|modal|//|split card|adventure|mdfc)",
        """- A face-down permanent or spell is a 2/2 with no name, text, subtypes or mana cost (708.2). Its real abilities, including replacement effects, don't exist while it's face down.
- A double-faced card outside the battlefield and stack has only its front face's characteristics (712.8a). A double-faced permanent can't be turned face down (712.16), and a face-down double-faced permanent can't transform (712.15a).
- A split card has both halves' characteristics combined in every zone except the stack (709.4); the player picks one half to cast (709.3).""",
    ),
    Playbook(
        "combat",
        "Combat damage",
        ("506", "509", "510", "702.19", "702.7", "702.4"),
        r"\b(attack|block|combat damage|first strike|double strike|trample|deathtouch)",
        """- First strike or double strike creates a separate first combat damage step; state-based actions happen between the two steps (510.1, 510.2, 704.3).
- Trample needs only lethal damage assigned to blockers before the rest goes to the player (702.19b); damage is assigned before any replacement effect changes how much is dealt (510.1).
- A creature removed from combat deals and receives no combat damage (506.4).""",
    ),
)


def select(question: str, rule_ids: list[str], limit: int = 3) -> list[Playbook]:
    """Playbooks for this question, most relevant first (rule-section matches before word matches)."""
    by_rules = [p for p in PLAYBOOKS if any(r.startswith(p.sections) for r in rule_ids if not r.startswith("glossary:"))]
    by_words = [p for p in PLAYBOOKS if p not in by_rules and re.search(p.words, question, re.I)]
    return (by_rules + by_words)[:limit]


def render(playbooks: list[Playbook]) -> str:
    if not playbooks:
        return ""
    parts = ["PLAYBOOKS (procedure reminders; the rule excerpts above are the authority)"]
    for p in playbooks:
        parts.append(f"{p.title}:\n{p.text}")
    return "\n\n".join(parts)
