# AIR
# what is being broadcast on shortwave, by whom, from where, when, in which
# language. four registers are merged and kept up to date by themselves:
#   EiBi   www.eibispace.de            (csv of the current season)
#   HFCC   www.hfcc.org                (zip, updated several times a week)
#   AOKI   Nagoya DX Circle  \ through shortwave.sbs, which also
#   HFBC   ITU               / knows where the transmitters are
# every register is asked at most once a day, and only whether it has changed.

import io, json, math, os, re, time, unicodedata, zipfile, gzip
import urllib.request, urllib.error

AGENT = 'dead-air/3 (norns)'
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, 'codes.json'), encoding='utf8') as _f: C = json.load(_f)
COUNTRY, LANG, TARGET, TX = C['country'], C['lang'], C['target'], C['tx']
CONTINENTS = ['EUROPE', 'ASIA', 'AFRICA', 'NORTH AMERICA', 'SOUTH AMERICA', 'OCEANIA', 'ANTARCTICA']
SECRET = ['CLANDESTINE', 'NUMBERS & SPIES', 'JAMMERS', 'MILITARY', 'TIME SIGNALS', 'WEATHER & AIRCRAFT', 'SHIPS & COASTS', 'MORSE & MARKERS', 'MACHINES', 'TRUCKERS & PIRATES']
# 3 letter names used by HFCC
L3 = {'Eng': 'ENGLISH', 'Fra': 'FRENCH', 'Deu': 'GERMAN', 'Spa': 'SPANISH', 'Por': 'PORTUGUESE', 'Rus': 'RUSSIAN', 'Ara': 'ARABIC', 'Zho': 'MANDARIN', 'Cmn': 'MANDARIN', 'Yue': 'CANTONESE', 'Jpn': 'JAPANESE', 'Kor': 'KOREAN', 'Vie': 'VIETNAMESE', 'Tha': 'THAI', 'Ind': 'INDONESIAN', 'Msa': 'MALAY', 'Hin': 'HINDI', 'Urd': 'URDU', 'Ben': 'BENGALI', 'Tam': 'TAMIL', 'Tel': 'TELUGU', 'Nep': 'NEPALI', 'Pus': 'PASHTO', 'Prs': 'DARI', 'Fas': 'FARSI', 'Tur': 'TURKISH', 'Swa': 'SWAHILI', 'Hau': 'HAUSA', 'Amh': 'AMHARIC', 'Som': 'SOMALI', 'Orm': 'OROMO', 'Tir': 'TIGRINYA', 'Kin': 'KINYARWANDA', 'Yor': 'YORUBA', 'Ibo': 'IGBO', 'Ron': 'ROMANIAN', 'Ita': 'ITALIAN', 'Pol': 'POLISH', 'Ukr': 'UKRAINIAN', 'Bod': 'TIBETAN', 'Uig': 'UIGHUR', 'Mya': 'BURMESE', 'Khm': 'KHMER', 'Lao': 'LAO', 'Mon': 'MONGOLIAN', 'Nld': 'DUTCH', 'Kur': 'KURDISH', 'Bis': 'BISLAMA', 'Mul': 'VARIOUS', 'Afr': 'AFRIKAANS', 'Zul': 'ZULU', 'Sin': 'SINHALA', 'Guj': 'GUJARATI', 'Mar': 'MARATHI', 'Pan': 'PUNJABI', 'Mal': 'MALAYALAM', 'Kan': 'KANNADA'}

