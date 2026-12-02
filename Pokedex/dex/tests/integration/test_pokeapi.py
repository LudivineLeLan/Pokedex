from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase


def fake_response(data):
    response = MagicMock()
    response.json.return_value = data
    return response


class PokeApiViewTests(SimpleTestCase):

    @patch("dex.views.requests.get")
    def test_list_page_displays_the_251_pokemon_of_the_api(self, mock_get):
        results = [{"name": "bulbasaur"}] + [
            {"name": f"pokemon-{i}"} for i in range(2, 252)
        ]
        mock_get.return_value = fake_response({"results": results})

        response = self.client.get("/dex/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bulbasaur")
        self.assertContains(response, 'data-name="pokemon-251"')
        self.assertContains(response, "data-name=", count=251)
        mock_get.assert_called_once_with("https://pokeapi.co/api/v2/pokemon?limit=251")

    @patch("dex.views.requests.get")
    def test_detail_page_displays_the_data_of_the_api(self, mock_get):
        mock_get.return_value = fake_response(
            {
                "id": 1,
                "name": "bulbasaur",
                "height": 7,
                "weight": 69,
                "base_experience": 64,
                "types": [{"type": {"name": "grass"}}],
                "abilities": [{"ability": {"name": "overgrow"}, "is_hidden": False}],
                "stats": [{"stat": {"name": "hp"}, "base_stat": 45}],
                "sprites": {"front_default": "https://example.com/1.png"},
                "cries": {},
            }
        )

        response = self.client.get("/dex/detail/1/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bulbasaur")
        self.assertContains(response, "grass")
        self.assertContains(response, "70 cm")
        mock_get.assert_called_once_with("https://pokeapi.co/api/v2/pokemon/1")