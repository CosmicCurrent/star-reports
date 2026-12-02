"""Lay out a generated report as a branded PDF."""
import sys, os, base64, io, asyncio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elements import sun, moon, pink_stars, gold_scatter, eye, border

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def b64(path):
    return base64.b64encode(open(path, "rb").read()).decode()


def svg_uri(svg):
    svg = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


GLY = {"Sun": "☉", "Moon": "☽", "Mercury": "☿", "Venus": "♀", "Mars": "♂", "Jupiter": "♃", "Saturn": "♄", "Uranus": "♅",
       "Neptune": "♆", "Pluto": "♇", "North Node": "☊", "South Node": "☋", "Chiron": "⚷", "Lilith": "⚸", "Ascendant": "AC", "Midheaven": "MC"}
ORDER = ["Ascendant", "Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto",
         "North Node", "South Node", "Chiron", "Lilith", "Midheaven"]
LOTG = {"Fortune": "⊗", "Spirit": "✦", "Eros": "☾", "Necessity": "✦", "Courage": "☾", "Victory": "✦", "Nemesis": "☾"}


def ordinal(n):
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


CSS = f"""
@font-face {{ font-family: Vibes; src: url(data:font/ttf;base64,{b64(D+'/fonts/GreatVibes-Regular.ttf')}); }}
@font-face {{ font-family: Cinzel; font-weight: 600; src: url(data:font/woff2;base64,{b64(D+'/fonts/cinzel-latin-600-normal.woff2')}); }}
@font-face {{ font-family: Lora; font-weight: 400; src: url(data:font/woff2;base64,{b64(D+'/fonts/lora-latin-400-normal.woff2')}); }}
@font-face {{ font-family: Lora; font-weight: 700; src: url(data:font/woff2;base64,{b64(D+'/fonts/lora-latin-700-normal.woff2')}); }}
@font-face {{ font-family: Lora; font-style: italic; src: url(data:font/woff2;base64,{b64(D+'/fonts/lora-latin-400-italic.woff2')}); }}
@font-face {{ font-family: 'DejaVu Sans'; src: url(data:font/ttf;base64,{b64(D+'/fonts/DejaVuSans.ttf')}); }}
@page {{ size: A4; margin: 0; }}
@page text {{ margin: 26mm 22mm 24mm 22mm; background: #fdf8f1; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: Lora, serif; color: #2d2433; }}
.full {{ width: 210mm; height: 297mm; position: relative; overflow: hidden;
  background: url(data:image/jpeg;base64,{b64(D+'/crystal.jpg')}) center/cover; break-after: page; }}
.pearl .full {{ background-image: url(data:image/jpeg;base64,{b64(D+'/biz.jpg')}); }}
.cloud .full {{ background-image: url(data:image/jpeg;base64,{b64(D+'/cloud.jpg')}); }}
.cover h1 {{ font-family: Vibes; font-weight: normal; color: #8a2be2; font-size: 62pt; line-height: .95;
  text-align: center; margin: 22mm 0 6mm; text-shadow: 0 0 12px rgba(255,255,255,.9); }}
.cover .name {{ font-family: Cinzel; font-weight: 600; color: #8a2be2; font-size: 34pt; text-align: center;
  letter-spacing: 3px; margin-top: 10mm; text-shadow: 0 0 10px #fff; }}
.cover .date {{ font-family: Vibes; color: #7a3fb0; font-size: 22pt; text-align: center; margin-top: 1mm; }}
.big3 {{ display: flex; justify-content: center; gap: 14mm; margin-top: 6mm; font-family: Cinzel; color: #7a3fb0; font-size: 14pt; }}
.big3 span b {{ color: #e04fa8; font-family: 'DejaVu Sans'; margin-right: 6px; }}
.deco {{ position: absolute; }}
.divider h2 {{ font-family: Cinzel; font-weight: 600; color: #5b2f91; text-align: center; margin: 0;
  position: absolute; width: 100%; padding: 0 12mm; line-height: 1.05; text-shadow: 0 0 18px rgba(255,255,255,.8); }}
.textflow {{ page: text; font-size: 11pt; line-height: 1.55; }}
.textflow h3 {{ font-family: Vibes; font-weight: normal; font-size: 32pt; color: #4a2b6e; text-align: center; margin: 2mm 0 4mm; line-height: 1.1; break-after: avoid; }}
.textflow .title {{ font-weight: 700; background: #f7a8dc; display: inline; padding: 1px 4px; }}
.textflow p {{ margin: 0 0 3.2mm; text-align: justify; orphans: 3; widows: 3; }}
.textflow h4 {{ font-family: Lora; font-size: 12pt; color: #c2368f; margin: 6mm 0 2mm; break-after: avoid; }}
.textflow ul {{ padding-left: 5mm; margin: 0 0 3mm; }}
.textflow li {{ margin-bottom: 2.4mm; text-align: justify; }}
.textflow li b {{ color: #4a2b6e; }}
.textflow .newpage {{ break-before: page; }}
.howto {{ background: #fde6f4; border-left: 4px solid #e04fa8; border-radius: 6px; padding: 4mm 5mm 2mm; margin: 5mm 0; break-inside: avoid; }}
.howto h4 {{ margin-top: 0 !important; }}
.sw {{ display: flex; gap: 5mm; align-items: flex-start; margin: 3mm 0 4mm; break-inside: avoid; }}
.sw .chip {{ flex: 0 0 22mm; height: 22mm; border-radius: 4mm; border: 1px solid #ecdcef; }}
.sw div {{ flex: 1; }}
.textflow table.ct {{ margin-bottom: 4mm; }}
.textflow .ct td:first-child {{ font-weight: 700; }}
.signoff {{ text-align: center !important; margin-top: 8mm !important; font-family: Vibes; font-size: 24pt; color: #c2368f; }}
.ct {{ width: 100%; border-collapse: collapse; font-size: 10pt; line-height: 1.3; }}
.ct th {{ background: #f7a8dc; text-align: left; padding: 1.6mm 3mm; }}
.ct td {{ padding: 1.2mm 3mm; border-bottom: 1px solid #ecdcef; }}
.ct tr:nth-child(even) td {{ background: #f6eefa; }}
.ct td.g {{ font-family: 'DejaVu Sans'; color: #8a2be2; width: 10mm; text-align: center; }}
"""