# always there, whatever the registers say: f, name, kind, itu, lat, lon
FIXED = [
 (4625, 'THE BUZZER', 1, 'RUS', 60.3, 30.3), (5448, 'THE PIP', 1, 'RUS', 47.3, 39.7), (3756, 'THE PIP', 1, 'RUS', 47.3, 39.7), (5367, 'SQUEAKY WHEEL', 1, 'RUS', 47.3, 39.7), (3363.5, 'SQUEAKY WHEEL', 1, 'RUS', 47.3, 39.7),
 (9155, 'HM01 CUBAN SPY NUMBERS', 1, 'CUB', 23, -82), (9330, 'HM01 CUBAN SPY NUMBERS', 1, 'CUB', 23, -82), (10345, 'HM01 CUBAN SPY NUMBERS', 1, 'CUB', 23, -82), (11635, 'HM01 CUBAN SPY NUMBERS', 1, 'CUB', 23, -82), (14375, 'HM01 CUBAN SPY NUMBERS', 1, 'CUB', 23, -82),
 (8300, 'V13 NEW STAR NUMBERS', 1, 'TWN', 24, 120.5), (9276, 'V13 NEW STAR NUMBERS', 1, 'TWN', 24, 120.5), (9725, 'V13 NEW STAR NUMBERS', 1, 'TWN', 24, 120.5), (11430, 'V13 NEW STAR NUMBERS', 1, 'TWN', 24, 120.5),
 (4724, 'US AIR FORCE GLOBAL', 3, 'USA', 40, -97), (8992, 'US AIR FORCE GLOBAL', 3, 'USA', 40, -97), (11175, 'US AIR FORCE GLOBAL', 3, 'USA', 40, -97), (15016, 'US AIR FORCE GLOBAL', 3, 'USA', 40, -97), (13200, 'US AIR FORCE GLOBAL', 3, 'USA', 40, -97), (5696, 'US COAST GUARD RESCUE', 3, 'USA', 36, -76),
 (27185, 'CB 19 TRUCKERS USA', 9, 'USA', 38, -90), (27025, 'CB 6 SUPERBOWL', 9, 'USA', 34, -90), (27555, 'CB LONG DISTANCE', 9, 'I', 43, 12), (26285, 'CB FREEBAND', 9, 'E', 40, -4), (27185, 'CB 19 EUROPE', 9, 'D', 51, 10), (27135, 'CB 15 RUSSIA TRUCKERS', 9, 'RUS', 55.7, 37.6),
 (6925, 'PIRATES OF AMERICA', 9, 'USA', 41, -80), (6285, 'PIRATES OF EUROPE', 9, 'HOL', 52.5, 6), (6295, 'PIRATES OF EUROPE', 9, 'HOL', 52.5, 6), (5780, 'PIRATES OF EUROPE', 9, 'HOL', 52.5, 6),
 (14230, 'PICTURES BY RADIO', 8, '', 45, 10), (7074, 'MACHINES CALLING EACH OTHER', 8, '', 45, 10), (14074, 'MACHINES CALLING EACH OTHER', 8, '', 45, 10), (10136, 'MACHINES CALLING EACH OTHER', 8, '', 45, 10), (3573, 'MACHINES CALLING EACH OTHER', 8, '', 45, 10),
 (14300, 'MARITIME NET', 6, 'USA', 35, -80), (2182, 'SEA DISTRESS FREQUENCY', 6, '', 43, 8), (8291, 'SEA DISTRESS FREQUENCY', 6, '', 43, 8),
]

