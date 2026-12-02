from django.test import TestCase
from unittest.mock import patch
from dex.models import Battle, BattlePokemon, PokemonSpecies, Team, TeamMember

class BattleViewTests(TestCase):
    def setUp(self):
        self.team_one = self.create_team("Rouge", 1)
        self.team_two = self.create_team("Bleue", 6)

    def create_team(self, name, first_pokedex_id):
        team = Team.objects.create(name=name)
        for position in range(1, 6):
            pokemon = PokemonSpecies.objects.create(
                pokedex_id=first_pokedex_id + position - 1,
                name=f"pokemon-{first_pokedex_id + position - 1}",
                height=10,
                weight=100,
                base_experience=50,
                hp_base=30,
                attack_base=60,
                defense_base=20,
            )
            TeamMember.objects.create(
                team=team,
                pokemon=pokemon,
                position=position,
            )
        return team

    def start_battle(self, mode):
        return self.client.post(
            "/dex/battles/",
            {
                "team_one": self.team_one.pk,
                "team_two": self.team_two.pk,
                "mode": mode,
            },
        )

    def test_battles_page_shows_full_team_form(self):
        response = self.client.get("/dex/battles/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Lancer le combat")
        self.assertContains(response, "Rouge")

    def test_only_full_teams_can_start_a_battle(self):
        incomplete_team = Team.objects.create(name="Incomplète")

        response = self.client.post(
            "/dex/battles/",
            {
                "team_one": self.team_one.pk,
                "team_two": incomplete_team.pk,
                "mode": Battle.Mode.PLAYER_VS_PLAYER,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Battle.objects.count(), 0)


    @patch("dex.views.random.uniform", return_value=1.0)
    @patch("dex.views.random.random", return_value=1.0)
    def test_player_battle_alternates_turns_and_saves_damage(self, mock_random, mock_uniform):
        response = self.start_battle(Battle.Mode.PLAYER_VS_PLAYER)
        battle = Battle.objects.get()
        self.assertRedirects(
            response,
            f"/dex/battles/{battle.pk}/",
        )
        self.assertEqual(BattlePokemon.objects.filter(battle=battle).count(), 10)

        response = self.client.get(f"/dex/battles/{battle.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Attaquer")

        response = self.client.post(f"/dex/battles/{battle.pk}/attack/")

        self.assertRedirects(response, f"/dex/battles/{battle.pk}/#arena")
        battle.refresh_from_db()
        self.assertEqual(battle.current_turn, Battle.Winner.TEAM_TWO)
        first_opponent = BattlePokemon.objects.get(
            battle=battle,
            side=Battle.Winner.TEAM_TWO,
            position=1,
        )
        self.assertEqual(first_opponent.hp_remaining, 5)

        self.client.post(f"/dex/battles/{battle.pk}/attack/")
        battle.refresh_from_db()
        self.assertEqual(battle.current_turn, Battle.Winner.TEAM_ONE)

    @patch("dex.views.random.uniform", return_value=1.0)
    @patch("dex.views.random.random", return_value=1.0)
    def test_ai_attacks_automatically_after_the_player(self, mock_random, mock_uniform):
        self.start_battle(Battle.Mode.PLAYER_VS_AI)
        battle = Battle.objects.get()

        self.client.post(f"/dex/battles/{battle.pk}/attack/")

        self.assertEqual(
            BattlePokemon.objects.get(
                battle=battle,
                side=Battle.Winner.TEAM_TWO,
                position=1,
            ).hp_remaining,
            5,
        )
        self.assertEqual(
            BattlePokemon.objects.get(
                battle=battle,
                side=Battle.Winner.TEAM_ONE,
                position=1,
            ).hp_remaining,
            5,
        )
        battle.refresh_from_db()
        self.assertEqual(battle.current_turn, Battle.Winner.TEAM_ONE)

    def test_battle_finishes_when_all_opposing_pokemon_are_defeated(self):
        self.start_battle(Battle.Mode.PLAYER_VS_AI)
        battle = Battle.objects.get()
        BattlePokemon.objects.filter(
            battle=battle,
            side=Battle.Winner.TEAM_TWO,
        ).update(hp_remaining=0)
        BattlePokemon.objects.filter(
            battle=battle,
            side=Battle.Winner.TEAM_TWO,
            position=1,
        ).update(hp_remaining=1)

        self.client.post(f"/dex/battles/{battle.pk}/attack/")

        battle.refresh_from_db()
        self.assertEqual(battle.status, Battle.Status.FINISHED)
        self.assertEqual(battle.winner, Battle.Winner.TEAM_ONE)
