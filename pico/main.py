# Ecran astro / meteo de l'espace - Inky Frame 7.3" (Pico W), sur secteur.
# Boucle : Wi-Fi -> NTP -> NASA DONKI (lu en flux) -> dessin -> Wi-Fi coupe
# -> attente REFRESH_MINUTES.

import gc
import time

import config
import layout
import net
import spaceweather
from picographics import PicoGraphics, DISPLAY_INKY_FRAME_7 as DISPLAY

try:
    import inky_frame
    led = inky_frame.led_busy
except ImportError:
    led = None

display = PicoGraphics(DISPLAY)
display.set_font("bitmap8")

RETRY_MINUTES = 15


def update():
    gc.collect()
    net.connect(config.WIFI_SSID, config.WIFI_PASSWORD)
    try:
        net.sync_time()
        sw = spaceweather.fetch(net.open_url, config.DONKI_BASE, config.NASA_API_KEY,
                                net.utc_now(), config.DONKI_DAYS,
                                config.UTC_OFFSET, config.EU_DST)
    finally:
        net.disconnect()
    gc.collect()
    layout.draw_screen(display, sw)
    display.update()          # ~30-40 s sur l'ecran 7 couleurs


def main():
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