BODY_CLASS = ['']


def doc(body):
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body class="{BODY_CLASS[0]}">{body}</body></html>'


def cover(ch, name, date_str, title=None, subtitle=None, hide_big3=False):
    pl = {p["body"]: p for p in ch["placements"]}
    big3 = f'''<div class="big3"><span><b>☉&#xFE0E;</b>{pl['Sun']['sign']}</span><span><b>☽&#xFE0E;</b>{pl['Moon']['sign']}</span><span><b>AS</b>{pl['Ascendant']['sign']}</span></div>'''
    return f"""<section class="full cover"><h1>{title or ("Your " + ("Sidereal " if ch['zodiac']=='sidereal' else "") + "Astrology<br>Report")}</h1>
<div style="display:flex;justify-content:center;margin-top:14mm">{moon(260,'m1')}</div>
<div class="name">{name.upper()}</div><div class="date">{subtitle or date_str}</div>
{"" if hide_big3 else big3}
<div class="deco" style="left:8mm;bottom:8mm">{gold_scatter(150,136,'g1')}</div>
<div class="deco" style="right:6mm;top:6mm;transform:rotate(180deg)">{gold_scatter(120,110,'g2')}</div></section>"""


def chart_table(ch, heading='Your Birth Chart'):
    pl = {p["body"]: p for p in ch["placements"]}
    rows = "".join(f"<tr><td class='g'>{GLY[b]}&#xFE0E;</td><td>{'Rising' if b=='Ascendant' else b}{' (Rx)' if pl[b]['retrograde'] else ''}</td>"
                   f"<td>{pl[b]['sign']}</td><td>{pl[b]['degree']}</td><td>{ordinal(pl[b]['house'])}</td></tr>" for b in ORDER)
    lrows = "".join(f"<tr><td class='g'>{LOTG[l['lot']]}&#xFE0E;</td><td>Lot of {l['lot']}</td><td>{l['sign']}</td><td>{l['degree']}</td><td>{ordinal(l['house'])}</td></tr>" for l in ch["lots"])
    return f"""<div class="textflow"><h3>{heading}</h3>
<p style="text-align:center;margin-bottom:5mm">{ch['zodiac'].title()} zodiac, {ch['houses']} houses</p>
<table class="ct"><tr><th></th><th>Placement</th><th>Sign</th><th>Degree</th><th>House</th></tr>{rows}</table>
<h4 style="text-align:center;margin-top:5mm">✧ Your Hermetic Lots</h4>
<table class="ct"><tr><th></th><th>Lot</th><th>Sign</th><th>Degree</th><th>House</th></tr>{lrows}</table></div>"""


