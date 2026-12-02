"""Bextoft Star Reports: web server for the reading page and report engine."""
import os, sys, json, uuid, time, sqlite3, asyncio, threading, re, datetime as dt
from fastapi import FastAPI, HTTPException, Request, Header
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import geonamescache, httpx
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "engine"))
import swisseph as swe
from chart import calc
from solar_return import solar_return
from transits import exact_transits, lunations, upcoming, birth_details
import generate as G
from report_pdf import build

swe.set_ephe_path(os.path.join(HERE, "engine", "ephe"))
API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
SECRET = os.environ.get("WIX_SHARED_SECRET", "change-me")
DATA = os.environ.get("DATA_DIR", os.path.join(HERE, "data"))
os.makedirs(os.path.join(DATA, "pdf"), exist_ok=True)
PUBLIC_URL = os.environ.get("PUBLIC_URL", "https://star-reports-production.up.railway.app")
PRICES = json.loads(os.environ.get("PRICES_GBP", '{"birth": 30, "pastlife": 30, "solar": 30, "business": 50}'))
NAMES = {"birth": "Birth Chart Reading", "pastlife": "Past Life Astrology Reading",
         "solar": "Solar Return Reading", "business": "Business Astrology Reading"}
PREVIEWS_PER_IP_PER_DAY = int(os.environ.get("PREVIEW_LIMIT", "15"))

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
from fastapi.staticfiles import StaticFiles
app.mount("/fonts", StaticFiles(directory=os.path.join(HERE, "engine", "assets", "fonts")), name="fonts")

# ---------- storage ----------
def db():
    c = sqlite3.connect(os.path.join(DATA, "orders.db"), check_same_thread=False)
    c.execute("""create table if not exists orders (id text primary key, type text, input text, preview text,
                 status text, done int, total int, payment_id text, created real, ip text, error text)""")
    cols = [r[1] for r in c.execute("pragma table_info(orders)")]
    if "amount" not in cols:
        c.execute("alter table orders add column amount real")
    if "paid_at" not in cols:
        c.execute("alter table orders add column paid_at real")
    c.execute("create table if not exists errors (at real, path text, error text)")
    c.commit()
    return c

DB = db()
LOCK = threading.Lock()

def q(sql, *a):
    with LOCK:
        cur = DB.execute(sql, a); DB.commit(); return cur.fetchall()

def get_order(oid):
    r = q("select id,type,input,preview,status,done,total,payment_id,error from orders where id=?", oid)
    if not r:
        raise HTTPException(404, "Order not found")
    k = ["id", "type", "input", "preview", "status", "done", "total", "payment_id", "error"]
    o = dict(zip(k, r[0])); o["input"] = json.loads(o["input"]); return o

# ---------- errors ----------
import traceback
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException


@app.exception_handler(Exception)
async def on_error(request: Request, exc: Exception):
    """Any crash comes back as JSON with a friendly message, and is logged for the orders page."""
    try:
        q("insert into errors values (?,?,?)", time.time(), request.url.path, traceback.format_exc()[-1500:])
    except Exception:
        pass
    return JSONResponse({"detail": "Something went wrong on our side. Please try again in a minute, and if it happens again, message Bex."}, status_code=500)


# ---------- places ----------
GC = geonamescache.GeonamesCache()
COUNTRIES = {k: v["name"] for k, v in GC.get_countries().items()}
ADMIN_GB = {"ENG": "England", "SCT": "Scotland", "WLS": "Wales", "NIR": "Northern Ireland"}
US_STATES = {k: v["name"] for k, v in GC.get_us_states().items()}
CITIES = sorted(GC.get_cities().values(), key=lambda c: -c["population"])
for c in CITIES:
    region = ADMIN_GB.get(c["admin1code"], "") if c["countrycode"] == "GB" else (US_STATES.get(c["admin1code"], "") if c["countrycode"] == "US" else "")
    c["label"] = ", ".join(x for x in [c["name"], region, COUNTRIES.get(c["countrycode"], c["countrycode"])] if x)
    c["key"] = c["name"].lower()
    c["alts"] = {a.lower() for a in c.get("alternatenames", []) if a.isascii()}
