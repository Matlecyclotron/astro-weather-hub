# Panneau FICTIF des prochaines navettes Toulouse -> Lune.
#
# Les horaires sont inventes mais deterministes : chaque jour a son propre
# programme, tire d'un generateur pseudo-aleatoire initialise avec la date.
# Le Pico et la maquette PC produisent donc exactement le meme tableau, et un
# depart deja affiche ne change pas d'un rafraichissement a l'autre.
# Compagnies et numeros totalement imaginaires.

COMPANIES = (
    ("Selene Express", "SLX"),
    ("Capitole Cosmos", "CPC"),
    ("Garonne Orbital", "GOR"),
    ("Violette Spatiale", "VLS"),
    ("Occitanie Lunaire", "OCL"),
)
COMPANIES_DEPOT = COMPANIES

# Liste privee eventuelle : COMPAGNIES dans config_local.py (ignore par git),
# meme format. Les maquettes du depot gardent la liste ci-dessus.
try:
    import config_local
    COMPANIES = tuple(config_local.COMPAGNIES)
except (ImportError, AttributeError):
    pass

FIRST, LAST = 6 * 60, 23 * 60 + 30     # premiers et derniers departs (minutes)
PER_DAY = 9                             # departs par jour


def _rng(seed):
    """Petit generateur LCG, identique en MicroPython et en CPython."""
    state = [(seed * 2654435761 + 12345) & 0x7FFFFFFF]

    def nxt(n):
        state[0] = (state[0] * 1103515245 + 12345) & 0x7FFFFFFF
        return (state[0] >> 8) % n
    return nxt


def day_schedule(z):
    """Programme du jour z (jours depuis 1970) : [(minute, compagnie, numero)]."""
    r = _rng(z)
    slots = (LAST - FIRST) // 5
    minutes = []
    while len(minutes) < PER_DAY:
        m = FIRST + r(slots + 1) * 5
        if all(abs(m - o) >= 30 for o in minutes):   # 30 min entre deux departs
            minutes.append(m)
    minutes.sort()
    out = []
    for m in minutes:
        name, code = COMPANIES[r(len(COMPANIES))]
        out.append((m, name, "%s %d" % (code, 100 + r(900))))
    return out


def next_departures(z_today, minute_now, n=3):
    """Les n prochains departs strictement apres maintenant (heure locale).

    Renvoie [(texte_heure, compagnie, numero, demain)].
    """
    res = []
    for k in range(3):
        for m, name, num in day_schedule(z_today + k):
            if k == 0 and m <= minute_now:
                continue
            res.append(("%02dh%02d" % (m // 60, m % 60), name, num, k > 0))
            if len(res) == n:
                return res
    return res
