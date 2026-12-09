# Configuration de l'ecran astro / meteo de l'espace.
# Copier ce fichier sur le Pico W avec les autres modules.

# --- Wi-Fi -------------------------------------------------------------
# Le plus simple : laisser ces valeurs et passer par le portail de
# configuration (le cadre cree le reseau PORTAIL_NOM, voir portail.py) ; les
# identifiants choisis sont alors enregistres dans /wifi.txt sur le Pico et
# passent avant ceux-ci.
WIFI_SSID = "MON_WIFI"
WIFI_PASSWORD = "MON_MOT_DE_PASSE"

# --- Portail de configuration -------------------------------------------
# Reseau cree par le cadre quand il ne peut pas se connecter au demarrage (ou
# si l'on maintient le bouton E au demarrage). Mot de passe : 8 caracteres au
# moins, affiche a l'ecran.
PORTAIL_NOM = "AstroHub-Setup"
PORTAIL_MOT_DE_PASSE = "etoiles1"
PORTAIL_DELAI_MIN = 10      # sans reponse, on reessaie la box (coupure de courant)

# --- Ecran ---------------------------------------------------------------
# "auto" : panneau Spectra 6 couleurs (sans orange) si la carte est un Pico 2 W
# (Inky Frame 7.3" recent), sinon l'ancien panneau 7 couleurs (Pico W).
# Forcer "spectra" ou "classique" si la detection se trompe.
ECRAN = "auto"

# --- Heure locale ------------------------------------------------------
# L'heure vient de NTP (UTC). HYPOTHESE : France (UTC+1, heure d'ete UE).
UTC_OFFSET = 1
EU_DST = True

# --- NASA DONKI --------------------------------------------------------
# DEMO_KEY : 30 requetes/heure et 50/jour par adresse IP. Chaque mise a jour
# fait 3 requetes : avec DEMO_KEY, ne pas descendre sous 2 h entre deux mises
# a jour. Cle gratuite (1000 requetes/heure) : https://api.nasa.gov
NASA_API_KEY = "DEMO_KEY"     # cle perso : dans config_local.py (voir en bas)
DONKI_BASE = "https://api.nasa.gov/DONKI/"
# Alternative sans cle, directement chez le CCMC (meme format de reponse) :
# DONKI_BASE = "https://kauai.ccmc.gsfc.nasa.gov/DONKI/WS/get/"
# NASA_API_KEY = ""
# Secours si DONKI ne donne pas les eruptions (FLR en 404 en decembre 2026) :
# liste GOES de la NOAA, 7 jours, sans cle. Mettre None pour s'en passer.
FLR_SECOURS = "https://services.swpc.noaa.gov/json/goes/primary/xray-flares-7-day.json"
DONKI_DAYS = 7                 # fenetre glissante affichee (jours)

# --- Reglages personnels -------------------------------------------------
# Cle NASA, mot de passe... dans pico/config_local.py (ignore par git, a copier
# sur le Pico avec les autres fichiers). Exemple de contenu :
#     NASA_API_KEY = "votre_cle"
try:
    from config_local import *   # noqa: F401,F403
except ImportError:
    pass

# --- Rafraichissement --------------------------------------------------
# DONKI publie quelques evenements par jour : inutile d'aller plus vite.
REFRESH_MINUTES = 120 if NASA_API_KEY == "DEMO_KEY" else 60
