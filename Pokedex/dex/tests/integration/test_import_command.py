from io import StringIO
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.test import TestCase

from dex.models import Move, PokemonSpecies, Type

REQUESTS_GET = "dex.management.commands.import_pokemons.requests.get"


def make_response(data, status_code=200):
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = data
    return response


def pokemon_payload(pokedex_id):
    is_first = pokedex_id == 1
    return {
        "id": pokedex_id,
        "name": "bulbasaur" if is_first else f"pokemon-{pokedex_id}",
        "height": 7,
        "weight": 69,
        "base_experience": 64,
        "stats": [
            {"stat": {"name": "hp"}, "base_stat": 45},
            {"stat": {"name": "attack"}, "base_stat": 49},
            {"stat": {"name": "defense"}, "base_stat": 50},
            {"stat": {"name": "special-attack"}, "base_stat": 65},
            {"stat": {"name": "special-defense"}, "base_stat": 66},
            {"stat": {"name": "speed"}, "base_stat": 40},
        ],
        "types": (
            [{"type": {"name": "grass"}}, {"type": {"name": "poison"}}]
            if is_first
            else [{"type": {"name": "normal"}}]
        ),
        "moves": [
            {"move": {"name": "tackle", "url": "https://pokeapi.co/api/v2/move/33/"}},
            {"move": {"name": "growl", "url": "https://pokeapi.co/api/v2/move/45/"}},
        ],
    }


def make_fake_get(failing_ids=()):

    def fake_get(url):
        if "/move/33/" in url:
            return make_response(
                {"type": {"name": "normal"}, "power": 40, "accuracy": 100, "pp": 35}
            )
        if "/move/45/" in url:
            return make_response(
                {"type": {"name": "normal"}, "power": None, "accuracy": 100, "pp": 40}
            )
        pokedex_id = int(url.rstrip("/").split("/")[-1])
        if pokedex_id in failing_ids:
            return make_response({}, status_code=404)
        return make_response(pokemon_payload(pokedex_id))

    return fake_get


def run_import():
    output = StringIO()
    call_command("import_pokemons", stdout=output)
    return output.getvalue()


class ImportPokemonsCommandTests(TestCase):
    @patch(REQUESTS_GET)
    def test_imports_pokemon_with_stats_types_and_moves(self, mock_get):
        mock_get.side_effect = make_fake_get()

        run_import()

        self.assertEqual(PokemonSpecies.objects.count(), 251)
        bulbasaur = PokemonSpecies.objects.get(pokedex_id=1)
        self.assertEqual(bulbasaur.name, "bulbasaur")
       
        self.assertEqual(bulbasaur.hp_base, 45)
        self.assertEqual(bulbasaur.attack_base, 49)
        self.assertEqual(bulbasaur.defense_base, 50)
        self.assertEqual(bulbasaur.special_attack_base, 65)
        self.assertEqual(bulbasaur.special_defense_base, 66)
        self.assertEqual(bulbasaur.speed_base, 40)
        self.assertEqual(
            set(bulbasaur.types.values_list("name", flat=True)),
            {"grass", "poison"},
        )
        self.assertEqual(Move.objects.get(name="tackle").power, 40)
        self.assertIsNone(Move.objects.get(name="growl").power)

        self.assertEqual(mock_get.call_count, 253)

    @patch(REQUESTS_GET)
    def test_running_the_import_twice_does_not_create_duplicates(self, mock_get):
        mock_get.side_effect = make_fake_get()

        run_import()
        run_import()

        self.assertEqual(PokemonSpecies.objects.count(), 251)
        self.assertEqual(Move.objects.count(), 2)
        self.assertEqual(Type.objects.count(), 3)

    @patch(REQUESTS_GET)
    def test_import_skips_a_pokemon_when_the_api_returns_an_error(self, mock_get):
        mock_get.side_effect = make_fake_get(failing_ids={5})

        output = run_import()

        self.assertEqual(PokemonSpecies.objects.count(), 250)
        self.assertFalse(PokemonSpecies.objects.filter(pokedex_id=5).exists())
        self.assertIn("Impossible de récupérer le Pokémon #5", output)