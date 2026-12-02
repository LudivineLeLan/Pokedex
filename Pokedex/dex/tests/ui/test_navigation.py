
from unittest.mock import MagicMock, patch

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from dex.models import PokemonSpecies, Team, TeamMember


def make_driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,900")
    options.page_load_strategy = "eager"
    return webdriver.Chrome(options=options)


class BrowserTestCase(StaticLiveServerTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.browser = make_driver()
        cls.addClassCleanup(cls.browser.quit)


class PokedexSearchTests(BrowserTestCase):
    def setUp(self):
        names = ["bulbasaur", "ivysaur", "venusaur"] + [
            f"pokemon-{i}" for i in range(4, 252)
        ]
        response = MagicMock()
        response.json.return_value = {"results": [{"name": n} for n in names]}

        patcher = patch("dex.views.requests.get", return_value=response)
        patcher.start()
        self.addCleanup(patcher.stop)

    def visible_names(self):
        cards = self.browser.find_elements(By.CSS_SELECTOR, ".card:not([hidden])")
        return [card.get_attribute("data-name") for card in cards]

    def test_search_filters_the_list_and_restores_it(self):
        self.browser.get(f"{self.live_server_url}/dex/")
        self.assertEqual(len(self.visible_names()), 251)

        search = self.browser.find_element(By.ID, "search")
        search.send_keys("SAUR")
        self.assertEqual(self.visible_names(), ["bulbasaur", "ivysaur", "venusaur"])

        search.send_keys(Keys.BACKSPACE * 4)

        self.assertEqual(len(self.visible_names()), 251)


class BattleJourneyTests(BrowserTestCase):
    """Parcours complet : formulaire de combat, attaques, victoire."""

    def setUp(self):
        self.create_team("Rouge", 1)
        self.create_team("Bleue", 6)

        for target in ("dex.views.random.uniform", "dex.views.random.random"):
            patcher = patch(target, return_value=1.0)
            patcher.start()
            self.addCleanup(patcher.stop)

    def create_team(self, name, first_pokedex_id):
        team = Team.objects.create(name=name)
        for position in range(1, 6):
            pokedex_id = first_pokedex_id + position - 1
            pokemon = PokemonSpecies.objects.create(
                pokedex_id=pokedex_id,
                name=f"pokemon-{pokedex_id}",
                height=10,
                weight=100,
                base_experience=50,
                hp_base=30,
                attack_base=60,
                defense_base=20,
            )
            TeamMember.objects.create(team=team, pokemon=pokemon, position=position)

    def attack_until_the_battle_ends(self):
        for _ in range(30):
            buttons = self.browser.find_elements(
                By.CSS_SELECTOR, ".battle-attack"
            )

            if not buttons:
                return

            hp_elements = self.browser.find_elements(
                By.CSS_SELECTOR, ".fighter-box__hp"
            )
            previous_hp = [element.text for element in hp_elements]

            buttons[0].click()

            # Wait until the previous page elements become stale.
            WebDriverWait(self.browser, 10).until(
                EC.staleness_of(hp_elements[0])
            )

            # Wait until the new page displays updated HP values.
            WebDriverWait(self.browser, 10).until(
                lambda browser: self.battle_hp_changed(browser, previous_hp)
            )

        self.fail("Le combat ne se termine pas")

    def battle_hp_changed(self, browser, previous_hp):
        try:
            current_hp = [
                element.text
                for element in browser.find_elements(
                    By.CSS_SELECTOR, ".fighter-box__hp"
                )
            ]
        except StaleElementReferenceException:
            return False

        return len(current_hp) == 2 and current_hp != previous_hp

    def test_player_can_start_a_battle_against_the_ai_and_win(self):
        self.browser.get(f"{self.live_server_url}/dex/battles/")
        Select(self.browser.find_element(By.ID, "id_team_one")).select_by_visible_text(
            "Rouge"
        )
        Select(self.browser.find_element(By.ID, "id_team_two")).select_by_visible_text(
            "Bleue"
        )
        Select(self.browser.find_element(By.ID, "id_mode")).select_by_value("ai")
        self.browser.find_element(By.CSS_SELECTOR, "button[type=submit]").click()
        WebDriverWait(self.browser, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".battle-attack"))
        )

        self.attack_until_the_battle_ends()

        page_text = self.browser.find_element(By.TAG_NAME, "body").text
        self.assertIn("Victoire de Rouge !", page_text)
