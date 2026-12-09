# Écran astro / météo de l'espace (Inky Frame 7.3" / Pico W)

Thème sombre. À gauche, en couleur : les 8 planètes du système solaire en vue 3D simulée
(orbites inclinées à 50°, perspective, planètes éclairées côté Soleil, anneau de Saturne,
Lune en point près de la Terre). Les distances sont en **échelle logarithmique** : à l'échelle
réelle, Mercure, Vénus, la Terre et Mars tiendraient en 15 px autour du Soleil.
À droite, en monochrome : la météo de l'espace des 7 derniers jours (NASA DONKI).
Pas d'heure affichée.

## Données affichées (NASA DONKI)

| Bloc | Endpoint | Ce qui est montré |
|---|---|---|
| Géomagnétisme | `GST` | Kp max observé, niveau de tempête NOAA (G1–G5), jauge 0–9 |
| Éruptions solaires | `FLR` | nombre (X / M / C), classe max par jour (graphe log), plus forte éruption |
| Éjections de masse coronale | `CME` | nombre, vitesse max, impact Terre prévu (modèle WSA-ENLIL) |

En bas à droite : un **panneau de départs fictif** des 3 prochaines navettes Toulouse → Lune
(compagnie, numéro, heure), généré par `pico/shuttles.py` à partir de l'heure réelle. Les
compagnies sont inventées ; le programme de chaque jour est déterministe (même tableau sur le
Pico et la maquette, pas de changement d'un rafraîchissement à l'autre).

DONKI ne recense que les tempêtes à partir de Kp 5 : sans tempête, l'écran affiche « Calme ».

## Fichiers

| Fichier | Rôle |
|---|---|
| `pico/config.py` | Wi-Fi, fuseau (**France par défaut**), clé NASA, fenêtre, rafraîchissement |
| `pico/net.py` | Wi-Fi, heure NTP, requête HTTPS lue en flux (HTTP/1.0) |
| `pico/spaceweather.py` | URLs DONKI, lecteur JSON en flux, analyse FLR / GST / CME, dates |
| `pico/shuttles.py` | Horaires fictifs des navettes Toulouse → Lune |
| `pico/astro.py` | Positions du Soleil, de la Lune et des 8 planètes (vérifiées sur des oppositions réelles, écart < 1°) |
| `pico/layout.py` | Mise en page 800×480 (API PicoGraphics) |
| `pico/portail.py` | Portail de configuration du Wi-Fi depuis un téléphone |
| `pico/main.py` | Boucle : Wi-Fi → NTP → DONKI → dessin → attente |
| `pc/render_mockup.py` | Maquette PNG sur PC avec le même code |
| `pc/simulateur.py` + `simulateur.html` | Simulateur web local (même code) |

## Clé API et mémoire

- `DEMO_KEY` : 30 requêtes/h et 50/jour. Une mise à jour = 3 requêtes, donc rafraîchissement
  toutes les 2 h avec `DEMO_KEY` (36 requêtes/jour), toutes les heures avec une clé perso
  gratuite (https://api.nasa.gov).
- Alternative sans clé dans `config.py` : le serveur DONKI du CCMC (`kauai.ccmc.gsfc.nasa.gov`).
- Les réponses CME peuvent peser des dizaines de ko : elles ne sont jamais chargées en
  entier. `spaceweather.scan()` lit le flux par morceaux de 512 octets et ne garde que les
  champs utiles. La requête est faite en HTTP/1.0 pour éviter l'encodage « chunked » que le
  module `requests` de MicroPython ne gère pas.

## Installation sur l'Inky Frame

Non encore testée sur le matériel : les points à vérifier sont listés dans `CLAUDE.md`.

### 1. Flasher le firmware Pimoroni

Il faut le firmware MicroPython **de Pimoroni pour l'Inky Frame** (il contient `picographics` et `inky_frame`), pas le MicroPython standard du Pico W.

Les Inky Frame 7.3" récents ont un **Pico 2 W** (puce RP2350) et un panneau **Spectra 6 couleurs** (sans orange) : prendre le fichier `pico2_w_inky-…uf2`, et le disque BOOTSEL s'appelle `RP2350` au lieu de `RPI-RP2`. Le code détecte la carte et choisit le bon pilote (`ECRAN` dans `config.py` pour forcer). Sur le Spectra, Jupiter est tramé rouge/jaune.

1. Télécharger le fichier `.uf2` pour l'Inky Frame sur la page des versions du dépôt GitHub [pimoroni/inky-frame](https://github.com/pimoroni/inky-frame/releases). La variante « with-filesystem », si elle existe, contient en plus des bibliothèques et des exemples.
2. Débrancher l'USB, maintenir le bouton **BOOTSEL** du Pico W (au dos de l'Inky Frame), rebrancher l'USB sur le PC, relâcher.
3. Un disque `RPI-RP2` apparaît : y copier le `.uf2`. Le Pico redémarre tout seul.
4. Vérifier :
   ```bash
   pip install mpremote
   mpremote exec "import picographics, inky_frame; print('ok')"
   ```
   Sous Linux, une erreur de droits sur `/dev/ttyACM0` se règle en ajoutant l'utilisateur au groupe `dialout` (`sudo adduser $USER dialout`, puis se reconnecter).

