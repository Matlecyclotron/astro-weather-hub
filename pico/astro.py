# Calculs astronomiques simplifies, sans dependance.
# Fonctionne a l'identique en MicroPython (Pico W) et en CPython (maquette PC).
#
# Precision visee : ~1 degre pour le Soleil/la Terre, ~1-2 degres pour la Lune,
# quelques degres pour Mercure/Venus/Mars. Largement suffisant pour un schema.

import math

RAD = math.pi / 180.0
SYNODIC_MONTH = 29.530589


def _norm(a):
    a = a % 360.0
    return a + 360.0 if a < 0 else a


def days_since_j2000(year, month, day, hour=12.0):
    """Jours depuis J2000.0 (1er janvier 2000, 12h TU), heure en TU."""
    # Algorithme du jour julien (calendrier gregorien), sans datetime.
    if month <= 2:
        year -= 1
        month += 12
    a = year // 100
    b = 2 - a + a // 4
    jd = (int(365.25 * (year + 4716)) + int(30.6001 * (month + 1))
          + day + b - 1524.5 + hour / 24.0)
    return jd - 2451545.0


def sun(d):
    """Longitude ecliptique geocentrique du Soleil (deg) et distance (UA)."""
    g = _norm(357.529 + 0.98560028 * d) * RAD
    q = _norm(280.459 + 0.98564736 * d)
    lon = _norm(q + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))
    r = 1.00014 - 0.01671 * math.cos(g) - 0.00014 * math.cos(2 * g)
    return lon, r


def earth_heliocentric(d):
    """Longitude heliocentrique de la Terre = longitude du Soleil + 180."""
    lon, r = sun(d)
    return _norm(lon + 180.0), r


def moon(d):
    """Longitude, latitude ecliptiques geocentriques (deg) et distance (km)."""
    lp = _norm(218.316 + 13.176396 * d)       # longitude moyenne
    m = _norm(134.963 + 13.064993 * d) * RAD  # anomalie moyenne
    ms = _norm(357.529 + 0.98560028 * d) * RAD
    dd = _norm(297.850 + 12.190749 * d) * RAD  # elongation moyenne
    f = _norm(93.272 + 13.229350 * d) * RAD    # argument de latitude
    lon = (lp + 6.289 * math.sin(m)
           + 1.274 * math.sin(2 * dd - m)      # evection
           + 0.658 * math.sin(2 * dd)          # variation
           - 0.186 * math.sin(ms))             # equation annuelle
    lat = 5.128 * math.sin(f)
    dist = 385001 - 20905 * math.cos(m)
    return _norm(lon), lat, dist


# Elements orbitaux J2000 (Standish) : L0, dL/jour, perihelie, excentricite, a (UA)
_PLANETS = {
    "mercure": (252.2503, 4.09233445, 77.4578, 0.20563, 0.3871),
    "venus":   (181.9798, 1.60213034, 131.6025, 0.00677, 0.7233),
    "mars":    (355.4330, 0.52402068, 336.0602, 0.09340, 1.5237),
    "jupiter": (34.39644, 3034.74612775 / 36525, 14.72847983, 0.04838624, 5.20288700),
    "saturne": (49.95424423, 1222.49362201 / 36525, 92.59887831, 0.05386179, 9.53667594),
    "uranus":  (313.23810451, 428.48202785 / 36525, 170.95427630, 0.04725744, 19.18916464),
    "neptune": (304.87997031, 218.45945325 / 36525, 44.96476227, 0.00859048, 30.06992276),
}

# Demi-grands axes (UA), Terre comprise, pour l'echelle du schema
SEMI_MAJOR = {"mercure": 0.3871, "venus": 0.7233, "terre": 1.0, "mars": 1.5237,
              "jupiter": 5.2029, "saturne": 9.5367, "uranus": 19.1892, "neptune": 30.0699}


def planet(name, d):
    """Longitude heliocentrique approchee (deg) et distance (UA)."""
    l0, n, peri, e, a = _PLANETS[name]
    l = _norm(l0 + n * d)
    m = _norm(l - peri) * RAD
    # Equation du centre (developpement a l'ordre 3 en e)
    c = ((2 * e - e ** 3 / 4) * math.sin(m) + 1.25 * e * e * math.sin(2 * m)
         + 13.0 / 12.0 * e ** 3 * math.sin(3 * m))
    nu = m + c
    lon = _norm(l + c / RAD)
    r = a * (1 - e * e) / (1 + e * math.cos(nu))
    return lon, r


def moon_phase(d):
    """Retourne (elongation deg 0-360, fraction eclairee 0-1, age en jours)."""
    s_lon, _ = sun(d)
    m_lon, _, _ = moon(d)
    elong = _norm(m_lon - s_lon)
    illum = (1 - math.cos(elong * RAD)) / 2
    age = elong / 360.0 * SYNODIC_MONTH
    return elong, illum, age


def phase_name(elong):
    """Nom francais de la phase (sans accents : police bitmap du Pico).

    Les phases principales ne sont annoncees qu'a +/- 1 jour (~12 degres).
    """
    for t, name in ((0, "Nouvelle lune"), (90, "Premier quartier"),
                    (180, "Pleine lune"), (270, "Dernier quartier"),
                    (360, "Nouvelle lune")):
        if abs(elong - t) <= 12:
            return name
    return ("Premier croissant", "Gibbeuse croissante",
            "Gibbeuse decroissante", "Dernier croissant")[int(elong // 90)]


def next_phase_days(elong):
    """Jours avant la prochaine phase principale et son nom."""
    targets = ((90, "Premier quartier"), (180, "Pleine lune"),
               (270, "Dernier quartier"), (360, "Nouvelle lune"))
    for t, name in targets:
        if elong < t - 1:
            return (t - elong) / 360.0 * SYNODIC_MONTH, name
    return (360 - elong + 90) / 360.0 * SYNODIC_MONTH, "Premier quartier"


def season(earth_lon):
    """Saison (hemisphere nord) d'apres la longitude du Soleil."""
    sun_lon = _norm(earth_lon + 180)
    return ("Printemps", "Ete", "Automne", "Hiver")[int(sun_lon // 90)]
