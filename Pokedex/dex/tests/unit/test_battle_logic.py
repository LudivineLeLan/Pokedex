from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from dex.views import _apply_battle_attack


def make_combatant(attack_base=0, defense_base=0, hp_remaining=0):
    return SimpleNamespace(
        pokemon=SimpleNamespace(
            attack_base=attack_base,
            defense_base=defense_base,
        ),
        hp_remaining=hp_remaining,
        save=MagicMock(),
    )


class ApplyBattleAttackTests(SimpleTestCase):
    @patch("dex.views.random.uniform", return_value=1.0)
    @patch("dex.views.random.random", return_value=1.0)
    def test_base_damage(self, mock_random, mock_uniform):
        attacker = make_combatant(attack_base=60)
        defender = make_combatant(defense_base=20, hp_remaining=100)

        damage, critical = _apply_battle_attack(attacker, defender)

        self.assertEqual(damage, 25)
        self.assertFalse(critical)
        self.assertEqual(defender.hp_remaining, 75)

    @patch("dex.views.random.uniform", return_value=1.0)
    @patch("dex.views.random.random", return_value=0.0)
    def test_critical_hit_multiplies_damage_by_one_and_a_half(
        self, mock_random, mock_uniform
    ):
        attacker = make_combatant(attack_base=60)
        defender = make_combatant(defense_base=20, hp_remaining=100)

        damage, critical = _apply_battle_attack(attacker, defender)

        # 25 * 1.5 = 37.5, tronque a 37 par int()
        self.assertEqual(damage, 37)
        self.assertTrue(critical)
        self.assertEqual(defender.hp_remaining, 63)

    @patch("dex.views.random.uniform", return_value=0.85)
    @patch("dex.views.random.random", return_value=1.0)
    def test_damage_is_at_least_one(self, mock_random, mock_uniform):
        attacker = make_combatant(attack_base=0)
        defender = make_combatant(defense_base=100, hp_remaining=10)

        damage, _ = _apply_battle_attack(attacker, defender)

        self.assertEqual(damage, 1)
        self.assertEqual(defender.hp_remaining, 9)

    @patch("dex.views.random.uniform", return_value=1.0)
    @patch("dex.views.random.random", return_value=1.0)
    def test_hp_never_goes_below_zero(self, mock_random, mock_uniform):
        attacker = make_combatant(attack_base=60)
        defender = make_combatant(defense_base=20, hp_remaining=10)

        _apply_battle_attack(attacker, defender)

        self.assertEqual(defender.hp_remaining, 0)