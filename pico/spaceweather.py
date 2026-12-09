# Meteo de l'espace via l'API NASA DONKI.
# Partage entre le Pico W et la maquette PC.
#
# Donnees retenues (fenetre glissante de DONKI_DAYS jours) :
#   FLR : eruptions solaires (classe C/M/X, heure du pic)
#   GST : tempetes geomagnetiques (indice Kp observe, >= 5 seulement)
#   CME : ejections de masse coronale (nombre, vitesse max, impact Terre prevu)
#
# RAM : les reponses DONKI (surtout CME) peuvent peser plusieurs dizaines de ko.
# On ne les charge jamais en entier : scan() lit le flux HTTP par morceaux de
# 512 octets et n'extrait que les quelques champs utiles.

# ------------------------------------------------------------ dates

def days_from_civil(y, m, d):
    """Jours depuis le 1970-01-01 (algorithme de H. Hinnant)."""
    y -= m <= 2
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def civil_from_days(z):
    z += 719468
    era = (z if z >= 0 else z - 146096) // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + (3 if mp < 10 else -9)
    return y + (m <= 2), m, d


def _last_sunday(y, m):
    """Jour (1-31) du dernier dimanche du mois m (mars ou octobre)."""
    z = days_from_civil(y, m, 31)
    return 31 - (z + 4) % 7          # (z+4)%7 : 0 = dimanche


def utc_offset_hours(y, m, d, h, base, eu_dst=True):
    """Decalage local (heures) avec l'heure d'ete europeenne si demandee."""
    if not eu_dst:
        return base
    start = (3, _last_sunday(y, 3))
    end = (10, _last_sunday(y, 10))
    now = (m, d)
    summer = (start < now < end) or (now == start and h >= 1) or (now == end and h < 1)
    return base + (1 if summer else 0)


def iso_date(z):
    y, m, d = civil_from_days(z)
    return "%04d-%02d-%02d" % (y, m, d)


# ------------------------------------------------------------ requetes

def build_urls(base, api_key, z_today, days):
    """URLs FLR / GST / CME pour la periode [aujourd'hui - days ; aujourd'hui]."""
    q = "?startDate=%s&endDate=%s" % (iso_date(z_today - days + 1), iso_date(z_today))
    if api_key:
        q += "&api_key=" + api_key
    return {k: base + k + q for k in ("FLR", "GST", "CME")}


def scan(read, keys, chunk=512):
    """Lit un flux JSON et renvoie [(cle, valeur_str), ...] dans l'ordre du flux.

    read(n) -> bytes. Seules les cles de `keys` sont retenues ; le JSON n'est
    jamais construit en memoire. Valeurs : chaine sans guillemets, ou jeton brut
    (nombre, true, false, null).
    """
    pats = [('"%s":' % k, k) for k in keys]
    out = []
    buf = ""
    eof = False
    while True:
        if not eof:
            data = read(chunk)
            if not data:
                eof = True
            else:
                buf += data.decode("utf-8", "ignore") if isinstance(data, bytes) else data
        while True:
            best, bk, bp = -1, None, None
            for p, k in pats:
                i = buf.find(p)
                if i >= 0 and (best < 0 or i < best):
                    best, bk, bp = i, k, p
            if best < 0:
                buf = buf[-48:]          # garde la fin (cle a cheval sur 2 morceaux)
                break
            j = best + len(bp)
            while j < len(buf) and buf[j] in " \r\n\t":
                j += 1
            if j >= len(buf):
                buf = buf[best:]
                break
            if buf[j] == '"':
                e = buf.find('"', j + 1)
                if e < 0:
                    buf = buf[best:]
                    break
                out.append((bk, buf[j + 1:e]))
            else:
                e = j
                while e < len(buf) and buf[e] not in ",}] \r\n":
                    e += 1
                if e >= len(buf) and not eof:
                    buf = buf[best:]
                    break
                out.append((bk, buf[j:e]))
            buf = buf[e:]
        if eof:
            return out


# ------------------------------------------------------------ analyse

_LETTERS = "ABCMX"


def flare_level(cls):
    """'M2.3' -> 3.36 (lettre A..X = 0..4, + log10 de l'intensite)."""
    import math
    try:
        k = _LETTERS.index(cls[0].upper())
        v = float(cls[1:] or 1)
        return k + math.log(max(v, 1.0)) / math.log(10)   # pas de log10 partout
    except (ValueError, IndexError):
        return 0.0


def _day_index(iso, z_first):
    """'2026-11-28T14:05Z' -> index du jour dans la fenetre (UTC)."""
    return days_from_civil(int(iso[0:4]), int(iso[5:7]), int(iso[8:10])) - z_first


def _short(iso, offset_h):
    """'2026-11-28T14:05Z' -> '28/11 15h05' en heure locale."""
    z = days_from_civil(int(iso[0:4]), int(iso[5:7]), int(iso[8:10]))
    h = int(iso[11:13]) + offset_h
    z += h // 24
    h %= 24
    _, m, d = civil_from_days(z)
    return "%02d/%02d %02dh%s" % (d, m, h, iso[14:16])