def up(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().upper()
    s = re.sub(r"[^A-Z0-9 .,'/&+()-]", ' ', s)
    return re.sub(r'\s+', ' ', s).strip(' ,.-')

def mins(s):
    try: return int(s[:2]) * 60 + int(s[2:4])
    except (ValueError, IndexError): return 0

DAY = {'Mo': 0, 'Tu': 1, 'We': 2, 'Th': 3, 'Fr': 4, 'Sa': 5, 'Su': 6}
def days_eibi(s):
    if not s: return 127
    m = re.match(r'^(Mo|Tu|We|Th|Fr|Sa|Su)-(Mo|Tu|We|Th|Fr|Sa|Su)$', s)
    if m:
        a, b, r = DAY[m.group(1)], DAY[m.group(2)], 0
        while True:
            r |= 1 << a
            if a == b: return r
            a = (a + 1) % 7
    if re.match(r'^[1-7]+$', s): return sum(1 << (int(c) - 1) for c in set(s))
    k = re.findall('Mo|Tu|We|Th|Fr|Sa|Su', s)
    if k: return sum(1 << DAY[x] for x in set(k))
    return 127
def days_sun1(s):
    k = [int(c) for c in set(re.sub(r'\D', '', s or '')) if '1' <= c <= '7']
    return sum(1 << ((c + 5) % 7) for c in k) or 127

SPEAKERS = re.compile(r'^(NHK|KBS|VOA|FEBC|FEBA|IBRA|ELWA|WRN|JRC|VORW|IRTS|PAB|JOODE|XEOI|TRANS WORLD RADIO|TWR|WORLD MUSIC RADIO|TAJIK RADIO|NEW KOREAN HOPE|NORTH KOREA REFORM|FREE RADIO)\b')
def kind(name, lang, itu):
    n = name
    if itu == 'CLA': return 0
    if 'JAMMER' in n or 'FIREDRAKE' in n: return 2
    if re.match(r'^(E|G|S|V|M|HM|XPA|P)\d\d', n) or 'NUMBERS' in n or ' SPY' in n: return 1
    if lang == 'TIME SIGNAL' or 'TIME SIGNAL' in n: return 4
    if 'VOLMET' in n or 'METEO' in n or 'WEATHER' in n or 'OCEANIC' in n or lang == 'AIRCRAFT DATA' or 'HFDL' in n or ' AIR ' in n or 'AERO' in n or 'WX' in n: return 5
    if lang in ('MORSE',) or 'MARKER' in n or 'BEACON' in n: return 7
    if 'HF TRADING' in n: return 8
    if 'SLOT MACHINE' in n or 'NAVY' in n or 'MILIT' in n or 'ARMY' in n or 'AIR FORCE' in n or 'HFGCS' in n or 'USAF' in n or 'RAF ' in n: return 3
    if lang in ('TELETYPE',) or 'FAX' in n or 'RTTY' in n or 'DWD' in n: return 8
    if 'AERADIO' in n or re.search(r'RADIO (CAR|NAT|SEA|AFI|EUR|SAM|CEP|CWP|NP|SP|IAR|MID)\b', n) or re.search(r'\bRADIO [A-Z]$', n): return 5
    # radios whose names look like the call sign of a ship or a coast
    if SPEAKERS.match(n): return -1
    if 'COAST' in n or re.match(r'^(X|V|P|S|T|I|F|D|E|J|K|N|W|Z|4X)[A-Z0-9]{2,4} .*RADIO', n) and not re.match(r'^[KW][A-Z]{3}\b', n) or 'RADIO MED' in n or 'MARITIME' in n or 'OLIMPIA' in n: return 6
    return -1

# where people broadcast. outside, whoever speaks is working
BC = ((2300, 2495), (3200, 3400), (3900, 4000), (4750, 5060), (5680, 6330), (6800, 7000), (7100, 7700), (9020, 10000), (11500, 12200), (13500, 13900), (15000, 15900), (17400, 18000), (18880, 19040), (21400, 21900), (25600, 26110))
def broadcast(f): return any(a <= f <= b for a, b in BC)

class Row:
    __slots__ = ('f', 'a', 'b', 'days', 'itu', 'name', 'lang', 'target', 'lat', 'lon', 'site', 'kind', 'src', 'snr', 'heard')
    def __init__(self, f, a, b, days, itu, name, lang, target, lat, lon, site, kind, src):
        self.f, self.a, self.b, self.days, self.itu, self.name, self.lang, self.target = f, a, b, days, itu, name, lang, target
        self.lat, self.lon, self.site, self.kind, self.src = lat, lon, site, kind, src
        self.snr, self.heard = None, 0
    def on(self, t):
        g = time.gmtime(t)
        m = g.tm_hour * 60 + g.tm_min
        if self.b > self.a:
            return self.a <= m < self.b and bool(self.days >> g.tm_wday & 1)
        if m >= self.a: return bool(self.days >> g.tm_wday & 1)
        return m < self.b and bool(self.days >> ((g.tm_wday + 6) % 7) & 1)
    def where(self): return self.lat is not None
    def radio(self): return self.kind <= 0 and (bool(self.lang) or self.src != 'E') and self.lang not in ('MORSE', 'TELETYPE', 'EMPTY CARRIER') and (broadcast(self.f) or self.name == 'SOUND OF HOPE')

# reading the registers ------------------------------------------------------------
def place(itu, rem):
    m = re.match(r'^/([A-Z]{1,3})(?:-([a-z0-9]+))?', rem or '')
    if m: itu, code = m.group(1), m.group(2) or ''
    else:
        m = re.match(r'^([a-z0-9]{1,3})(?:$|[^a-z0-9])', rem or '')
        code = m.group(1) if m else ''
    t = TX.get(itu)
    if not t: return None, None, ''
    p = t.get(code) or t.get('') or (next(iter(t.values())) if t else None)
    return (p[0], p[1], p[2]) if p else (None, None, '')

def read_eibi(text):
    out = []
    for l in text.split('\n')[1:]:
        p = l.strip('\r').split(';')
        if len(p) < 9 or '-' not in p[1]: continue
        try: f = float(p[0])
        except ValueError: continue
        if not 1800 <= f <= 29900 or 'irr' in p[2] and len(p[2]) == 3: continue
        a, b = p[1].split('-')
        lat, lon, site = place(p[3], p[7])
        name = up(p[4])
        lang = LANG.get(p[5].split(',')[0], '') if p[5] else ''
        out.append(Row(f, mins(a), mins(b), days_eibi(p[2]), p[3], name, lang, p[6], lat, lon, site, kind(name, lang, p[3]), 'E'))
    return out

def read_hfcc(z):
    z = zipfile.ZipFile(io.BytesIO(z))
    names = {n.lower(): n for n in z.namelist()}
    get = lambda k: z.read(names[k]).decode('latin1').split('\n') if k in names else []
    org, site = {}, {}
    for l in get('broadcas.txt'):
        m = re.match(r'^(\w{3})\s+(.+)', l)
        if m: org[m.group(1)] = up(m.group(2))[:34]
    for l in get('site.txt'):
        m = re.match(r'^(\w{3})\s+(.+?)\s+(\w{1,3})\s+(\d+)([NS])(\d+)\s+(\d+)([EW])(\d+)', l)
        if m: site[m.group(1)] = (up(m.group(2))[:20], (int(m.group(4)) + int(m.group(6)) / 60.) * (1 if m.group(5) == 'N' else -1), (int(m.group(7)) + int(m.group(9)) / 60.) * (1 if m.group(8) == 'E' else -1))
    out = []
    main = [n for n in z.namelist() if re.match(r'(?i)[ab]\d\dall\d\d\.txt', n)]
    today = time.strftime('%y%m%d', time.gmtime())
    for l in (z.read(main[0]).decode('latin1').split('\n') if main else []):
        if l.startswith(';') or len(l) < 125: continue
        try: f = float(l[0:5])
        except ValueError: continue
        fd, td = l[81:87], l[88:94]
        flip = lambda s: s[4:6] + s[2:4] + s[0:2]
        if re.match(r'\d{6}', fd) and re.match(r'\d{6}', td) and not flip(fd) <= today <= flip(td): continue
        s = site.get(l[47:50])
        lang = l[103:113].strip()
        brc = l[118:121].strip()
        name = org.get(brc, brc)
        out.append(Row(f, mins(l[6:10]), mins(l[11:15]), days_sun1(l[73:80]), l[114:117].strip(), name, L3.get(lang[:3], up(lang)), l[16:46].strip(), s[1] if s else None, s[2] if s else None, s[0] if s else '', kind(name, '', ''), 'H'))
    return out

def read_sbs(text):
    dec = json.JSONDecoder()
    i = text.find('"schedules"')
    i = text.find('[', i) + 1
    out = []
    n = len(text)
    while i < n:
        while i < n and text[i] in ', \n\r\t': i += 1
        if i >= n or text[i] != '{': break
        r, i = dec.raw_decode(text, i)
        src = r.get('source', '')
        if src in ('EiBi', 'HFCC'): continue
        try: f = float(r['freq'])
        except (KeyError, ValueError, TypeError): continue
        if not 1800 <= f <= 29900: continue
        lang = r.get('language') or ''
        lang = L3.get(lang, LANG.get(lang, up(lang))) if len(lang) <= 3 else up(lang)
        lang = {'A1B': 'MORSE', 'A1A': 'MORSE'}.get(lang, lang).split('/')[0][:16]
        name = up(r.get('station'))[:34]
        dl = r.get('days') or ''
        d = days_eibi(dl) if src.startswith('EiBi') else days_sun1(dl)
        itu = r.get('country') or ''
        lat, lon = r.get('txLat'), r.get('txLon')
        ok = isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and (lat or lon)
        out.append(Row(f, mins(r.get('start', '')), mins(r.get('end', '')), d, itu, name, lang, r.get('target') or '', lat if ok else None, lon if ok else None, up(r.get('txSite'))[:20], kind(name, lang, itu), 'A' if src.startswith('AOKI') else 'S'))
    return out

def overlap(x, y):
    def seg(r): return [(r.a, r.b)] if r.b > r.a else [(r.a, 1440), (0, r.b)]
    o = 0
    for a, b in seg(x):
        for c, d in seg(y): o += max(0, min(b, d) - max(a, c))
    m = min(sum(b - a for a, b in seg(x)), sum(b - a for a, b in seg(y))) or 1
    return o / float(m)

def km(a, b, c, d):
    p = math.pi / 180
    h = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(min(1, math.sqrt(h)))

# the registers disagree; where two of them talk about the same thing, the first
# one names it and the others add what they know
def merge(lists):
    by = {}
    for L in lists:
        for r in L:
            b = by.setdefault(int(r.f + .5), [])
            twin = None
            for q in b:
                if q.src[0] == r.src[0] or abs(q.f - r.f) > 1: continue
                if overlap(q, r) < .5: continue
                near = q.where() and r.where() and km(q.lat, q.lon, r.lat, r.lon) < 250
                if near or (q.itu == r.itu and not (q.where() and r.where())) or (q.name[:6] == r.name[:6] and len(q.name) > 5):
                    twin = q
                    break
            if twin:
                if not twin.where() and r.where(): twin.lat, twin.lon, twin.site = r.lat, r.lon, r.site
                if not twin.lang: twin.lang = r.lang
                if r.src[0] not in twin.src: twin.src += r.src[0]
            else: b.append(r)
    out = [r for b in by.values() for r in b]
    out.sort(key=lambda r: r.f)
    return out

def save(path, rows):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf8') as f:
        for r in rows:
            f.write('\t'.join(('%g' % r.f, str(r.a), str(r.b), str(r.days), r.itu, r.name, r.lang, r.target, '' if r.lat is None else '%.2f' % r.lat, '' if r.lon is None else '%.2f' % r.lon, r.site, str(r.kind), r.src)) + '\n')
    os.replace(tmp, path)

def load(path):
    out = []
    try:
        with open(path, encoding='utf8') as f:
            for l in f:
                p = l.rstrip('\n').split('\t')
                if len(p) == 13:
                    out.append(Row(float(p[0]), int(p[1]), int(p[2]), int(p[3]), p[4], p[5], p[6], p[7], float(p[8]) if p[8] else None, float(p[9]) if p[9] else None, p[10], kind(p[5], p[6], p[4]), p[12]))
    except (OSError, ValueError): pass
    for f, n, k, itu, lat, lon in FIXED: out.append(Row(float(f), 0, 1440, 127, itu, n, '', '', float(lat), float(lon), '', k, 'F'))
    return out

# keeping up to date -----------------------------------------------------------------
def season(t=None):
    g = time.gmtime(t)
    def last_sunday(y, m):
        d = 31
        while time.gmtime(__import__('calendar').timegm((y, m, d, 0, 0, 0)))[6] != 6: d -= 1
        return d
    y = g.tm_year
    md = (g.tm_mon, g.tm_mday)
    if (3, last_sunday(y, 3)) <= md < (10, last_sunday(y, 10)): return 'a%02d' % (y % 100)
    return 'b%02d' % ((y if md >= (10, 1) else y - 1) % 100)

def get(url, dir_, name, every):
    body, meta = os.path.join(dir_, name), os.path.join(dir_, name + '.meta')
    m = {}
    try:
        with open(meta) as f: m = json.load(f)
    except (OSError, ValueError): pass
    if m.get('url') == url and os.path.exists(body) and 0 <= time.time() - m.get('t', 0) < every:
        return body, False
    h = {'User-Agent': AGENT, 'Accept-Encoding': 'gzip'}
    if m.get('url') == url and os.path.exists(body):
        if m.get('etag'): h['If-None-Match'] = m['etag']
        if m.get('mod'): h['If-Modified-Since'] = m['mod']
    new = False
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60)
        d = r.read()
        if r.headers.get('Content-Encoding') != 'gzip': d = gzip.compress(d, 5)
        with open(body + '.tmp', 'wb') as f: f.write(d)
        os.replace(body + '.tmp', body)
        m = {'url': url, 'etag': r.headers.get('ETag'), 'mod': r.headers.get('Last-Modified')}
        new = True
    except urllib.error.HTTPError as e:
        if e.code != 304:
            if not os.path.exists(body): raise
            m['url'] = url
    m['t'] = time.time()
    with open(meta, 'w') as f: json.dump(m, f)
    return body, new

