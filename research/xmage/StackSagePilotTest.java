package org.mage.test.stacksage;

import mage.constants.PhaseStep;
import mage.constants.Zone;
import mage.counters.CounterType;
import org.junit.Test;
import org.mage.test.serverside.base.CardTestPlayerBase;

/**
 * Stack Sage Phase 6 pilot: questions from the hand audit that the LLM judge got wrong,
 * written as XMage scenarios. If XMage's answer matches the gold answer, an engine
 * check could have caught the judge's mistake.
 */
public class StackSagePilotTest extends CardTestPlayerBase {

    // Audit #40: the judge said the Vampire deals damage in the second step and its controller gains 3.
    // Gold: the Vampire dies after first-strike damage, so no life is gained.
    @Test
    public void firstStrikeKillsLifelinkBlockerBeforeItDealsDamage() {
        addCard(Zone.BATTLEFIELD, playerA, "Warclamp Mastiff"); // 1/1 first strike
        addCard(Zone.BATTLEFIELD, playerB, "Vizkopa Vampire"); // 3/1 lifelink
        attack(1, playerA, "Warclamp Mastiff");
        block(1, playerB, "Vizkopa Vampire", "Warclamp Mastiff");
        setStrictChooseMode(true);
        setStopAt(1, PhaseStep.END_COMBAT);
        execute();
        assertGraveyardCount(playerB, "Vizkopa Vampire", 1);
        assertPermanentCount(playerA, "Warclamp Mastiff", 1);
        assertLife(playerB, 20);
    }

    // Audit #99: the judge said nobody sacrifices anything. Gold: Aydan must sacrifice Slum Reaper itself.
    @Test
    public void slumReaperSacrificesItselfWhenAlone() {
        addCard(Zone.BATTLEFIELD, playerA, "Swamp", 4);
        addCard(Zone.HAND, playerA, "Slum Reaper");
        castSpell(1, PhaseStep.PRECOMBAT_MAIN, playerA, "Slum Reaper");
        setChoice(playerA, "Slum Reaper");
        setStopAt(1, PhaseStep.BEGIN_COMBAT);
        execute();
        assertGraveyardCount(playerA, "Slum Reaper", 1);
    }

    // Audit #90: the judge said Vorinclex halves the poison to 0. Gold: Vorinclex doubles the counters
    // Arielle puts on Nico (each Necropede: 1 -> 2), so 4 poison counters.
    @Test
    public void vorinclexDoublesInfectPoison() {
        addCard(Zone.BATTLEFIELD, playerA, "Vorinclex, Monstrous Raider");
        addCard(Zone.BATTLEFIELD, playerA, "Necropede", 2);
        attack(1, playerA, "Necropede");
        attack(1, playerA, "Necropede");
        setStopAt(1, PhaseStep.END_COMBAT);
        execute();
        assertCounterCount(playerB, CounterType.POISON, 4);
    }

    // Audit #51: the judge said Duplicant becomes 4/4 from Skullbriar's counters. Gold: 1/1, because
    // Duplicant's ability sets power/toughness in layer 7b, before counters apply.
    @Test
    public void duplicantIgnoresCountersOnExiledSkullbriar() {
        addCard(Zone.BATTLEFIELD, playerA, "Island", 6);
        addCard(Zone.HAND, playerA, "Duplicant");
        addCard(Zone.BATTLEFIELD, playerB, "Skullbriar, the Walking Grave");
        addCounters(1, PhaseStep.UPKEEP, playerB, "Skullbriar, the Walking Grave", CounterType.P1P1, 3);
        castSpell(1, PhaseStep.PRECOMBAT_MAIN, playerA, "Duplicant");
        setChoice(playerA, true); // "you may exile"
        addTarget(playerA, "Skullbriar, the Walking Grave");
        setStopAt(1, PhaseStep.BEGIN_COMBAT);
        execute();
        assertExileCount(playerB, "Skullbriar, the Walking Grave", 1);
        assertPowerToughness(playerA, "Duplicant", 1, 1);
    }
}
