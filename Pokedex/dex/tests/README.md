# Étape 1
Pour un projet plus lisible, je commence par réorganiser mes dossiers et fichiers, en créant un dossier spécifique pour les tests et des sous-dossiers pour chaque type de tests, et en déplaçant les tests pré-existants au bon endroit.

Avant, tous les tests étaient dans un seul fichier `tests.py` de 346 lignes. Ils sont désormais répartis dans `unit/`, `integration/` et `ui/`. Cela me permet de lancer chaque catégorie séparément, ce qui servira dans le pipeline : les tests rapides pourront tourner à chaque push et les plus lents seulement quand c'est utile.

Je n'ai pas modifié le contenu des 19 tests existants. Seuls les imports ont changé (`from .models` est devenu `from dex.models`), car un chemin relatif ne fonctionne plus depuis un sous-dossier. Les 19 tests passent toujours après le déplacement.

Les tests des modèles sont dans `unit/` parce qu'ils vérifient les règles métier portées par les modèles (cinq Pokémon maximum, pas de doublon), sans passer par les vues. Ils utilisent quand même la base de test de Django, ce ne sont donc pas des tests unitaires purs.

# Étape 2 : ajout des tests supplémentaires
- J'ajoute les tests manquants à mon projet, en commençant par un test unitaire avec test_battle_logic. J'utilise SimpleTestCase, qui interdit d'accéder à la base de données, par sécurité, pour que le test ne touche jamais la base directement. Je choisis de tester chaque partie de la fonction pour couvrir chaque comportement : les dégâts de base, le coup critique, les dégâts minimum de 1 et les PV qui ne descendent pas sous 0.

Ce fichier teste `_apply_battle_attack`, la fonction qui calcule les dégâts, parce que c'est la règle centrale du combat. Elle n'était testée qu'à travers une requête HTTP complète.

Les dégâts dépendent du hasard (variation de 0,85 à 1 et coup critique avec 10 % de chance). J'utilise `@patch` sur `random` pour fixer les valeurs, ce qui rend chaque résultat prévisible. Je n'ai pas créé de Pokémon en base : la fonction lit seulement quelques attributs et appelle `save()`, je fournis de faux combattants avec `SimpleNamespace` et `MagicMock`.

- Je créé désormais 'test_pokeapi.py` qui contient deux tests :

**Page liste** : je simule une réponse avec 251 noms. Je vérifie que la page affiche le premier et le dernier Pokémon, qu'elle contient 251 cartes, et que l'URL appelée est bien `https://pokeapi.co/api/v2/pokemon?limit=251`. Vérifier l'URL permet de détecter une modification accidentelle de la requête.
**Page fiche** : je simule la réponse d'un Pokémon avec seulement les champs que lit le template `details.html`. Je vérifie que la page affiche le nom, le type et la taille convertie (une taille de 7 dans l'API s'affiche "70 cm").

Mes vues utilisent seulement la méthode `.json()` de la réponse. Mon faux objet fournit donc uniquement celle-là, avec un `MagicMock`.

J'utilise `SimpleTestCase` comme pour la logique de combat : ces vues n'utilisent pas la base de données, et si cela change un jour, le test échouera.

Mes vues ne gèrent pas le cas où PokéAPI renvoie une réponse inattendue ou ne répond pas. Dans la vue `second_gen`, la réponse est lue directement avec `.json()` puis on accède à la clé `results`, sans vérifier le statut de la réponse. Si l'API renvoie une erreur, la page liste plante avec une `KeyError`, donc une erreur 500 pour l'utilisateur. Les appels n'ont pas non plus de `timeout` : si l'API est lente, la page reste bloquée.

Je ne teste pas ce cas, car le test échouerait : il décrirait un comportement que le code n'a pas. Écrire un test qui accepte le plantage reviendrait à le présenter comme un comportement voulu. J'ai choisi de ne pas modifier le code des vues pour l'instant, et je note cette limite. Une correction possible serait de vérifier le statut de la réponse et d'afficher un message d'erreur, puis d'ajouter le test correspondant.

- J'ajoute le fichier 'test_import_command.py' qui contient trois tests :

**Import complet** : les 251 Pokémon sont créés avec leurs stats, leurs types et leurs attaques, et une attaque déjà connue n'est pas redemandée à l'API (253 appels en tout). Chaque stat a une valeur différente dans mon faux Pokémon, pour détecter une inversion entre deux stats.
**Import lancé deux fois** : la commande est faite pour être relancée, donc je vérifie qu'elle ne crée pas de doublons.
**Erreur de l'API** : si PokéAPI renvoie une erreur pour un Pokémon, la commande l'ignore, affiche un avertissement et continue avec les autres.
La commande `import_pokemons` remplit la base à partir de PokéAPI. Elle est indispensable, car les équipes utilisent les Pokémon stockés localement. Comme pour les vues, je remplace `requests.get` avec `@patch`, mais ici la commande appelle des URL différentes (une par Pokémon, une par attaque). J'utilise donc `side_effect` avec une fonction qui répond selon l'URL demandée, au lieu d'une réponse fixe.

Je garde la vraie base de test de Django (`TestCase`), car ce que je vérifie, c'est ce qui est écrit en base.