def refresh(dir_, say=lambda *a: None):
    s = season()
    jobs = [('EIBI', 'http://www.eibispace.de/dx/sked-%s.csv' % s, 'eibi.gz'), ('HFCC', 'http://www.hfcc.org/data/%s/%sallx2.zip' % (s, s), 'hfcc.gz'), ('AOKI HFBC', 'https://shortwave.sbs/data/schedules.json', 'sbs.gz')]
    changed, have, notes = False, {}, []
    for n, u, f in jobs:
        try:
            have[f], new = get(u, dir_, f, 20 * 3600)
            changed |= new
            notes.append(n)
        except Exception as e:
            if os.path.exists(os.path.join(dir_, f)): have[f] = os.path.join(dir_, f)
            notes.append(n + ' ' + repr(e)[:60])
    out = os.path.join(dir_, 'air.tsv')
    if have and (changed or not os.path.exists(out)):
        L = []
        for f, rd in (('eibi.gz', lambda d: read_eibi(d.decode('latin1'))), ('hfcc.gz', read_hfcc), ('sbs.gz', lambda d: read_sbs(d.decode('utf8', 'replace')))):
            if f not in have: continue
            try:
                with gzip.open(have[f]) as g: L.append(rd(g.read()))
            except Exception as e: notes.append(f + ' ' + repr(e)[:80])
        if L and sum(len(x) for x in L) > 2000: save(out, merge(L))
        else: changed = False
    say(notes)
    return out if os.path.exists(out) else None, changed

