# Wi-Fi, heure NTP et requete HTTPS "en flux" pour le Pico W.

import time
import network


def connect(ssid, password, timeout_s=20, essais=3):
    """Connexion a la box, en plusieurs essais (la puce Wi-Fi du Pico rate
    parfois le premier, surtout juste apres avoir ete eteinte)."""
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    try:
        wlan.config(pm=0xa11140)     # pas de mise en veille du Wi-Fi : plus fiable
    except Exception:
        pass
    statut = None
    for essai in range(essais):
        if wlan.isconnected():
            return wlan
        if essai:
            print("Wi-Fi : nouvel essai (statut %s)" % statut)
            try:
                wlan.disconnect()
            except Exception:
                pass
            time.sleep(3)
        wlan.connect(ssid, password)
        t0 = time.time()
        while not wlan.isconnected() and time.time() - t0 < timeout_s:
            statut = wlan.status()
            if statut == -3:         # STAT_WRONG_PASSWORD : inutile d'insister
                raise OSError("Wi-Fi: mot de passe refuse par %s" % ssid)
            time.sleep(0.5)
    if wlan.isconnected():
        return wlan
    raise OSError("Wi-Fi: echec de connexion a %s (statut %s)" % (ssid, statut))


def disconnect():
    wlan = network.WLAN(network.STA_IF)
    try:
        wlan.disconnect()
    except Exception:
        pass
    wlan.active(False)


def sync_time():
    """Regle l'horloge interne sur l'heure UTC (NTP)."""
    import ntptime
    for _ in range(3):
        try:
            ntptime.settime()
            return
        except Exception:
            time.sleep(2)
    raise OSError("NTP injoignable")


def utc_now():
    t = time.gmtime()
    return t[0], t[1], t[2], t[3], t[4]


class _Stream:
    """Corps de reponse HTTP lu par morceaux (pas de chargement complet)."""

    def __init__(self, sock):
        self.s = sock

    def read(self, n):
        return self.s.read(n)

    def close(self):
        self.s.close()


def open_url(url, timeout_s=20):
    """GET HTTPS en HTTP/1.0 : le serveur repond sans 'chunked', ce que le
    module requests de MicroPython ne sait pas decoder."""
    import socket
    import ssl
    proto, _, host, path = url.split("/", 3)
    port = 443 if proto == "https:" else 80
    ai = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)[0]
    s = socket.socket(ai[0], socket.SOCK_STREAM, ai[2])
    s.settimeout(timeout_s)
    s.connect(ai[-1])
    if port == 443:
        try:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.verify_mode = ssl.CERT_NONE
            s = ctx.wrap_socket(s, server_hostname=host)
        except AttributeError:
            s = ssl.wrap_socket(s, server_hostname=host)
    req = ("GET /%s HTTP/1.0\r\nHost: %s\r\nUser-Agent: inky-astro\r\n"
           "Accept: application/json\r\n\r\n" % (path, host))
    s.write(req.encode())
    status = s.readline()
    code = int(status.split()[1])
    while True:                      # saute les en-tetes
        line = s.readline()
        if not line or line == b"\r\n":
            break
    if code != 200:
        s.close()
        raise OSError("DONKI HTTP %d" % code)
    return _Stream(s)
