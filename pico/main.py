# Ecran astro / meteo de l'espace - Inky Frame 7.3" (Pico W), sur secteur.
# Boucle : Wi-Fi -> NTP -> NASA DONKI (lu en flux) -> dessin -> Wi-Fi coupe
# -> attente REFRESH_MINUTES.
# Au demarrage, si le Wi-Fi n'est pas configure ou ne repond pas (ou si le
# bouton E est maintenu) : portail de configuration (portail.py), puis
# redemarrage. Ensuite, une box injoignable donne un simple bandeau d'erreur.

import gc
import sys
import time

import machine

import config
import layout
import net
import portail
import spaceweather
from picographics import PicoGraphics

ECRAN = getattr(config, "ECRAN", "auto")
if ECRAN == "auto":   # "Raspberry Pi Pico2 W (Inky) with RP2350" -> Spectra
    ECRAN = "spectra" if "Pico2" in sys.implementation._machine else "classique"
if ECRAN == "spectra":
    from picographics import DISPLAY_INKY_FRAME_SPECTRA_7 as DISPLAY
    layout.ORANGE_NATIF = False     # 6 encres : orange trame rouge/jaune
else:
    from picographics import DISPLAY_INKY_FRAME_7 as DISPLAY
print("Ecran :", ECRAN)

try:
    import inky_frame
    led = inky_frame.led_busy
    bouton_config = inky_frame.button_e
except (ImportError, AttributeError):
    led = bouton_config = None

display = PicoGraphics(DISPLAY)
display.set_font("bitmap8")

RETRY_MINUTES = 15


def identifiants():
    """(ssid, mdp) : ceux du portail (/wifi.txt), sinon ceux de config.py."""
    ids = portail.lire_identifiants()
    if ids:
        return ids
    if config.WIFI_SSID and config.WIFI_SSID != "MON_WIFI":
        return config.WIFI_SSID, config.WIFI_PASSWORD
    return None


def configurer(erreur=None):
    """Affiche les instructions, sert le portail, puis redemarre le Pico."""
    layout.draw_portail(display, config.PORTAIL_NOM, config.PORTAIL_MOT_DE_PASSE,
                        portail.IP, erreur, config.PORTAIL_DELAI_MIN)
    display.update()
    portail.lancer(config.PORTAIL_NOM, config.PORTAIL_MOT_DE_PASSE,
                   erreur=erreur, delai_s=config.PORTAIL_DELAI_MIN * 60)
    machine.reset()                 # identifiants enregistres, ou delai ecoule


def verifier_wifi():
    """Au demarrage : portail si aucun identifiant ou si la box refuse."""
    if bouton_config and bouton_config.read():
        portail.oublier()
        configurer()
    ids = identifiants()
    if ids is None:
        configurer()
    try:
        net.connect(ids[0], ids[1])  # on reste connecte pour la 1re mise a jour
    except OSError as e:
        print(e)
        net.disconnect()
        configurer("Connexion impossible à %s : vérifiez le mot de passe." % ids[0])


def update():
    gc.collect()
    ids = identifiants()
    net.connect(ids[0], ids[1])
    try:
        net.sync_time()
        sw = spaceweather.fetch(net.open_url, config.DONKI_BASE, config.NASA_API_KEY,
                                net.utc_now(), config.DONKI_DAYS,
                                config.UTC_OFFSET, config.EU_DST,
                                getattr(config, "FLR_SECOURS", None))
    finally:
        net.disconnect()
    gc.collect()
    layout.draw_screen(display, sw)
    display.update()          # ~30-40 s sur l'ecran 7 couleurs


def main():
    verifier_wifi()
    while True:
        if led:
            led.on()
        try:
            update()
            wait = config.REFRESH_MINUTES
        except Exception as e:  # on garde l'ancien affichage + bandeau d'erreur
            print("Erreur:", e)
            try:
                layout.draw_error(display, "Erreur : %s" % e)
                display.update()
            except Exception:
                pass
            wait = RETRY_MINUTES
        if led:
            led.off()
        gc.collect()
        time.sleep(wait * 60)


main()