# what is on the air now -------------------------------------------------------------
class Air:
    def __init__(self): self.rows, self.now, self.t = [], [], 0
    def use(self, rows): self.rows, self.t = rows, 0
    def onair(self):
        if abs(time.time() - self.t) > 30:
            t = time.time()
            self.now = [r for r in self.rows if r.on(t)]
            self.t = t
        return self.now
    def group(self, r): return SECRET[r.kind] if r.kind >= 0 else None
    def stations(self, cont=None, sub=None):
        out = []
        for r in self.onair():
            if cont == 'SECRET':
                if r.kind < 0 or (sub and SECRET[r.kind] != sub): continue
            elif cont:
                if r.kind > 0 and r.kind not in (9,): continue
                c = COUNTRY.get(r.itu)
                if not c or c[1] != cont or (sub and r.itu != sub): continue
            out.append(r)
        return out
    def tree(self):
        n = {}
        for r in self.onair():
            if r.kind >= 0: n['SECRET'] = n.get('SECRET', 0) + 1
            c = COUNTRY.get(r.itu)
            if c and c[1] and (r.kind <= 0 or r.kind == 9): n[c[1]] = n.get(c[1], 0) + 1
        return [(k, n[k]) for k in CONTINENTS + ['SECRET'] if n.get(k)]
    def countries(self, cont):
        n = {}
        for r in self.stations(cont):
            k = SECRET[r.kind] if cont == 'SECRET' else r.itu
            e = n.setdefault(k, [0, 0.0, 0.0, 0])
            e[0] += 1
            if r.where(): e[1] += r.lat; e[2] += r.lon; e[3] += 1
        out = []
        for k, e in n.items():
            nm = k if cont == 'SECRET' else COUNTRY[k][0]
            out.append((k, nm, e[0], e[1] / e[3] if e[3] else 0, e[2] / e[3] if e[3] else 0))
        out.sort(key=lambda x: SECRET.index(x[0]) if cont == 'SECRET' else -x[2])
        return out
    # who is this?
    def at(self, f, tol=1.6):
        best, bd = None, 9e9
        for r in self.onair():
            d = abs(r.f - f)
            if d <= tol:
                k = d * 10 - (r.snr or 0) * .05 + (3 if r.kind == 2 else 0) + (2 if not r.where() else 0) - len(r.src)
                if k < bd: best, bd = r, k
        return best