CITY_BY_ID = {str(c["geonameid"]): c for c in CITIES}

@app.get("/api/places")
def places(q_: str = "", q: str = ""):
    s = (q or q_).strip().lower()
    if len(s) < 2:
        return []
    hits = [c for c in CITIES if c["key"].startswith(s)]
    if len(hits) < 8:
        hits += [c for c in CITIES if c not in hits and any(a.startswith(s) for a in c["alts"])][:8]
    return [{"id": str(c["geonameid"]), "label": c["label"]} for c in hits[:8]]

def place(pid):
    c = CITY_BY_ID.get(str(pid))
    if not c:
        raise HTTPException(400, "Please choose a place from the list")
    return c

# ---------- charts ----------
def charts(o):
    swe.set_ephe_path(os.path.join(HERE, "engine", "ephe"))
    i = o["input"]
    bp = place(i["birth_place"])
    zodiac = "sidereal" if o["type"] == "pastlife" else i.get("zodiac", "tropical")
    houses = "whole" if (zodiac == "sidereal" or o["type"] == "business") else i.get("houses", "whole")
    natal = calc(i["date"], i["time"], bp["timezone"], bp["latitude"], bp["longitude"], zodiac, houses)
    if o["type"] != "solar":
        return natal, None
    sp = place(i["sr_place"])
    natal = calc(i["date"], i["time"], bp["timezone"], bp["latitude"], bp["longitude"], "tropical", houses)
    sr = solar_return(natal, int(i["sr_year"]), sp["latitude"], sp["longitude"], sp["timezone"], houses)
    return sr, natal

def ordinal(n):
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"

ROWS = ["Ascendant", "Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto",
        "North Node", "South Node", "Chiron", "Lilith", "Midheaven"]

def table_json(ch, natal=None):
    pl = {p["body"]: p for p in ch["placements"]}
    npl = {p["body"]: p for p in natal["placements"]} if natal else None
    rows = []
    for b in ROWS:
        p = pl[b]
        r = {"body": "Rising" if b == "Ascendant" else b, "sign": p["sign"], "degree": p["degree"], "house": ordinal(p["house"]), "rx": p["retrograde"]}
        if npl:
            n = npl[b]; r["natal"] = f"{n['sign']} {n['degree']}, {ordinal(n['house'])}"
        rows.append(r)
    lots = [{"lot": l["lot"], "sign": l["sign"], "degree": l["degree"], "house": ordinal(l["house"])} for l in ch["lots"]]
    return {"zodiac": ch["zodiac"], "houses": ch["houses"], "rows": rows, "lots": [] if natal else lots}

LOCKED = {
    "birth": ["Welcome to your chart", "Rising, Sun and Moon in full", "All twelve houses", "The North and South Nodes", "Chiron", "Lilith",
              "Midheaven", "Your hermetic lots", "Every aspect in your chart", "Your elemental balance"],
    "pastlife": ["The Soul's Origins", "Elemental Balance: The Soul's Alchemy", "The Unprocessed Imprint", "Sun, Moon and Rising as past life roles",
                 "Planets and houses through your lifetimes", "Chiron and Lilith", "The Nodes: your karmic pathway", "Archetypal roles across lifetimes",
                 "Karmic loops and repeating patterns", "Your current life contract"],
    "solar": ["Introduction to your year", "Sun, Moon and Rising: core focus of the year", "Planetary transits of your year", "Karmic and energetic markers",
              "Birth chart and solar return comparison", "Month by month energetic flow"],
    "business": ["Your goals, answered in brief", "A full chapter for each of your goals", "Your natural gifts", "Money and pricing",
                 "Social media and marketing, with content ideas and captions", "How your clients experience you", "Your purpose",
                 "Looking after yourself", "Your best dates ahead"],
}

