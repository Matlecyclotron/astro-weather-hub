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

1. Flasher le firmware MicroPython **Pimoroni pour Inky Frame**.
2. Renseigner `NASA_API_KEY` dans `config.py` si tu en as une.
3. Copier les 8 fichiers de `pico/` à la racine du Pico (Thonny ou `mpremote cp pico/*.py :`).
4. Redémarrer.
5. Au premier démarrage, le cadre ne connaît pas ta box : il crée le réseau Wi-Fi
   **AstroHub-Setup** (mot de passe `etoiles1`, affiché à l'écran). Connecte-toi
   avec un téléphone : la page de configuration s'ouvre (sinon http://192.168.4.1).
   Choisis ta box, tape son mot de passe, valide ; le cadre redémarre et se connecte.
   Pour changer de box plus tard : maintenir le bouton E au démarrage. On peut aussi
   renseigner `WIFI_SSID` et `WIFI_PASSWORD` dans `config.py`.

## Maquette sur PC

```
pip install pillow
python pc/render_mockup.py                 # données DONKI fictives
python pc/render_mockup.py --heure 22:30   # heure UTC simulée (navettes)
python pc/render_mockup.py --live          # vraies données DONKI
python pc/render_mockup.py --date 2027-06-21 --vive
```

## Simulateur web (local)

```
python pc/simulateur.py              # puis ouvrir http://127.0.0.1:8000
```

La page imite le cadre et son rafraîchissement e-ink. On y choisit la date et l'heure, un scénario DONKI (exemple, calme, semaine vide, forte tempête ou vraies données NASA), une panne simulée et la palette. Le mode « Lecture » fait avancer le temps de cycle en cycle. La page affiche aussi la console du Pico et les navettes du jour.

L'inclinaison et la perspective se règlent avec `ELEV` et `DCAM` en tête de `pico/layout.py`.

## Limites connues

- Police `bitmap8` sans accents : textes écrits sans.
- Gris clair simulé par tramage (1 pixel sur 4 éteint) dans le panneau monochrome.
- Sur fond noir, le bleu réel de l'encre est sombre : la Terre ressort moins que sur la maquette « vive ».
- Certificat TLS non vérifié sur le Pico (pas de magasin de certificats).
- Code non encore testé sur le matériel ; l'API DONKI n'a pas pu être appelée depuis mon environnement.

## Licence

Code sous licence [GNU GPL v3.0](LICENSE).
