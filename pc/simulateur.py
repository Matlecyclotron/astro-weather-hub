#!/usr/bin/env python3
"""Simulateur web local de l'ecran astro / meteo de l'espace.

Reutilise tels quels les modules du Pico (pico/*.py) et la fausse
PicoGraphics de render_mockup.py : l'image affichee dans le navigateur est
celle que dessinerait le Pico.

    pip install pillow
    python pc/simulateur.py              # puis ouvrir http://127.0.0.1:8000
    python pc/simulateur.py --port 8080

Le serveur n'ecoute que sur 127.0.0.1 (machine locale).
"""

import argparse
import base64
import copy
import io
import json
import os
import sys
import threading
import time
import traceback
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import render_mockup as rm   # noqa: E402  (ajoute deja pico/ au chemin)
import config                # noqa: E402
import layout                # noqa: E402
import shuttles              # noqa: E402
import spaceweather          # noqa: E402

PAGE = os.path.join(HERE, "simulateur.html")
RENDER_LOCK = threading.Lock()      # layout.py n'est pas prevu pour du parallele

# Cache des vraies reponses DONKI : DEMO_KEY = 30 req/h et 50 req/jour.
LIVE_CACHE_S = 30 * 60
_live = {"t": 0, "raw": None, "utc": None}
_quota = {"requests": []}           # horodatages des requetes NASA faites


# ------------------------------------------------------------ scenarios

def _scenario_raw(name, date):
    """Reponses DONKI brutes (texte JSON, format reel) pour un scenario."""
    raw = rm.sample_donki(date)
    if name == "exemple":
        return raw
    flr = json.loads(raw["FLR"])
    gst = json.loads(raw["GST"])
    cme = json.loads(raw["CME"])
    if name == "calme":
        # quelques petites eruptions, pas de tempete (DONKI : rien sous Kp 5), pas de CME
        flr = [f for f in flr if f["classType"].startswith("C")][:3]
        return {"FLR": json.dumps(flr), "GST": "[]", "CME": "[]"}
    if name == "vide":
        # semaine sans aucun evenement : DONKI renvoie des listes vides
        return {"FLR": "[]", "GST": "[]", "CME": "[]"}
    if name == "tempete":
        classes = ["M3.2", "X2.8", "M7.1", "X9.0", "M4.4", "X1.5", "M9.9", "M2.0", "X3.3", "M5.5"]
        for f, c in zip(flr, classes):
            f["classType"] = c
        kps = [7.33, 8.67, 9.0]
        for k, v in zip(gst[0]["allKpIndex"], kps):
            k["kpIndex"] = v
        g2 = copy.deepcopy(gst[0])
        g2["startTime"] = g2["allKpIndex"][0]["observedTime"] = flr[-1]["peakTime"]
        g2["allKpIndex"] = g2["allKpIndex"][:1]
        g2["allKpIndex"][0]["kpIndex"] = 6.0
        gst.append(g2)
        speeds = [2350.0, 2900.0, 1700.0]
        for c, v in zip(cme, speeds):
            c["cmeAnalyses"][0]["speed"] = v
        cme[0]["cmeAnalyses"][0]["enlilList"][0]["isEarthGB"] = True
        return {"FLR": json.dumps(flr), "GST": json.dumps(gst), "CME": json.dumps(cme)}
    raise ValueError("scenario inconnu : %s" % name)


