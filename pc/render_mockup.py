#!/usr/bin/env python3
"""Genere une maquette PNG 800x480 de l'ecran, sans materiel.

Reutilise tel quel le code du Pico (pico/layout.py, astro.py, weather.py) en
lui fournissant une fausse PicoGraphics basee sur Pillow.

    pip install pillow
    python render_mockup.py                      # donnees d'exemple
    python render_mockup.py --live               # vraies donnees NASA DONKI
    python render_mockup.py --date 2027-03-20    # changer la date (astro)
"""

import argparse
import io
import json
import time
import os
import sys
import urllib.request

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pico"))
sys.modules.setdefault("network", type(sys)("network"))   # portail.py, hors Pico

import astro    # noqa: E402
import config   # noqa: E402
import layout   # noqa: E402
import spaceweather  # noqa: E402

# Couleurs approximatives des encres reelles (Pimoroni, palette "desaturee")
PALETTE = {
    0: (0, 0, 0),         # noir
    1: (255, 255, 255),   # blanc
    2: (58, 91, 70),      # vert
    3: (61, 59, 94),      # bleu
    4: (156, 72, 75),     # rouge
    5: (208, 190, 71),    # jaune
    6: (177, 106, 73),    # orange
    7: (255, 255, 255),   # "taupe"/clean
}
# Variante plus saturee pour mieux lire la maquette a l'ecran
PALETTE_VIVE = {0: (0, 0, 0), 1: (255, 255, 255), 2: (0, 160, 60), 3: (30, 60, 200),
                4: (220, 30, 30), 5: (255, 220, 0), 6: (255, 130, 0), 7: (255, 255, 255)}

FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf",
)


class FakePicoGraphics:
    """Imitation minimale de picographics.PicoGraphics (DISPLAY_INKY_FRAME_7)."""

    def __init__(self, palette, width=800, height=480):
        self.palette = palette
        self.img = Image.new("RGB", (width, height), palette[1])
        self.draw = ImageDraw.Draw(self.img)
        self.draw.fontmode = "1"          # pas d'anti-aliasing, comme l'e-ink
        self.pen = palette[0]
        self._fonts = {}

    def _font(self, scale):
        if scale not in self._fonts:
            size = int(9 * scale)
            for path in FONT_CANDIDATES:
                try:
                    self._fonts[scale] = ImageFont.truetype(path, size)
                    break
                except OSError:
                    continue
            else:
                self._fonts[scale] = ImageFont.load_default(size)
        return self._fonts[scale]

    # --- API PicoGraphics utilisee par layout.py
    def set_font(self, name):
        pass

    def set_pen(self, idx):
        self.pen = self.palette[idx]

    def clear(self):
        self.draw.rectangle((0, 0, self.img.width, self.img.height), fill=self.pen)

    def rectangle(self, x, y, w, h):
        if w > 0 and h > 0:
            self.draw.rectangle((x, y, x + w - 1, y + h - 1), fill=self.pen)

    def circle(self, x, y, r):
        self.draw.ellipse((x - r, y - r, x + r, y + r), fill=self.pen)

    def line(self, x1, y1, x2, y2):
        self.draw.line((x1, y1, x2, y2), fill=self.pen)

    def pixel(self, x, y):
        self.draw.point((x, y), fill=self.pen)

    def triangle(self, x1, y1, x2, y2, x3, y3):
        self.draw.polygon(((x1, y1), (x2, y2), (x3, y3)), fill=self.pen)

    def text(self, s, x, y, wordwrap=-1, scale=1):
        self.draw.text((x, y - scale), s, font=self._font(scale), fill=self.pen)

    def measure_text(self, s, scale=1):
        return int(self._font(scale).getlength(s))

    def update(self):
        pass