Je ne teste pas la limite aux 10 premières attaques, car c'est une optimisation pour ménager l'API et non une règle de jeu.

- Enfin, j'ajoute les tests UI avec Selenium. Ceux-ci lancent un vrai navigateur (Chrome) pour piloter l'application comme un vrai utilisateur. Comme ils sont plus lents, je n'en ai écris que deux. 

**Recherche dans la liste** : la recherche est écrite en JavaScript dans la page, et le client de test de Django n'exécute pas de JavaScript. Seul un navigateur peut la tester. Le test vérifie que la saisie filtre les cartes sans tenir compte de la casse et que l'effacement les réaffiche toutes.
**Parcours de combat** : un navigateur remplit le formulaire, lance un combat contre l'IA, clique sur "Attaquer" jusqu'à la fin et vérifie la victoire. C'est le scénario principal du projet.

J'utilise `StaticLiveServerTestCase`, qui lance un vrai serveur et sert aussi les fichiers CSS. Chrome tourne en mode headless (sans fenêtre), nécessaire pour le pipeline. Je règle `page_load_strategy` sur `eager` pour ne pas dépendre des polices Google et des images externes.

Je mocke `requests.get` comme pour les tests d'intégration : le serveur de test tourne dans le même processus que le test, donc le mock s'applique aussi aux requêtes du navigateur. Je fixe aussi le hasard du combat, pour que le vainqueur soit toujours le même.

Après chaque clic sur "Attaquer", la page se recharge. J'utilise deux attentes explicites pour gérer ce rechargement : `staleness_of` vérifie que l'ancien élément HTML n'est plus présent dans le document, puis `WebDriverWait` attend que les nouveaux éléments affichent des PV différents. Cela évite de lire des éléments qui appartiennent à l'ancienne page et limite les erreurs liées au timing du navigateur. La boucle d'attaques est limitée à 30 passages, pour qu'un bug qui bloque le combat fasse échouer le test au lieu de le bloquer indéfiniment.


# Étape 3 : Choix du pipeline CI

J'ai choisi de conserver les étapes séparées (vérification Django, tests unitaires, tests d'intégration et tests UI) plutôt que de lancer une seule commande globale. En cas d'échec, les journaux indiquent directement quelle catégorie pose problème. Les tests UI sont lancés en dernier, car ils démarrent un serveur et un vrai navigateur, et sont plus lents que les autres.

Les deux pipelines utilisent `uv` et `uv.lock` afin de reprendre les dépendances déjà déclarées par le projet. L'option `--locked` évite qu'un build modifie le verrou ou utilise une résolution différente : si `pyproject.toml` et `uv.lock` ne sont plus cohérents, la CI échoue et signale qu'il faut mettre à jour le verrou dans le dépôt. J'installe tous les groupes de dépendances, y compris `dev`, parce que Selenium y est déclaré.

J'utilise la version Python de `.python-version` pour éviter que la CI teste une version différente de celle choisie pour le projet. Je vérifie d'abord la configuration avec `manage.py check`, puis j'exécute les tests depuis le dossier `Pokedex/`, là où se trouve `manage.py`.

Chrome doit être installé séparément dans chaque environnement CI, car les tests Selenium ont besoin d'un navigateur réel même s'il est lancé sans fenêtre. Dans Docker, Chrome ne peut pas créer ses espaces de noms Linux ; l'option `--no-sandbox` est donc nécessaire dans cet environnement. Je limite son utilisation au navigateur de test dans le conteneur Jenkins. `--disable-dev-shm-usage` évite aussi les problèmes liés à la mémoire partagée limitée du conteneur.

Le `Jenkinsfile` reprend les mêmes commandes que le workflow GitHub Actions, mais Jenkins ne lit pas le fichier `.github/workflows/ci.yml`. Le `Dockerfile.jenkins` ajoute `uv` et Chrome à l'image Jenkins officielle, qui ne fournit pas ces outils. Pour Jenkins, les déclencheurs sont donc configurés dans le job ; les pull requests nécessitent un job Multibranch dédié.

J'ai configuré Jenkins pour récupérer le dépôt GitHub et exécuter le pipeline à partir du `Jenkinsfile`. J'ai activé le déclencheur `GitHub hook trigger for GITScm polling` dans la configuration du job.

Pour automatiser le lancement du pipeline, j'ai également préparé un webhook dans les paramètres du dépôt GitHub. Son URL pointe vers l'endpoint de Jenkins : `http://localhost:8082/github-webhook/`.

Cependant, Jenkins tourne dans un conteneur Docker sur ma machine locale. GitHub ne peut pas accéder à cette adresse, car `localhost` désigne la machine qui effectue la requête, et non mon ordinateur. Le webhook ne peut donc pas déclencher le pipeline automatiquement dans cette configuration.

Il faudrait exposer Jenkins sur Internet avec un outil comme ngrok pour permettre à GitHub de lui envoyer ses notifications. Je n'ai pas réalisé cette étape, conformément au périmètre de l'exercice.

## Lancer les tests
Depuis le dossier `Pokedex/` :

```bash
uv run python manage.py test                        # tous les tests
uv run python manage.py test dex.tests.unit         # tests unitaires
uv run python manage.py test dex.tests.integration  # tests d'intégration
```