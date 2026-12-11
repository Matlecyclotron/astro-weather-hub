# CLAUDE.md — Écran astro / météo de l'espace

Le propriétaire du projet (Mathieu) écrit en français : réponds en français.

## Objectif

Un cadre e-ink posé chez soi, alimenté sur secteur, qui affiche :
- **à gauche, en couleur :** les 8 planètes du système solaire en vue 3D simulée, à leurs positions réelles du jour ;
- **à droite, en monochrome :** la météo de l'espace des 7 derniers jours (NASA DONKI), puis un panneau **fictif** des prochaines navettes Toulouse → Lune.

## Matériel

- Pimoroni **Inky Frame 7.3"**, écran 800×480. Le cadre de Mathieu (reçu en décembre 2026) est le modèle récent : **Pico 2 W (RP2350) et panneau Spectra 6 couleurs** (noir, blanc, vert, bleu, rouge, jaune : index 0 à 5 comme l'ancien panneau, **pas d'orange**, les index 6 et 7 sortent en jaune), pilote `DISPLAY_INKY_FRAME_SPECTRA_7`. L'ancien modèle (Pico W, 7 couleurs avec orange, `DISPLAY_INKY_FRAME_7`) reste géré : `config.ECRAN = "auto"` choisit selon la carte. Sur Spectra, `layout.ORANGE_NATIF = False` et Jupiter est tramé rouge/jaune. Un rafraîchissement prend environ 30 à 40 s.
- Firmware **MicroPython Pimoroni pour Inky Frame**, qui fournit `picographics` et `inky_frame` : fichier `pico2_w_inky-…-with-filesystem.uf2` pour le Pico 2 W (le disque BOOTSEL s'appelle alors `RP2350`).
- Les polices du firmware (`bitmap8`…) n'ont que l'ASCII : le projet a **sa propre police bitmap avec accents** (voir « Police avec accents »).

## Architecture

Tout le code du Pico est dans `pico/`. La maquette PC réutilise ces mêmes modules sans les modifier.

| Module | Rôle |
|---|---|
| `config.py` | Lit en dernier `config_local.py` s'il existe (**ignoré par git** : clé NASA perso, jamais dans `config.py`). `ECRAN` (`auto` / `spectra` / `classique`), Wi-Fi (et portail : `PORTAIL_NOM`, `PORTAIL_MOT_DE_PASSE`, `PORTAIL_DELAI_MIN`), fuseau (`UTC_OFFSET`, `EU_DST`, France par défaut), `NASA_API_KEY`, `DONKI_BASE`, `DONKI_DAYS`, `REFRESH_MINUTES` |
| `net.py` | Wi-Fi, NTP (`sync_time`, `utc_now`), `open_url()` : GET HTTPS en **HTTP/1.0** lu en flux |
| `spaceweather.py` | Dates sans `datetime` (`days_from_civil`, heure d'été UE), URLs DONKI, `scan()` = lecteur JSON en flux, analyse FLR / GST / CME, `assemble()` → dictionnaire `sw` |
| `shuttles.py` | Horaires fictifs déterministes des navettes (LCG maison, une graine par jour) |
| `astro.py` | Positions du Soleil, de la Lune et des 8 planètes (éléments de Standish J2000 + équation du centre) |
| `layout.py` | Tout le dessin 800×480. N'utilise que l'API PicoGraphics : `set_pen`, `clear`, `rectangle`, `circle`, `line`, `pixel`, `triangle`, `text`, `measure_text`. Tout texte passe par `_text` / `_width` (police du projet), jamais `d.text` directement |
| `police.py` | Police bitmap avec accents, **commune avec taxo-explore** (garder les deux copies identiques, ainsi que `pc/polices.py`). Fichiers `pico/polices/sans-gras-1..5.bin` (un par valeur de `scale`) |
| `portail.py` | Portail captif de configuration du Wi-Fi, **commun avec taxo-explore** (n'importe rien du projet : garder les deux copies identiques). Point d'accès WPA2, faux DNS, formulaire, identifiants dans `/wifi.txt` sur la flash |
| `main.py` | Démarrage : portail si aucun identifiant (`/wifi.txt`, sinon `config.py`), si la box refuse, ou si le bouton E est maintenu ; puis `machine.reset()`. Boucle : Wi-Fi → NTP → DONKI → `layout.draw_screen(display, sw)` → `display.update()` → Wi-Fi coupé → attente. Après le démarrage, une box injoignable donne un bandeau d'erreur, pas le portail |

`pc/simulateur.py` (serveur, bibliothèque standard) et `pc/simulateur.html` forment un simulateur web local qui importe `render_mockup` et les modules du Pico.

Le fichier `pc/render_mockup.py` fournit `FakePicoGraphics`, une imitation de PicoGraphics basée sur Pillow. Il génère aussi de fausses réponses DONKI au format réel, qui passent par le même `scan()`.

**Règle :** `layout.py`, `astro.py`, `spaceweather.py` et `shuttles.py` doivent rester compatibles MicroPython. Pas de `datetime`, pas de f-strings complexes, pas de `random` (son comportement diffère entre CPython et MicroPython), pas de bibliothèque externe. Si tu utilises une nouvelle primitive de dessin, ajoute-la aussi à `FakePicoGraphics`.

## Commandes

```bash
pip install pillow
python pc/render_mockup.py                         # maquette, données DONKI fictives (2026-12-02 18:00 UTC)
python pc/render_mockup.py --heure 22:30           # autre heure UTC (fait changer les navettes)
python pc/render_mockup.py --date 2027-06-10 --vive -o pc/maquette_juin_2027.png
python pc/render_mockup.py --live                  # vraies données NASA DONKI
python pc/render_mockup.py --spectra               # panneau Spectra (sans orange) → pc/maquette_spectra.png avec -o
python pc/render_mockup.py --panne FLR            # services DONKI en panne (FLR, GST, CME)
python pc/render_mockup.py --portail --vive       # écran du portail de configuration du Wi-Fi
python pc/test_portail.py                          # test du portail sous CPython (DNS, redirections, formulaire)
python pc/simulateur.py                            # simulateur web local, http://127.0.0.1:8000
python pc/polices.py --echelles 1 2 3 4 5          # régénère pico/polices/*.bin (taille 5 : chiffre Kp)
mpremote cp pico/*.py :                            # copie sur le Pico
mpremote cp -r pico/polices :                      # et des polices (dossier /polices du Pico)
```

`--vive` utilise des couleurs saturées pour l'écran du PC. Sans cette option, la palette imite les encres réelles, plus ternes. Après chaque changement de mise en page, régénère `pc/maquette.png`, `pc/maquette_couleurs_vives.png` et `pc/maquette_juin_2027.png`, ainsi que `pc/maquette_spectra.png` (`--spectra`), puis regarde le résultat.

## Police avec accents (`pico/police.py`, `pc/polices.py`)

Demandée par Mathieu (décembre 2026), d'abord faite dans taxo-explore ; les deux fichiers sont communs aux deux projets.
- `pc/polices.py` rend sur le PC chaque caractère de **DejaVu Sans Bold** (9 px × `scale`, sans anticrénelage, exactement comme l'ancienne maquette) et l'enregistre en **segments horizontaux** dans `pico/polices/sans-gras-<scale>.bin`. Ici `--echelles 1 2 3 4 5` (le chiffre Kp est en taille 5). Jeu : ASCII, Latin-1, Latin étendu A, ponctuation typographique (337 caractères).
- `pico/police.py` garde la table en mémoire (6 octets par caractère, dichotomie), lit les dessins dans le fichier à la demande et les met en cache ; chaque segment = un `d.rectangle(x, y, n, 1)`. Caractère absent → « ? ». Sans fichier de police → repli sur `bitmap8`, accents retirés (`police.ascii`).
- La maquette passe par le même module : **le rendu PC est celui du cadre**.
- Licence DejaVu (Bitstream Vera + domaine public) dans `pico/polices/LICENCE.txt` ; les fichiers ne portent pas les noms « Bitstream » ni « Vera ».

## Décisions de design (validées par Mathieu, ne pas revenir dessus sans lui demander)

- **Pas d'horloge** : l'écran se rafraîchit trop lentement. Seule la date est affichée.
- **Thème sombre partout** (fond noir).
- **La couleur est réservée au système solaire.** Le panneau droit est **monochrome** : du blanc, et un gris clair obtenu en éteignant 1 pixel sur 4 (`_text_grey`, `_grey_rect`).
- **Soleil** : un simple disque jaune, sans rayons ni contour.
- **Vue 3D simulée** : plan de l'écliptique incliné (`ELEV = 50°`), légère perspective (`DCAM`), planètes du fond plus petites, tri par profondeur, face nuit tramée, anneau de Saturne.
- **Les 8 planètes**, avec des distances en **échelle logarithmique** (`orbit_px`, `R_MIN` / `R_MAX`). La mention « échelle log » figure à l'écran. La Lune n'est qu'un point près de la Terre. Pas de couronne des mois.
- **La saison** (hémisphère nord) s'affiche sous le titre « Système solaire ».
- **Météo spatiale** sur 7 jours glissants : Kp max et niveau NOAA G1–G5 avec jauge (GST), éruptions C/M/X avec graphique log par jour et la plus forte (FLR), CME avec leur nombre, leur vitesse max et l'impact Terre prévu. Sans tempête (DONKI ne recense qu'à partir de Kp 5), l'écran affiche « Calme ». Chaque rubrique a un titre en petites capitales incrusté dans son trait de séparation (`_filet_titre`, choisi en décembre 2026 parmi trois variantes) : « TEMPÊTES GÉOMAGNÉTIQUES », « ÉRUPTIONS SOLAIRES », « ÉJECTIONS DE MASSE CORONALE ».
- **L'encadré Lune et la météo terrestre (Open-Meteo) ont été supprimés** à la demande de Mathieu.
- **Navettes Toulouse → Lune FICTIVES** : les compagnies sont inventées (Selene Express, Capitole Cosmos, Garonne Orbital, Violette Spatiale, Occitanie Lunaire). Ne jamais utiliser de vraies marques. Exception voulue par Mathieu pour son cadre à lui seulement : une liste privée `COMPAGNIES` dans `pico/config_local.py` (ignoré par git) remplace celle de `shuttles.py` ; elle ne doit jamais entrer dans le dépôt, et les maquettes commitées se font sans `--prive`. Chaque jour compte 9 départs entre 6h et 23h30, espacés d'au moins 30 min. Le programme est déterministe par jour et calé sur l'heure locale réelle. Le panneau affiche les 3 prochains départs, avec « dem. » pour ceux du lendemain.

## Contraintes

- **RAM du Pico W** (environ 200 ko libres) : ne jamais faire `json.load` sur une réponse DONKI, car les réponses CME peuvent peser des dizaines de ko. Utiliser `spaceweather.scan()`, qui lit par morceaux de 512 octets et ne garde que les clés listées dans `KEYS`.
- **HTTP/1.0 obligatoire** dans `net.open_url()` : le module `requests` de MicroPython ne gère pas le « chunked ».
- **Quota NASA** : `DEMO_KEY` est comptée par adresse IP : les tests `--live` depuis le PC consomment le quota du cadre (429 Too Many Requests vu le 9 décembre 2026).
- **Quota NASA (suite)** : `DEMO_KEY` est limitée à 30 requêtes par heure et 50 par jour. Une mise à jour fait 3 requêtes, d'où un rafraîchissement toutes les 120 min avec `DEMO_KEY` et toutes les 60 min avec une clé personnelle. Il existe aussi une alternative sans clé, le serveur du CCMC (`kauai.ccmc.gsfc.nasa.gov`), dans `config.py`.
- L'heure vient de NTP (UTC). L'heure locale est calculée avec `UTC_OFFSET` et la règle d'heure d'été européenne.
- Sur fond noir, le bleu réel de l'encre est sombre : la Terre et Neptune ressortent peu.

## Non testé / à vérifier sur le matériel

- Sur le vrai cadre (Pico 2 W, Spectra), vérifiés : firmware, `mpremote`, portail depuis un iPhone (un Samsung S22 n'ouvre pas la page : données mobiles / Wi-Fi intelligent), couleurs 0 à 5 du pilote Spectra. Le rendu complet de l'écran reste à confirmer.
- Premier appel réel à DONKI le 9 décembre 2026 (`--live`) : GST et CME sont lus correctement. **`FLR` répond 404** chez api.nasa.gov, quelles que soient les dates (panne ou changement d'API, à surveiller) ; le serveur du CCMC (`kauai…`) ne répondait pas. Depuis, un service en panne ne bloque plus l'écran : `fetch()` le note dans `sw["missing"]` et son bloc affiche « Indisponible (NASA) » ; le bandeau d'erreur ne reste que si les trois échouent. Maquette : `--panne FLR`. Si FLR manque, les éruptions viennent de la **liste GOES de la NOAA** (`config.FLR_SECOURS`, `services.swpc.noaa.gov/json/goes/primary/xray-flares-7-day.json`, sans clé, ~17 ko, champs `max_time` / `max_class` renommés en `peakTime` / `classType` par `scan_noaa_flares`). Les champs de FLR (`peakTime`, `classType`) restent à confirmer.
- `ssl.SSLContext` ou `ssl.wrap_socket` selon la version du firmware. Le certificat TLS n'est pas vérifié.
- Mémoire réelle pendant `scan()` et le dessin, à mesurer avec `gc.mem_free()`.
- Police du projet sur le Pico : durée du dessin (un `rectangle` par segment de pixels), lecture des fichiers `/polices/*.bin`, `__file__` des modules. Lisibilité du gris tramé et des textes en taille 1.
- Rendu réel de la police `bitmap8` (la maquette l'imite avec DejaVu Sans Bold) et lisibilité du gris tramé.
- Durée de `display.update()` et comportement de `time.sleep` long sur secteur.
- Portail sur le vrai Pico W : paramètres de `WLAN(AP_IF).config` (`ssid`/`key`, repli `essid`/`password`), adresse du point d'accès, ouverture automatique de la page sur Android et iPhone, `select.poll` sur deux sockets, `inky_frame.button_e.read()` au démarrage.
