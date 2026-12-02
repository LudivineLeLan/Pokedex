from django.test import TestCase
from dex.models import Battle, PokemonSpecies, Team, TeamMember



class TeamViewTests(TestCase):
    def setUp(self):
        self.team = Team.objects.create(name="Kanto")
        self.pokemon = PokemonSpecies.objects.create(
            pokedex_id=1,
            name="bulbasaur",
            height=7,
            weight=69,
            base_experience=64,
        )

    def test_team_page_lists_teams_and_create_form(self):
        response = self.client.get("/dex/teams/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Kanto")
        self.assertContains(response, "Créer une équipe")

    def test_can_create_team_without_an_account(self):
        response = self.client.post("/dex/teams/", {"name": "Johto"})

        self.assertRedirects(response, "/dex/teams/")
        self.assertTrue(Team.objects.filter(name="Johto").exists())

    def test_can_add_and_remove_pokemon(self):
        pokemons = [self.pokemon]
        for pokedex_id in (2, 3):
            pokemons.append(
                PokemonSpecies.objects.create(
                    pokedex_id=pokedex_id,
                    name=f"pokemon-{pokedex_id}",
                    height=10,
                    weight=100,
                    base_experience=50,
                )
            )

        for pokemon in pokemons:
            response = self.client.post(
                f"/dex/teams/{self.team.pk}/members/add/",
                {"pokemon": pokemon.pk},
            )
            self.assertRedirects(response, "/dex/teams/")

        member = TeamMember.objects.get(team=self.team, pokemon=pokemons[1])
        response = self.client.post(
            f"/dex/teams/{self.team.pk}/members/{member.pk}/remove/"
        )
        self.assertRedirects(response, "/dex/teams/")
        self.assertFalse(TeamMember.objects.filter(pk=member.pk).exists())
        self.assertEqual(
            list(
                self.team.members.order_by("position").values_list(
                    "position", flat=True
                )
            ),
            [1, 2],
        )

    def test_cannot_add_more_than_five_pokemon(self):
        TeamMember.objects.create(team=self.team, pokemon=self.pokemon, position=1)
        for pokedex_id in range(2, 7):
            pokemon = PokemonSpecies.objects.create(
                pokedex_id=pokedex_id,
                name=f"pokemon-{pokedex_id}",
                height=10,
                weight=100,
                base_experience=50,
            )
            if pokedex_id <= 5:
                TeamMember.objects.create(
                    team=self.team,
                    pokemon=pokemon,
                    position=pokedex_id,
                )

        response = self.client.post(
            f"/dex/teams/{self.team.pk}/members/add/",
            {"pokemon": 6},
            follow=True,
        )

        self.assertEqual(TeamMember.objects.filter(team=self.team).count(), 5)
        self.assertContains(response, "ne peut pas dépasser cinq Pokémon")

    def test_can_delete_team_without_battles(self):
        response = self.client.post(f"/dex/teams/{self.team.pk}/delete/")

        self.assertRedirects(response, "/dex/teams/")
        self.assertFalse(Team.objects.filter(pk=self.team.pk).exists())

    def test_cannot_delete_team_used_in_a_battle(self):
        opponent = Team.objects.create(name="Johto")
        Battle.objects.create(
            team_one=self.team,
            team_two=opponent,
            mode=Battle.Mode.PLAYER_VS_PLAYER,
        )

        response = self.client.post(
            f"/dex/teams/{self.team.pk}/delete/",
            follow=True,
        )

        self.assertTrue(Team.objects.filter(pk=self.team.pk).exists())
        self.assertContains(response, "a participé à un combat")