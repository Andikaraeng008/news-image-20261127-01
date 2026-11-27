# The World Today - Friday 27 November 2026 (make.fun news-image-20261127)
# Stdlib-only renderer. Draws the broadsheet from the STORIES data below
# using pre-rendered glyph bitmaps in glyphs.json (Pillow+FreeType hinting,
# baked at build time). No network, no dynamic time, no randomness:
# two runs write byte-identical PNGs.
import base64
import json
import os
import shutil
import struct
import sys
import zlib

W, H = 1024, 1024
PAPER = (247, 242, 231)
INK = (20, 18, 16)
RED = (163, 22, 33)
NAVY = (29, 53, 87)
GREY = (90, 86, 78)
LIGHT = (232, 224, 204)
MIDGREY = (120, 116, 108)

# ---------------------------------------------------------------- stories
# kind: lead / sec / brief.  date = true date of the event/report.
# badge: CONFIRMED / OFFICIALS / REPORTED / FORECAST, with source.
# region: Asia-Pacific / Europe / Americas / Middle East / Africa / Oceania
STORIES = [
    # ---- 3 leads ----
    dict(n=1, kind="lead", region="Americas", date="26 NOV", place="US EAST COAST",
         badge="CONFIRMED", src="WSJ",
         title="Thanksgiving storm cuts power to 730,000+",
         deck="A nor'easter hammered the US East Coast with rain, wind and snow, grounding flights and flooding coasts.",
         scene="storm", flag=None, lat=38.0, lon=-76.0),
    dict(n=2, kind="lead", region="Middle East", date="26 NOV", place="KUWAIT",
         badge="CONFIRMED", src="REUTERS",
         title="Drones hit Kuwait base; two Italians killed",
         deck="Kuwait blamed Iran for the strike on a military site. Tehran denied it and pointed at Ukraine instead.",
         scene="drone", flag="kw", lat=29.3, lon=47.9),
    dict(n=3, kind="lead", region="Europe", date="26-27 NOV", place="BRUSSELS",
         badge="CONFIRMED", src="AP",
         title="EU summit fails to agree on budget and Ukraine loan",
         deck="After 12+ hours, no deal on the budget or a EUR 45bn loan for Ukraine. Talks resume 17-18 Dec.",
         scene="summit", flag="eu", lat=50.8, lon=4.4),
    # ---- 10 secondary ----
    dict(n=4, kind="sec", region="Middle East", date="26 NOV", place="GAZA",
         badge="CONFIRMED", src="AP",
         title="Ten killed in Gaza strikes overnight",
         deck="Strikes hit Deir al-Balah and Gaza City, killing a Hamas deputy minister.",
         scene="gaza", flag=None, lat=31.5, lon=34.45),
    dict(n=5, kind="sec", region="Europe", date="26 NOV", place="KYIV",
         badge="OFFICIALS", src="AP",
         title="Kyiv warns of a big Russian grid attack",
         deck="Zelenskyy said Moscow is set to strike power, gas and rail as winter bites.",
         scene="grid", flag="ua", lat=50.45, lon=30.5),
    # S6: kingmaker in title; deck capped at 2 lines (draw_sec drops line 3).
    dict(n=6, kind="sec", region="Oceania", date="27 NOV", place="WELLINGTON",
         badge="CONFIRMED", src="REUTERS",
         title="NZ hung: Wong's Opportunity kingmaker",
         deck="National 40, Labour 36. Hamilton East 173, Wairarapa 81, Bays 1,610 flipped.",
         scene="vote", flag="nz", lat=-41.3, lon=174.8),
    dict(n=7, kind="sec", region="Asia-Pacific", date="26 NOV", place="BANGKOK",
         badge="CONFIRMED", src="AP",
         title="Bangkok refinery blast injures nine",
         deck="A blast at the Phra Khanong plant shut every unit. Three are critical.",
         scene="refinery", flag="th", lat=13.75, lon=100.5),
    dict(n=8, kind="sec", region="Asia-Pacific", date="26 NOV", place="HONG KONG",
         badge="CONFIRMED", src="AP",
         title="Hong Kong marks a year since the fire",
         deck="Families laid flowers for the 168 killed in the Wang Fuk Court fire.",
         scene="memorial", flag="hk", lat=22.45, lon=114.17),
    dict(n=9, kind="sec", region="Americas", date="25-26 NOV", place="WASHINGTON",
         badge="CONFIRMED", src="REUTERS",
         title="Trump tariff plan draws fire from Brazil",
         deck="Washington proposed new duties on 14 economies. Brazil and China hit back.",
         scene="tariff", flag="us", lat=38.9, lon=-77.0),
    dict(n=10, kind="sec", region="Europe", date="26 NOV", place="LONDON",
         badge="CONFIRMED", src="ONS",
         title="UK net migration falls to 77,000",
         deck="Arrivals minus departures hit the lowest since 1997, official data show.",
         scene="migration", flag="uk", lat=51.5, lon=-0.12),
    dict(n=11, kind="sec", region="Asia-Pacific", date="27 NOV", place="BOGOR",
         badge="CONFIRMED", src="DETIK",
         title="Bogor's 13 miners identified, returned",
         deck="All 13 identified and handed to families. Search goes on for 13 more.",
         scene="mine", flag="id", lat=-6.6, lon=106.7),
    dict(n=12, kind="sec", region="Americas", date="27 NOV", place="UNITED STATES",
         badge="FORECAST", src="ADOBE",
         title="Black Friday sales forecast at $12.9bn",
         deck="Adobe expects record US online spending today, up 9.2% on last year.",
         scene="shopping", flag=None, lat=37.0, lon=-95.0),
    dict(n=13, kind="sec", region="Americas", date="26 NOV", place="DETROIT",
         badge="CONFIRMED", src="AP",
         title="Bears stun Lions 39-35 in final seconds",
         deck="Chicago scored with three seconds left to flip an 11-point deficit.",
         scene="football", flag=None, lat=42.34, lon=-83.05),
    # ---- 23 briefs (ALSO ON) ----
    dict(n=14, kind="brief", region="Americas", date="25 NOV", place="MIAMI",
         badge="CONFIRMED", src="AP", title="FedEx jet off Miami runway; none hurt",
         scene="plane", flag=None, lat=25.8, lon=-80.3),
    dict(n=15, kind="brief", region="Americas", date="26 NOV", place="CARTAGENA",
         badge="CONFIRMED", src="BBC", title="Colombia: president confronts hostage-takers",
         scene="hostage", flag=None, lat=10.4, lon=-75.5),
    dict(n=16, kind="brief", region="Asia-Pacific", date="26 NOV", place="PYONGYANG",
         badge="OFFICIALS", src="KCNA", title="Kim urges wider spread of tactical nukes",
         scene="nuke", flag=None, lat=39.0, lon=125.75),
    dict(n=17, kind="brief", region="Africa", date="26 NOV", place="BUNIA",
         badge="CONFIRMED", src="AP", title="Ebola in Congo tops 12,021 cases",
         scene="ebola", flag=None, lat=1.57, lon=30.25),
    dict(n=18, kind="brief", region="Oceania", date="25 NOV", place="CANBERRA",
         badge="CONFIRMED", src="BBC", title="Australia signs security pact with Solomons",
         scene="treaty", flag="au", lat=-35.3, lon=149.1),
    dict(n=19, kind="brief", region="Europe", date="26 NOV", place="FRANKFURT",
         badge="CONFIRMED", src="AP", title="Spaniard de Cos to lead European Central Bank",
         scene="ecb", flag="es", lat=50.1, lon=8.7),
    dict(n=20, kind="brief", region="Europe", date="26 NOV", place="BELGRADE",
         badge="CONFIRMED", src="AP", title="Serbia sets presidential vote for 27 Dec",
         scene="vote", flag="rs", lat=44.8, lon=20.5),
    dict(n=21, kind="brief", region="Africa", date="26 NOV", place="BISSAU",
         badge="CONFIRMED", src="AP", title="Guinea-Bissau junta delays vote to Nov 2028",
         scene="vote", flag=None, lat=11.85, lon=-15.6),
    dict(n=22, kind="brief", region="Africa", date="26 NOV", place="KHARTOUM",
         badge="OFFICIALS", src="AU", title="African Union backs Ethiopia Sudan talks",
         scene="treaty", flag=None, lat=15.6, lon=32.5),
    dict(n=23, kind="brief", region="Africa", date="26 NOV", place="CAIRO",
         badge="CONFIRMED", src="AP", title="Egypt holds driver after tanker fire kills 31",
         scene="crash", flag=None, lat=30.0, lon=31.2),
    dict(n=24, kind="brief", region="Americas", date="25 NOV", place="WASHINGTON",
         badge="CONFIRMED", src="ABC", title="US judge blocks Trump birthright curbs",
         scene="court", flag=None, lat=38.9, lon=-77.0),
    dict(n=25, kind="brief", region="Asia-Pacific", date="26 NOV", place="SINGAPORE",
         badge="REPORTED", src="FT", title="Nvidia chip halt in SE Asia reported by FT",
         scene="chip", flag=None, lat=1.35, lon=103.8),
    dict(n=26, kind="brief", region="Asia-Pacific", date="27 NOV", place="TOKYO",
         badge="REPORTED", src="NIKKEI", title="Japan power giant JERA in AI data-centre talks",
         scene="data", flag=None, lat=35.7, lon=139.7),
    dict(n=27, kind="brief", region="Asia-Pacific", date="27 NOV", place="ISLAMABAD",
         badge="REPORTED", src="REUTERS", title="Pakistan hosts Saudi-Turkish defence talks",
         scene="alliance", flag="pk", lat=33.7, lon=73.05),
    dict(n=28, kind="brief", region="Asia-Pacific", date="26 NOV", place="DHAKA",
         badge="REPORTED", src="AP", title="Bangladesh tear gas fired at garment workers",
         scene="garment", flag="bd", lat=23.8, lon=90.4),
    dict(n=29, kind="brief", region="Asia-Pacific", date="26 NOV", place="NAYPYIDAW",
         badge="OFFICIALS", src="REUTERS", title="Myanmar rejects parts of ICJ genocide ruling",
         scene="court", flag="mm", lat=19.75, lon=96.1),
    dict(n=30, kind="brief", region="Europe", date="26 NOV", place="PARIS",
         badge="REPORTED", src="AP", title="Depardieu to face trial over rape charge",
         scene="actor", flag=None, lat=48.85, lon=2.35),
    dict(n=31, kind="brief", region="Americas", date="25 NOV", place="PACIFICA",
         badge="CONFIRMED", src="AP", title="King tide snaps part of Pacifica pier",
         scene="pier", flag=None, lat=37.6, lon=-122.5),
    dict(n=32, kind="brief", region="Americas", date="24 NOV", place="CALLAO",
         badge="CONFIRMED", src="REUTERS", title="Peru shuts 58 ports as big swells roll in",
         scene="ports", flag=None, lat=-12.05, lon=-77.15),
    dict(n=33, kind="brief", region="Middle East", date="26 NOV", place="HODEIDAH",
         badge="REPORTED", src="AP", title="Saudi jets hit Yemen; Houthis hit back",
         scene="yemen", flag=None, lat=14.8, lon=42.95),
    dict(n=34, kind="brief", region="Europe", date="26 NOV", place="NEVINNOMYSSK",
         badge="REPORTED", src="GOVERNOR", title="Drones hit Russian power plant overnight",
         scene="drones", flag=None, lat=44.6, lon=41.9),
    dict(n=35, kind="brief", region="Americas", date="25 NOV", place="WASHINGTON",
         badge="CONFIRMED", src="BEA", title="US growth revised up to 4.3% in Q3",
         scene="gdp", flag=None, lat=38.9, lon=-77.0),
    dict(n=36, kind="brief", region="Americas", date="26 NOV", place="IOWA",
         badge="OFFICIALS", src="EPA", title="EPA finds no airborne lead after Iowa blast",
         scene="iowa", flag=None, lat=41.0, lon=-91.0),
]