Reflasher une variante « with-filesystem » efface la mémoire du Pico, donc aussi les identifiants Wi-Fi enregistrés par le portail.

### 2. Configurer et copier le code

1. Si tu as une clé NASA personnelle, crée `pico/config_local.py` contenant `NASA_API_KEY = "ta_clé"` (fichier ignoré par git, lu par `config.py`). Sans ce fichier, c'est `DEMO_KEY`.
2. Copier les 9 fichiers et le dossier des polices (accents) :
   ```bash
   mpremote cp pico/*.py :          # à la racine du Pico
   mpremote cp -r pico/polices :    # dossier /polices
   mpremote ls
   ```
   Avec Thonny : interpréteur « MicroPython (Raspberry Pi Pico) », puis clic droit sur les fichiers et le dossier `polices` > « Upload to / ».

### 3. Premier démarrage : configuration du Wi-Fi

Au premier démarrage, le cadre ne connaît pas la box : il affiche des instructions et crée le réseau Wi-Fi **AstroHub-Setup** (mot de passe `etoiles1`, affiché à l'écran). Avec un téléphone, se connecter à ce réseau : la page de configuration s'ouvre (sinon http://192.168.4.1). Choisir la box, taper son mot de passe, valider. Le cadre redémarre, se connecte et affiche le système solaire et la météo de l'espace.

- Pour changer de box plus tard : maintenir le bouton **E** au démarrage.
- Sans réponse en 10 minutes, le cadre réessaie la box (utile après une coupure de courant, quand le cadre redémarre avant la box).
- On peut aussi renseigner `WIFI_SSID` et `WIFI_PASSWORD` dans `pico/config.py`.

### Suivi et mises à jour

- Cadre branché au PC, `mpremote` affiche les messages du programme ; Ctrl-C l'arrête, `mpremote reset` le relance.
- Nouveau code : relancer `mpremote cp pico/*.py :` (les identifiants Wi-Fi sont conservés).

## Maquette sur PC

```
pip install pillow
python pc/render_mockup.py                 # données DONKI fictives
python pc/render_mockup.py --heure 22:30   # heure UTC simulée (navettes)
python pc/render_mockup.py --live          # vraies données DONKI
python pc/render_mockup.py --date 2027-06-21 --vive
python pc/render_mockup.py --spectra       # panneau Spectra 6 couleurs (sans orange)
```

## Simulateur web (local)

```
python pc/simulateur.py              # puis ouvrir http://127.0.0.1:8000
```

La page imite le cadre et son rafraîchissement e-ink. On y choisit la date et l'heure, un scénario DONKI (exemple, calme, semaine vide, forte tempête ou vraies données NASA), une panne simulée et la palette. Le mode « Lecture » fait avancer le temps de cycle en cycle. La page affiche aussi la console du Pico et les navettes du jour.

L'inclinaison et la perspective se règlent avec `ELEV` et `DCAM` en tête de `pico/layout.py`.

## Limites connues

- Police bitmap du projet (DejaVu Sans Bold convertie par `pc/polices.py`) : sans le dossier `/polices` sur le Pico, repli sur `bitmap8` sans accents.
- Gris clair simulé par tramage (1 pixel sur 4 éteint) dans le panneau monochrome.
- Sur fond noir, le bleu réel de l'encre est sombre : la Terre ressort moins que sur la maquette « vive ».
- Certificat TLS non vérifié sur le Pico (pas de magasin de certificats).
- Code non encore testé sur le matériel ; l'API DONKI n'a pas pu être appelée depuis mon environnement.

## Licence

Code sous licence [GNU GPL v3.0](LICENSE).
