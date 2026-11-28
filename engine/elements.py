"""Original decorative SVG elements for Bextoft star reports."""
import math

GOLD_DEF = """<defs><linearGradient id="{id}" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#f1d98b"/><stop offset=".5" stop-color="#d4a947"/>
<stop offset="1" stop-color="#b08530"/></linearGradient></defs>"""


def star_path(cx, cy, r, inner=0.45, points=5, rot=-90, wobble=0.0, seed=1):
    pts = []
    for i in range(points * 2):
        rr = r if i % 2 == 0 else r * inner
        if wobble:
            rr *= 1 + wobble * math.sin(seed * 7.3 + i * 2.1)
        a = math.radians(rot + i * 180 / points)
        pts.append(f"{cx + rr * math.cos(a):.1f},{cy + rr * math.sin(a):.1f}")
    return "M" + " L".join(pts) + "Z"


def sun(size=220, gid="gs"):
    c = 100
    rays = []
    for i in range(16):
        a = math.radians(i * 22.5)
        if i % 2 == 0:
            # straight pointed ray
            l, w = 92, 9
        else:
            l, w = 78, 6
        tip = (c + l * math.cos(a), c + l * math.sin(a))
        b1 = (c + 50 * math.cos(a + math.radians(w)), c + 50 * math.sin(a + math.radians(w)))
        b2 = (c + 50 * math.cos(a - math.radians(w)), c + 50 * math.sin(a - math.radians(w)))
        ctrl = (c + (l - 18) * math.cos(a + math.radians(6)), c + (l - 18) * math.sin(a + math.radians(6)))
        rays.append(f'<path d="M{b1[0]:.1f},{b1[1]:.1f} Q{ctrl[0]:.1f},{ctrl[1]:.1f} {tip[0]:.1f},{tip[1]:.1f} L{b2[0]:.1f},{b2[1]:.1f}Z"/>')
    return f"""<svg width="{size}" height="{size}" viewBox="0 0 200 200">{GOLD_DEF.format(id=gid)}
<g fill="url(#{gid})" stroke="#7a5a1e" stroke-width="1.2" stroke-linejoin="round">{''.join(rays)}
<circle cx="100" cy="100" r="50"/></g>
<circle cx="100" cy="100" r="41" fill="none" stroke="#7a5a1e" stroke-width="1" stroke-dasharray="2 3"/>
<path d="{star_path(100,100,16,0.4,4,-90)}" fill="#fff6d8" stroke="#7a5a1e" stroke-width="1"/></svg>"""


def moon(size=200, gid="gm"):
    return f"""<svg width="{size}" height="{size}" viewBox="0 0 200 200">{GOLD_DEF.format(id=gid)}
<path d="M120,18 A84,84 0 1,0 120,182 A66,66 0 1,1 120,18Z" fill="url(#{gid})" stroke="#7a5a1e" stroke-width="2"/>
<path d="{star_path(160,70,9,0.42)}" fill="url(#{gid})"/><path d="{star_path(176,120,6,0.42)}" fill="url(#{gid})"/></svg>"""


def pink_stars(size=160):
    s = "".join(f'<path d="{star_path(x,y,r,0.48,5,rot,0.12,i)}"/>' for i, (x, y, r, rot) in enumerate(
        [(60, 50, 34, -80), (130, 85, 20, -100), (45, 125, 26, -70), (110, 150, 18, -95)]))
    return f'<svg width="{size}" height="{size}" viewBox="0 0 180 180"><g fill="#e195d3" stroke="#e195d3" stroke-width="5" stroke-linejoin="round">{s}</g></svg>'


def gold_scatter(w=220, h=200, gid="gsc"):
    pts = [(40, 170, 16), (95, 120, 18), (150, 70, 17), (195, 25, 9), (205, 62, 8), (18, 150, 6),
           (70, 185, 6), (120, 160, 6), (128, 88, 6), (172, 55, 5), (60, 135, 7), (205, 100, 5)]
    s = "".join(f'<path d="{star_path(x,y,r,0.42)}"/>' for x, y, r in pts)
    return f'<svg width="{w}" height="{h}" viewBox="0 0 220 200">{GOLD_DEF.format(id=gid)}<g fill="url(#{gid})">{s}</g></svg>'


def eye(size=200):
    lashes = "".join(
        f'<line x1="{100+70*math.cos(math.radians(a)):.1f}" y1="{95-38*math.sin(math.radians(a)):.1f}" '
        f'x2="{100+86*math.cos(math.radians(a)):.1f}" y2="{95-52*math.sin(math.radians(a)):.1f}"/>'
        for a in range(25, 160, 15))
    return f"""<svg width="{size}" height="{size*0.62:.0f}" viewBox="0 0 200 125">
<g fill="none" stroke="#c9a46a" stroke-width="3" stroke-linecap="round">
<path d="M10,95 Q100,10 190,95 Q100,170 10,95Z"/><circle cx="100" cy="95" r="26"/>{lashes}</g>
<circle cx="100" cy="95" r="11" fill="#c9a46a"/></svg>"""


def border(width=520):
    mid = width / 2
    items = []
    for side in (-1, 1):
        for i, d in enumerate([40, 70, 100, 150, 190]):
            x = mid + side * d
            if i in (1, 3):
                items.append(f'<path d="{star_path(x,12,5,0.4,4)}"/>')
            else:
                items.append(f'<circle cx="{x}" cy="12" r="1.8"/>')
        items.append(f'<path d="{star_path(mid + side * 235, 12, 4, 0.4, 4)}"/>')
    return f"""<svg width="{width}" height="24" viewBox="0 0 {width} 24">
<g stroke="#cdb08a" stroke-width="1"><line x1="0" y1="12" x2="{mid-22}" y2="12"/><line x1="{mid+22}" y1="12" x2="{width}" y2="12"/></g>
<g fill="#cdb08a">{''.join(items)}
<path d="M{mid+4},2 A10,10 0 1,0 {mid+4},22 A8,8 0 1,1 {mid+4},2Z"/></g></svg>"""
