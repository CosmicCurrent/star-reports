"""Solar return chart: the moment the Sun returns to its natal degree."""
import swisseph as swe
from datetime import datetime
from zoneinfo import ZoneInfo
from chart import calc


def solar_return(natal, year, lat, lon, tz, houses="whole"):
    sun = natal["raw"]["Sun"]
    bday = natal["birth_local"]
    start = swe.julday(year, bday.month, bday.day, 0) - 3
    jd = swe.solcross_ut(sun, start, swe.FLG_SWIEPH)
    y, m, d, h = swe.revjul(jd)
    utc = datetime(y, m, d, tzinfo=ZoneInfo("UTC")).timestamp() + h * 3600
    local = datetime.fromtimestamp(round(utc / 60) * 60, ZoneInfo(tz))
    sr = calc(local.strftime("%Y-%m-%d"), local.strftime("%H:%M"), tz, lat, lon, "tropical", houses)
    sr["return_moment"] = local
    return sr