def sample_donki(date):
    """Reponses DONKI fictives mais au format reel (texte JSON brut).

    Elles passent par le meme lecteur en flux que sur le Pico.
    """
    z = spaceweather.days_from_civil(*date)

    def t(days_ago, hhmm):
        return "%sT%sZ" % (spaceweather.iso_date(z - days_ago), hhmm)

    flares = [(6, "09:12", "C3.1"), (5, "02:40", "M1.4"), (5, "17:55", "C8.0"),
              (4, "11:03", "X1.2"), (4, "21:30", "M2.7"), (3, "06:18", "M5.6"),
              (2, "13:44", "C4.9"), (1, "04:51", "C2.2"), (1, "19:07", "M1.1"),
              (0, "08:26", "C6.3")]
    flr = [{"flrID": t(a, h) + "-FLR-001",
            "instruments": [{"displayName": "GOES-P: EXIS 1.0-8.0"}],
            "beginTime": t(a, h), "peakTime": t(a, h), "endTime": t(a, h),
            "classType": c, "sourceLocation": "S14W22", "activeRegionNum": 14290,
            "linkedEvents": [{"activityID": t(a, h) + "-CME-001"}],
            "link": "https://webtools.ccmc.gsfc.nasa.gov/DONKI/view/FLR/1/"}
           for a, h, c in flares]
    gst = [{"gstID": t(3, "15:00") + "-GST-001", "startTime": t(3, "15:00"),
            "allKpIndex": [{"observedTime": t(3, "15:00"), "kpIndex": 5.33, "source": "NOAA"},
                           {"observedTime": t(3, "18:00"), "kpIndex": 6.67, "source": "NOAA"},
                           {"observedTime": t(2, "00:00"), "kpIndex": 5.67, "source": "NOAA"}],
            "linkedEvents": [{"activityID": t(5, "03:00") + "-CME-001"}]}]

    def cme(a, h, speed, earth, arrival):
        return {"activityID": t(a, h) + "-CME-001", "catalog": "M2M_CATALOG",
                "startTime": t(a, h), "sourceLocation": "S14W22",
                "note": "Halo CME seen in SOHO LASCO C2/C3 and STEREO A COR2.",
                "instruments": [{"displayName": "SOHO: LASCO/C2"}],
                "cmeAnalyses": [{"time21_5": t(a, h), "latitude": -12.0, "longitude": 18.0,
                                 "halfAngle": 40.0, "speed": speed, "type": "O",
                                 "isMostAccurate": True, "levelOfData": 1,
                                 "enlilList": [{"modelCompletionTime": t(a, h),
                                                "au": 2.0, "isEarthGB": earth,
                                                "estimatedShockArrivalTime": arrival,
                                                "impactList": None}]}],
                "linkedEvents": None}

    cmes = [cme(5, "03:00", 1180.0, True, None),
            cme(4, "12:36", 1450.0, False, t(-2, "09:00")),
            cme(2, "22:10", 540.0, False, None)]
    return {"FLR": json.dumps(flr), "GST": json.dumps(gst), "CME": json.dumps(cmes)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="interroger NASA DONKI")
    ap.add_argument("--date", default="2026-12-02", help="AAAA-MM-JJ (donnees d'exemple)")
    ap.add_argument("--heure", default="18:00", help="HH:MM en UTC (donnees d'exemple)")
    ap.add_argument("--vive", action="store_true", help="couleurs saturees")
    ap.add_argument("--spectra", action="store_true",
                    help="panneau Spectra 6 couleurs (Pico 2 W) : pas d'orange")
    ap.add_argument("--panne", nargs="*", default=[], choices=("FLR", "GST", "CME"),
                    help="services DONKI en panne (donnees d'exemple)")
    ap.add_argument("--prive", action="store_true",
                    help="compagnies privees de config_local.py (pas pour le depot)")
    ap.add_argument("--portail", action="store_true",
                    help="ecran du portail de configuration du Wi-Fi")
    ap.add_argument("--erreur", help="message d'erreur de l'ecran du portail")
    ap.add_argument("-o", "--out", default=os.path.join(HERE, "maquette.png"))
    args = ap.parse_args()
    import shuttles
    if not args.prive:    # les PNG du depot ne montrent que la liste publique
        shuttles.COMPANIES = shuttles.COMPANIES_DEPOT
    palette = PALETTE_VIVE if args.vive else PALETTE
    if args.spectra:      # comme sur le cadre : l'index 6 sort en jaune
        palette = dict(palette)
        palette[6] = palette[7] = palette[5]
        layout.ORANGE_NATIF = False

    if args.portail:
        import portail
        disp = FakePicoGraphics(palette)
        layout.draw_portail(disp, config.PORTAIL_NOM, config.PORTAIL_MOT_DE_PASSE,
                            portail.IP, args.erreur, config.PORTAIL_DELAI_MIN)
        disp.img.save(args.out)
        print("Maquette du portail ecrite :", args.out)
        return

    if args.live:
        now = time.gmtime()
        utc = (now.tm_year, now.tm_mon, now.tm_mday, now.tm_hour, now.tm_min)
        sw = spaceweather.fetch(lambda u: urllib.request.urlopen(u, timeout=30),
                                config.DONKI_BASE, config.NASA_API_KEY, utc,
                                config.DONKI_DAYS, config.UTC_OFFSET, config.EU_DST,
                                config.FLR_SECOURS)
    else:
        y, m, d = (int(v) for v in args.date.split("-"))
        hh, mm = (int(v) for v in args.heure.split(":"))
        utc = (y, m, d, hh, mm)
        raw = sample_donki((y, m, d))
        res = {k: spaceweather.scan(io.BytesIO(raw[k].encode()).read, spaceweather.KEYS[k],
                                    chunk=64) for k in raw if k not in args.panne}
        off = spaceweather.utc_offset_hours(y, m, d, hh, config.UTC_OFFSET, config.EU_DST)
        z_loc = spaceweather.days_from_civil(y, m, d) + (hh + off) // 24
        sw = spaceweather.assemble(res, utc, off, config.DONKI_DAYS,
                                   spaceweather.civil_from_days(z_loc), args.panne)

    disp = FakePicoGraphics(palette)
    layout.draw_screen(disp, sw)
    disp.img.save(args.out)
    print("Maquette ecrite :", args.out)
    print("Kp max", sw["storms"], "| eruptions", sw["flares"]["counts"],
          sw["flares"]["max_class"], "| CME", sw["cmes"])


if __name__ == "__main__":
    main()