def compare_table(sr, natal):
    a = {p["body"]: p for p in natal["placements"]}
    b = {p["body"]: p for p in sr["placements"]}
    def cell(p):
        return f"{p['sign']} {p['degree']}<br><span style='color:#8a6a9a;font-size:9pt'>{ordinal(p['house'])} house{' (Rx)' if p['retrograde'] else ''}</span>"
    rows = "".join(f"<tr><td class='g'>{GLY[k]}&#xFE0E;</td><td>{'Rising' if k=='Ascendant' else k}</td><td>{cell(a[k])}</td><td>{cell(b[k])}</td></tr>" for k in ORDER)
    return f"""<div class="textflow"><h3>Your Birth Chart and Solar Return</h3>
<p style="text-align:center;margin-bottom:4mm">Tropical zodiac, {sr['houses']} houses</p>
<table class="ct"><tr><th></th><th>Placement</th><th>Birth Chart</th><th>Solar Return</th></tr>{rows}</table></div>"""


def divider(label, n):
    size = 110 if len(label) <= 6 else (72 if len(label) <= 10 else 54)
    art = {"Sun": sun(330, f"s{n}"), "Moon": moon(300, f"m{n}"), "Rising": eye(300), "The Nodes": moon(260, f"m{n}"), "Lilith": moon(260, f"m{n}")}.get(label, gold_scatter(300, 270, f"g{n}"))
    return f"""<section class="full divider"><h2 style="font-size:{size}pt;top:{70 if size==110 else 75}mm">{label}</h2>
<div class="deco" style="left:50%;top:140mm;transform:translateX(-50%)">{art}</div>
<div class="deco" style="left:12mm;top:14mm">{pink_stars(110)}</div>
<div class="deco" style="right:14mm;bottom:16mm">{pink_stars(90)}</div></section>"""


async def build(ch, name, date_str, sections, path, title=None, theme='', table_title='Your Birth Chart', natal=None, skip_table=False, subtitle=None):
    BODY_CLASS[0] = theme
    from pypdf import PdfReader, PdfWriter
    from playwright.async_api import async_playwright
    parts = [("full", cover(ch, name, date_str, title, subtitle, hide_big3=natal is not None))] + ([] if skip_table else [("text", compare_table(ch, natal) if natal else chart_table(ch, table_title))])
    buf, n = [], 0
    for kind, label, html in sections:
        if kind == "divider":
            if buf:
                parts.append(("text", '<div class="textflow">' + "".join(buf) + "</div>")); buf = []
            n += 1
            parts.append(("full", divider(label, n)))
        else:
            buf.append(f'<div class="{"newpage" if buf else ""}">{html}</div>' if "<h3>" in html else html)
    if buf:
        parts.append(("text", '<div class="textflow">' + "".join(buf) + "</div>"))
    overlay = doc(f"""<div style="width:210mm;height:297mm;position:relative">
<img src="{svg_uri(border(520))}" style="position:absolute;top:12mm;left:30mm;width:150mm">
<img src="{svg_uri(border(520))}" style="position:absolute;bottom:11mm;left:30mm;width:150mm"></div>""")
    async with async_playwright() as p:
        b = await p.chromium.launch(**({'executable_path': os.environ['CHROME_PATH']} if os.environ.get('CHROME_PATH') else {}))
        pg = await b.new_page()

        async def render(h):
            await pg.set_content(h, wait_until="networkidle")
            return PdfReader(io.BytesIO(await pg.pdf(prefer_css_page_size=True, print_background=True)))
        ov = (await render(overlay)).pages[0]
        out = PdfWriter()
        for kind, h in parts:
            for page in (await render(doc(h))).pages:
                if kind == "text":
                    page.merge_page(ov)
                out.add_page(page)
        out.write(path)
        await b.close()
