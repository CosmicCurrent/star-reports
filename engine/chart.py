"""Bextoft star report: chart calculator (test version)."""
import sys, json
from datetime import datetime
from zoneinfo import ZoneInfo
import swisseph as swe

SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
         "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
BODIES = [("Sun", swe.SUN), ("Moon", swe.MOON), ("Mercury", swe.MERCURY),
          ("Venus", swe.VENUS), ("Mars", swe.MARS), ("Jupiter", swe.JUPITER),
          ("Saturn", swe.SATURN), ("Uranus", swe.URANUS), ("Neptune", swe.NEPTUNE),
          ("Pluto", swe.PLUTO), ("North Node", swe.TRUE_NODE),
          ("Chiron", swe.CHIRON), ("Lilith", swe.MEAN_APOG)]
ASPECTS = [("Conjunction", 0, 8), ("Sextile", 60, 5), ("Square", 90, 7),
           ("Trine", 120, 7), ("Opposition", 180, 8)]
ASPECT_BODIES = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter",
                 "Saturn", "Uranus", "Neptune", "Pluto"]


def fmt(lon):
    s = int(lon // 30)
    d = lon % 30
    return SIGNS[s], f"{int(d)}°{int(round((d % 1) * 60)):02d}'"


def calc(date, time, tz, lat, lon, zodiac="tropical", houses="whole"):
    if zodiac == "sidereal":
        houses = "whole"  # sidereal always uses Whole Sign
    time = (time or "").strip()[:5]  # some phones send 09:40:00
    local = datetime.strptime(f"{date.strip()} {time}", "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo(tz))
    utc = local.astimezone(ZoneInfo("UTC"))
    jd = swe.julday(utc.year, utc.month, utc.day, utc.hour + utc.minute / 60)
    flags = swe.FLG_SWIEPH | swe.FLG_SPEED
    if zodiac == "sidereal":
        swe.set_sid_mode(swe.SIDM_LAHIRI)
        flags |= swe.FLG_SIDEREAL
    hsys = b"P" if houses == "placidus" else b"W"
    cusps, ascmc = swe.houses_ex(jd, lat, lon, hsys, flags & swe.FLG_SIDEREAL)
    asc, mc = ascmc[0], ascmc[1]
    asc_sign = int(asc // 30)

    pos = {}
    for name, b in BODIES:
        r, _ = swe.calc_ut(jd, b, flags)
        pos[name] = (r[0], r[3] < 0)
    pos["South Node"] = ((pos["North Node"][0] + 180) % 360, False)
    pos["Ascendant"] = (asc, False)
    pos["Midheaven"] = (mc, False)

    # Lots (day/night aware). Day chart = Sun above the actual horizon.
    sun, moon = pos["Sun"][0], pos["Moon"][0]
    day = (asc - sun) % 360 < 180
    fortune = (asc + moon - sun) % 360 if day else (asc + sun - moon) % 360
    spirit = (asc + sun - moon) % 360 if day else (asc + moon - sun) % 360
    venus, mars, jup, sat, merc = (pos[p][0] for p in ["Venus", "Mars", "Jupiter", "Saturn", "Mercury"])
    lots = {
        "Fortune": fortune,
        "Spirit": spirit,
        "Eros": (asc + venus - spirit) % 360 if day else (asc + spirit - venus) % 360,
        "Necessity": (asc + fortune - merc) % 360 if day else (asc + merc - fortune) % 360,
        "Courage": (asc + fortune - mars) % 360 if day else (asc + mars - fortune) % 360,
        "Victory": (asc + jup - spirit) % 360 if day else (asc + spirit - jup) % 360,
        "Nemesis": (asc + fortune - sat) % 360 if day else (asc + sat - fortune) % 360,
    }

    def house(l):
        if houses == "whole":
            return (int(l // 30) - asc_sign) % 12 + 1
        for i in range(12):
            start, end = cusps[i], cusps[(i + 1) % 12]
            if (l - start) % 360 < (end - start) % 360:
                return i + 1

    out = {"zodiac": zodiac, "houses": "Placidus" if houses == "placidus" else "Whole Sign", "day_chart": day,
           "placements": [], "lots": [], "aspects": [],
           "birth_local": local, "lot_lons": lots,
           "raw": {**{k: v[0] for k, v in pos.items()}, "cusps": list(cusps[:12])}}
    for name, (l, rx) in pos.items():
        sign, deg = fmt(l)
        out["placements"].append({"body": name, "sign": sign, "degree": deg,
                                  "house": house(l), "retrograde": rx})
    for name, l in lots.items():
        sign, deg = fmt(l)
        out["lots"].append({"lot": name, "sign": sign, "degree": deg, "house": house(l)})
    for i, a in enumerate(ASPECT_BODIES):
        for b in ASPECT_BODIES[i + 1:]:
            sep = abs(pos[a][0] - pos[b][0]) % 360
            sep = min(sep, 360 - sep)
            for asp, angle, orb in ASPECTS:
                if abs(sep - angle) <= orb:
                    out["aspects"].append({"a": a, "aspect": asp, "b": b,
                                           "orb": round(abs(sep - angle), 1)})
    return out


if __name__ == "__main__":
    swe.set_ephe_path(sys.argv[1] if len(sys.argv) > 1 else None)
    for z, h in [("tropical", "whole"), ("tropical", "placidus"), ("sidereal", "whole")]:
        c = calc("1990-10-22", "09:40", "Europe/London", 52.2053, 0.1218, z, h)
        print(f"\n===== {z.upper()} | {c['houses']} | day chart: {c['day_chart']}")
        for p in c["placements"]:
            print(f"{p['body']:<11} {p['sign']:<12} {p['degree']:>7}  house {p['house']:>2}{'  Rx' if p['retrograde'] else ''}")
        print("-- Lots")
        for l in c["lots"]:
            print(f"{l['lot']:<11} {l['sign']:<12} {l['degree']:>7}  house {l['house']:>2}")
        print("-- Aspects")
        for a in c["aspects"]:
            print(f"{a['a']} {a['aspect']} {a['b']} (orb {a['orb']})")