def _fetch_live(utc, log):
    """3 requetes NASA DONKI, avec cache pour menager le quota."""
    now = time.time()
    if _live["raw"] and now - _live["t"] < LIVE_CACHE_S:
        log.append("DONKI : reponses en cache (%d min), pas de requete NASA"
                   % ((now - _live["t"]) // 60))
        return _live["raw"], _live["utc"]
    y, m, d = utc[:3]
    urls = spaceweather.build_urls(config.DONKI_BASE, config.NASA_API_KEY,
                                   spaceweather.days_from_civil(y, m, d), config.DONKI_DAYS)
    raw = {}
    for kind, url in urls.items():
        t0 = time.time()
        with urllib.request.urlopen(url, timeout=30) as r:
            raw[kind] = r.read().decode("utf-8", "ignore")
        _quota["requests"].append(time.time())
        log.append("GET %s -> %d octets en %.1f s"
                   % (url.split("?")[0], len(raw[kind]), time.time() - t0))
    _live.update(t=now, raw=raw, utc=utc)
    return raw, utc


# ------------------------------------------------------------ rendu

def render(params):
    """Execute un cycle du Pico et renvoie un dictionnaire pour la page."""
    log = []
    scenario = params.get("scenario", "exemple")
    vive = params.get("vive") == "1"
    error = params.get("erreur", "")

    if scenario == "live":
        g = time.gmtime()
        utc = (g.tm_year, g.tm_mon, g.tm_mday, g.tm_hour, g.tm_min)
    else:
        y, m, d = (int(v) for v in params.get("date", "2026-12-02").split("-"))
        hh, mm = (int(v) for v in params.get("heure", "18:00").split(":"))
        utc = (y, m, d, hh, mm)
    y, m, d, hh, mm = utc

    log.append("Wi-Fi : connexion a %s" % config.WIFI_SSID)
    log.append("NTP : %04d-%02d-%02d %02d:%02d UTC" % utc)
    if error == "wifi":
        raise_err = "Wi-Fi indisponible"
    elif error == "donki":
        raise_err = "DONKI HTTP 429 (quota)"
    else:
        raise_err = None

    if scenario == "live":
        raw, utc_raw = _fetch_live(utc, log)
    else:
        raw = _scenario_raw(scenario, (y, m, d))
        urls = spaceweather.build_urls(config.DONKI_BASE, config.NASA_API_KEY,
                                       spaceweather.days_from_civil(y, m, d), config.DONKI_DAYS)
        for kind, url in urls.items():
            log.append("GET %s (simule, %d octets)" % (url.split("?")[0], len(raw[kind])))

    res = {}
    for k in ("FLR", "GST", "CME"):
        res[k] = spaceweather.scan(io.BytesIO(raw[k].encode()).read, spaceweather.KEYS[k])
        log.append("scan() %s : %d octets lus par blocs de 512, %d paires gardees"
                   % (k, len(raw[k]), len(res[k])))
    log.append("Wi-Fi coupe")

    off = spaceweather.utc_offset_hours(y, m, d, hh, config.UTC_OFFSET, config.EU_DST)
    z_loc = spaceweather.days_from_civil(y, m, d) + (hh + off) // 24
    sw = spaceweather.assemble(res, utc, off, config.DONKI_DAYS,
                               spaceweather.civil_from_days(z_loc))

    disp = rm.FakePicoGraphics(rm.PALETTE_VIVE if vive else rm.PALETTE)
    t0 = time.time()
    with RENDER_LOCK:
        if raise_err:
            # sur le Pico : l'ancien affichage reste, un bandeau rouge s'ajoute
            layout.draw_screen(disp, sw)
            layout.draw_error(disp, "Erreur : %s" % raise_err)
            log.append("ERREUR : %s -> bandeau, nouvel essai dans 15 min" % raise_err)
        else:
            layout.draw_screen(disp, sw)
    log.append("layout.draw_screen() : %d ms (PC)" % ((time.time() - t0) * 1000))
    log.append("display.update() : ~30-40 s sur l'Inky Frame")
    wait = 15 if raise_err else config.REFRESH_MINUTES
    log.append("Attente %d min" % wait)

    buf = io.BytesIO()
    disp.img.save(buf, "PNG")
    deps = shuttles.next_departures(sw["local_day"], sw["local_minute"], 9)
    hour = time.time() - 3600
    return {
        "png": base64.b64encode(buf.getvalue()).decode(),
        "utc": "%04d-%02d-%02d %02d:%02d" % utc,
        "local_offset": off,
        "wait_minutes": wait,
        "log": log,
        "sw": sw,
        "departures": deps,
        "quota_last_hour": len([t for t in _quota["requests"] if t > hour]),
        "api_key": "DEMO_KEY" if config.NASA_API_KEY == "DEMO_KEY" else "personnelle",
    }


# ------------------------------------------------------------ serveur

class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        if url.path in ("/", "/index.html"):
            with open(PAGE, "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
        elif url.path == "/api/render":
            params = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
            try:
                out = render(params)
                self._send(200, json.dumps(out).encode(), "application/json")
            except Exception as e:
                traceback.print_exc()
                body = json.dumps({"error": "%s: %s" % (type(e).__name__, e)}).encode()
                self._send(500, body, "application/json")
        else:
            self._send(404, b"introuvable", "text/plain")

    def log_message(self, fmt, *args):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print("Simulateur : http://127.0.0.1:%d  (Ctrl+C pour arreter)" % args.port)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
