"""Write a full birth chart report in Bex's voice from calculated chart data."""
import sys, json, asyncio, re, os, time
import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
VOICE = open(os.path.join(HERE, "voice.md")).read()
MODEL = "claude-sonnet-5-5"
RULERS = {"Aries": "Mars", "Taurus": "Venus", "Gemini": "Mercury", "Cancer": "Moon", "Leo": "Sun",
          "Virgo": "Mercury", "Libra": "Venus", "Scorpio": "Pluto (traditional ruler Mars)",
          "Sagittarius": "Jupiter", "Capricorn": "Saturn", "Aquarius": "Uranus (traditional ruler Saturn)",
          "Pisces": "Neptune (traditional ruler Jupiter)"}
SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius",
         "Capricorn", "Aquarius", "Pisces"]
ELEMENT = {s: ["Fire", "Earth", "Air", "Water"][i % 4] for i, s in enumerate(SIGNS)}
SUB = ("Use the sub headings <h4>✧ Core Traits</h4>, <h4>✧ Strengths to Leverage</h4>, "
       "<h4>✧ Challenges to Address</h4> and <h4>✧ How to Embody This in Daily Life</h4> (5 to 7 tips).")


def ordinal(n):
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def chart_summary(ch, name):
    lines = [f"Client first name: {name}", f"Zodiac: {ch['zodiac']}. House system: {ch['houses']}."]
    for p in ch["placements"]:
        lines.append(f"{p['body']}: {p['degree']} {p['sign']}, {ordinal(p['house'])} house{' (retrograde)' if p['retrograde'] else ''}")
    for l in ch["lots"]:
        lines.append(f"Lot of {l['lot']}: {l['degree']} {l['sign']}, {ordinal(l['house'])} house")
    lines.append("Aspects: " + "; ".join(f"{a['a']} {a['aspect'].lower()} {a['b']} (orb {a['orb']}°)" for a in ch["aspects"]))
    return "\n".join(lines)