def parse_flares(pairs, z_first, days, offset_h):
    per_day = [0.0] * days
    counts = {"C": 0, "M": 0, "X": 0}
    best = None
    events = []
    peak = cls = None
    for k, v in pairs:
        if k == "peakTime":
            peak = v
        elif k == "classType":
            cls = v
        if peak and cls:            # ordre des champs indifferent
            lvl = flare_level(cls)
            i = _day_index(peak, z_first)
            if not 0 <= i < days:        # hors fenetre (liste NOAA)
                peak = cls = None
                continue
            per_day[i] = max(per_day[i], lvl)
            if cls[:1].upper() in counts:
                counts[cls[:1].upper()] += 1
            if best is None or lvl > best[0]:
                best = (lvl, cls, _short(peak, offset_h))
            if lvl >= 3:                 # classes M et X seulement
                events.append((peak, "Éruption " + cls))
            peak = cls = None
    return {"per_day": per_day, "counts": counts,
            "total": sum(counts.values()),
            "max_class": best[1] if best else None,
            "max_time": best[2] if best else None,
            "events": events}


def parse_storms(pairs, offset_h):
    kp_max, when, t = 0.0, None, None
    storms = []                      # [debut, kp max] par tempete
    for k, v in pairs:
        if k == "startTime":
            storms.append([v, 0.0])
        elif k == "observedTime":
            t = v
        elif k == "kpIndex":
            try:
                kp = float(v)
            except ValueError:
                continue
            if storms:
                storms[-1][1] = max(storms[-1][1], kp)
            if kp >= kp_max:
                kp_max, when = kp, t
    events = [(st, "Tempête Kp %.1f" % kp) for st, kp in storms]
    return {"kp_max": kp_max, "kp_time": _short(when, offset_h) if when else None,
            "events": events}


def parse_cmes(pairs, offset_h):
    vmax, arrival = 0.0, None
    earth = False
    cmes = []                        # [debut, vitesse max] par CME
    for k, v in pairs:
        if k == "startTime":
            cmes.append([v, 0.0])
        elif k == "speed":
            try:
                sp = float(v)
            except ValueError:
                continue
            vmax = max(vmax, sp)
            if cmes:
                cmes[-1][1] = max(cmes[-1][1], sp)
        elif k == "isEarthGB" and v == "true":
            earth = True
        elif k == "estimatedShockArrivalTime" and v not in ("null", ""):
            if arrival is None or v < arrival:
                arrival = v
    events = [(st, "CME %d km/s" % sp if sp else "CME") for st, sp in cmes]
    return {"count": len(cmes), "speed_max": vmax,
            "earth_arrival": _short(arrival, offset_h) if arrival else None,
            "earth_glancing": earth, "events": events}


KEYS = {
    "FLR": ("peakTime", "classType"),
    "GST": ("startTime", "observedTime", "kpIndex"),
    "CME": ("startTime", "speed", "isEarthGB", "estimatedShockArrivalTime"),
}

# Secours pour les eruptions : liste GOES de la NOAA (7 jours, sans cle),
# champs renommes vers ceux de DONKI. Une eruption en cours a max_class null.
NOAA_FLR_KEYS = {"max_time": "peakTime", "max_class": "classType"}


def scan_noaa_flares(read):
    return [(NOAA_FLR_KEYS[k], v) for k, v in scan(read, tuple(NOAA_FLR_KEYS))
            if v != "null"]


def fetch(opener, base, api_key, utc_now, days, base_offset, eu_dst=True,
          flr_secours=None):
    """utc_now = (annee, mois, jour, heure, minute). opener(url) -> objet .read(n)/.close().

    Renvoie le dictionnaire attendu par layout.draw_screen().
    """
    import gc
    y, m, d, h, mi = utc_now
    off = utc_offset_hours(y, m, d, h, base_offset, eu_dst)
    z_utc = days_from_civil(y, m, d)
    z_loc = z_utc + (h + off) // 24
    urls = build_urls(base, api_key, z_utc, days)
    res = {}
    missing = []
    err = None
    for kind, url in urls.items():
        # Un service en panne (ex. FLR en 404 en decembre 2026) ne doit pas
        # priver l'ecran des deux autres : son bloc affichera "indisponible".
        try:
            r = opener(url)
            try:
                res[kind] = scan(r.read, KEYS[kind])
            finally:
                r.close()
        except OSError as e:
            print("DONKI", kind, ":", e)
            missing.append(kind)
            err = e
        gc.collect()
    if "FLR" in missing and flr_secours:     # eruptions : liste de la NOAA
        try:
            r = opener(flr_secours)
            try:
                res["FLR"] = scan_noaa_flares(r.read)
            finally:
                r.close()
            missing.remove("FLR")
            print("Eruptions : source NOAA")
        except OSError as e:
            print("NOAA eruptions :", e)
        gc.collect()
    if len(missing) == len(urls):
        raise err                    # rien n'a repondu : reseau ou NASA en panne
    return assemble(res, (y, m, d, h, mi), off, days, civil_from_days(z_loc), missing)


def assemble(res, utc_now, off, days, local_date, missing=()):
    """missing = services DONKI qui n'ont pas repondu ("FLR", "GST", "CME")."""
    import astro
    y, m, d, h, mi = utc_now
    z_first = days_from_civil(y, m, d) - days + 1
    fl = parse_flares(res.get("FLR", []), z_first, days, off)
    st = parse_storms(res.get("GST", []), off)
    cm = parse_cmes(res.get("CME", []), off)
    ev = fl["events"] + st["events"] + cm["events"]
    ev.sort(key=lambda e: e[0], reverse=True)
    loc_min = ((h + off) % 24) * 60 + mi
    return {
        "date": local_date,
        "local_day": days_from_civil(*local_date),
        "local_minute": loc_min,
        "days_j2000": astro.days_since_j2000(y, m, d, h + mi / 60.0),
        "window_days": days,
        "first_day": z_first,
        "flares": fl,
        "storms": st,
        "cmes": cm,
        "events": [(_short(t, off), txt) for t, txt in ev[:6]],
        "missing": list(missing),
    }