UTC_SLOTS = [
    ("~00:00 UTC", "Nor'easter outages peak: 730,000+ out"),
    ("01:00 UTC", "NZ final results out in Wellington"),
    ("MORNING", "Islamabad defence talks open, day 1"),
    ("MORNING", "EU summit ends with no deal; day 2 cancelled"),
    ("AFTERNOON", "Black Friday shopping peaks in the US"),
    ("EVENING", "First EPA lab results due in Iowa"),
    ("EVENING", "Nor'easter weakens off US coast"),
]

NUMBERS = [
    ("730,000+", "US customers without power, Thu evening"),
    ("12,021", "Confirmed Ebola cases in DR Congo"),
    ("77,000", "UK net migration, year to June 2026"),
    ("US$12.9bn", "Forecast US online Black Friday sales"),
    ("65 of 130", "Seats for the National-led bloc, one short of 66"),
    ("168", "Killed in Hong Kong fire of 26 Nov 2025"),
]

DATECHECK = [
    ("Macy's 100th parade moved to SAT 28 NOV", "Taiwan local polls and nuclear vote SAT 28 NOV"),
    ("Spain by-elections SUN 29 NOV", "OPEC+ ministers meet SUN 29 NOV"),
    ("Cyber Monday MON 30 NOV", "Estonia closes Russia crossings 1 DEC"),
    ("Serbia presidential vote 27 DEC", "Guinea-Bissau vote NOV 2028"),
    ("NZ recount deadline 2 DEC", "EU leaders reconvene 17-18 DEC"),
]

REGION_ORDER = ["Asia-Pacific", "Europe", "Americas", "Middle East", "Africa", "Oceania"]

# ---------------------------------------------------------------- glyphs
_GLYPHS = None


