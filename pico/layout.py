# Mise en page 800x480 : systeme solaire + meteo de l'espace (theme sombre).
#
# N'utilise que l'API PicoGraphics (set_pen, clear, rectangle, circle, line,
# pixel, triangle, text, measure_text). Sur le Pico c'est le vrai ecran ;
# sur PC, pc/render_mockup.py fournit une imitation qui produit un PNG.
# Textes avec accents : police bitmap de police.py (repli sur la police du
# firmware, sans accents, si les fichiers pico/polices/ manquent).

import math

_LN10 = math.log(10)   # math.log10 / math.hypot absents de certains MicroPython
import astro
import police

# Palette Inky Frame 7.3" (index des encres). Le panneau Spectra (Pico 2 W) a
# les memes index 0-5 mais pas d'orange : main.py met alors ORANGE_NATIF a
# False et l'orange (Jupiter) devient une trame rouge / jaune.
BLACK, WHITE, GREEN, BLUE, RED, YELLOW, ORANGE = 0, 1, 2, 3, 4, 5, 6
ORANGE_NATIF = True

# Theme sombre : fond noir partout. Couleurs reservees au systeme solaire,
# panneau meteo spatiale en monochrome (blanc + gris trame).
BG, FG, ACCENT, ACCENT2 = BLACK, WHITE, ORANGE, YELLOW

W, H = 800, 480
SPLIT = 480            # largeur du panneau "systeme solaire"
CX, CY = 240, 238      # centre du schema (le Soleil)

# Vue 3D simulee : camera inclinee de ELEV degres au-dessus du plan de
# l'ecliptique, avec une legere perspective (DCAM = distance de la camera, px).
ELEV = 50
DCAM = 1100
_SE, _CE = math.sin(ELEV * math.pi / 180), math.cos(ELEV * math.pi / 180)

# Les 8 planetes, distances en echelle logarithmique (sinon Mercure, Venus,
# la Terre et Mars tiendraient dans quelques pixels autour du Soleil).
PLANETS = ("mercure", "venus", "terre", "mars", "jupiter", "saturne", "uranus", "neptune")
PLANET_STYLE = {  # couleur, rayon (px), libelle
    "mercure": (WHITE, 3, "Mercure"),
    "venus": (YELLOW, 5, "Vénus"),
    "terre": (BLUE, 6, "Terre"),
    "mars": (RED, 4, "Mars"),
    "jupiter": (ORANGE, 11, "Jupiter"),
    "saturne": (YELLOW, 8, "Saturne"),
    "uranus": (GREEN, 6, "Uranus"),
    "neptune": (BLUE, 6, "Neptune"),
}
SUN_R = 16
R_MIN, R_MAX = 30, 218        # orbites de Mercure et de Neptune (px)

JOURS = ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche")
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre")


# ---------------------------------------------------------------- outils

def _text(d, s, x, y, scale=1, pen=FG):
    d.set_pen(pen)
    p = police.police(scale)
    if p:
        p.dessiner(d, s, int(x), int(y))
    else:
        d.text(police.ascii(s), int(x), int(y), -1, scale)


