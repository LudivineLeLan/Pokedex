from django.test import TestCase
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone
from unittest.mock import patch
from dex.models import Battle, PokemonSpecies, Team, TeamMember


class TeamModelTests(TestCase):
    def setUp(self):
        self.team = Team.objects.create(name="Kanto")

    def test_team_can_be_created_without_an_account(self):
        self.assertEqual(self.team.name, "Kanto")

    def create_pokemon(self, pokedex_id):
        return PokemonSpecies.objects.create(
            pokedex_id=pokedex_id,
            name=f"pokemon-{pokedex_id}",
            height=10,
            weight=100,
            base_experience=50,
        )

    def test_team_can_contain_five_distinct_pokemon_in_distinct_positions(self):
        for position in range(1, 6):
            TeamMember.objects.create(
                team=self.team,
                pokemon=self.create_pokemon(position),
                position=position,
            )

        self.assertTrue(self.team.is_full)

    def test_team_member_position_cannot_exceed_five(self):
        member = TeamMember(
            team=self.team,
            pokemon=self.create_pokemon(1),
            position=6,
        )

        with self.assertRaises(ValidationError):
            member.full_clean()

        with self.assertRaises(IntegrityError):
            TeamMember.objects.create(
                team=self.team,
                pokemon=member.pokemon,
                position=6,
            )

    def test_same_pokemon_cannot_be_added_twice_to_a_team(self):
        pokemon = self.create_pokemon(1)
        TeamMember.objects.create(team=self.team, pokemon=pokemon, position=1)

        with self.assertRaises(IntegrityError):
            TeamMember.objects.create(team=self.team, pokemon=pokemon, position=2)

class BattleModelTests(TestCase):
    def setUp(self):
        self.team_one = Team.objects.create(name="Red")
        self.team_two = Team.objects.create(name="Blue")

    def test_battle_starts_pending_without_a_winner(self):
        battle = Battle.objects.create(
            team_one=self.team_one,
            team_two=self.team_two,
            mode=Battle.Mode.PLAYER_VS_AI,
        )

        self.assertEqual(battle.status, Battle.Status.PENDING)
        self.assertIsNone(battle.winner)

    def test_battle_teams_must_be_different(self):
        with self.assertRaises(IntegrityError):
            Battle.objects.create(
                team_one=self.team_one,
                team_two=self.team_one,
                mode=Battle.Mode.PLAYER_VS_PLAYER,
            )

    def test_finished_battle_requires_a_winner(self):
        with self.assertRaises(IntegrityError):
            Battle.objects.create(
                team_one=self.team_one,
                team_two=self.team_two,
                mode=Battle.Mode.PLAYER_VS_PLAYER,
                status=Battle.Status.FINISHED,
            )

    def test_finished_battle_can_record_its_winner(self):
        battle = Battle.objects.create(
            team_one=self.team_one,
            team_two=self.team_two,
            mode=Battle.Mode.PLAYER_VS_PLAYER,
            status=Battle.Status.FINISHED,
            winner=Battle.Winner.TEAM_TWO,
            finished_at=timezone.now(),
        )

        self.assertEqual(battle.winner, Battle.Winner.TEAM_TWO)