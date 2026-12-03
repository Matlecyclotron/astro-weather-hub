# Configuration de l'ecran astro / meteo de l'espace.
# Copier ce fichier sur le Pico W avec les autres modules.

# --- Wi-Fi -------------------------------------------------------------
WIFI_SSID = "MON_WIFI"
WIFI_PASSWORD = "MON_MOT_DE_PASSE"

# --- Heure locale ------------------------------------------------------
# L'heure vient de NTP (UTC). HYPOTHESE : France (UTC+1, heure d'ete UE).
UTC_OFFSET = 1
EU_DST = True

# --- NASA DONKI --------------------------------------------------------
# DEMO_KEY : 30 requetes/heure et 50/jour par adresse IP. Chaque mise a jour
# fait 3 requetes : avec DEMO_KEY, ne pas descendre sous 2 h entre deux mises
# a jour. Cle gratuite (1000 requetes/heure) : https://api.nasa.gov
NASA_API_KEY = "DEMO_KEY"
DONKI_BASE = "https://api.nasa.gov/DONKI/"
# Alternative sans cle, directement chez le CCMC (meme format de reponse) :
# DONKI_BASE = "https://kauai.ccmc.gsfc.nasa.gov/DONKI/WS/get/"
# NASA_API_KEY = ""
DONKI_DAYS = 7                 # fenetre glissante affichee (jours)

# --- Rafraichissement --------------------------------------------------
# DONKI publie quelques evenements par jour : inutile d'aller plus vite.
REFRESH_MINUTES = 120 if NASA_API_KEY == "DEMO_KEY" else 60