PREVIEW_TASK = {
    "birth": "a free sneak peek of their birth chart",
    "pastlife": "a free sneak peek of their past life astrology reading, reading each placement as a past life role",
    "solar": "a free sneak peek of their solar return year ahead, reading each placement for the year from this birthday to the next",
    "business": "a free sneak peek of their business astrology reading, reading the Sun as brand identity, the Moon as what fulfils them at work and the Rising sign as how clients first see them",
}

def preview_prompt(o, ch):
    pl = {p["body"]: p for p in ch["placements"]}
    parts = []
    order = [("Ascendant", "Rising"), ("Sun", "Sun"), ("Moon", "Moon")] if o["type"] == "birth" else [("Sun", "Sun"), ("Moon", "Moon"), ("Ascendant", "Rising")]
    for b, lab in order:
        p = pl[b]
        parts.append(f"{lab} in {p['sign']}" + ("" if b == "Ascendant" else f" in the {ordinal(p['house'])} house"))
    return (f"Write {PREVIEW_TASK[o['type']]}, covering: " + "; ".join(parts) + ". For each one write an <h3> heading (e.g. 'Your Sun in Libra in the 12th House' or 'Your Scorpio Rising'), "
            "the title line, two paragraphs, then <h4>✧ How to Use This in Everyday Life</h4> with 4 or 5 tips. About 250 words each. Leave them wanting the full reading.")

# ---------- API ----------
@app.get("/", response_class=HTMLResponse)
def index():
    return open(os.path.join(HERE, "static", "index.html")).read()

@app.get("/reading/{oid}", response_class=HTMLResponse)
def reading_page(oid: str):
    """The link in the customer's email: shows progress, then the download button."""
    get_order(oid)
    return open(os.path.join(HERE, "static", "reading.html")).read()


@app.get("/api/config")
def config():
    return {"prices": PRICES, "names": NAMES, "locked": LOCKED}

@app.post("/api/preview")
async def preview(req: Request):
    i = await req.json()
    t = i.get("type")
    if t not in NAMES:
        raise HTTPException(400, "Unknown reading")
    for f in ["name", "date", "time", "birth_place"] + (["sr_place", "sr_year"] if t == "solar" else []) + (["goals"] if t == "business" else []):
        if not str(i.get(f, "")).strip():
            raise HTTPException(400, f"Please fill in {f.replace('_', ' ')}")
    ip = req.headers.get("x-forwarded-for", req.client.host if req.client else "").split(",")[0]
    if q("select count(*) from orders where ip=? and created>?", ip, time.time() - 86400)[0][0] >= PREVIEWS_PER_IP_PER_DAY:
        raise HTTPException(429, "You have made a lot of previews today. Please try again tomorrow.")
    cleanup()
    try:
        dt.datetime.strptime(f"{str(i['date']).strip()} {str(i['time']).strip()[:5]}", "%Y-%m-%d %H:%M")
    except ValueError:
        raise HTTPException(400, "Please check your date and time of birth.")
    oid = uuid.uuid4().hex[:16]
    o = {"id": oid, "type": t, "input": {k: (str(v)[:2000]) for k, v in i.items()}}
    ch, natal = charts(o)
    log = []
    async with httpx.AsyncClient() as c:
        html = await G.write_section(c, asyncio.Semaphore(1), G.chart_summary(ch, i["name"]), preview_prompt(o, ch), 3500, API_KEY, 0, log,
                                     {"pastlife": G.PAST_LIFE_VOICE, "solar": G.SR_VOICE, "business": G.BIZ_VOICE_OLD}.get(t, ""))
    (secs, _) = await G.polish([("text", None, html)], API_KEY)
    html = secs[0][2]
    q("insert into orders (id,type,input,preview,status,done,total,payment_id,created,ip,error) values (?,?,?,?,?,?,?,?,?,?,?)",
      oid, t, json.dumps(o["input"]), html, "preview", 0, 0, None, time.time(), ip, None)
    extra = {}
    if t == "solar":
        m = ch["return_moment"]; extra["return_moment"] = m.strftime("%d %B %Y at %H:%M")
    return {"order_id": oid, "table": table_json(ch, natal), "preview": html, "locked": LOCKED[t], "price": PRICES[t], "name": NAMES[t], **extra}