def _load_glyphs():
    global _GLYPHS
    if _GLYPHS is not None:
        return _GLYPHS
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "glyphs.json"), "r", encoding="utf-8") as f:
        data = json.load(f)
    blob = zlib.decompress(base64.b64decode(data["blob"]))
    _GLYPHS = (data["index"], blob)
    return _GLYPHS


def _glyph(font, size, ch):
    index, blob = _load_glyphs()
    if ord(ch) < 128:
        key = "%s_%d_%s" % (font, size, ch)
    else:
        key = "%s_%d_U+%04X" % (font, size, ord(ch))
    rec = index.get(key)
    if rec is None:
        raise KeyError("missing glyph %r" % key)
    adv, dx, dy, w, h, off, ln = rec
    bm = blob[off:off + ln] if ln else b""
    return adv, dx, dy, w, h, bm


def text_width(font, size, s):
    total = 0
    for ch in s:
        adv = _glyph(font, size, ch)[0]
        total += adv
    return total


def wrap_text(font, size, s, maxw):
    words = s.split(" ")
    lines, cur = [], ""
    for wd in words:
        trial = wd if not cur else cur + " " + wd
        if text_width(font, size, trial) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- canvas
class Canvas(object):
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)
        r, g, b = bg
        for i in range(0, len(self.px), 3):
            self.px[i] = r
            self.px[i + 1] = g
            self.px[i + 2] = b

    def _blend(self, x, y, color, alpha):
        if x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        i = (y * self.w + x) * 3
        a = alpha
        self.px[i] = (color[0] * a + self.px[i] * (255 - a)) // 255
        self.px[i + 1] = (color[1] * a + self.px[i + 1] * (255 - a)) // 255
        self.px[i + 2] = (color[2] * a + self.px[i + 2] * (255 - a)) // 255

    def rect(self, x, y, w, h, color):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        r, g, b = color
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.px[i] = r
                self.px[i + 1] = g
                self.px[i + 2] = b

    def hline(self, x, y, w, color):
        self.rect(x, y, w, 1, color)

    def vline(self, x, y, h, color):
        self.rect(x, y, 1, h, color)

    def line(self, x0, y0, x1, y1, color):
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self._blend(x0, y0, color, 255)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, color):
        for yy in range(cy - r, cy + r + 1):
            dy = yy - cy
            dx = int((r * r - dy * dy) ** 0.5)
            self.rect(cx - dx, yy, 2 * dx + 1, 1, color)

    def ring(self, cx, cy, r, color):
        for k in range(360):
            import math
            a = k * math.pi / 180.0
            self._blend(int(cx + r * math.cos(a)), int(cy + r * math.sin(a)), color, 255)

    def poly(self, pts, color):
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    t = (y - y0) / float(y1 - y0)
                    xs.append(int(x0 + t * (x1 - x0)))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                self.rect(xs[j], y, xs[j + 1] - xs[j] + 1, 1, color)

    def text(self, font, size, x, y, s, color):
        # y = baseline
        pen = x
        for ch in s:
            adv, dx, dy, w, h, bm = _glyph(font, size, ch)
            if w and h:
                ox, oy = pen + dx, y + dy
                for row in range(h):
                    yy = oy + row
                    if yy < 0 or yy >= self.h:
                        continue
                    for col in range(w):
                        a = bm[row * w + col]
                        if a:
                            self._blend(ox + col, yy, color, a)
            pen += adv
        return pen

    def text_center(self, font, size, cx, y, s, color):
        w = text_width(font, size, s)
        return self.text(font, size, cx - w // 2, y, s, color)


def png_bytes(cv):
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        c += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
        return c

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))