def _text_grey(d, s, x, y, scale=2):
    """Texte gris clair : texte blanc dont 1 pixel sur 4 est eteint (scale >= 2)."""
    _text(d, s, x, y, scale, FG)
    w, h = _width(d, s, scale), 9 * scale
    d.set_pen(BG)
    for yy in range(int(y) - 3 * scale, int(y) + h, 2):     # accents compris
        for xx in range(int(x) + (yy // 2) % 2, int(x) + w, 2):
            d.pixel(xx, yy)


def _width(d, s, scale=1):
    p = police.police(scale)
    return p.largeur(s) if p else d.measure_text(police.ascii(s), scale)


def _text_center(d, s, cx, y, scale=1, pen=FG):
    _text(d, s, cx - _width(d, s, scale) // 2, y, scale, pen)


def _thick_line(d, x1, y1, x2, y2, t=2):
    for o in range(t):
        d.line(int(x1), int(y1) + o, int(x2), int(y2) + o)
        d.line(int(x1) + o, int(y1), int(x2) + o, int(y2))


def proj(lon_deg, r, cx=CX, cy=CY, k=1.0):
    """Projette un point du plan de l'ecliptique -> (x, y, facteur d'echelle).

    lon 0 a droite, sens direct ; les longitudes 0-180 sont "au fond".
    k = facteur d'echelle local (pour l'orbite lunaire autour de la Terre).
    """
    a = lon_deg * math.pi / 180
    X, Y = r * math.cos(a), r * math.sin(a)
    f = DCAM / (DCAM + Y * _CE * k)
    return cx + X * f * k, cy - Y * _SE * f * k, f


def _orbit(d, r, step_deg, dot=1, cx=CX, cy=CY, k=1.0):
    """Orbite en pointilles (l'e-ink n'a pas de gris). Gros points devant."""
    a = 0
    while a < 360:
        x, y, f = proj(a, r, cx, cy, k)
        if dot > 1 and f > 1.0:
            d.circle(int(x), int(y), dot - 1)
        else:
            d.pixel(int(x), int(y))
        a += step_deg


def _sphere(d, x, y, r, pen, lx, ly):
    """Disque eclaire par une source situee en (lx, ly) : moitie nuit tramee."""
    x, y = int(x), int(y)
    rr = r * r
    if pen == ORANGE and not ORANGE_NATIF:     # orange trame : rouge + jaune
        d.set_pen(RED)
        d.circle(x, y, r)
        d.set_pen(YELLOW)
        for i in range(-r, r + 1):
            for j in range(-r, r + 1):
                if (i + j) % 2 == 0 and i * i + j * j <= rr:
                    d.pixel(x + i, y + j)
    else:
        d.set_pen(pen)
        d.circle(x, y, r)
    dist = math.sqrt((lx - x) ** 2 + (ly - y) ** 2) or 1
    ux, uy = (lx - x) / dist, (ly - y) / dist
    d.set_pen(BLACK)
    for i in range(-r, r + 1):
        for j in range(-r, r + 1):
            if i * i + j * j <= rr:
                s = i * ux + j * uy
                # nuit pleine au fond, tramage 1/2 pres du terminateur
                if s < -r * 0.45 or (s < 0 and (i + j) % 2 == 0):
                    d.pixel(x + i, y + j)


def weekday(y, m, d):
    """0 = lundi (algorithme de Zeller adapte)."""
    t = (0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4)
    if m < 3:
        y -= 1
    return (y + y // 4 - y // 100 + y // 400 + t[m - 1] + d + 6) % 7


def _temp(d, value, x, y, scale, pen=FG):
    """Ecrit une temperature avec un petit rond pour le symbole degre."""
    s = "%d" % round(value)
    _text(d, s, x, y, scale, pen)
    w = _width(d, s, scale)
    r = max(2, scale + 1)
    d.set_pen(pen)
    d.circle(int(x + w + r + 1), int(y + r + 1), r)
    d.set_pen(BG)
    d.circle(int(x + w + r + 1), int(y + r + 1), max(1, r - max(1, scale // 2 + 1)))
    return w + 2 * r + 3


# ------------------------------------------------------ systeme solaire

def orbit_px(a_ua):
    """Echelle logarithmique : Mercure (0,39 UA) -> R_MIN px, Neptune (30 UA) -> R_MAX px."""
    lo, hi = math.log(0.3871) / _LN10, math.log(30.07) / _LN10
    return R_MIN + (math.log(a_ua) / _LN10 - lo) / (hi - lo) * (R_MAX - R_MIN)


def _saturn_ring(d, x, y, r, front):
    """Anneau de Saturne : moitie arriere (front=False) ou avant (front=True)."""
    d.set_pen(FG)
    a, b = r * 2.1, r * 2.1 * _SE * 0.55
    for k in range(0, 360, 6):
        t = k * math.pi / 180
        if (math.sin(t) > 0) == front:
            d.pixel(int(x + a * math.cos(t)), int(y + b * math.sin(t)))
            d.pixel(int(x + 0.85 * a * math.cos(t)), int(y + 0.85 * b * math.sin(t)))


def draw_solar_system(d, days, year):
    # Etoiles fixes (pseudo-aleatoire deterministe), hors du disque orbital
    d.set_pen(FG)
    seed = 12345
    for _ in range(120):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = seed % SPLIT
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = seed % H
        ex = (x - CX) / (R_MAX + 24.0)
        ey = (y - CY) / (R_MAX * _SE + 50.0)
        if ex * ex + ey * ey > 1:
            d.pixel(x, y)

    # Orbites (pointilles ; celle de la Terre en gros points)
    for name in PLANETS:
        r = orbit_px(astro.SEMI_MAJOR[name])
        d.set_pen(FG)
        if name == "terre":
            _orbit(d, r, 3, dot=2)
        else:
            _orbit(d, r, 3 if r > 120 else 4)

    # Corps celestes, du plus lointain au plus proche
    bodies = [(0.0, "soleil", 0.0, 0.0)]
    for name in PLANETS:
        if name == "terre":
            lon, _ = astro.earth_heliocentric(days)
        else:
            lon, _ = astro.planet(name, days)
        r = orbit_px(astro.SEMI_MAJOR[name])
        bodies.append((math.sin(lon * math.pi / 180) * r, name, lon, r))
    bodies.sort(key=lambda b: -b[0])

    for _, name, lon, orb in bodies:
        if name == "soleil":
            d.set_pen(YELLOW)               # rond jaune epure
            d.circle(CX, CY, SUN_R)
            continue
        pen, rad, label = PLANET_STYLE[name]
        x, y, f = proj(lon, orb)
        r = max(2, int(rad * f + 0.5))
        if name == "saturne":
            _saturn_ring(d, x, y, r, False)
        if name == "terre":
            _draw_earth(d, days, x, y, r)
        else:
            _sphere(d, x, y, r, pen, CX, CY)
        if name == "jupiter":
            d.set_pen(RED)
            d.line(int(x - r + 2), int(y) + 1, int(x + r - 2), int(y) + 1)
            _sphere_shadow(d, x, y, r, CX, CY)
        if name == "saturne":
            _saturn_ring(d, x, y, r, True)
        _text_center(d, label, x, y + r + 3, 1, FG)

    # Titres
    e_lon, _ = astro.earth_heliocentric(days)
    _text(d, "Système solaire", 14, 12, 2, FG)
    _text(d, astro.season(e_lon), 14, 32, 1, ACCENT2)
    _text(d, "Vue en perspective, distances en échelle log", 14, H - 18, 1, FG)


def _draw_earth(d, days, ex, ey, er):
    """Terre (ocean bleu, continent vert, nuit tramee) + petite Lune."""
    d.set_pen(BLUE)
    d.circle(int(ex), int(ey), er)
    d.set_pen(GREEN)
    d.circle(int(ex) - er // 3, int(ey) - er // 4, max(1, er // 2))
    _sphere_shadow(d, ex, ey, er, CX, CY)
    m_lon, _, _ = astro.moon(days)
    mx, my, _ = proj(m_lon, er + 5, ex, ey)
    d.set_pen(FG)
    d.circle(int(mx), int(my), 1)


def _sphere_shadow(d, x, y, r, lx, ly):
    """Ajoute seulement l'ombre (cote nuit) a un disque deja dessine."""
    x, y = int(x), int(y)
    dist = math.sqrt((lx - x) ** 2 + (ly - y) ** 2) or 1
    ux, uy = (lx - x) / dist, (ly - y) / dist
    d.set_pen(BLACK)
    for i in range(-r, r + 1):
        for j in range(-r, r + 1):
            if i * i + j * j <= r * r:
                s = i * ux + j * uy
                if s < -r * 0.45 or (s < 0 and (i + j) % 2 == 0):
                    d.pixel(x + i, y + j)


# ------------------------------------------------------ meteo spatiale

def _grey_rect(d, x, y, w, h):
    """Gris clair simule : tramage 3 pixels blancs sur 4."""
    d.set_pen(FG)
    d.rectangle(x, y, w, h)
    d.set_pen(BG)
    for yy in range(y + (y % 2), y + h, 2):
        for xx in range(x + ((yy // 2) % 2) * 1, x + w, 2):
            d.pixel(xx, yy)


def kp_label(kp):
    """Echelle NOAA des tempetes geomagnetiques (G1 a G5)."""
    if kp < 5:
        return "", "Pas de tempête"
    g = min(5, int(kp) - 4)
    return "G%d" % g, ("mineure", "modérée", "forte", "sévère", "extrême")[g - 1]


INITIALES = ("L", "M", "M", "J", "V", "S", "D")


def draw_flare_chart(d, fl, first_day, x, y, w, h):
    """Classe max des eruptions par jour, echelle logarithmique B..X10."""
    days = len(fl["per_day"])
    lo, hi = 1.0, 5.0                   # B1 .. X10
    base = y + h
    # niveaux C, M, X en pointilles + reperes
    for lvl, name in ((2, "C"), (3, "M"), (4, "X")):
        yy = int(base - (lvl - lo) / (hi - lo) * h)
        d.set_pen(FG)
        for xx in range(x + 12, x + w, 4):
            d.pixel(xx, yy)
        _text(d, name, x, yy - 4, 1, FG)
    d.set_pen(FG)
    d.line(x + 12, base, x + w, base)
    step = (w - 12) / days
    for i, lvl in enumerate(fl["per_day"]):
        bx = int(x + 12 + i * step + 3)
        bw = max(3, int(step) - 6)
        if lvl > lo:
            bh = int((min(lvl, hi) - lo) / (hi - lo) * h)
            if lvl >= 3:                 # M et X : blanc plein
                d.set_pen(FG)
                d.rectangle(bx, base - bh, bw, bh)
            else:                        # C et moins : gris
                _grey_rect(d, bx, base - bh, bw, bh)
        # initiale du jour (0 = lundi ; 1970-01-01 etait un jeudi)
        wd = (first_day + i + 3) % 7
        _text_center(d, INITIALES[wd], bx + bw // 2, base + 4, 1, FG)


def _filet_titre(d, titre, x, xr, y):
    """Trait de separation portant le titre de la rubrique (petites capitales)."""
    tw = _width(d, titre, 1)
    d.set_pen(FG)
    d.line(x, y, x + 6, y)
    _text(d, titre, x + 12, y - 4, 1, FG)
    d.set_pen(FG)
    d.line(x + 18 + tw, y, xr, y)


def draw_space_weather(d, sw, x0):
    x = x0 + 20
    xr = W - 16
    y, m, dd = sw["date"]
    _text_grey(d, JOURS[weekday(y, m, dd)], x, 12, 2)
    _text_grey(d, "Météo spatiale", xr - _width(d, "Météo spatiale", 2), 12, 2)
    _text(d, "%d %s %d" % (dd, MOIS[m - 1], y), x, 34, 3, FG)

    # --- Geomagnetisme : indice Kp max sur la fenetre
    _filet_titre(d, "TEMPÊTES GÉOMAGNÉTIQUES", x, xr, 68)
    st = sw["storms"]
    kp = st["kp_max"]
    absent = sw.get("missing", ())
    _text(d, "Indice Kp max, %d jours" % sw["window_days"], x, 78, 1, FG)
    if "GST" in absent:
        kp = 0
        _text(d, "?", x, 90, 5, FG)
        _text(d, "Indisponible", x + 112, 84, 2, FG)
        _text_grey(d, "données NASA", x + 112, 106, 2)
    elif kp >= 5:
        _text(d, "%.0f" % kp if kp == int(kp) else "%.1f" % kp, x, 90, 5, FG)
        g, name = kp_label(kp)
        _text(d, "Tempête " + g, x + 112, 84, 2, FG)
        _text_grey(d, name, x + 112, 106, 2)
        if st["kp_time"]:
            _text(d, st["kp_time"], x + 112, 128, 1, FG)
    else:
        _text(d, "< 5", x, 90, 5, FG)
        _text(d, "Calme", x + 112, 84, 2, FG)
        _text_grey(d, "pas de tempête", x + 112, 106, 2)
    # jauge 0-9
    seg_w = (xr - x - 8 * 3) // 9
    for i in range(9):
        sx = x + i * (seg_w + 3)
        if i < int(round(kp)):
            d.set_pen(FG)
            d.rectangle(sx, 144, seg_w, 9)
        else:
            d.set_pen(FG)
            d.rectangle(sx, 144, seg_w, 1)
            d.rectangle(sx, 152, seg_w, 1)
            d.rectangle(sx, 144, 1, 9)
            d.rectangle(sx + seg_w - 1, 144, 1, 9)

    # --- Eruptions solaires
    fl = sw["flares"]
    _filet_titre(d, "ÉRUPTIONS SOLAIRES", x, xr, 164)
    if "FLR" in absent:
        _text_grey(d, "Indisponible (NASA)", x, 230, 2)
    else:
        _draw_flares(d, sw, fl, x, xr)

    # --- Ejections de masse coronale
    cm = sw["cmes"]
    _filet_titre(d, "ÉJECTIONS DE MASSE CORONALE", x, xr, 326)
    if "CME" in absent:
        _text_grey(d, "Indisponible (NASA)", x, 346, 2)
    else:
        _draw_cmes(d, cm, x, xr)

    draw_shuttles(d, sw, x, xr, 382)


def _draw_flares(d, sw, fl, x, xr):
    c = fl["counts"]
    n = fl["total"]
    _text(d, "%d éruption%s" % (n, "s" if n > 1 else ""), x, 174, 2, FG)
    det = "X %d   M %d   C %d" % (c["X"], c["M"], c["C"])
    _text(d, det, xr - _width(d, det, 1), 179, 1, FG)
    draw_flare_chart(d, fl, sw["first_day"], x, 200, xr - x, 80)
    if fl["max_class"]:
        _text(d, "Max %s  le %s" % (fl["max_class"], fl["max_time"]), x, 300, 2, FG)
    else:
        _text(d, "Aucune éruption notable", x, 300, 2, FG)


def _draw_cmes(d, cm, x, xr):
    _text(d, "%d CME" % cm["count"], x, 336, 2, FG)
    if cm["count"]:
        sp = "max %d km/s" % round(cm["speed_max"])
        _text_grey(d, sp, xr - _width(d, sp, 2), 336, 2)
    if cm["earth_arrival"]:
        msg = "Impact Terre %s" % cm["earth_arrival"]
    elif cm["earth_glancing"]:
        msg = "Frôle la Terre"
    else:
        msg = "Pas d'impact prévu"
    _text(d, msg, x, 357, 2, FG)


def draw_shuttles(d, sw, x, xr, y0):
    """Panneau de depart FICTIF : prochaines navettes Toulouse -> Lune."""
    import shuttles
    deps = shuttles.next_departures(sw["local_day"], sw["local_minute"], 3)
    # bandeau titre en negatif (fond blanc, texte noir), facon aeroport
    d.set_pen(FG)
    d.rectangle(x, y0, xr - x, 16)
    _text(d, "DÉPARTS  TOULOUSE > LUNE", x + 6, y0 + 4, 1, BG)
    _text(d, "HEURE", xr - 6 - _width(d, "HEURE", 1), y0 + 4, 1, BG)
    yy = y0 + 24
    for hhmm, name, num, tomorrow in deps:
        _text(d, num, x, yy, 2, FG)
        _text(d, name, x + 92, yy + 5, 1, FG)
        tw = _width(d, hhmm, 2)
        _text(d, hhmm, xr - tw, yy, 2, FG)
        if tomorrow:
            _text(d, "dem.", xr - tw - 30, yy + 5, 1, FG)
        yy += 24
        # pointilles entre les lignes
        d.set_pen(FG)
        for xx in range(x, xr, 4):
            d.pixel(xx, yy - 5)


# --------------------------------------------------------------- ecran

def draw_screen(d, w):
    d.set_pen(BG)
    d.clear()
    days = w["days_j2000"]
    draw_solar_system(d, days, w["date"][0])
    # separation verticale discrete entre les deux panneaux
    d.set_pen(FG)
    for yy in range(16, H - 16, 4):
        d.pixel(SPLIT, yy)
    draw_space_weather(d, w, SPLIT)


def _lignes(d, texte, largeur, scale):
    """Coupe un texte en lignes de `largeur` pixels au plus (sur les espaces)."""
    out, ligne = [], ""
    for mot in texte.split():
        essai = mot if not ligne else ligne + " " + mot
        if ligne and _width(d, essai, scale) > largeur:
            out.append(ligne)
            ligne = mot
        else:
            ligne = essai
    if ligne:
        out.append(ligne)
    return out


def _pointilles(d, x, y, w):
    d.set_pen(FG)
    for xx in range(x, x + w, 4):
        d.pixel(xx, y)


def draw_portail(d, nom, mot_de_passe, ip, erreur=None, delai_min=10):
    """Ecran du portail de configuration du Wi-Fi (voir portail.py)."""
    d.set_pen(BG)
    d.clear()
    x, y = 40, 30
    _text(d, "Configuration du Wi-Fi", x, y, 4)
    y += 50
    if erreur:
        ls = _lignes(d, erreur, W - 2 * x, 2)[:2]
        d.set_pen(RED)
        d.rectangle(0, y - 6, W, 22 * len(ls) + 8)
        for l in ls:
            _text(d, l, x, y, 2, WHITE)
            y += 22
        y += 12
    else:
        _text_grey(d, "Le cadre ne connaît pas encore votre box.", x, y, 2)
        y += 34
    etapes = (
        ("1.", "Sur votre téléphone, connectez-vous au réseau Wi-Fi :"),
        (None, nom),
        (None, "mot de passe : " + mot_de_passe),
        ("2.", "Une page s'ouvre (sinon, allez sur http://%s )." % ip),
        ("3.", "Choisissez votre box, tapez son mot de passe, validez."),
    )
    for num, texte in etapes:
        if num:
            y += 10
            _text(d, num, x, y, 2)
            for l in _lignes(d, texte, W - x - 70, 2):
                _text(d, l, x + 30, y, 2)
                y += 24
        else:
            _text(d, texte, x + 30, y, 3, ACCENT2)
            y += 34
    y = H - 72
    _pointilles(d, x, y - 12, W - 2 * x)
    _text_grey(d, "Le cadre redémarre ensuite et affiche le ciel du jour.", x, y, 2)
    _text_grey(d, "Sans réponse en %d min, il réessaie la box (coupure de courant)."
               % delai_min, x, y + 22, 2)
    _text_grey(d, "Pour changer de box plus tard : bouton E maintenu au démarrage.",
               x, y + 44, 2)


def draw_error(d, msg):
    """Petit bandeau d'erreur en bas de l'ecran, sans tout effacer."""
    d.set_pen(RED)
    d.rectangle(SPLIT, H - 20, W - SPLIT, 20)
    _text(d, msg[:48], SPLIT + 6, H - 16, 1, WHITE)