def cleanup():
    """Delete orders and readings older than 12 months."""
    cutoff = time.time() - 365 * 86400
    for (oid,) in q("select id from orders where created<?", cutoff):
        try:
            os.remove(os.path.join(DATA, "pdf", f"{oid}.pdf"))
        except FileNotFoundError:
            pass
    q("delete from orders where created<?", cutoff)

def _paid_rows(month=None):
    rows = q("select id,type,input,status,coalesce(paid_at,created),payment_id,amount from orders where status!='preview' order by coalesce(paid_at,created) desc")
    out = []
    for oid, t, inp, st, when, pid, amt in rows:
        d = dt.datetime.fromtimestamp(when, dt.timezone.utc).astimezone(ZoneInfo("Europe/London"))
        if month and d.strftime("%Y-%m") != month:
            continue
        out.append({"id": oid, "type": t, "input": json.loads(inp), "status": st, "date": d, "payment_id": pid or "", "amount": amt})
    return out


@app.get("/admin", response_class=HTMLResponse)
def admin(key: str = ""):
    """Bex's order list: bookmark /admin?key=YOUR_SECRET"""
    check_secret(key)
    rows = _paid_rows()
    week = q("select count(*) from orders where created>?", time.time() - 7 * 86400)[0][0]
    tr = ""
    for r in rows[:300]:
        i = r["input"]
        dl = f'<a href="/api/download/{r["id"]}">PDF</a>' if r["status"] == "ready" else ""
        amt = f"£{r['amount']:.2f}" if r["amount"] is not None else "not recorded"
        tr += (f"<tr><td>{r['date']:%d %b %Y %H:%M}</td><td>{NAMES[r['type']]}</td><td>{amt}</td><td>{i.get('name','')}</td><td>{i.get('email','')}</td>"
               f"<td>{ {'ready': '✅ Delivered', 'writing': '✍️ Writing', 'error': '⚠️ Problem'}.get(r['status'], r['status'])}</td><td>{dl}</td></tr>")
    total = sum(r["amount"] or 0 for r in rows)
    months = sorted({r["date"].strftime("%Y-%m") for r in rows}, reverse=True)
    links = " ".join(f'<a class="btn" href="/admin/month.csv?key={key}&month={m}">⬇ {dt.datetime.strptime(m, "%Y-%m"):%B %Y}</a>' for m in months) or "Downloads appear here once you have sales."
    return f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Star Report Orders</title>