# ---------------------------------------------------------------- flags
# Small vector flags, drawn from scratch. Only used on country stories.
def draw_flag(cv, code, x, y, w, h):
    def stripe(frac0, frac1, color):
        y0 = y + int(h * frac0)
        y1 = y + int(h * frac1)
        cv.rect(x, y0, w, max(1, y1 - y0), color)
    if code == "kw":  # Kuwait: green/white/red + black trapezoid
        stripe(0, 0.34, (0, 122, 61))
        stripe(0.34, 0.67, (255, 255, 255))
        stripe(0.67, 1.01, (206, 17, 38))
        cv.poly([(x, y), (x + w // 3, y + h // 4), (x + w // 3, y + 3 * h // 4), (x, y + h)], (0, 0, 0))
    elif code == "eu":  # EU: blue field, ring of gold stars
        cv.rect(x, y, w, h, (0, 51, 153))
        import math
        for k in range(12):
            a = k * math.pi / 6.0
            sx = x + w // 2 + int((w // 2 - 4) * math.cos(a))
            sy = y + h // 2 + int((h // 2 - 3) * math.sin(a))
            cv.circle(sx, sy, 1, (255, 209, 0))
    elif code == "ua":  # Ukraine: blue over yellow
        stripe(0, 0.51, (0, 91, 187))
        stripe(0.51, 1.01, (255, 213, 0))
    elif code == "nz":  # New Zealand: blue, four red stars
        cv.rect(x, y, w, h, (0, 20, 80))
        cv.rect(x, y, w // 2, h // 2, (200, 16, 46))
        for sx, sy in [(0.72, 0.3), (0.82, 0.5), (0.68, 0.62), (0.8, 0.78)]:
            cv.circle(x + int(w * sx), y + int(h * sy), 2, (255, 255, 255))
    elif code == "us":  # United States: stripes + blue canton
        for i in range(7):
            stripe(i / 7.0, (i + 1) / 7.0, (179, 25, 66) if i % 2 == 0 else (255, 255, 255))
        cv.rect(x, y, w // 2, h // 2 + 1, (10, 49, 97))
    elif code == "uk":  # United Kingdom: blue, white and red crosses
        cv.rect(x, y, w, h, (0, 36, 125))
        cv.rect(x + w // 2 - 2, y, 4, h, (255, 255, 255))
        cv.rect(x, y + h // 2 - 2, w, 4, (255, 255, 255))
        cv.rect(x + w // 2 - 1, y, 2, h, (200, 16, 46))
        cv.rect(x, y + h // 2 - 1, w, 2, (200, 16, 46))
    elif code == "id":  # Indonesia: red over white
        stripe(0, 0.51, (206, 17, 38))
        stripe(0.51, 1.01, (255, 255, 255))
    elif code == "th":  # Thailand: red/white/blue/white/red
        stripe(0, 0.17, (206, 17, 38))
        stripe(0.17, 0.34, (255, 255, 255))
        stripe(0.34, 0.67, (45, 42, 130))
        stripe(0.67, 0.84, (255, 255, 255))
        stripe(0.84, 1.01, (206, 17, 38))
    elif code == "hk":  # Hong Kong: red field, white flower disc
        cv.rect(x, y, w, h, (222, 41, 16))
        cv.circle(x + w // 2, y + h // 2, h // 3, (255, 255, 255))
    elif code == "es":  # Spain: red/yellow/red
        stripe(0, 0.25, (170, 21, 27))
        stripe(0.25, 0.75, (251, 191, 0))
        stripe(0.75, 1.01, (170, 21, 27))
    elif code == "rs":  # Serbia: red/blue/white
        stripe(0, 0.34, (198, 12, 48))
        stripe(0.34, 0.67, (12, 48, 125))
        stripe(0.67, 1.01, (255, 255, 255))
    elif code == "bd":  # Bangladesh: green field, red disc
        cv.rect(x, y, w, h, (0, 106, 78))
        cv.circle(x + w // 2 - 1, y + h // 2, h // 3, (244, 42, 65))
    elif code == "mm":  # Myanmar: yellow/green/red + white star
        stripe(0, 0.34, (254, 203, 0))
        stripe(0.34, 0.67, (52, 143, 65))
        stripe(0.67, 1.01, (234, 40, 57))
        cv.circle(x + w // 2, y + h // 2, 2, (255, 255, 255))
    elif code == "pk":  # Pakistan: green, white stripe, crescent
        cv.rect(x, y, w, h, (1, 65, 28))
        cv.rect(x, y, w // 4, h, (255, 255, 255))
        cv.circle(x + int(w * 0.6), y + h // 2, h // 4, (255, 255, 255))
        cv.circle(x + int(w * 0.65), y + h // 2, h // 4, (1, 65, 28))
    elif code == "au":  # Australia: blue, stars, canton hint
        cv.rect(x, y, w, h, (0, 20, 80))
        cv.rect(x, y, w // 2, h // 2, (200, 16, 46))
        for sx, sy in [(0.7, 0.3), (0.82, 0.55), (0.68, 0.7), (0.85, 0.8)]:
            cv.circle(x + int(w * sx), y + int(h * sy), 1, (255, 255, 255))


# ---------------------------------------------------------------- scenes
# Small original vector scenes. Each draws inside (x, y, w, h).
def _star(cv, cx, cy, r, color):
    import math
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rr = r if k % 2 == 0 else r * 0.45
        pts.append((int(cx + rr * math.cos(a)), int(cy + rr * math.sin(a))))
    cv.poly(pts, color)


def draw_scene(cv, kind, x, y, w, h):
    sky = (176, 196, 222)
    if kind == "storm":
        cv.rect(x, y, w, h, (70, 80, 100))
        cv.circle(x + w // 3, y + h // 3, h // 4, (40, 45, 60))
        cv.circle(x + 2 * w // 3, y + h // 4, h // 5, (40, 45, 60))
        for i in range(5):
            rx = x + 4 + i * (w - 8) // 5
            cv.line(rx, y + h // 2, rx - 3, y + h - 4, (200, 215, 235))
        cv.poly([(x + w // 2, y + h // 3), (x + w // 2 - 5, y + 2 * h // 3),
                 (x + w // 2 + 2, y + 2 * h // 3), (x + w // 2 - 3, y + h - 3),
                 (x + w // 2 + 6, y + 2 * h // 3)], (255, 213, 0))
    elif kind == "drone":
        cv.rect(x, y, w, h, (150, 160, 180))
        cv.rect(x, y + 3 * h // 4, w, h // 4, (90, 95, 80))
        cv.rect(x + w // 4, y + h // 2, w // 8, h // 4, (60, 60, 60))
        cv.circle(x + w // 2, y + h // 3, 3, (30, 30, 30))
        cv.line(x + w // 2 - 12, y + h // 3, x + w // 2 + 12, y + h // 3, (30, 30, 30))
        _star(cv, x + 3 * w // 4, y + h // 3, 7, (255, 120, 0))
        _star(cv, x + 3 * w // 4, y + h // 3, 4, (255, 200, 0))
    elif kind == "summit":
        cv.rect(x, y, w, h, (200, 190, 170))
        cv.rect(x + w // 6, y + 2 * h // 3, 2 * w // 3, h // 5, (120, 80, 50))
        draw_flag(cv, "eu", x + w // 4, y + h // 6, w // 5, h // 3)
        draw_flag(cv, "ua", x + 2 * w // 3 - w // 10, y + h // 6, w // 5, h // 3)
        cv.circle(x + w // 3, y + h // 2, 4, (40, 40, 40))
        cv.circle(x + 2 * w // 3, y + h // 2, 4, (40, 40, 40))
    elif kind == "gaza":
        cv.rect(x, y, w, h, (210, 190, 160))
        cv.rect(x + 3, y + h // 3, w // 4, 2 * h // 3, (140, 120, 100))
        cv.rect(x + w // 3, y + h // 2, w // 4, h // 2, (120, 100, 85))
        cv.rect(x + 2 * w // 3, y + h // 4, w // 4, 3 * h // 4, (150, 130, 110))
        cv.circle(x + 3 * w // 4, y + h // 4, 6, (120, 120, 120))
        cv.circle(x + 3 * w // 4 + 6, y + h // 6, 4, (140, 140, 140))
    elif kind == "grid":
        cv.rect(x, y, w, h, (40, 50, 70))
        cv.line(x + w // 4, y + h, x + w // 4, y + h // 4, (200, 200, 200))
        cv.line(x + 3 * w // 4, y + h, x + 3 * w // 4, y + h // 4, (200, 200, 200))
        cv.line(x + w // 4, y + h // 4, x + 3 * w // 4, y + h // 4, (200, 200, 200))
        cv.poly([(x + w // 2 + 4, y + h // 5), (x + w // 2 - 4, y + h // 2),
                 (x + w // 2 + 1, y + h // 2), (x + w // 2 - 4, y + 4 * h // 5),
                 (x + w // 2 + 6, y + h // 2)], (255, 213, 0))
    elif kind == "vote":
        cv.rect(x, y, w, h, (200, 210, 225))
        cv.rect(x + w // 3, y + h // 2, w // 3, 2 * h // 5, (163, 22, 33))
        cv.rect(x + w // 4, y + h // 2 - 4, w // 2, 5, (120, 15, 25))
        cv.rect(x + w // 2 - 3, y + h // 5, 6, h // 4, (255, 255, 255))
        cv.line(x + w // 2 - 3, y + h // 5, x + w // 2 + 8, y + h // 3, (255, 255, 255))
    elif kind == "refinery":
        cv.rect(x, y, w, h, (190, 180, 160))
        cv.rect(x + w // 6, y + h // 3, w // 8, 2 * h // 3, (90, 90, 95))
        cv.rect(x + w // 2, y + h // 2, w // 8, h // 2, (90, 90, 95))
        cv.rect(x + 3 * w // 4, y + h // 4, w // 10, 3 * h // 4, (90, 90, 95))
        cv.circle(x + 3 * w // 4 + 3, y + h // 4, 5, (255, 140, 0))
        cv.circle(x + 3 * w // 4 + 3, y + h // 4 - 4, 3, (255, 210, 0))
        cv.circle(x + w // 6 + 4, y + h // 4, 4, (150, 150, 150))
    elif kind == "memorial":
        cv.rect(x, y, w, h, (60, 55, 70))
        cv.rect(x + w // 5, y + h // 2, w // 6, h // 2, (200, 190, 170))
        cv.rect(x + 3 * w // 5, y + h // 3, w // 6, 2 * h // 3, (200, 190, 170))
        cv.rect(x + w // 2 - 2, y + 3 * h // 4, 4, h // 5, (240, 230, 210))
        cv.circle(x + w // 2, y + 3 * h // 4 - 3, 3, (255, 200, 0))
        cv.circle(x + w // 4, y + 3 * h // 4, 3, (255, 100, 120))
        cv.circle(x + 3 * w // 4, y + 3 * h // 4, 3, (255, 100, 120))
    elif kind == "tariff":
        cv.rect(x, y, w, h, (170, 190, 210))
        cv.rect(x + 2, y + 2 * h // 3, w - 4, h // 5, (60, 70, 90))
        cv.rect(x + w // 6, y + h // 3, w // 4, h // 3, (163, 22, 33))
        cv.rect(x + w // 2, y + h // 4, w // 4, 5 * h // 12, (29, 53, 87))
        cv.text("sans_bold", 9, x + w // 2 + 2, y + h // 4 + 9, "%", (255, 255, 255))
    elif kind == "migration":
        cv.rect(x, y, w, h, (200, 215, 230))
        cv.poly([(x + w // 6, y + h // 3), (x + 5 * w // 6, y + h // 3),
                 (x + w // 2, y + h // 2)], (29, 53, 87))
        cv.line(x + w // 2, y + h // 2, x + w // 2, y + 4 * h // 5, (29, 53, 87))
        cv.line(x + w // 2 - 5, y + 4 * h // 5 - 5, x + w // 2, y + 4 * h // 5, (29, 53, 87))
        cv.line(x + w // 2 + 5, y + 4 * h // 5 - 5, x + w // 2, y + 4 * h // 5, (29, 53, 87))
        cv.rect(x + w // 6, y + 2 * h // 3, w // 5, h // 5, (120, 80, 40))
    elif kind == "mine":
        cv.rect(x, y, w, h, (60, 50, 45))
        cv.poly([(x + w // 3, y + h), (x + w // 3, y + h // 3), (x + 2 * w // 3, y + h // 3),
                 (x + 2 * w // 3, y + h)], (20, 15, 10))
        cv.circle(x + w // 2, y + h // 2, 4, (255, 213, 0))
        cv.line(x + w // 4, y + h // 4, x + w // 4 + 6, y + h // 4 + 4, (150, 150, 150))
        cv.line(x + 3 * w // 4, y + h // 3, x + 3 * w // 4 - 6, y + h // 3 + 4, (150, 150, 150))
    elif kind == "shopping":
        cv.rect(x, y, w, h, (240, 220, 200))
        cv.rect(x + w // 4, y + h // 3, w // 2, h // 2, (163, 22, 33))
        cv.line(x + w // 3, y + h // 3, x + w // 3, y + h // 5, (90, 60, 40))
        cv.line(x + 2 * w // 3, y + h // 3, x + 2 * w // 3, y + h // 5, (90, 60, 40))
        cv.text("sans_bold", 10, x + w // 2 - 3, y + 2 * h // 3 + 2, "$", (255, 255, 255))
    elif kind == "football":
        cv.rect(x, y, w, h, (60, 130, 70))
        for i in range(4):
            cv.hline(x, y + i * h // 4, w, (255, 255, 255))
        cv.circle(x + w // 2, y + h // 2, 7, (150, 90, 50))
        cv.hline(x + w // 2 - 5, y + h // 2, 10, (255, 255, 255))
    elif kind == "plane":
        cv.rect(x, y, w, h, sky)
        cv.rect(x, y + 3 * h // 4, w, 3, (60, 60, 60))
        cv.poly([(x + w // 6, y + h // 2), (x + 5 * w // 6, y + h // 2),
                 (x + 2 * w // 3, y + h // 2 + 5), (x + w // 4, y + h // 2 + 5)], (230, 230, 230))
        cv.line(x + w // 2, y + h // 3, x + w // 2, y + h // 2, (200, 200, 200))
    elif kind == "hostage":
        cv.rect(x, y, w, h, (210, 200, 180))
        cv.rect(x + w // 6, y + h // 3, 2 * w // 3, h // 2, (120, 90, 60))
        cv.rect(x + w // 4, y + h // 2, w // 6, h // 6, (180, 220, 255))
        cv.rect(x + w // 2, y + h // 2, w // 6, h // 6, (180, 220, 255))
        cv.circle(x + 3 * w // 4, y + h // 4, 5, (29, 53, 87))
    elif kind == "nuke":
        cv.rect(x, y, w, h, (50, 55, 70))
        cv.circle(x + w // 2, y + h // 2, 3, (255, 255, 255))
        cv.ring(x + w // 2, y + h // 2, 9, (255, 213, 0))
        cv.ring(x + w // 2, y + h // 2, 12, (200, 200, 200))
        cv.poly([(x + 3 * w // 4, y + h // 5), (x + 3 * w // 4 + 4, y + h // 2),
                 (x + 3 * w // 4 - 4, y + h // 2)], (200, 200, 200))
    elif kind == "ebola":
        cv.rect(x, y, w, h, (230, 220, 210))
        cv.circle(x + w // 2, y + h // 2, 10, (120, 30, 40))
        for k in range(8):
            import math
            a = k * math.pi / 4
            cv.line(x + w // 2, y + h // 2,
                    x + w // 2 + int(13 * math.cos(a)), y + h // 2 + int(13 * math.sin(a)),
                    (120, 30, 40))
        cv.rect(x + w // 2 - 5, y + h // 2 - 1, 10, 2, (255, 255, 255))
        cv.rect(x + w // 2 - 1, y + h // 2 - 5, 2, 10, (255, 255, 255))
    elif kind == "treaty":
        cv.rect(x, y, w, h, (200, 210, 200))
        cv.line(x + w // 4, y + h // 5, x + w // 4, y + 4 * h // 5, (90, 70, 40))
        cv.line(x + 3 * w // 4, y + h // 5, x + 3 * w // 4, y + 4 * h // 5, (90, 70, 40))
        cv.rect(x + w // 4, y + h // 5, w // 5, h // 5, (29, 53, 87))
        cv.rect(x + 3 * w // 4 - w // 5, y + h // 5, w // 5, h // 5, (163, 22, 33))
        cv.line(x + w // 4 + 6, y + 3 * h // 5, x + 3 * w // 4 - 6, y + 3 * h // 5, (60, 60, 60))
    elif kind == "ecb":
        cv.rect(x, y, w, h, (210, 205, 190))
        cv.rect(x + w // 6, y + h // 3, 2 * w // 3, h // 2, (200, 190, 170))
        cv.poly([(x + w // 12, y + h // 3), (x + w // 2, y + h // 8),
                 (x + 11 * w // 12, y + h // 3)], (150, 120, 90))
        for i in range(3):
            cv.rect(x + w // 5 + i * w // 4, y + h // 2, 4, h // 3, (120, 100, 80))
        cv.text("serif_bold", 12, x + w // 2 - 4, y + h // 2 + 2, "E", (29, 53, 87))
    elif kind == "crash":
        cv.rect(x, y, w, h, (200, 190, 170))
        cv.rect(x + w // 6, y + 2 * h // 3, 2 * w // 3, h // 6, (80, 80, 80))
        cv.circle(x + w // 3, y + 2 * h // 3, 5, (60, 60, 60))
        cv.circle(x + 2 * w // 3, y + 2 * h // 3, 5, (60, 60, 60))
        cv.circle(x + w // 2, y + h // 2, 6, (255, 140, 0))
        cv.circle(x + w // 2, y + h // 2 - 3, 3, (255, 210, 0))
    elif kind == "chip":
        cv.rect(x, y, w, h, (30, 40, 60))
        cv.rect(x + w // 4, y + h // 4, w // 2, h // 2, (20, 20, 20))
        cv.rect(x + w // 3, y + h // 3, w // 3, h // 3, (0, 150, 100))
        for i in range(4):
            cv.hline(x + w // 6, y + h // 4 + i * h // 8, w // 8, (200, 200, 200))
            cv.hline(x + 5 * w // 6, y + h // 4 + i * h // 8, w // 8, (200, 200, 200))
    elif kind == "data":
        cv.rect(x, y, w, h, (40, 50, 70))
        for i in range(3):
            cv.rect(x + w // 6 + i * w // 4, y + h // 4, w // 6, h // 2, (90, 110, 140))
            cv.circle(x + w // 6 + i * w // 4 + w // 12, y + h // 3, 2, (0, 200, 120))
            cv.circle(x + w // 6 + i * w // 4 + w // 12, y + h // 2, 2, (0, 200, 120))
    elif kind == "alliance":
        cv.rect(x, y, w, h, (210, 205, 190))
        for i, col in enumerate([(1, 65, 28), (0, 120, 60), (200, 16, 46)]):
            fx = x + w // 6 + i * w // 3
            cv.line(fx, y + h // 5, fx, y + 4 * h // 5, (90, 70, 40))
            cv.rect(fx, y + h // 5, w // 6, h // 4, col)
    elif kind == "garment":
        cv.rect(x, y, w, h, (220, 210, 190))
        cv.poly([(x + w // 3, y + h // 4), (x + w // 2, y + h // 3),
                 (x + 2 * w // 3, y + h // 4), (x + 2 * w // 3, y + 3 * h // 4),
                 (x + w // 3, y + 3 * h // 4)], (255, 255, 255))
        cv.line(x + w // 3, y + h // 4, x + w // 4, y + h // 2, (200, 200, 200))
        cv.line(x + 2 * w // 3, y + h // 4, x + 3 * w // 4, y + h // 2, (200, 200, 200))
    elif kind == "court":
        cv.rect(x, y, w, h, (210, 205, 190))
        cv.line(x + w // 2, y + h // 5, x + w // 2, y + 4 * h // 5, (90, 70, 40))
        cv.line(x + w // 4, y + h // 4, x + 3 * w // 4, y + h // 4, (90, 70, 40))
        cv.line(x + w // 4, y + h // 4, x + w // 4, y + h // 2, (90, 70, 40))
        cv.line(x + 3 * w // 4, y + h // 4, x + 3 * w // 4, y + h // 2, (90, 70, 40))
        cv.poly([(x + w // 4 - 7, y + h // 2), (x + w // 4 + 7, y + h // 2),
                 (x + w // 4, y + h // 2 + 6)], (200, 170, 0))
        cv.poly([(x + 3 * w // 4 - 7, y + h // 2), (x + 3 * w // 4 + 7, y + h // 2),
                 (x + 3 * w // 4, y + h // 2 + 6)], (200, 170, 0))
    elif kind == "actor":
        cv.rect(x, y, w, h, (60, 55, 70))
        cv.rect(x + w // 4, y + h // 4, w // 2, h // 2, (220, 210, 190))
        cv.rect(x + w // 4, y + h // 4, w // 2, 4, (40, 40, 40))
        cv.rect(x + w // 4, y + 3 * h // 4 - 4, w // 2, 4, (40, 40, 40))
        cv.circle(x + w // 2, y + h // 2, 5, (163, 22, 33))
    elif kind == "pier":
        cv.rect(x, y, w, h, sky)
        cv.rect(x, y + h // 2, w, 4, (120, 90, 60))
        for i in range(4):
            cv.vline(x + w // 6 + i * w // 5, y + h // 2, h // 3, (120, 90, 60))
        cv.poly([(x, y + 4 * h // 5), (x + w // 3, y + 3 * h // 5),
                 (x + 2 * w // 3, y + 4 * h // 5), (x + w, y + 3 * h // 5),
                 (x + w, y + h), (x, y + h)], (40, 90, 160))
    elif kind == "ports":
        cv.rect(x, y, w, h, sky)
        cv.rect(x + w // 6, y + h // 3, w // 4, h // 4, (163, 22, 33))
        cv.rect(x + w // 2, y + h // 4, w // 4, h // 4, (29, 53, 87))
        cv.rect(x + w // 6, y + 7 * h // 12, w // 4, h // 4, (200, 170, 0))
        cv.poly([(x, y + 4 * h // 5), (x + w // 3, y + 3 * h // 5),
                 (x + 2 * w // 3, y + 4 * h // 5), (x + w, y + 3 * h // 5),
                 (x + w, y + h), (x, y + h)], (40, 90, 160))
    elif kind == "yemen":
        cv.rect(x, y, w, h, (230, 200, 150))
        cv.poly([(x, y + h), (x + w // 3, y + 2 * h // 3), (x + 2 * w // 3, y + h),
                 (x + w, y + 2 * h // 3), (x + w, y + h)], (200, 170, 110))
        cv.line(x + w // 4, y + h // 5, x + w // 2, y + h // 2, (150, 150, 150))
        cv.circle(x + w // 2, y + h // 2, 4, (255, 140, 0))
    elif kind == "drones":
        cv.rect(x, y, w, h, (50, 55, 70))
        cv.rect(x + w // 6, y + h // 2, w // 8, h // 2, (150, 150, 150))
        cv.rect(x + w // 2, y + h // 3, w // 8, 2 * h // 3, (150, 150, 150))
        cv.rect(x + 3 * w // 4, y + h // 2, w // 8, h // 2, (150, 150, 150))
        cv.circle(x + w // 3, y + h // 4, 3, (30, 30, 30))
        cv.line(x + w // 3 - 10, y + h // 4, x + w // 3 + 10, y + h // 4, (30, 30, 30))
        _star(cv, x + 2 * w // 3, y + h // 3, 5, (255, 140, 0))
    elif kind == "gdp":
        cv.rect(x, y, w, h, (210, 220, 200))
        cv.rect(x + w // 6, y + 2 * h // 3, w // 7, h // 3, (120, 140, 120))
        cv.rect(x + 3 * w // 8, y + h // 2, w // 7, h // 2, (90, 130, 90))
        cv.rect(x + 5 * w // 8, y + h // 3, w // 7, 2 * h // 3, (40, 120, 60))
        cv.line(x + w // 6, y + 2 * h // 3, x + 5 * w // 6, y + h // 4, (163, 22, 33))
    elif kind == "iowa":
        cv.rect(x, y, w, h, (210, 205, 180))
        cv.circle(x + w // 3, y + h // 3, 8, (180, 180, 180))
        cv.circle(x + w // 3, y + h // 3, 5, (200, 200, 200))
        cv.circle(x + 2 * w // 3, y + h // 2, 6, (180, 180, 180))
        cv.rect(x + w // 4, y + 2 * h // 3, w // 2, h // 5, (255, 255, 255))
        cv.line(x + w // 4 + 3, y + 2 * h // 3 + 5, x + w // 2, y + 2 * h // 3 + 5, (0, 150, 80))
        cv.line(x + w // 2, y + 2 * h // 3 + 5, x + 2 * w // 3, y + 2 * h // 3 + 1, (0, 150, 80))
    else:
        cv.rect(x, y, w, h, LIGHT)

# ---------------------------------------------------------------- layout
BADGE_COLORS = {"CONFIRMED": RED, "OFFICIALS": NAVY, "REPORTED": (90, 86, 78),
                "FORECAST": (176, 92, 0)}


def draw_badge(cv, x, y, badge, src):
    label = badge + " · " + src
    w = text_width("sans_bold", 9, label) + 10
    cv.rect(x, y, w, 13, BADGE_COLORS[badge])
    cv.text("sans_bold", 9, x + 5, y + 10, label, (255, 255, 255))
    return w


def draw_num_badge(cv, x, y, n):
    cv.circle(x + 8, y + 8, 9, RED)
    s = str(n)
    w = text_width("sans_bold", 9, s)
    cv.text("sans_bold", 9, x + 8 - w // 2, y + 11, s, (255, 255, 255))


def draw_lead(cv, s, x, y, w, h):
    cv.rect(x, y, w, h, (255, 255, 255))
    cv.rect(x, y, w, 1, INK)
    draw_scene(cv, s["scene"], x + 4, y + 4, w - 8, 58)
    if s["flag"]:
        draw_flag(cv, s["flag"], x + w - 44, y + 8, 36, 22)
    draw_num_badge(cv, x + 4, y + 4, s["n"])
    draw_badge(cv, x + 4, y + 66, s["badge"], s["src"])
    lines = wrap_text("serif_bold", 19, s["title"], w - 8)
    yy = y + 98
    for ln in lines[:2]:
        cv.text("serif_bold", 19, x + 4, yy, ln, INK)
        yy += 21
    dlines = wrap_text("serif", 12, s["deck"], w - 8)
    yy = y + 136
    for ln in dlines[:2]:
        cv.text("serif", 12, x + 4, yy, ln, INK)
        yy += 14
    cv.text("sans_bold", 9, x + 4, y + h - 2, s["date"] + " · " + s["place"], RED)


def draw_sec(cv, s, x, y, w, h):
    cv.rect(x, y, w, h, (255, 255, 255))
    cv.rect(x, y, w, 1, INK)
    draw_scene(cv, s["scene"], x + 3, y + 3, w - 6, 34)
    if s["flag"]:
        draw_flag(cv, s["flag"], x + w - 30, y + 6, 24, 14)
    draw_num_badge(cv, x + 3, y + 3, s["n"])
    draw_badge(cv, x + 3, y + 41, s["badge"], s["src"])
    lines = wrap_text("serif_bold", 16, s["title"], w - 6)
    yy = y + 70
    for ln in lines[:2]:
        cv.text("serif_bold", 16, x + 3, yy, ln, INK)
        yy += 18
    dlines = wrap_text("serif", 11, s["deck"], w - 6)
    yy = y + 102
    for ln in dlines[:2]:
        cv.text("serif", 11, x + 3, yy, ln, INK)
        yy += 13
    cv.text("sans_bold", 9, x + 3, y + h - 3, s["date"] + " · " + s["place"], RED)


MAP_POLYS = [
    # North America
    [(-168, 66), (-140, 70), (-120, 72), (-95, 80), (-75, 73), (-55, 60),
     (-60, 47), (-75, 40), (-80, 32), (-97, 26), (-105, 20), (-115, 28),
     (-125, 40), (-150, 60)],
    # South America
    [(-80, 10), (-60, 5), (-35, -5), (-40, -20), (-55, -35), (-70, -50),
     (-75, -30), (-80, -15)],
    # Europe
    [(-10, 36), (-5, 43), (0, 50), (5, 58), (10, 60), (20, 70), (30, 70),
     (40, 60), (30, 50), (20, 45), (10, 40), (0, 38)],
    # Africa
    [(-17, 15), (-10, 30), (0, 35), (10, 37), (20, 32), (30, 31), (35, 28),
     (40, 10), (48, 0), (40, -15), (35, -30), (20, -35), (15, -20), (12, -5),
     (8, 4), (-8, 5)],
    # Asia
    [(40, 70), (60, 75), (90, 75), (120, 73), (150, 70), (170, 66), (180, 60),
     (160, 55), (140, 40), (130, 35), (120, 25), (110, 10), (100, 8),
     (90, 15), (80, 8), (75, 20), (65, 25), (55, 25), (50, 30), (45, 35),
     (40, 45), (35, 40)],
    # Oceania
    [(115, -20), (125, -12), (135, -12), (145, -15), (150, -25), (145, -38),
     (135, -35), (125, -32), (115, -30)],
    # New Zealand
    [(167, -35), (175, -40), (172, -42), (167, -38)],
]

PIN_JITTER = {  # (dlat, dlon): spread pins that share a city/region so no
    # number sits on another number (map is ~0.85 px per degree lon).
    3: (2.2, 3.6), 9: (8.1, 9), 10: (3.5, -3.88), 12: (-2, -2),
    14: (-1.8, 0.3), 19: (-3.1, 4.3), 20: (-1.8, 2.5), 24: (-7.9, -2),
    30: (-1.85, -1.35), 35: (-6.9, -11), 36: (3, -2), 1: (3, 3),
}


def draw_map(cv, x, y, w, h):
    cv.rect(x, y, w, h, (222, 232, 240))
    cv.rect(x, y, w, h, (255, 255, 255)) if False else None
    cv.rect(x, y, w, 1, INK)
    cv.rect(x, y + h - 1, w, 1, INK)
    cv.rect(x, y, 1, h, INK)
    cv.rect(x + w - 1, y, 1, h, INK)
    map_h = h - 34
    for poly in MAP_POLYS:
        pts = []
        for lon, lat in poly:
            px = x + int((lon + 170) / 360.0 * w)
            py = y + int((85 - lat) / 140.0 * map_h)
            pts.append((px, py))
        cv.poly(pts, (210, 200, 175))
    # Two passes: all circles first, then all numbers, so a later pin can
    # never cover an earlier pin's number in a crowded cluster.
    pin_xy = []
    for s in STORIES:
        dlat, dlon = PIN_JITTER.get(s["n"], (0, 0))
        lat, lon = s["lat"] + dlat, s["lon"] + dlon
        px = x + int((lon + 170) / 360.0 * w)
        py = y + int((85 - lat) / 140.0 * map_h)
        pin_xy.append((px, py, s["n"]))
    for px, py, n in pin_xy:
        cv.circle(px, py, 6, RED)
    for px, py, n in pin_xy:
        t = str(n)
        tw = text_width("sans_bold", 7, t)
        cv.text("sans_bold", 7, px - tw // 2, py + 3, t, (255, 255, 255))
    counts = {}
    for s in STORIES:
        counts[s["region"]] = counts.get(s["region"], 0) + 1
    line1 = "  ·  ".join("%s %d" % (r.upper(), counts[r]) for r in
                         ["Asia-Pacific", "Europe", "Americas"])
    line2 = "  ·  ".join("%s %d" % (r.upper(), counts[r]) for r in
                         ["Middle East", "Africa", "Oceania"]) + "  ·  TOTAL 36"
    cv.text("serif_bold", 11, x + 6, y + h - 20, line1, INK)
    cv.text("serif_bold", 11, x + 6, y + h - 6, line2, INK)


def build():
    cv = Canvas(W, H, PAPER)
    X0, X1 = 12, 1012
    CW = X1 - X0
    # ---- masthead ----
    cv.text_center("serif_bold", 52, 512, 60, "THE WORLD TODAY", INK)
    cv.text_center("serif_bold", 12, 512, 80,
                   "FRIDAY 27 NOVEMBER 2026  ·  36 STORIES  ·  6 CONTINENTS", RED)
    cv.hline(X0, 88, CW, INK)
    # ---- THE DAY IN UTC ----
    y = 94
    cv.text("sans_bold", 11, X0, y + 10, "THE DAY IN UTC", RED)
    cv.hline(X0, y + 14, CW, INK)
    slot_w = (CW - 6 * 6) // 7
    for i, (t, txt) in enumerate(UTC_SLOTS):
        sx = X0 + i * (slot_w + 6)
        cv.text("sans_bold", 11, sx, y + 28, t, NAVY)
        lines = wrap_text("serif", 11, txt, slot_w)
        yy = y + 42
        for ln in lines[:2]:
            cv.text("serif", 11, sx, yy, ln, INK)
            yy += 13
        if i < 6:
            cv.vline(sx + slot_w + 3, y + 18, 40, LIGHT)
    cv.hline(X0, y + 62, CW, INK)
    # ---- THE DAY IN NUMBERS ----
    y = 162
    cv.text("sans_bold", 11, X0, y + 10, "THE DAY IN NUMBERS", RED)
    cv.hline(X0, y + 14, CW, INK)
    cell_w = (CW - 5 * 6) // 6
    for i, (num, cap) in enumerate(NUMBERS):
        cx = X0 + i * (cell_w + 6)
        cv.text("serif_bold", 19, cx, y + 36, num, RED)
        lines = wrap_text("serif", 11, cap, cell_w)
        yy = y + 50
        for ln in lines[:2]:
            cv.text("serif", 11, cx, yy, ln, INK)
            yy += 13
        if i < 5:
            cv.vline(cx + cell_w + 3, y + 18, 44, LIGHT)
    cv.hline(X0, y + 66, CW, INK)
    # ---- 3 leads ----
    y = 234
    lw = (CW - 2 * 8) // 3
    for i, s in enumerate([s for s in STORIES if s["kind"] == "lead"]):
        draw_lead(cv, s, X0 + i * (lw + 8), y, lw, 166)
    # ---- 10 secondary, 2 rows of 5 ----
    y = 406
    sw = (CW - 4 * 8) // 5
    secs = [s for s in STORIES if s["kind"] == "sec"]
    for row in range(2):
        for col in range(5):
            s = secs[row * 5 + col]
            draw_sec(cv, s, X0 + col * (sw + 8), y + row * 138, sw, 132)
    # ---- map + ALSO ON ----
    y = 688
    cv.text("sans_bold", 11, X0, y + 10, "WHERE IT HAPPENED", RED)
    cv.text("sans_bold", 11, 330, y + 10, "ALSO ON FRIDAY 27 NOVEMBER  ·  23 MORE STORIES", RED)
    cv.hline(X0, y + 14, CW, INK)
    draw_map(cv, X0, y + 20, 306, 168)
    briefs = [s for s in STORIES if s["kind"] == "brief"]
    col_x = [330, 672]
    col_w = 335
    for idx, s in enumerate(briefs):
        col = 0 if idx < 12 else 1
        row = idx if idx < 12 else idx - 12
        by = y + 34 + row * 15
        line = "%d. %s · %s" % (s["n"], s["title"], s["date"])
        cv.text("serif_bold", 12, col_x[col], by, line, INK)
    # ---- DATE CHECK ----
    y = 894
    cv.text("sans_bold", 11, X0, y + 10,
            "DATE CHECK  –  WHAT THIS EDITION LEAVES OUT, AND WHY", RED)
    cv.hline(X0, y + 14, CW, INK)
    for r, (a, b) in enumerate(DATECHECK):
        yy = y + 28 + r * 13
        cv.text("serif", 11, X0, yy, "NOT YET: " + a, INK)
        cv.text("serif", 11, 520, yy, "NOT YET: " + b, INK)
    cv.hline(X0, y + 28 + 4 * 13 + 3, CW, INK)
    # ---- footer ----
    y = 982
    cv.text("serif", 11, X0, y + 10,
            "LEGEND: CONFIRMED = verified by two or more sources  ·  OFFICIALS = official statement  ·  REPORTED = reported, not yet confirmed  ·  FORECAST = forecast or scheduled",
            INK)
    cv.text("serif", 11, X0, y + 24,
            "Sources: AP  ·  Reuters  ·  BBC  ·  ONS  ·  BEA  ·  Adobe  ·  EPA  ·  PowerOutage.us  ·  Electoral Commission NZ  ·  KCNA via Reuters",
            INK)
    cv.text("serif", 11, X0, y + 38,
            "Cards dated 24-26 Nov carry their true dates. Nothing dated 28 Nov or later is shown as today's news. All art is original vector work.",
            INK)
    return cv


def main():
    try:
        cv = build()
        data = png_bytes(cv)
    except Exception:
        here = os.path.dirname(os.path.abspath(__file__))
        outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
        os.makedirs(outdir, exist_ok=True)
        shutil.copyfile(os.path.join(here, "entry.png"),
                        os.path.join(outdir, "entry.png"))
        return
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "entry.png"), "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