def plan(ch):
    pl = {p["body"]: p for p in ch["placements"]}
    asc_i = SIGNS.index(pl["Ascendant"]["sign"])
    zod = ch["zodiac"]
    s = []
    s.append(("text", None, f"Write the welcome section for this {zod} birth chart report. Heading: <h3>Welcome to Your {zod.title()} Birth Chart Report</h3>. "
              f"About 450 words. Warmly explain what a birth chart is, what {zod} astrology is and how it differs simply, what the report covers "
              "(Rising, Sun and Moon, the planets through all twelve houses, the Nodes, Chiron, Lilith, Midheaven, the hermetic lots, the aspects and the elements), "
              f"and that it uses {ch['houses']} houses so charts made elsewhere with other settings may look slightly different. "
              "Say the report is guidance to take what resonates and leave the rest. End with how to get the most from it (read slowly, journal, revisit). No sub headings.", 2000))
    for body, label, words in [("Ascendant", "Rising", 1300), ("Sun", "Sun", 1300), ("Moon", "Moon", 1300)]:
        p = pl[body]
        head = f"Your Rising Sign in {p['sign']}" if body == "Ascendant" else f"Your {body} in {p['sign']}"
        extra = "" if body == "Ascendant" else f" Weave in its {ordinal(p['house'])} house placement in its own paragraph."
        s.append(("divider", label, None, 0))
        s.append(("text", None, f"Write the {label} section. Heading: <h3>{head}</h3> then the title line. About {words} words.{extra} {SUB}", 4500))
    s.append(("divider", "The Planets and Houses", None, 0))
    s.append(("text", None, "Write a short introduction (about 250 words, heading <h3>Planetary Placements and Houses</h3>) explaining what planets and houses are "
              "and how to read the house sections that follow. No sub headings.", 1500))
    for h in range(1, 13):
        sign = SIGNS[(asc_i + h - 1) % 12] if ch["houses"] == "Whole Sign" else None
        inside = [p for p in ch["placements"] if p["house"] == h and p["body"] not in ("Ascendant", "Midheaven", "North Node", "South Node", "Chiron", "Lilith")]
        if sign is None:
            sign = SIGNS[int(ch["raw"]["cusps"][h - 1] // 30)]
        ruler = RULERS[sign].split(" (")[0]
        rp = pl.get(ruler)
        if inside:
            pls = ", ".join(f"{p['body']} in {p['sign']}" for p in inside if p["body"] not in ("Sun", "Moon"))
            done = [p["body"] for p in inside if p["body"] in ("Sun", "Moon")]
            task = (f"Planets here: {', '.join(p['body'] + ' in ' + p['sign'] for p in inside)}. "
                    + (f"The {' and '.join(done)} already had full sections, so only mention briefly how it colours this house. " if done else "")
                    + (f"For each of these planets ({pls}) write a sub section <h4>✧ [Planet] in [Sign] in the {ordinal(h)} House</h4> of about 300 words. " if pls else ""))
        else:
            task = (f"This house holds no planets. Explain what an empty house means (a calmer, more settled area of life), describe how {sign} colours it, "
                    f"then follow its ruler {ruler}" + (f", which sits in {rp['sign']} in your {ordinal(rp['house'])} house," if rp else "") +
                    " and explain how that links the two areas of life. ")
        words = (700 if not inside else 550) + 300 * len([p for p in inside if p["body"] not in ("Sun", "Moon")])
        s.append(("text", None, f"Write the section for the {ordinal(h)} house. Heading: <h3>Your {ordinal(h)} House in {sign}</h3> then a title line naming the house theme "
                  f"(e.g. The House of Self and Identity). Explain what the house governs and how {sign} shapes it. {task}"
                  f"End with <h4>✧ How to Use Your {ordinal(h)} House in Daily Life</h4> with 4 to 6 tips. About {words} words.", words * 3 + 1000))
    for body, label, words, note in [
        ("North Node", "The Nodes", 1500, f"Cover both the North Node in {pl['North Node']['sign']} ({ordinal(pl['North Node']['house'])} house) and South Node in {pl['South Node']['sign']} ({ordinal(pl['South Node']['house'])} house). Heading <h3>Your North and South Nodes</h3>. Use sub headings for each node, then <h4>✧ How to Embody This in Daily Life</h4>."),
        ("Chiron", "Chiron", 1000, None), ("Lilith", "Lilith", 1000, None), ("Midheaven", "Midheaven", 1000, None)]:
        p = pl[body]
        s.append(("divider", label, None, 0))
        if note is None:
            note = (f"Heading <h3>Your {label} in {p['sign']}</h3>" + (f" (in the {ordinal(p['house'])} house)" if body != "Midheaven" else "") +
                    f". First briefly explain what {label} is. {SUB}")
        s.append(("text", None, f"Write the {label} section. {note} About {words} words.", words * 3 + 1000))
    s.append(("divider", "The Hermetic Lots", None, 0))
    lots_txt = "; ".join(f"Lot of {l['lot']} in {l['sign']}, {ordinal(l['house'])} house" for l in ch["lots"])
    s.append(("text", None, "Write the hermetic lots section. Heading <h3>Your Hermetic Lots</h3>. Start with about 200 words explaining what the hermetic lots are "
              f"(ancient points calculated from the Ascendant, Sun, Moon and planets) and that this is a {'day' if ch['day_chart'] else 'night'} chart. "
              f"Then a sub section <h4>✧ Lot of [Name] in [Sign]</h4> for each of these, about 330 words each, explaining what the lot represents, its sign and house, "
              f"and ending with two or three practical ways to work with it written into the prose: {lots_txt}.", 9000))
    s.append(("divider", "The Aspects", None, 0))
    asp = ch["aspects"]
    for i in range(0, len(asp), 6):
        chunk = asp[i:i + 6]
        intro = ("Start with heading <h3>The Aspects</h3> and about 200 words explaining what aspects are and what conjunctions, sextiles, squares, trines and oppositions mean. "
                 if i == 0 else "Continue the aspects section (no <h3>). ")
        names = "; ".join(f"{a['a']} {a['aspect']} {a['b']}" for a in chunk)
        s.append(("text", None, intro + f"Write a sub section <h4>✧ [Planet] [Aspect] [Planet]</h4> for each of these aspects, about 300 words each, with the practical "
                  f"way to work with it woven into the final paragraph: {names}.", 7000))
    counts = {}
    for p in ch["placements"]:
        if p["body"] in ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "Ascendant"):
            counts[ELEMENT[p["sign"]]] = counts.get(ELEMENT[p["sign"]], 0) + 1
    s.append(("divider", "The Elements", None, 0))
    s.append(("text", None, f"Write the elements section. Heading <h3>Your Elemental Balance</h3>. Counts of the ten planets plus Rising by element: "
              f"{json.dumps(counts)}. Explain each element, what their balance shows, what is strongest and what may need nurturing, with <h4>✧ Bringing Your Elements Into Balance</h4> "
              "and 5 to 7 tips. About 900 words. Finish the whole report with a warm closing paragraph thanking them, then <p class=\"signoff\">Bex Tofts Astrologer</p>.", 4000))
    return s


def clean(html):
    html = re.sub(r"^```(html)?|```$", "", html.strip()).strip()
    html = html.replace(" — ", ", ").replace("—", ", ").replace(" – ", ", ").replace("–", "-")
    return html


PROGRESS = {}


async def write_section(client, sem, summary, prompt, max_tokens, key, idx, log, extra_voice=""):
    body = {"model": MODEL, "max_tokens": max_tokens, "thinking": {"type": "between_tools"},
            "system": [{"type": "text", "text": VOICE + extra_voice, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": f"CHART DATA\n{summary}\n\nTASK\n{prompt}"}]}
    async with sem:
        for attempt in range(6):
            r = await client.post("https://api.anthropic.com/v1/messages", json=body, timeout=300,
                                  headers={"x-api-key": key, "anthropic-version": "2023-06-01"})
            if r.status_code == 200:
                d = r.json()
                log.append(d["usage"])
                cb = PROGRESS.get(id(log))
                if cb: cb()
                print(f"  section {idx} done ({d['usage']['output_tokens']} tokens, {[c['type'] for c in d['content']]})", flush=True)
                if d.get("stop_reason") == "max_tokens":
                    print(f"  section {idx}: hit max_tokens", flush=True)
                return clean("".join(c.get("text", "") for c in d["content"] if c.get("type") == "text"))
            if r.status_code < 500 and r.status_code != 429:
                raise RuntimeError(r.text)
            wait = 15 * (attempt + 1)
            print(f"  section {idx}: {r.status_code}, retrying in {wait}s", flush=True)
            await asyncio.sleep(wait)
        raise RuntimeError(r.text)


async def generate(ch, name, key, parallel=4, plan_fn=None, extra_voice="", summary=None):
    summary = summary or chart_summary(ch, name)
    sections = (plan_fn or plan)(ch)
    sem = asyncio.Semaphore(parallel)
    log = []
    async with httpx.AsyncClient() as client:
        tasks = [write_section(client, sem, summary, s[2], s[3], key, i, log, extra_voice) if s[0] == "text" else None
                 for i, s in enumerate(sections)]
        results = await asyncio.gather(*[t for t in tasks if t])
    it = iter(results)
    out = [(s[0], s[1], next(it) if s[0] == "text" else None) for s in sections]
    return out, log


PAST_LIFE_VOICE = """

PAST LIFE REPORT TONE
- This is a sidereal past life astrology report. Interpret the chart as a map of the soul's memory across lifetimes: the South Node, 12th house, Moon, Saturn, Pluto, Chiron and the elemental balance carry the strongest past life threads.
- Describe past lifetimes with rich, evocative imagery of eras, places, roles and ways of living (temples, villages, courts, guilds, healers, scribes, sailors and so on), always chosen to fit the chart's signs, houses and elements, and presented as the soul's story the chart suggests.
- Keep it gentle, compassionate and empowering. Never describe graphic violence, abuse, death scenes or trauma in detail. Speak of old wounds, fears and patterns softly, always linked to healing and freedom now.
- Always bring it back to this lifetime: how the old pattern or gift shows up today and practical ways to heal it or use it.
"""


def plan_past_life(ch):
    pl = {p["body"]: p for p in ch["placements"]}
    s = []
    def T(prompt, words):
        s.append(("text", None, prompt + f" About {words} words.", words * 3 + 1000))
    def D(label):
        s.append(("divider", label, None, 0))
    sn, nn = pl["South Node"], pl["North Node"]
    T("Write the opening section. Heading <h3>What is Past Life Astrology?</h3>. Explain past life astrology and reincarnation warmly and simply, that this report uses the sidereal zodiac "
      "and Whole Sign houses (so charts made elsewhere may differ), and the key points it reads (South Node, North Node, planets and houses, Chiron, Lilith, the 12th house). "
      "Say it is guidance to take what resonates. Then <h4>✧ How to Use This Report</h4> with numbered style short sub points written as <ul> tips: reflect, journal prompts, healing practices, "
      "align with your purpose, practical integration steps, be patient and compassionate with yourself.", 1400)
    D("The Soul's Origins")
    T(f"Write <h3>The Soul's Origins</h3> with a title line. Describe the earliest settings and civilisations the soul's chart suggests (South Node in {sn['sign']} in the {ordinal(sn['house'])} house, "
      f"the 12th house, the Moon in {pl['Moon']['sign']} and the dominant elements), the kind of communities and roles the soul knew, and the gifts formed there. "
      "Use 2 or 3 <h4>✧</h4> sub headings of your own, and finish with <h4>✧ Reconnecting With Your Origins</h4> and 4 to 6 tips.", 1500)
    D("Elemental Balance")
    T("Write <h3>Elemental Balance: The Soul's Alchemy</h3> with a title line. Count the elements of the ten planets plus Rising from the chart data, explain each element as a soul memory, "
      "what is strongest and what the soul is learning to develop, with <h4>✧</h4> sub headings for each element and <h4>✧ Balancing Your Elements</h4> with 5 tips.", 1300)
    D("The Unprocessed Imprint")
    T("Write <h3>The Unprocessed Imprint</h3> with the title line <span class=\"title\">Understanding the Weight You Have Been Carrying</span>. Using Saturn, Pluto, Chiron, the Moon and the 12th house, "
      "gently describe the emotional patterns and sensitivities carried over from past lives, how they may show up today (fears, habits, sensitivities, longings), and why this lifetime is a time to release them. "
      "Use <h4>✧</h4> sub headings of your own and end with <h4>✧ Gently Releasing the Imprint</h4> and 5 to 7 tips.", 1400)
    for body, label in [("Sun", "Sun"), ("Moon", "Moon"), ("Ascendant", "Rising")]:
        p = pl[body]
        D(label)
        head = f"Your Rising Sign in {p['sign']}" if body == "Ascendant" else f"Your {body} in {p['sign']}"
        T(f"Write <h3>{head}</h3> then a title line. Interpret it as a past life role the soul has played again and again"
          + ("" if body == "Ascendant" else f", including its {ordinal(p['house'])} house placement") +
          ". Use <h4>✧ Past Life Settings and Roles</h4>, <h4>✧ The Gift You Carry</h4>, <h4>✧ The Karmic Lesson</h4> and <h4>✧ Integration in Daily Life</h4> with 5 to 7 tips.", 1500)
    D("Planets and Houses")
    T("Write a short introduction <h3>Planets and Houses Through Your Lifetimes</h3> explaining how each planet and its house tells part of the soul's story. No sub headings.", 300)
    for body in ["Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]:
        p = pl[body]
        T(f"Write <h3>{body} in {p['sign']} in the {ordinal(p['house'])} House</h3> then a title line. Briefly say what {body} rules, then the past life settings and roles this placement suggests, "
          f"the karmic gift and the karmic challenge. Use <h4>✧ Past Life Echoes</h4>, <h4>✧ Karmic Gifts</h4>, <h4>✧ Karmic Challenges</h4> and <h4>✧ Integration in Daily Life</h4> with 4 to 6 tips.", 900)
    for body in ["Chiron", "Lilith"]:
        p = pl[body]
        D(body)
        T(f"Write <h3>Your {body} in {p['sign']} in the {ordinal(p['house'])} House</h3> then a title line. Explain what {body} is, then the soul wound or exiled power it holds from past lives, "
          f"how it shows up now and how it becomes a gift. Use <h4>✧</h4> sub headings of your own and end with <h4>✧ Healing in Daily Life</h4> and 5 to 7 tips.", 1300)
    D("The Nodes")
    T(f"Write <h3>The Nodes: Your Karmic Pathway</h3> with a title line. Cover the South Node in {sn['sign']} in the {ordinal(sn['house'])} house (what the soul has mastered and over relies on) and "
      f"the North Node in {nn['sign']} in the {ordinal(nn['house'])} house (the direction of growth in this life), with <h4>✧</h4> sub headings for each, then <h4>✧ Walking Your North Node Path</h4> with 6 to 8 tips.", 2000)
    D("Archetypal Roles")
    T("Write <h3>Archetypal Roles Across Lifetimes</h3> with the title line <span class=\"title\">The Soul in Motion</span>. Explain what soul archetypes are, then identify FIVE archetypes clearly drawn from this chart, "
      "each as <h4>✧ The [Archetype Name]</h4> with a short italic line of keywords, which placements it comes from, two or three past life settings where it appeared, and how it shows up and can be used today.", 2600)
    D("Karmic Loops")
    T("Write <h3>Karmic Loops and Repeating Patterns</h3> with a title line. Explain what karmic loops are, then identify FOUR loops drawn from this chart, each as <h4>✧ Loop [n]: [Name]</h4> with "
      "<p><b>Core Pattern:</b> ...</p>, <p><b>Origin:</b> placements</p>, how it formed in past lives, how it shows up now, and <p><b>Breaking the Loop:</b></p> followed by 3 or 4 tips as a list.", 2600)
    D("Current Life Contract")
    T("Write <h3>Current Life Integration and Contract</h3> with a title line. Bring the whole report together: the soul's contract for this lifetime, the gifts to use, the patterns to release and the purpose "
      "the North Node points to. Use <h4>✧</h4> sub headings of your own, then <h4>✧ Your Soul Contract in Daily Life</h4> with 6 to 8 tips. Finish the whole report with a warm closing paragraph thanking them, "
      "then <p class=\"signoff\">Bex Tofts Astrologer</p>.", 1600)
    return s


BANNED = re.compile(r"\b(rather than|instead of|not just|not only|not merely|isn't about|is not about|less about|more than just)\b", re.I)


async def polish(sections, key):
    """Rewrite contrast phrases; never let this tidy-up step break a reading."""
    try:
        return await _polish(sections, key)
    except Exception:
        return sections, 0


async def _polish(sections, key):
    """Rewrite any sentence that slipped into a contrasting construction."""
    found = []
    for i, (k, l, h) in enumerate(sections):
        if not h:
            continue
        for sent in re.findall(r"[^.!?<>]*[.!?]", h):
            if BANNED.search(sent):
                found.append((i, sent.strip()))
    if not found:
        return sections, 0
    prompt = ("Rewrite each sentence below so it says what something IS, with no contrasting construction at all "
              "(no 'rather than', 'instead of', 'not just', 'not only', 'more than just', 'isn't about', 'less about'). Keep the meaning, warmth, British spelling "
              "and length. No em dashes. Return ONLY a JSON array of strings in the same order.\n\n" + json.dumps([s for _, s in found], ensure_ascii=False))
    async with httpx.AsyncClient() as c:
        r = await c.post("https://api.anthropic.com/v1/messages", timeout=300,
                         headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                         json={"model": MODEL, "max_tokens": 8000, "thinking": {"type": "between_tools"},
                               "messages": [{"role": "user", "content": prompt}]})
    text = "".join(b.get("text", "") for b in r.json()["content"] if b.get("type") == "text")
    new = json.loads(re.search(r"\[.*\]", text, re.S).group(0))
    out = [list(s) for s in sections]
    for (i, old), rep in zip(found, new):
        out[i][2] = out[i][2].replace(old, clean(rep), 1)
    return [tuple(s) for s in out], len(found)


SR_VOICE = """

SOLAR RETURN REPORT TONE
- This is a Solar Return report for the year from this birthday to the next. The Solar Return chart describes the themes, focus and growth of that year.
- Write about the year ahead as possibilities and invitations ("this year invites you to", "you may find"), upbeat and encouraging, with practical ways to make the most of each theme.
"""


def sr_summary(sr, natal, name, place):
    m = sr["return_moment"]
    return (f"SOLAR RETURN CHART for {name}, for the year {m.year} to {m.year + 1}, cast for {place} at the exact solar return on {m.strftime('%d %B %Y, %H:%M')}.\n"
            + chart_summary(sr, name) + "\n\nNATAL CHART for comparison:\n" + chart_summary(natal, name))


def plan_solar_return(sr, natal):
    from datetime import date
    pl = {p["body"]: p for p in sr["placements"]}
    npl = {p["body"]: p for p in natal["placements"]}
    m = sr["return_moment"]
    asc_i = SIGNS.index(pl["Ascendant"]["sign"])
    s = []
    def T(prompt, words):
        s.append(("text", None, prompt + f" About {words} words.", words * 3 + 1000))
    def D(label):
        s.append(("divider", label, None, 0))
    T(f"Write <h3>Introduction to Your Solar Return Year</h3> with NO title line, in Bex's own solar return style. Do not explain what a Solar Return is and do not open with the client's name. "
      f"Open straight into the year: 'Your Solar Return chart for {m.strftime('%B %Y')} opens a year of ...' naming the big themes, followed by one short line of genuine excitement such as '... this is going to be such a special year for you!'. "
      "Then say what the Solar Return Rising sign sets as the tone of the year. Then one paragraph each for the Sun, the Moon and the main planets or groups of planets, each opening with the placement itself "
      "(e.g. 'The Moon in Virgo in the 8th house brings an emotional focus on ...'). Finish with a paragraph starting 'Overall, this Solar Return describes a year of ...' and ending with how they are likely to feel by their next birthday. "
      "No sub headings, no aspects jargon.", 750)
    D("Sun, Moon and Rising")
    for body, label in [("Sun", "Sun"), ("Moon", "Moon"), ("Ascendant", "Rising")]:
        p = pl[body]
        head = f"Solar Return Rising in {p['sign']}" if body == "Ascendant" else f"Solar Return {body} in {p['sign']}, {ordinal(p['house'])} House"
        intro = ("Start with <h3>Sun, Moon and Rising: Core Focus of the Year</h3> and about 200 words on how these three set the tone of the year, then " if body == "Sun" else "")
        T(intro + f"Write <h4>✧ {head}</h4>: what it means for the year, where the focus and growth lie, and finish with a <ul> of 4 or 5 practical ways to work with it.", 800 if body == "Sun" else 650)
    D("Planetary Transits")
    planets = ["Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]
    for i in (0, 4):
        chunk = planets[i:i + 4]
        intro = ("Start with <h3>Planetary Transits: The Shifting Currents of Your Year</h3> and about 150 words of introduction, then " if i == 0 else "Continue (no <h3>): ")
        T(intro + "for each of these Solar Return placements write <h4>✧ [Planet] in [Sign], [n] House</h4> with about 350 words on how it plays out in everyday life this year, ending with one practical tip woven into the last sentence: "
          + "; ".join(f"{b} in {pl[b]['sign']}, {ordinal(pl[b]['house'])} house" for b in chunk) + ".", 1500)
    D("Markers of the Year")
    T("Write <h3>Karmic and Energetic Markers of the Year</h3> with about 150 words of introduction on the deeper inner work of the year, then <h4>✧</h4> sub sections of about 400 words for: "
      + "; ".join(f"{b} in {pl[b]['sign']}, {ordinal(pl[b]['house'])} house" for b in ["North Node", "Chiron", "Lilith"]) + ", each ending with practical ways to work with it.", 1500)
    D("Chart Comparison")
    T("Write <h3>Solar Return and Natal Chart Comparison</h3> with about 200 words explaining that a planet in the same sign strengthens familiar qualities and a change of sign opens a new chapter. "
      "Then for each planet a sub section <h4>✧ [Planet]: Natal [Sign] to Solar Return [Sign]</h4> of about 150 words: "
      + "; ".join(f"{b}: natal {npl[b]['sign']}, solar return {pl[b]['sign']}" for b in ["Sun", "Moon"] + planets) + ".", 1900)
    D("Month by Month")
    months = []
    y, mo = m.year, m.month
    for k in range(12):
        dd = date(y, mo, 15)
        import swisseph as swe
        jd = swe.julday(dd.year, dd.month, dd.day, 12)
        slon = swe.calc_ut(jd, swe.SUN)[0][0]
        ssign = SIGNS[int(slon // 30)]
        house = (SIGNS.index(ssign) - asc_i) % 12 + 1
        months.append(f"{dd.strftime('%B %Y')} (the Sun moves through {ssign}, lighting up your Solar Return {ordinal(house)} house)")
        mo += 1
        if mo > 12:
            mo, y = 1, y + 1
    for i in (0, 4, 8):
        intro = ("Start with <h3>Month by Month Energetic Flow</h3> and one sentence saying to use this as a monthly check in. " if i == 0 else "Continue (no <h3>). ")
        last = (" Finish the whole report with a warm closing paragraph about the year, then <p class=\"signoff\">Bex Tofts Astrologer</p>." if i == 8 else "")
        T(intro + "For each month write <h4>✧ [Month Year]</h4>, about 380 words on the energy, focus and feelings of that month, linked to the Solar Return themes and the house the Sun lights up, "
          "then <p><b>Focus of the month:</b></p> and a <ul> of 5 short focus points (no bold lead in): " + "; ".join(months[i:i + 4]) + "." + last, 1600)
    return s


BIZ_VOICE_OLD = """

BUSINESS REPORT TONE
- This is a business astrology report. Use the birth chart to give genuinely useful, specific business strategy tailored to the client's own business and goals (given in the task). Refer to their goals and numbers naturally.
- Be practical and concrete: content ideas, posting rhythms, offers, pricing mindset, sales approaches that feel natural, systems, routines and timing. Every section ends with clear actions.
- Encouraging and confident about their potential, never promising specific income or results. Astrology shows strengths, timing and style; their actions create the results.
"""


def plan_business(ch, goals, transits):
    pl = {p["body"]: p for p in ch["placements"]}
    lots = {l["lot"]: l for l in ch["lots"]}
    asc_i = SIGNS.index(pl["Ascendant"]["sign"])
    def hs(h):
        sign = SIGNS[(asc_i + h - 1) % 12] if ch["houses"] == "Whole Sign" else SIGNS[int(ch["raw"]["cusps"][h - 1] // 30)]
        ruler = RULERS[sign].split(" (")[0]
        inside = [p["body"] for p in ch["placements"] if p["house"] == h and p["body"] not in ("Ascendant", "Midheaven")]
        r = pl.get(ruler)
        return (f"{ordinal(h)} house in {sign}, ruled by {ruler}" + (f" (in {r['sign']}, {ordinal(r['house'])} house)" if r else "")
                + (f", containing {', '.join(inside)}" if inside else ", with no planets"))
    G = f" The client's business and goals in their own words: \"{goals}\"."
    s = []
    def T(prompt, words):
        s.append(("text", None, prompt + G + f" About {words} words.", words * 3 + 1000))
    def D(label):
        s.append(("divider", label, None, 0))
    T("Write <h3>Welcome to Your Business Astrology Report</h3>. Explain how the birth chart works as a business blueprint, that this report is built around their goals, "
      f"that it uses {ch['houses']} houses so charts elsewhere may differ, and that it is guidance to follow as they choose. End with how to use it (read, highlight, return to the action plan). No sub headings.", 650)
    D("Your Business Blueprint")
    for body, label in [("Sun", "Sun"), ("Moon", "Moon"), ("Ascendant", "Rising")]:
        p = pl[body]
        head = {"Sun": f"Your Sun in {p['sign']}: Your Brand Identity", "Moon": f"Your Moon in {p['sign']}: What Fulfils You at Work",
                "Ascendant": f"Your {p['sign']} Rising: How Clients First See You"}[body]
        T(f"Write <h3>{head}</h3> then a title line. Interpret it for their business ({ordinal(p['house'])} house where relevant), with <h4>✧ Your Business Strengths</h4>, "
          f"<h4>✧ Watch Outs</h4> and <h4>✧ Putting It Into Practice</h4> with 5 tips.", 1000)
    D("Money and Value")
    T(f"Write <h3>Money and Value</h3> with a title line. Use the {hs(2)}, Venus in {pl['Venus']['sign']} ({ordinal(pl['Venus']['house'])} house), Jupiter in {pl['Jupiter']['sign']} "
      f"({ordinal(pl['Jupiter']['house'])} house) and the Lot of Fortune in {lots['Fortune']['sign']} ({ordinal(lots['Fortune']['house'])} house). Cover their natural earning style, pricing and worth, "
      "the income streams that suit them best (relate to their subscriptions, app and readings), money mindset, with <h4>✧</h4> sub headings and end with <h4>✧ Money Actions</h4> and 6 tips.", 2000)
    D("Marketing and Social Media")
    T(f"Write <h3>Communication, Marketing and Social Media</h3> with a title line. Use the {hs(3)}, Mercury in {pl['Mercury']['sign']} ({ordinal(pl['Mercury']['house'])} house) and the {hs(11)}. "
      "Cover their natural voice, the content styles and formats that suit them, how to sell in a way that feels natural and fun for them, growing their audience and turning followers into paying customers. "
      "Use <h4>✧</h4> sub headings including <h4>✧ Content Ideas Made For Your Chart</h4> with at least 10 specific post or reel ideas, and end with <h4>✧ Your Weekly Social Media Rhythm</h4> as a day by day list.", 2400)
    D("Daily Work and Productivity")
    T(f"Write <h3>Daily Work and Productivity</h3> with a title line. Use the {hs(6)}, Mars in {pl['Mars']['sign']} ({ordinal(pl['Mars']['house'])} house) and Saturn in {pl['Saturn']['sign']} ({ordinal(pl['Saturn']['house'])} house). "
      "Cover how they work best, routines, systems and automation, energy and avoiding burnout, with <h4>✧</h4> sub headings and end with <h4>✧ Your Ideal Work Week</h4> and practical tips.", 1500)
    D("Career and Visibility")
    T(f"Write <h3>Career, Reputation and Visibility</h3> with a title line. Use the {hs(10)} and the Midheaven in {pl['Midheaven']['sign']}. Cover what they are here to be known for, their public image, "
      "becoming the go to name in their field, and visibility opportunities (collaborations, press, podcasts, live content), ending with <h4>✧ Visibility Actions</h4> and 5 tips.", 1500)
    D("Clients and Partnerships")
    T(f"Write <h3>Clients and Partnerships</h3> with a title line. Use the {hs(7)}. Describe their ideal client and customer, how to attract and keep them, collaborations and partnerships that suit them, "
      "and community building, ending with <h4>✧ Client Actions</h4> and 5 tips.", 1200)
    D("Growth and Success")
    T(f"Write <h3>Growth and Success</h3> with a title line. Use Jupiter in {pl['Jupiter']['sign']} ({ordinal(pl['Jupiter']['house'])} house), the Lot of Victory in {lots['Victory']['sign']} ({ordinal(lots['Victory']['house'])} house) "
      f"and the Lot of Spirit in {lots['Spirit']['sign']} ({ordinal(lots['Spirit']['house'])} house). Explain the lots briefly. Cover where expansion and wins come from and how to scale, with <h4>✧</h4> sub headings and <h4>✧ Growth Actions</h4>.", 1600)
    D("Purpose and Direction")
    T(f"Write <h3>Purpose and Direction</h3> with a title line. Use the North Node in {pl['North Node']['sign']} ({ordinal(pl['North Node']['house'])} house) and South Node in {pl['South Node']['sign']} "
      f"({ordinal(pl['South Node']['house'])} house) for the bigger mission of their business, what to grow into and what to stop leaning on, ending with <h4>✧ Living Your Purpose in Business</h4> and 5 tips.", 1200)
    counts = {}
    for p in ch["placements"]:
        if p["body"] in ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "Ascendant"):
            counts[ELEMENT[p["sign"]]] = counts.get(ELEMENT[p["sign"]], 0) + 1
    D("Your Working Style")
    T(f"Write <h3>Your Working Style</h3> with a title line. Element counts of the planets plus Rising: {json.dumps(counts)}. Cover how their elemental balance shapes the way they work, plan, sell and rest, "
      "a summary of their top business strengths and their main challenges, with <h4>✧</h4> sub headings and <h4>✧ Working With Your Style</h4> tips.", 1200)
    hits, ingresses, retro = transits
    D("Your Action Plan")
    T("Write <h3>The Timing of Your Year</h3> with a title line. Using these upcoming transits, explain what each period means for their business and what to do then (launch, promote, build, rest, review). "
      "Group them in date order as <h4>✧ [Month range]: [Theme]</h4> sub headings. Include Mercury retrograde periods as times to review, refresh old content and avoid big launches if possible. Transits: "
      + "; ".join(hits) + ". Ingresses: " + "; ".join(ingresses) + ". Stations: " + "; ".join(retro) + ".", 2000)
    T("Write <h3>Your Action Plan</h3> with a title line. Bring the whole report together into a clear plan towards their goals: <h4>✧ Your First 30 Days</h4>, <h4>✧ Days 31 to 60</h4>, <h4>✧ Days 61 to 90</h4> "
      "each as a list of specific actions, then <h4>✧ Your Best Launch and Promotion Windows</h4> summarising the best dates from the transits above, and <h4>✧ Your Ongoing Monthly Rhythm</h4>. "
      "Transits for reference: " + "; ".join(hits) + ". Finish the whole report with a warm, motivating closing paragraph, then <p class=\"signoff\">Bex Tofts Astrologer</p>.", 1600)
    return s


BIZ_VOICE = """

BUSINESS READING STYLE (match Bex's business readings exactly)
- Written as a personal letter style reading from Becky to the client, warm and chatty ("we will come back to this", "this is such a lovely placement"), using their first name now and then. Never thank them for their message, never say you loved reading it, and never say something in their chart made you smile, because the reading is generated straight away.
- Built around the client's own goals. Use the birth chart to give specific, practical business guidance, and give precise dates from the transit lists provided whenever timing is mentioned (e.g. "on the 7th of January 2027"). Only use dates from the lists provided. Never invent dates.
- Explain each house, ruler, lot or transit in plain words the first time it appears ("the ruler is like the manager of that department").
- Every chapter ends with a pink box exactly like this: <div class="howto"><h4>How to use this</h4><ul><li>...</li></ul></div> with 4 to 7 practical steps, each tied to a placement or date.
- Encouraging and honest. Never promise specific income or results: the chart shows strengths, style and timing, and their actions create the results.
- Within chapters use <h4> sub headings (no ✧ needed) like "The 6th house: your daily work".
"""


async def extract_goals(goals, key):
    prompt = ("Turn this client's message about their business into 3 to 6 short goal questions written in their voice, like 'Can I build a full diary of committed regulars?' "
              "or 'How can I reach £10,000 a month after tax?'. Keep their numbers. Return ONLY a JSON array of strings.\n\n" + goals)
    async with httpx.AsyncClient() as c:
        r = await c.post("https://api.anthropic.com/v1/messages", timeout=120, headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                         json={"model": MODEL, "max_tokens": 800, "thinking": {"type": "between_tools"}, "messages": [{"role": "user", "content": prompt}]})
    text = "".join(b.get("text", "") for b in r.json()["content"] if b.get("type") == "text")
    return json.loads(re.search(r"\[.*\]", text, re.S).group(0))


def plan_business2(ch, goals_text, goal_qs, exact4, next18, born):
    pl = {p["body"]: p for p in ch["placements"]}
    lots = {l["lot"]: l for l in ch["lots"]}
    asc_i = SIGNS.index(pl["Ascendant"]["sign"])
    def hs(h):
        sign = SIGNS[(asc_i + h - 1) % 12] if ch["houses"] == "Whole Sign" else SIGNS[int(ch["raw"]["cusps"][h - 1] // 30)]
        ruler = RULERS[sign].split(" (")[0]
        inside = [p["body"] for p in ch["placements"] if p["house"] == h and p["body"] not in ("Ascendant", "Midheaven")]
        r = pl.get(ruler)
        return (f"{ordinal(h)} house in {sign}, ruled by {ruler}" + (f" (in {r['sign']}, {ordinal(r['house'])} house)" if r else "")
                + (f", containing {', '.join(inside)}" if inside else ", with no planets"))
    houses = "; ".join(hs(h) for h in range(1, 13))
    G = (f" The client's message: \"{goals_text}\". Their goals as questions: " + " | ".join(goal_qs) + f". Houses: {houses}.")
    TR4 = " Exact transit dates for the next four years: " + "; ".join(exact4) + "."
    TR18 = " Next 12 months of lunations, eclipses and stations: " + "; ".join(next18) + "."
    TR12 = " Exact transit dates for the next twelve months: " + "; ".join(exact4) + "."
    s = []
    def T(prompt, words, tr=""):
        s.append(("text", None, prompt + G + tr + f" About {words} words.", words * 3 + 1200))
    def D(label):
        s.append(("divider", label, None, 0))
    T(f"Write <h3>Welcome, {{name}}!</h3> (use their first name). Open with 'Welcome to your Business Astrology Reading' and one or two sentences on what the reading covers. Do not thank them, do not say you loved reading their message and do not say anything made you smile. Then introduce a couple of chart details with a phrase like 'Two details in your chart stand out straight away': {born} "
      "Then summarise their goals warmly and say every chapter ends with a little pink box called How to use this. Then <h4>How this reading works</h4> (birth chart, houses, rulers as managers, "
      "the Lots, and transits for timing, and a few helpful dates for the year ahead), <h4>A little note about your chart</h4> (Whole Sign houses, the oldest system, each house one whole sign, "
      f"their rising sign is {pl['Ascendant']['sign']}, charts on other apps may show different houses, all dates are in UK time) and <h4>This reading is your guidance</h4> "
      "(free to choose their own path, pace and timing). End with: So make yourself a cup of tea, get comfortable, and let's begin.", 900)
    rows = "; ".join(f"{b} in {pl[b]['sign']}, {ordinal(pl[b]['house'])} house" for b in ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "North Node", "Chiron"])
    lrows = "; ".join(f"Lot of {l['lot']} in {l['sign']}, {ordinal(l['house'])} house" for l in ch["lots"])
    T("Write <h3>Your Chart at a Glance</h3> with one sentence saying it is a quick reference to come back to. Then <h4>Your Big Three</h4> with one short paragraph each for the Sun, Moon and Ascendant "
      f"(Sun in {pl['Sun']['sign']} {ordinal(pl['Sun']['house'])} house, Moon in {pl['Moon']['sign']} {ordinal(pl['Moon']['house'])} house, Ascendant {pl['Ascendant']['degree']} {pl['Ascendant']['sign']}), "
      "each starting with a bold phrase like <b>Your Sun is in Cancer</b>. Then <h4>Your key placements</h4> and a table <table class=\"ct\"><tr><th>Placement</th><th>Where it sits</th><th>What it means for your business</th></tr>...</table> "
      f"with one row each for: {rows}. Name each house by its business theme (e.g. '7th house of clients'). Then <h4>Your Lots</h4> and a table with columns Lot, Where it sits, What it means for your business for: {lrows}. "
      "Keep the meaning column to under 9 words.", 900)
    D("Your Goals")
    T("Write <h3>Your Goals, Answered in Brief</h3> with one sentence saying these are the headlines and the rest of the reading explores each in depth. Then for each goal question an <h4> with the question, "
      "followed by one or two paragraphs giving a clear, encouraging answer from the chart and what to focus on right now. Mention a date only if it is genuinely useful.", 160 * len(goal_qs) + 60, TR12)
    for q in goal_qs:
        T(f"Write a full chapter answering this goal: \"{q}\". Give it an <h3> chapter title in Bex's style (e.g. 'Building a Full Diary of Regulars'), then an italic one line summary of the key placements as <p><i>...</i></p>. "
          "Use the most relevant houses, rulers, planets, lots and aspects with <h4> sub headings, focused on what they can do now. Mention at most one or two dates, and only where a date genuinely helps. "
          "Then <h4>Start this week</h4> with 3 to 5 specific actions they can take in the next seven days (scripts, captions, offers or steps where useful), then the How to use this box. "
          "Other chapters cover the other goals, so stay focused on this one.", 1200, TR12)
    D("Your Business Gifts")
    counts = {}
    for p in ch["placements"]:
        if p["body"] in ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "Ascendant"):
            counts[ELEMENT[p["sign"]]] = counts.get(ELEMENT[p["sign"]], 0) + 1
    cr = RULERS[pl["Ascendant"]["sign"]].split(" (")[0]
    BRAND = (f"their personal brand colours worked out from their chart, for their social media, website, products and materials. Explain how the colours were chosen from: the Ascendant in {pl['Ascendant']['sign']}, "
             f"the chart ruler {cr} in {pl[cr]['sign']}, the Sun in {pl['Sun']['sign']}, the Moon in {pl['Moon']['sign']}, the Lot of Fortune in {lots['Fortune']['sign']}, the Lot of Spirit in {lots['Spirit']['sign']}, "
             f"and the element balance {json.dumps(counts)}, using the traditional colours of each sign (bold phrase per placement). Then <h4>Your palette</h4> with exactly SIX colours that work well together "
             "as a modern, usable brand palette, including one dark colour for text. Write each colour as <div class=\"sw\"><span class=\"chip\" style=\"background:#RRGGBB\"></span><div><b>Colour Name</b><br>Hex code: <b>#RRGGBB</b><br>"
             "one or two sentences on which placement it comes from and how to use it</div></div>. Then <h4>How to use your colours</h4> (the 60, 30, 10 rule as a short list, and saving the hex codes in a Canva brand kit), "
             "<h4>Fonts to match</h4> (one heading and one text font available free in Canva, chosen to suit their Ascendant), and <h4>Logo and image ideas</h4> (4 or 5 ideas drawn from their chart)")
    core = [
        ("Your Natural Gifts", f"what the 6th house of daily work, the 10th house of career and the Midheaven in {pl['Midheaven']['sign']} say about their natural talents and the work they are made for", 1000),
        ("Money and Pricing", f"the 2nd house, its ruler, Venus, Jupiter and the Lot of Fortune: earning style, pricing and value, income streams that suit them, with a sub heading of specific offer and pricing ideas made for their chart", 1200),
        ("Social Media and Marketing", "the 3rd house, Mercury and the 11th house: their natural voice, content that suits them, selling without feeling salesy, a sub heading with at least 12 specific content ideas, a sub heading with 4 ready to use captions or story scripts written in a voice that suits their chart, and a simple weekly posting rhythm", 1600),
        ("Your Brand Colours", BRAND, 1100),
        ("How Your Clients Experience You", "the 7th house, the Ascendant and the Moon: what clients love about them and how to keep them loyal", 900),
        ("Your Purpose", "the North and South Nodes and the Lot of Spirit, ending with a section 'Your purpose in one sentence'", 800),
        ("Looking After Yourself", "the 6th and 12th houses, Mars, Saturn and Neptune: energy, boundaries, rest and avoiding burnout", 800),
    ]
    for title, focus, w in core:
        T(f"Write the chapter <h3>{title}</h3> then an italic one line summary of key placements as <p><i>...</i></p>. Cover {focus}. Their goals have their own chapters, so complement them and avoid repeating, "
          "linking back to their goals where it helps. Keep the focus on what they can do now. End with the How to use this box.", w)
    T("Write <h3>Your Best Dates Ahead</h3>. One short intro paragraph saying the reading is about what they can do now, and these are simply a few helpful dates to have in their diary over the next twelve months. "
      "Then choose the FIVE or SIX most useful dates or windows for their goals from the lists (for example a strong window to launch or promote, a good time to review prices, a New Moon for a fresh start, "
      "and a Mercury retrograde or eclipse when it is best to avoid big launches). Write them as a <ul>, each '<b>[date]:</b> what is happening and what to do'. Dates are in UK time. No How to use this box.", 400, TR12 + TR18)
    T("Write <h3>Reflection and Next Steps</h3> with a short warm intro, then a <ul> of 6 journal questions for them to answer (like 'What am I most excited about?' and 'What is my very first step, and when will I take it?'). "
      "Then <h3>A Final Note</h3>: a heartfelt closing letter using their name, summarising their gifts and the exciting timing ahead, ending with <p>With love,<br>Becky</p><p class=\"signoff\">Bex Tofts Astrologer</p>.", 450)
    return s