<style>body{{font-family:Georgia,serif;background:#f6eefa;color:#2d2433;padding:20px}}h1{{color:#8a2be2}}h2{{color:#8a2be2;font-size:20px}}table{{border-collapse:collapse;width:100%;background:#fff}}
th{{background:#f7a8dc;text-align:left;padding:8px}}td{{padding:7px 8px;border-bottom:1px solid #ecdcef;font-size:14px}}.box{{background:#fff;padding:12px 16px;border-radius:12px;display:inline-block;margin:0 10px 16px 0}}
.btn{{display:inline-block;background:#e04fa8;color:#fff;text-decoration:none;padding:8px 14px;border-radius:20px;margin:0 8px 8px 0}}</style>
<h1>Star Report Orders</h1><div class="box"><b>{len(rows)}</b> paid readings</div><div class="box"><b>£{total:.2f}</b> in sales</div><div class="box"><b>{week}</b> sneak peeks in the last 7 days</div>
<h2>Monthly spreadsheets for your accounts</h2><p>{links}</p>
{_errors_html()}
<table><tr><th>Date</th><th>Reading</th><th>Paid</th><th>Name</th><th>Email</th><th>Status</th><th></th></tr>{tr or '<tr><td colspan=7>No orders yet</td></tr>'}</table>"""


def _errors_html():
    rows = q("select at, path, error from errors order by at desc limit 10")
    if not rows:
        return ""
    items = "".join(f"<li><b>{dt.datetime.fromtimestamp(a, dt.timezone.utc).astimezone(ZoneInfo('Europe/London')):%d %b %H:%M}</b> {p}<pre style='white-space:pre-wrap;font-size:11px'>{(e or '').replace('<','&lt;')[-600:]}</pre></li>" for a, p, e in rows)
    return f"<h2>Recent problems (send these to Claude)</h2><ul>{items}</ul>"


@app.get("/admin/month.csv")
def admin_csv(key: str = "", month: str = ""):
    check_secret(key)
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise HTTPException(400, "Month should look like 2026-11")
    import csv, io
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Date paid (UK time)", "Reading", "Amount paid (GBP)", "Customer name", "Customer email", "Wix payment ID", "Status"])
    rows = sorted(_paid_rows(month), key=lambda r: r["date"])
    for r in rows:
        w.writerow([r["date"].strftime("%d/%m/%Y %H:%M"), NAMES[r["type"]], f"{r['amount']:.2f}" if r["amount"] is not None else "",
                    r["input"].get("name", ""), r["input"].get("email", ""), r["payment_id"],
                    {"ready": "Delivered", "writing": "Writing", "error": "Problem"}.get(r["status"], r["status"])])
    w.writerow([])
    w.writerow(["Total", "", f"{sum(r['amount'] or 0 for r in rows):.2f}"])
    name = f"Star_Report_Sales_{dt.datetime.strptime(month, '%Y-%m'):%B_%Y}.csv"
    from fastapi.responses import Response
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})


def check_secret(x):
    if x != SECRET:
        raise HTTPException(403, "Forbidden")

@app.get("/api/order/{oid}")
def order_info(oid: str, x_secret: str = Header(None)):
    """For the Wix backend: the price and name to charge."""
    check_secret(x_secret)
    o = get_order(oid)
    return {"id": oid, "type": o["type"], "name": NAMES[o["type"]], "price": PRICES[o["type"]], "status": o["status"],
            "customer_name": o["input"].get("name"), "email": o["input"].get("email")}

@app.post("/api/link")
async def link(req: Request, x_secret: str = Header(None)):
    check_secret(x_secret)
    b = await req.json()
    t = q("select type from orders where id=?", b["orderId"])
    if not t:
        raise HTTPException(404, "Order not found")
    # Wix has just charged the price from /api/order, so record that amount
    q("update orders set payment_id=?, amount=? where id=?", b["paymentId"], PRICES[t[0][0]], b["orderId"])
    return {"ok": True}

@app.post("/api/paid")
async def paid(req: Request, x_secret: str = Header(None)):
    """Called by the Wix backend when Wix confirms a successful payment."""
    check_secret(x_secret)
    b = await req.json()
    r = q("select id, status from orders where payment_id=?", b["paymentId"])
    if not r:
        raise HTTPException(404, "No order for this payment")
    oid, status = r[0]
    q("update orders set paid_at=coalesce(paid_at, ?) where id=?", time.time(), oid)
    if status in ("preview", "error"):
        q("update orders set status='writing', done=0, total=1, error=null where id=?", oid)
        threading.Thread(target=run_job, args=(oid,), daemon=True).start()
    o = get_order(oid)
    return {"ok": True, "orderId": oid, "email": o["input"].get("email"), "firstName": (o["input"].get("name") or "").strip().split(" ")[0].title(),
            "readingName": NAMES[o["type"]], "link": f"{PUBLIC_URL}/reading/{oid}"}

@app.get("/api/status/{oid}")
def status(oid: str):
    o = get_order(oid)
    return {"status": o["status"], "done": o["done"], "total": max(o["total"], 1),
            "download": f"/api/download/{oid}" if o["status"] == "ready" else None}

@app.get("/api/download/{oid}")
def download(oid: str):
    o = get_order(oid)
    path = os.path.join(DATA, "pdf", f"{oid}.pdf")
    if o["status"] != "ready" or not os.path.exists(path):
        raise HTTPException(404, "Not ready yet")
    fname = re.sub(r"[^A-Za-z]", "", o["input"]["name"]) + "_" + NAMES[o["type"]].replace(" ", "_") + ".pdf"
    return FileResponse(path, media_type="application/pdf", filename=fname)

# ---------- report jobs ----------
def run_job(oid):
    swe.set_ephe_path(os.path.join(HERE, "engine", "ephe"))  # Swiss Ephemeris settings are per thread
    try:
        asyncio.run(_job(oid))
    except Exception as e:
        q("update orders set status='error', error=? where id=?", str(e)[:500], oid)

async def _job(oid):
    o = get_order(oid)
    i, t, name = o["input"], o["type"], o["input"]["name"].strip().split()[0].title()
    ch, natal = charts(o)
    today = dt.date.today()
    kw = {}
    if t == "birth":
        plan = G.plan(ch); extra = ""; summary = None
    elif t == "pastlife":
        plan = G.plan_past_life(ch); extra = G.PAST_LIFE_VOICE; summary = None
    elif t == "solar":
        sp = place(i["sr_place"])
        plan = G.plan_solar_return(ch, natal); extra = G.SR_VOICE; summary = G.sr_summary(ch, natal, name, sp["label"])
    else:
        goals = await G.extract_goals(i["goals"], API_KEY)
        ex = exact_transits(ch, today, 365)
        _, ingr, stations = upcoming(ch, today, 365)
        nxt = [x for x in lunations(ch, today, 365) if "Eclipse" in x or "New Moon" in x] + stations + ingr
        plan = [(k, l, (p.replace("{name}", name) if p else p), m) for k, l, p, m in G.plan_business2(ch, i["goals"], goals, ex, nxt, birth_details(ch))]
        extra = G.BIZ_VOICE; summary = None
    total = sum(1 for s in plan if s[0] == "text") + 2
    q("update orders set total=?, done=0 where id=?", total, oid)
    log = []
    G.PROGRESS[id(log)] = lambda: q("update orders set done=done+1 where id=?", oid)
    secs = await _generate(ch, name, plan, extra, summary, log)
    secs, _ = await G.polish(secs, API_KEY)
    q("update orders set done=done+1 where id=?", oid)
    path = os.path.join(DATA, "pdf", f"{oid}.pdf")
    if t == "birth":
        await build(ch, name, _fmt(i["date"]), secs, path)
    elif t == "pastlife":
        await build(ch, name, _fmt(i["date"]), secs, path, title="Your Past Life<br>Astrology Report")
    elif t == "solar":
        y = int(i["sr_year"]); m = ch["return_moment"]
        await build(ch, name, f"{m:%B %Y} to {m.replace(year=m.year + 1):%B %Y}" if not (m.month == 2 and m.day == 29) else f"{y} to {y+1}",
                    secs, path, title="Your Solar<br>Return", theme="cloud", natal=natal)
    else:
        await build(ch, name, _fmt(i["date"]), secs, path, title="Your Business<br>Astrology Reading", theme="pearl", skip_table=True,
                    subtitle="Your business and the path ahead")
    G.PROGRESS.pop(id(log), None)
    q("update orders set status='ready', done=total where id=?", oid)

async def _generate(ch, name, plan, extra, summary, log):
    summary = summary or G.chart_summary(ch, name)
    sem = asyncio.Semaphore(5)
    async with httpx.AsyncClient() as client:
        tasks = [G.write_section(client, sem, summary, s[2], s[3], API_KEY, n, log, extra) for n, s in enumerate(plan) if s[0] == "text"]
        res = await asyncio.gather(*tasks)
    it = iter(res)
    return [(s[0], s[1], next(it) if s[0] == "text" else None) for s in plan]

def _fmt(d):
    y, m, dd = d.split("-"); return f"{int(dd)}/{int(m)}/{y}"
