"""Upcoming transits to a natal chart over the next 12 months."""
import swisseph as swe
from datetime import date, timedelta, datetime

SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius",
         "Capricorn", "Aquarius", "Pisces"]
SLOW = [("Jupiter", swe.JUPITER), ("Saturn", swe.SATURN), ("Uranus", swe.URANUS),
        ("Neptune", swe.NEPTUNE), ("Pluto", swe.PLUTO)]
TARGETS = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Ascendant", "Midheaven"]
ASP = [("conjunct", 0), ("sextile", 60), ("square", 90), ("trine", 120), ("opposite", 180)]


def ordinal(n):
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def upcoming(natal, start, days=365, orb=1.0):
    raw = natal["raw"]
    asc_i = int(raw["Ascendant"] // 30)
    flags = swe.FLG_SWIEPH | swe.FLG_SPEED
    if natal["zodiac"] == "sidereal":
        swe.set_sid_mode(swe.SIDM_LAHIRI); flags |= swe.FLG_SIDEREAL
    windows, ingresses, retro = {}, [], []
    prev_sign, prev_speed = {}, {}
    for k in range(days):
        d = start + timedelta(days=k)
        jd = swe.julday(d.year, d.month, d.day, 12)
        for name, b in SLOW + [("Mercury", swe.MERCURY), ("Venus", swe.VENUS), ("Mars", swe.MARS)]:
            r = swe.calc_ut(jd, b, flags)[0]
            lon, spd = r[0], r[3]
            sign = int(lon // 30)
            if name in ("Jupiter", "Saturn") and name in prev_sign and sign != prev_sign[name]:
                ingresses.append(f"{d:%d %B %Y}: {name} enters {SIGNS[sign]}, your {ordinal((sign - asc_i) % 12 + 1)} house")
            prev_sign[name] = sign
            if name in ("Mercury", "Venus", "Mars") and name in prev_speed and (spd < 0) != (prev_speed[name] < 0):
                retro.append(f"{d:%d %B %Y}: {name} {'stations retrograde' if spd < 0 else 'stations direct'} in {SIGNS[sign]}")
            prev_speed[name] = spd
            if name in dict(SLOW):
                for t in TARGETS:
                    sep = abs(lon - raw[t]) % 360
                    sep = min(sep, 360 - sep)
                    for an, ang in ASP:
                        if abs(sep - ang) <= orb:
                            key = (name, an, t)
                            w = windows.setdefault(key, [])
                            if w and (d - w[-1][1]).days <= 1:
                                w[-1][1] = d
                            else:
                                w.append([d, d])
    hits = []
    for (p, an, t), ws in windows.items():
        for a, b in ws:
            hits.append((a, f"{a:%d %b %Y} to {b:%d %b %Y}: transiting {p} {an} natal {'Rising' if t == 'Ascendant' else t}"))
    hits.sort()
    return [h for _, h in hits], ingresses, retro


TARGETS2 = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "Ascendant", "Midheaven"]
DAYRULER = ["Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Sun"]  # Monday first


def exact_transits(natal, start, days):
    """Exact (closest approach) dates of slow planet transits to natal points and lots."""
    raw = dict(natal["raw"])
    for l in natal["lots"]:
        pass
    lots = natal.get("lot_lons", {})
    targets = {t: raw[t] for t in TARGETS2}
    targets.update({f"Lot of {k}": v for k, v in lots.items() if k in ("Fortune", "Spirit", "Victory")})
    flags = swe.FLG_SWIEPH
    if natal["zodiac"] == "sidereal":
        swe.set_sid_mode(swe.SIDM_LAHIRI); flags |= swe.FLG_SIDEREAL
    series = {}
    for k in range(days):
        d = start + timedelta(days=k)
        jd = swe.julday(d.year, d.month, d.day, 12)
        for name, b in SLOW:
            series.setdefault(name, []).append((d, swe.calc_ut(jd, b, flags)[0][0]))
    out = []
    for name, ser in series.items():
        for t, tl in targets.items():
            if name == t:
                pass
            for an, ang in ASP:
                prev2 = prev1 = None
                for d, lon in ser:
                    sep = abs(lon - tl) % 360
                    o = abs(min(sep, 360 - sep) - ang)
                    if prev1 is not None and prev2 is not None and prev1[1] <= prev2[1] and prev1[1] <= o and prev1[1] < 0.6:
                        tn = "Rising" if t == "Ascendant" else t
                        lbl = "returns to its birth position" if (name == t and an == "conjunct") else f"{an} your natal {tn}"
                        out.append((prev1[0], f"{prev1[0]:%d %B %Y}: transiting {name} {lbl}"))
                    prev2, prev1 = prev1, (d, o)
    out.sort()
    return [s for _, s in out]


def lunations(natal, start, days):
    asc_i = int(natal["raw"]["Ascendant"] // 30)
    flags = swe.FLG_SWIEPH
    if natal["zodiac"] == "sidereal":
        swe.set_sid_mode(swe.SIDM_LAHIRI); flags |= swe.FLG_SIDEREAL
    out, prev = [], None
    for k in range(days):
        d = start + timedelta(days=k)
        jd = swe.julday(d.year, d.month, d.day, 12)
        s = swe.calc_ut(jd, swe.SUN, flags)[0][0]; m = swe.calc_ut(jd, swe.MOON, flags)[0][0]
        el = (m - s) % 360
        if prev is not None and el < prev:
            frac = (360 - prev) / (el + 360 - prev)
            ev = datetime.combine(d - timedelta(days=1), datetime.min.time()).replace(hour=12) + timedelta(days=frac)
            jd_e = swe.julday(ev.year, ev.month, ev.day, ev.hour + ev.minute / 60); sign = int(swe.calc_ut(jd_e, swe.MOON, flags)[0][0] // 30)
            out.append(f"{ev:%d %B %Y}: New Moon in {SIGNS[sign]}, your {ordinal((sign - asc_i) % 12 + 1)} house")
        if prev is not None and prev < 180 <= el:
            frac = (180 - prev) / (el - prev)
            ev = datetime.combine(d - timedelta(days=1), datetime.min.time()).replace(hour=12) + timedelta(days=frac)
            jd_e = swe.julday(ev.year, ev.month, ev.day, ev.hour + ev.minute / 60); sign = int(swe.calc_ut(jd_e, swe.MOON, flags)[0][0] // 30)
            out.append(f"{ev:%d %B %Y}: Full Moon in {SIGNS[sign]}, your {ordinal((sign - asc_i) % 12 + 1)} house")
        prev = el
    # eclipses
    jd0 = swe.julday(start.year, start.month, start.day, 0); jd1 = jd0 + days
    t = jd0
    while True:
        r = swe.sol_eclipse_when_glob(t, swe.FLG_SWIEPH)
        if r[1][0] > jd1: break
        y, mo, dd, h = swe.revjul(r[1][0]); lon = swe.calc_ut(r[1][0], swe.SUN, flags)[0][0]; sign = int(lon // 30)
        out.append(f"{dd:02d} {date(y, mo, dd):%B %Y}: Solar Eclipse in {SIGNS[sign]}, your {ordinal((sign - asc_i) % 12 + 1)} house")
        t = r[1][0] + 20
    t = jd0
    while True:
        r = swe.lun_eclipse_when(t, swe.FLG_SWIEPH)
        if r[1][0] > jd1: break
        y, mo, dd, h = swe.revjul(r[1][0]); lon = swe.calc_ut(r[1][0], swe.MOON, flags)[0][0]; sign = int(lon // 30)
        out.append(f"{dd:02d} {date(y, mo, dd):%B %Y}: Lunar Eclipse in {SIGNS[sign]}, your {ordinal((sign - asc_i) % 12 + 1)} house")
        t = r[1][0] + 20
    return sorted(out, key=lambda x: (int(x.split()[2].rstrip(':')), ["January","February","March","April","May","June","July","August","September","October","November","December"].index(x.split()[1]), int(x.split()[0])))


def birth_details(natal):
    raw = natal["raw"]
    d = natal["birth_local"]
    el = (raw["Moon"] - raw["Sun"]) % 360
    phase = ["New Moon", "Waxing Crescent", "First Quarter", "Waxing Gibbous", "Full Moon", "Waning Gibbous", "Last Quarter", "Waning Crescent"][int(((el + 22.5) % 360) // 45)]
    return f"Born on a {d:%A}, which is ruled by {DAYRULER[d.weekday()]}, under a {phase} Moon (Moon {el:.0f} degrees ahead of the Sun)."
