#!/usr/bin/env python3
# ETHER
# the bridge between this norns and the shortwave receivers of the world.
#
# the receivers are KiwiSDRs: real radios with real aerials, left open to
# listeners by the people who own them. only those whose owners allow external
# programs are used (ext_api > 0) and never when they are full. at most three
# at a time, one connection each, no reconnecting in a hurry.
#
# it also knows the timetable of the world (air.py), hears which of those
# stations are really arriving (census), and looks for the receiver that can
# hear the one you want (hunt).
#
# nothing to install: only the python standard library.
#   receiver --websocket--> here --/b_setn--> a ring buffer inside scsynth
#   lua  <--osc-->  here
#
# usage: ether.py <port> <lua port> <data dir> <snapshot>

import array, base64, json, math, os, random, re, socket, struct, sys, threading, time, wave
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import air, babel

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 57123
LUA = ('127.0.0.1', int(sys.argv[2]) if len(sys.argv) > 2 else 10111)
DATA = sys.argv[3] if len(sys.argv) > 3 else '/tmp/'
SNAP = sys.argv[4] if len(sys.argv) > 4 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sites.txt')
LIST = 'http://rx.linkfanel.net/kiwisdr_com.js'
AGENT = 'dead-air/3 (norns)'
RING = 65536

udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 1 << 18)
# this box has no battery for its clock: when the network corrects it, time
# jumps. here time only ever goes forward, at its own pace
EPOCH = time.time() - time.monotonic()
def clock(): return EPOCH + time.monotonic()
alive = clock()
running = True

# osc ---------------------------------------------------------------------------
def ostr(s):
    b = s.encode('utf8') if isinstance(s, str) else s
    return b + b'\0' * (4 - len(b) % 4)

def osc(path, *args):
    tags, body = ',', b''
    for a in args:
        if isinstance(a, int):
            tags += 'i'; body += struct.pack('>i', a)
        elif isinstance(a, float):
            tags += 'f'; body += struct.pack('>f', a)
        else:
            tags += 's'; body += ostr(a)
    return ostr(path) + ostr(tags) + body

def parse(d):
    def s(i):
        j = d.index(b'\0', i)
        return d[i:j].decode('utf8', 'replace'), (j // 4 + 1) * 4
    path, i = s(0)
    if i >= len(d):
        return path, []
    tags, i = s(i)
    out = []
    for t in tags[1:]:
        if t == 'i': out.append(struct.unpack('>i', d[i:i + 4])[0]); i += 4
        elif t == 'f': out.append(struct.unpack('>f', d[i:i + 4])[0]); i += 4
        elif t == 'd': out.append(struct.unpack('>d', d[i:i + 8])[0]); i += 8
        elif t == 's': v, i = s(i); out.append(v)
    return path, out

def lua(path, *args):
    try: udp.sendto(osc(path, *args), LUA)
    except OSError: pass

# the directory -------------------------------------------------------------------
class Site:
    __slots__ = ('host', 'port', 'lat', 'lon', 'name', 'snr', 'bad', 'cen', 'cent', 'anon')
    def __init__(self, host, port, lat, lon, name, snr):
        self.host, self.port, self.lat, self.lon, self.name, self.snr = host, port, lat, lon, name, snr
        self.bad = 0.0
        self.cen, self.cent, self.anon = {}, 0, []

sites = []

def plain(s):
    import unicodedata
    s = re.sub(r'\\u[0-9a-f]{4}', '', s)
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    s = re.sub(r'[^A-Za-z0-9 ,.\'/-]', ' ', s)
    s = re.sub(r'\s*,[\s,]*', ', ', s)
    return re.sub(r'\s+', ' ', s).strip(' ,.-').upper()[:30]

def load(path):
    out = []
    try:
        with open(path, encoding='utf8') as f:
            for l in f:
                p = l.rstrip('\n').split('\t')
                if len(p) == 6:
                    out.append(Site(p[0], int(p[1]), float(p[2]), float(p[3]), p[5], float(p[4])))
    except (OSError, ValueError): pass
    return out

def fetch():
    r = urllib.request.Request(LIST, headers={'User-Agent': AGENT})
    t = urllib.request.urlopen(r, timeout=20).read().decode('utf8', 'replace')
    t = re.sub(r',\s*([\]}])', r'\1', t[t.index('['):t.rindex(']') + 1])
    out = []
    for k in json.loads(t):
        try:
            if k.get('offline') != 'no' or k.get('status') != 'active': continue
            if int(k.get('ext_api', 0)) <= 0: continue
            if int(k['users']) >= int(k['users_max']): continue
            m = re.match(r'\(([-\d.]+), ([-\d.]+)\)', k['gps'])
            u = re.match(r'http://([^:/]+)(?::(\d+))?', k['url'])
            if not m or not u: continue
            lat, lon = float(m.group(1)), float(m.group(2))
            if abs(lat) < .5 and abs(lon) < .5: continue
            name = plain(k.get('loc') or k.get('name') or '')
            if re.match(r'^[\d., /-]*$', name): name = plain(k.get('name') or '?')
            lo, hi = (k.get('bands') or '0-30000000').split('-')[:2]
            if int(hi) < 29000000: continue
            out.append(Site(u.group(1), int(u.group(2) or 80), lat, lon, name or '?', float((k.get('snr') or '0').split(',')[0])))
        except (KeyError, ValueError): continue
    return out

def save(path, L):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf8') as f:
        for s in sorted(L, key=lambda s: s.lon):
            f.write('%s\t%d\t%.2f\t%.2f\t%.0f\t%s\n' % (s.host, s.port, s.lat, s.lon, s.snr, s.name))
    os.replace(tmp, path)

def directory():
    global sites
    cache = os.path.join(DATA, 'sites.txt')
    sites = load(cache) or load(SNAP)
    lua('/da/dir', cache if os.path.exists(cache) else SNAP, len(sites))
    wait = 2
    while running:
        try:
            fresh = os.path.exists(cache) and time.time() - os.path.getmtime(cache) < 3 * 3600
            if not fresh:
                L = fetch()
                if len(L) > 20:
                    bad = {(s.host, s.port): s.bad for s in sites}
                    for s in L: s.bad = bad.get((s.host, s.port), 0.0)
                    sites = L
                    save(cache, L)
                    lua('/da/dir', cache, len(L))
            wait = 1800
        except Exception:
            wait = min(600, wait * 2)
        t = clock()
        while running and clock() - t < wait: time.sleep(1)

def dist(a, b, c, d):
    p = math.pi / 180
    h = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(min(1, math.sqrt(h)))

def choose(lat, lon, avoid):
    now = clock()
    C = [s for s in sites if s.bad < now and (s.host, s.port) not in avoid]
    if not C: return None
    C.sort(key=lambda s: dist(lat, lon, s.lat, s.lon))
    best = C[0]
    d0 = dist(lat, lon, best.lat, best.lon)
    # among the close ones, better ears first, with a little luck
    near = [s for s in C[:8] if dist(lat, lon, s.lat, s.lon) < d0 + 350]
    return max(near, key=lambda s: s.snr + random.random() * 14)

# is there an internet at all? asked only when something has failed
class Net:
    ok, t, how = True, 0, (('rx.linkfanel.net', 80), ('www.kiwisdr.com', 80), ('www.eibispace.de', 80))
    lock = threading.Lock()
    def ask(self):
        with self.lock:
            if clock() - self.t < 3: return self.ok
            was, self.ok = self.ok, False
            for a in self.how:
                try:
                    socket.create_connection(a, 3).close()
                    self.ok = True
                    break
                except OSError: pass
            self.t = clock()
            if self.ok != was:
                print('internet', 'back' if self.ok else 'gone', flush=True)
                lua('/da/net', 1 if self.ok else 0)
                if self.ok: lua('/da/say', 'BACK ON AIR', '')
            return self.ok
    # while it is missing, look for it; when it returns, so do we
    def watch(self):
        while running:
            time.sleep(2)
            lua('/da/net', 1 if self.ok else 0)
            if self.ok: continue
            try:
                if self.ask() and not rxs[0].want: HUNT.surprise()
            except Exception as e: print('watch', repr(e), flush=True)
NET = Net()

# one websocket ----------------------------------------------------------------------
class Gone(Exception): pass

class Socket:
    def __init__(self, site, kind, stamp):
        host, port = site.host, site.port
        for hop in range(3):
            self.s = socket.create_connection((host, port), 7)
            self.s.settimeout(9)
            key = base64.b64encode(os.urandom(16)).decode()
            self.s.sendall(('GET /ws/kiwi/%d/%s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
                'Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nUser-Agent: %s\r\n\r\n' % (stamp, kind, host, port, key, AGENT)).encode())
            self.f = self.s.makefile('rb')
            first, loc = self.f.readline(400), None
            while True:
                l = self.f.readline(2000)
                if l in (b'\r\n', b''): break
                if l[:9].lower() == b'location:': loc = l[9:].strip().decode('ascii', 'replace')
            if b' 101 ' in first: break
            self.close()
            m = re.match(r'http://([^:/]+)(?::(\d+))?', loc or '')
            if not m or (m.group(1), int(m.group(2) or 80)) == (host, port): raise Gone('refused ' + repr(first) + str(loc))
            host, port = m.group(1), int(m.group(2) or 80)
            site.host, site.port = host, port
        else: raise Gone('too many doors')
        self.lock = threading.Lock()
    def send(self, m, op=1):
        b = m.encode() if isinstance(m, str) else m
        k = os.urandom(4)
        n = len(b)
        h = bytes([0x80 | op]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack('>H', n))
        with self.lock:
            self.s.sendall(h + k + bytes(c ^ k[i & 3] for i, c in enumerate(b)))
    def recv(self):
        h = self.f.read(2)
        if len(h) < 2: raise Gone('closed')
        n = h[1] & 127
        if n == 126: n = struct.unpack('>H', self.f.read(2))[0]
        elif n == 127: n = struct.unpack('>Q', self.f.read(8))[0]
        if n > 4000000: raise Gone('size')
        d = self.f.read(n)
        op = h[0] & 15
        if op == 8: raise Gone('closed')
        if op == 9: self.send(d, 10)
        return d
    def close(self):
        try: self.s.close()
        except OSError: pass

# a receiver somewhere -------------------------------------------------------------------
OFF, CALL, LIVE, FAIL = 0, 1, 2, 3

class Rx:
    def __init__(self, n):
        self.n = n
        self.site, self.want, self.state = None, None, OFF
        self.f, self.mod, self.lo, self.hi = 6000.0, 'am', -4000, 4000
        self.sent = None
        self.sm = -127.0
        self.buf = self.bus = None
        self.sc = ('127.0.0.1', 57110)
        self.w = 0
        self.gen = 0
        self.row = None
        self.head = {}
        self.first, self.census, self.rowt = None, False, 0
        self.born = 0
        self.sr = 12000.0
        self.floor, self.gain, self.mark = -100.0, .5, None
        self.tape, self.big, self.came, self.late, self.packets = [], True, 0, 0.0, 0

    def go(self, lat, lon, site=None):
        self.want, self.first = (lat, lon), site
        self.row, self.snrs = None, []
        self.came = 0
        self.gen += 1
        g = self.gen
        threading.Thread(target=self.life, args=(g,), daemon=True).start()

    def off(self):
        self.gen += 1
        self.want, self.state, self.site = None, OFF, None

    def life(self, g):
        tries = 0
        while running and g == self.gen and self.want:
            avoid = set((r.site.host, r.site.port) for r in rxs if r is not self and r.site)
            s, self.first = self.first, None
            if not s or (s.host, s.port) in avoid: s = choose(self.want[0], self.want[1], avoid)
            if not s:
                self.state = FAIL
                time.sleep(4)
                continue
            if s is not self.site: self.row, self.snrs = None, []
            self.site, self.state = s, CALL
            report(self)
            t = clock()
            why = ''
            try: self.session(s, g)
            except Exception as e: why = repr(e)
            if os.environ.get('DA_DEBUG'): print('  %s:%d %s' % (s.host, s.port, why), flush=True)
            if g != self.gen or not running: return
            # not their fault, if it is our own internet that has gone
            if not NET.ask():
                self.state, self.first, tries = FAIL, s, 0
                report(self)
                while running and g == self.gen and not NET.ok: time.sleep(.3)
                if g != self.gen or not running: return
                continue
            s.bad = clock() + (900 if clock() - t < 20 else 240)
            self.state = FAIL
            report(self)
            # never in a hurry: these are other people's radios
            tries = tries + 1 if clock() - t < 30 else 0
            time.sleep(min(60, 1.2 * 1.5 ** tries))

    def session(self, s, g):
        stamp = int(clock() * 1000) % 1000000000 + self.n
        k = Socket(s, 'SND', stamp)
        wf = None
        try:
            k.send('SET auth t=kiwi p=#')
            self.sent = None
            beat = 0
            first = True
            while running and g == self.gen:
                now = clock()
                if now - beat > 1:
                    k.send('SET keepalive'); beat = now
                d = k.recv()
                tag = d[:3]
                if tag == b'MSG':
                    m = d[4:].decode('utf8', 'replace')
                    for kv in m.split(' '):
                        name, _, val = kv.partition('=')
                        if name in ('too_busy', 'down', 'redirect', 'ip_limit', 'inactivity_timeout', 'kiwi_kick') and not (name == 'inactivity_timeout' and val == '0') \
                           or (name == 'badp' and val not in ('0', '')):
                            raise Gone(kv[:60])
                    if 'audio_rate' in m: k.send('SET AR OK in=12000 out=44100')
                    if 'sample_rate' in m:
                        self.sr = float(re.search(r'sample_rate=([\d.]+)', m).group(1))
                        for c in ('SET squelch=0 max=0', 'SET genattn=0', 'SET gen=0 mix=-1', 'SET ident_user=dead_air',
                                  'SET agc=1 hang=0 thresh=-110 slope=6 decay=1200 manGain=50', 'SET compression=0'): k.send(c)
                        self.tune(k)
                elif tag == b'SND' and len(d) > 12:
                    if first:
                        first = False
                        self.state, self.born = LIVE, now
                        report(self)
                        if self.n == 0:
                            wf = threading.Thread(target=self.water, args=(s, stamp, g), daemon=True)
                            wf.start()
                    self.sm = struct.unpack('>H', d[8:10])[0] / 10.0 - 127
                    # the remote AGC lifts silence as high as speech. know the
                    # difference: follow the floor, and let emptiness be quiet
                    k0 = (self.mod, int(self.f) // 400)
                    if k0 != self.mark: self.mark, self.floor = k0, min(self.sm, self.floor + 6) if self.mark else self.sm
                    self.floor = min(self.floor + .012, self.sm) if self.sm < self.floor else self.floor + min(.012, self.sm - self.floor)
                    snr = self.sm - self.floor
                    # the spectrum knows better, when there is one
                    r = self.row
                    if self.n == 0 and r and r[0] < self.f < r[0] + r[1]:
                        c = int((self.f - r[0]) / r[1] * 1024)
                        snr = max(snr, max(r[2][max(0, c - 6):c + 7]) - r[3] - 12)
                    goal = .26 + .74 * max(0.0, min(1.0, (snr - 1.5) / 9.0))
                    self.gain += (goal - self.gain) * (.35 if goal > self.gain else .05)
                    self.audio(d[3], d[10:])
                    self.tune(k)
        finally:
            k.close()

    def tune(self, k):
        c = (round(self.f, 3), self.mod, self.lo, self.hi)
        now = clock()
        if c != self.sent and now - getattr(self, 'last', 0) > .09:
            self.last = now
            self.sent = c
            k.send('SET mod=%s low_cut=%d high_cut=%d freq=%.3f' % (c[1], c[2], c[3], c[0]))

    def audio(self, flags, pcm):
        # only for the diary: how the sound arrives, and the last seconds of it, untouched
        now = clock()
        if self.n == 0:
            self.tape.append(pcm)
            if len(self.tape) > 260: del self.tape[:60]
            self.big = flags & 0x80 == 0
            if self.came: self.late = max(self.late, now - self.came)
            self.came, self.packets = now, self.packets + 1
        if self.buf is None: return
        a = array.array('h')
        a.frombytes(pcm[:len(pcm) // 2 * 2])
        if (sys.byteorder == 'little') != bool(flags & 0x80): a.byteswap()
        n, i, g = len(a), 0, 7.6e-5 * self.gain
        while i < n:
            m = min(512, n - i, RING - self.w)
            h = self.head.get(m)
            if h is None:
                h = self.head[m] = (ostr('/b_setn') + ostr(',iii' + 'f' * m), struct.Struct('>iii%df' % m))
            udp.sendto(h[0] + h[1].pack(self.buf, self.w, m, *[x * g for x in a[i:i + m]]), self.sc)
            i += m
            self.w = (self.w + m) % RING
        udp.sendto(osc('/c_set', self.bus, float(self.w), self.bus + 1, float(self.sr)), self.sc)

    # the real spectrum around the dial
    def water(self, s, stamp, g):
        k = None
        try:
            k = Socket(s, 'W/F', stamp)
            k.send('SET auth t=kiwi p=#')
            beat, z, sent, ok, sweep = 0, ZOOM, None, False, None
            while running and g == self.gen and self.state == LIVE:
                now = clock()
                if now - beat > 1:
                    k.send('SET keepalive'); beat = now
                if ok and (s.cent == 0 or now - s.cent > 420 or self.census) and sweep is None and not HUNT.busy and now - self.born > 2.5:
                    self.census = False
                    sweep = [list(SWEEP), {}, [], now]
                if ok and sweep is not None:
                    if not sweep[0] or now - sweep[3] > 14:
                        count(s, sweep[1], sweep[2])
                        sweep, sent = None, None
                        lua('/da/census', s.name, len(s.cen), len(s.anon))
                    elif sent != ('c', sweep[0][0]):
                        sent = ('c', sweep[0][0])
                        k.send('SET zoom=4 cf=%.3f' % sweep[0][0])
                        sweep.append(now)
                elif ok and sent != (round(self.f, 1), z) and now - getattr(self, 'lastw', 0) > .12:
                    self.lastw = now
                    sent = (round(self.f, 1), z)
                    k.send('SET zoom=%d cf=%.3f' % (z, self.f))
                d = k.recv()
                if d[:3] == b'MSG':
                    if not ok and (b'wf_setup' in d or b'wf_fft_size' in d):
                        ok = True
                        for c in ('SET maxdb=-10 mindb=-110', 'SET wf_speed=3', 'SET wf_comp=0', 'SET ident_user=dead_air'): k.send(c)
                elif d[:3] == b'W/F' and len(d) >= 16 + 1024:
                    x, fz = struct.unpack('<II', d[4:12])
                    zz = fz & 0xffff
                    span = 30000.0 / (1 << zz)
                    f0 = x * 30000.0 / (1024 << 14)
                    b = bytes(d[16:1040])
                    if sweep is not None:
                        c = sweep[0][0]
                        if zz == 4 and abs(f0 + span / 2 - c) < 60:
                            n = sweep[1].setdefault(c, [])
                            n.append((f0, span, b))
                            if len(n) >= 3: sweep[0].pop(0)
                        elif now - sweep[-1] > 2.5 if len(sweep) > 4 else False: sweep[0].pop(0)
                        continue
                    if zz != z: continue
                    fl = sorted(b[::4])[110]
                    self.row, self.rowt = (f0, span, b, fl), now
                    self.snrs = (getattr(self, 'snrs', []) + [(now, self.f, self.snr(self.f))])[-8:]
                    if self.n == 0:
                        out = []
                        for i in range(0, 1024, 8):
                            v = (max(b[i:i + 8]) - fl - 5) * .42
                            out.append(chr(65 + (0 if v < 0 else 15 if v > 15 else int(v))))
                        lua('/da/wf', float(f0), float(span), ''.join(out))
        except Exception: pass
        finally:
            if k: k.close()

    def snr(self, f):
        r = self.row
        if not r: return 0
        c = int((f - r[0]) / r[1] * 1024)
        if c < 3 or c > 1020: return 0
        w = max(2, int(2.2 / (r[1] / 1024)))
        return max(r[2][max(0, c - w):c + w + 1]) - r[3]

    # the next thing that rises above the floor
    def seek(self, way, f):
        r = self.row
        if not r: return None
        f0, span, b, fl = r
        kb = span / 1024
        lim = 16
        best = None
        rng = range(4, 1020) if way > 0 else range(1019, 3, -1)
        for i in rng:
            fi = f0 + (i + .5) * kb
            if (fi - f) * way < 4: continue
            # a carrier has shoulders; a crackle does not
            if b[i] > fl + lim and b[i] >= max(b[i - 3:i + 4]) and max(b[i - 1], b[i + 1]) > fl + 7:
                best = fi
                break
        return best

ZOOM = 6   # 469 kHz across
SWEEP = [3200, 5200, 6300, 7300, 9300, 11000, 12100, 13700, 15400, 17600, 21500, 26900]

# a sweep of the bands becomes a list of who is really arriving here --------------------
def count(site, rows, _):
    seen, anon, now = {}, [], clock()
    sched = {}
    for r in AIR.onair(): sched.setdefault(int(r.f + .5), []).append(r)
    for c, L in rows.items():
        if not L: continue
        f0, span, _b = L[-1]
        n = len(L)
        b = [max(x[2][i] for x in L) for i in range(1024)]
        kb = span / 1024
        # the floor is local: bands are not flat
        fl = []
        for q in range(0, 1024, 64): fl.append(sorted(b[max(0, q - 64):q + 128])[int(len(b[max(0, q - 64):q + 128]) * .4)])
        for i in range(2, 1022):
            v = b[i] - fl[i >> 6]
            if v < 9 or b[i] < b[i - 1] or b[i] < b[i + 1]: continue
            f = f0 + (i + .5) * kb
            hit = False
            same = [r for k in range(int(f - 2), int(f + 3)) for r in sched.get(k, ()) if abs(r.f - f) < 2.2]
            # one carrier, many claimants: the likeliest of them, if it can get here at all.
            # the register knows who is on the air, not who is heard
            same = [(reach(site, r, now), r) for r in same]
            same = [x for x in same if x[0] >= LIKELY]
            if same:
                r = max(same, key=lambda x: x[0] - (3 if x[1].kind == 2 else 0))[1]
                hit = True
                if v > seen.get(r, 0): seen[r] = v
            if not hit and v > 19 and 2000 < f < 29000: anon.append((v, round(f, 1)))
    anon.sort(reverse=True)
    keep = []
    for v, f in anon:
        if all(abs(f - g) > 6 for _v, g in keep): keep.append((v, f))
        if len(keep) >= 50: break
    site.cen, site.cent, site.anon = seen, clock(), sorted(f for _v, f in keep)

# who could hear this? ------------------------------------------------------------------
def sun(lat, lon, t):
    d = t / 86400.0
    dec = -23.44 * math.cos(((d + 10) % 365.25) / 365.25 * 2 * math.pi) * math.pi / 180
    h = ((d % 1) * 360 - 180 + lon) * math.pi / 180
    p = lat * math.pi / 180
    return math.asin(max(-1, min(1, math.sin(p) * math.sin(dec) + math.cos(p) * math.cos(dec) * math.cos(h)))) * 180 / math.pi
def dark(lat, lon, t): return 1 / (1 + math.exp(max(-30, min(30, (sun(lat, lon, t) + 1) / 3.5))))
def mid(a, b, c, d):
    p = math.pi / 180
    x = math.cos(a * p) * math.cos(b * p) + math.cos(c * p) * math.cos(d * p)
    y = math.cos(a * p) * math.sin(b * p) + math.cos(c * p) * math.sin(d * p)
    z = math.sin(a * p) + math.sin(c * p)
    return math.atan2(z, math.sqrt(x * x + y * y)) / p, math.atan2(y, x) / p

def source(r):
    if r.where(): return r.lat, r.lon
    t = air.TARGET.get(r.target)
    return (t[1], t[2]) if t else (30.0, 20.0)
def promise(s, r, now, learn=True):
    lat, lon = source(r)
    d = max(30.0, dist(lat, lon, s.lat, s.lon))
    m = mid(lat, lon, s.lat, s.lon)
    t = time.time()
    n = (dark(lat, lon, t) + dark(s.lat, s.lon, t) + 2 * dark(m[0], m[1], t)) / 4
    f = r.f
    if f < 5000: w, c = n, 700
    elif f < 8000: w, c = .25 + .75 * n, 1300
    elif f < 12500: w, c = .75 + .25 * n * (1 - n) * 4, 2300
    elif f < 18000: w, c = 1 - .85 * n, 3400
    elif f < 25000: w, c = 1 - .95 * n, 4500
    else: w, c = 1 - .8 * n, 300 if d < 900 else 4000
    v = 10 * w * math.exp(-(math.log(d / c) / 1.0) ** 2 / 2) + s.snr / 14.0
    if d < 60: v += 8
    t = air.TARGET.get(r.target)
    if t: v += 2.2 * math.exp(-(dist(s.lat, s.lon, t[1], t[2]) / 2400.0) ** 2)
    if 'H' in r.src: v += 1.2
    if learn and now - s.cent < 900:
        k = s.cen.get(r)
        v += 7 + k / 10.0 if k else -7
    return v

# could this wave get from there to here, now? 0 no, 10 surely
LIKELY = .5
def reach(s, r, now):
    lat, lon = source(r)
    d = max(30.0, dist(lat, lon, s.lat, s.lon))
    m = mid(lat, lon, s.lat, s.lon)
    t = time.time()
    n = (dark(lat, lon, t) + dark(s.lat, s.lon, t) + 2 * dark(m[0], m[1], t)) / 4
    f = r.f
    if f < 5000: w, c = n, 700
    elif f < 8000: w, c = .25 + .75 * n, 1300
    elif f < 12500: w, c = .75 + .25 * n * (1 - n) * 4, 2300
    elif f < 18000: w, c = 1 - .85 * n, 3400
    elif f < 25000: w, c = 1 - .95 * n, 4500
    else: w, c = 1 - .8 * n, 300 if d < 900 else 4000
    v = 10 * max(.12, w) * math.exp(-math.log(d / c) ** 2 / 2)
    return max(v, 4.0) if d < 200 else v
# somebody else on the same frequency, who would be louder here
def rival(s, r, now):
    best = 0.0
    for x in AIR.onair():
        if x is not r and abs(x.f - r.f) < 1.6 and x.name[:6] != r.name[:6]: best = max(best, reach(s, x, now))
    return best
# who is this, and are we sure? 2 heard, 1 perhaps, 0 nobody we can name
def identify(rx, v):
    f, now, t = rx.f, clock(), HUNT.target
    if t and abs(t.f - f) > 3 and now - HUNT.since > 1.5: t = HUNT.target = None
    s = rx.site
    live = rx.state == LIVE and s is not None
    # the one that was asked for, even if others share its frequency
    if t and abs(t.f - f) < 1.6:
        if not live or v < 11: return t, 1
        q = reach(s, t, now)
        if HUNT.duel[:2] != (s, t): HUNT.duel = (s, t, rival(s, t, now))
        return t, 2 if q >= LIKELY * .5 and q >= HUNT.duel[2] * .6 else 1
    if not s: return None, 0
    best, bk, br = None, -1, 0
    for r in AIR.onair():
        d = abs(r.f - f)
        if d > 1.6: continue
        q = reach(s, r, now)
        if q < LIKELY: continue
        k = q * (1.2 - d * .6) * (.3 if r.kind == 2 else 1) + (2 if s.cen.get(r) else 0) + len(r.src) * .2
        if k > bk: best, bk = r, k
    if not best or not live or v < 6: return None, 0
    return best, 2 if v >= 11 else 1

WORLD = ((48, 8), (60, 18), (40, -90), (45, -120), (36, 138), (24, 120), (14, 100), (20, 78), (-38, 175), (-33, 147), (-28, -60), (0, 37), (33, -5), (20, -156), (62, -20), (27, 85))
class Hunter:
    def __init__(self):
        self.gen, self.cont, self.sub, self.way, self.busy = 0, None, None, 1, False
        self.target, self.since, self.duel = None, 0, (None, None, 0)
        self.stay, self.here, self.spot, self.been = 0, 0, None, []
    # a different place: whatever was being looked for in the old one is over
    def scope(self, a, b):
        if (a, b) == (self.cont, self.sub): return
        self.cont, self.sub = a, b
        self.gen += 1
        self.busy = False
    def hunt(self, r, why='hunt'):
        self.gen += 1
        threading.Thread(target=self.run, args=(self.gen, r, why), daemon=True).start()
    def set(self, r):
        rx = rxs[0]
        m = mode(r)
        f = r.f - .8 if m == 'cw' else r.f
        self.target, self.since = r, clock()
        rx.f, rx.mod = f, 'usb' if m in ('cw', 'usb') else m
        rx.lo, rx.hi = (-4300, 4300) if m == 'am' else (-2800, -200) if m == 'lsb' else (200, 2800)
        rx.snrs = []
        lua('/da/set', float(f), m)
        tell(r, r.f, 0.0, 1)
    def measure(self, g, r, t=1.5):
        t0, rx = clock(), rxs[0]
        best = 0
        while clock() - t0 < t and g == self.gen:
            time.sleep(.1)
            v = [x[2] for x in getattr(rx, 'snrs', []) if x[0] > t0 and abs(x[1] - rx.f) < .5]
            if len(v) >= 3: return sum(v[-3:]) / 3.0
            if v: best = max(v)
        return best
    def run(self, g, r, why):
        self.busy = True
        try: self.chase(g, r, why)
        finally:
            if g == self.gen: self.busy = False
    def chase(self, g, r, why):
        rx, now = rxs[0], clock()
        self.set(r)
        if not NET.ok: return lua('/da/say', 'NO INTERNET', 'WAITING FOR IT TO COME BACK')
        tried = []
        # where we already are comes first, if it has a chance
        # (but it has no right to keep us for ever, nor to pass one station for another)
        if rx.site is not self.spot: self.spot, self.here = rx.site, 0
        self.here += 1
        rest = not self.stay or self.here <= self.stay
        if rx.state == LIVE and rx.site and rest and rival(rx.site, r, now) <= reach(rx.site, r, now):
            c = rx.site.cen.get(r) if now - rx.site.cent < 900 else None
            if c or promise(rx.site, r, now) > 5.5:
                v = self.measure(g, r)
                if g != self.gen: return
                tried.append((v, rx.site))
                if v >= 12: return self.done(r, v)
        avoid = set((q.site.host, q.site.port) for q in rxs[1:] if q.site)
        # the best ears for this station, where nobody covers it; and not always the same
        same = [x for x in AIR.onair() if x is not r and abs(x.f - r.f) < 1.6 and x.name[:6] != r.name[:6]]
        def worth(s):
            v = promise(s, r, now) + (random.random() * 1.2 if self.stay else 0) - (2.5 if self.stay and s.name in self.been else 0)
            if same: v -= 1.5 * max(0.0, max(reach(s, x, now) for x in same) - .7 * reach(s, r, now))
            return v
        C = sorted((s for s in sites if s.bad < now and (s.host, s.port) not in avoid), key=lambda s: -worth(s))
        n = 0
        for s in C[:40]:
            if any(dist(s.lat, s.lon, q.lat, q.lon) < 350 for _v, q in tried): continue
            n += 1
            if n > 3 or g != self.gen: break
            lua('/da/try', s.name, n)
            rx.go(s.lat, s.lon, s)
            t0 = clock()
            while clock() - t0 < 6 and g == self.gen and not (rx.state == LIVE and rx.site is s):
                if rx.state == FAIL or rx.site not in (s, None) and clock() - t0 > 1: break
                time.sleep(.1)
            if g != self.gen: return
            if not NET.ok: return lua('/da/found', '', 0.0)
            if not (rx.state == LIVE and rx.site is s):
                tried.append((0, s)); continue
            v = self.measure(g, r, 4.0)
            if g != self.gen: return
            tried.append((v, s))
            if v >= 12: return self.done(r, v)
        if not tried or g != self.gen: return
        v, s = max(tried, key=lambda x: x[0])
        # this one does not arrive today. does anybody else from there?
        if v < 11 and why == 'place' and rx.state == LIVE and self.listen_around(g):
            L = self.arriving(True)
            if L and g == self.gen:
                self.set(L[0][1])
                return self.done(L[0][1], L[0][0])
            if g != self.gen: return
        if rx.site is not s and v > 0:
            rx.go(s.lat, s.lon, s)
        self.done(r, v)
    def done(self, r, v):
        s = rxs[0].site
        if s and s.name not in self.been[-1:]: self.been = (self.been + [s.name])[-6:]
        r.snr = v
        r.heard = 1 if v >= 11 else -1
        lua('/da/found', r.name, float(v))
    # step by step through what is on the air, here or everywhere
    def next(self, f, way, waited=False, hops=0):
        self.way = way
        if not waited and not hops: self.gen += 1
        if not NET.ok: return lua('/da/say', 'NO INTERNET', 'WAITING FOR IT TO COME BACK')
        rx = rxs[0]
        s = rx.site
        now = clock()
        L = AIR.stations(self.cont, self.sub) if self.cont else AIR.onair()
        fresh = s and now - s.cent < 900
        # in the whole world the antenna travels too, after some stations
        if s is not self.spot: self.spot, self.here = s, 0
        tired = not self.cont and self.stay and self.here >= self.stay and not waited
        if fresh and not tired:
            A = [(r.f, r) for r in L if s.cen.get(r, 0) > 11 and r.kind != 2]
            if not self.cont: A += [(q, None) for q in s.anon]
            A.sort(key=lambda x: x[0] * way)
            B = [x for x in A if (x[0] - f) * way > 2.5]
            # somewhere new, and nothing further along: go round
            if self.stay and not B and (waited or hops): B = [x for x in A if abs(x[0] - f) > 2.5]
            if B:
                q, r = B[0]
                self.here += 1 if self.stay else 0
                self.busy = False
                if r: self.gen += 1; self.set(r)
                else: self.gen += 1; self.target = None; lua('/da/set', float(round(q)) if abs(q - round(q)) < .3 else float(q), '')
                return
        if not L: return lua('/da/say', 'NOTHING ON AIR', '')
        # we have just arrived: listen around before saying there is nothing
        if not fresh and rx.state == LIVE and not waited and not tired:
            rx.census = True
            lua('/da/say', 'LISTENING AROUND', s.name if s else '')
            g, t0 = self.gen, clock()
            self.busy = False
            while clock() - t0 < 11 and g == self.gen and not (rx.site and now - rx.site.cent < 900 and rx.site.cent > 0):
                if rx.state == FAIL: break
                time.sleep(.2)
            if g == self.gen: return self.next(f, way, True, hops)
            return
        if self.cont:
            B = sorted((r for r in L if (r.f - f) * way > 2.5 and r.heard >= 0), key=lambda r: r.f * way)
            if not B: B = sorted((r for r in L if r.heard >= 0), key=lambda r: r.f * way) or sorted(L, key=lambda r: r.f * way)
            # alone on the air, and already heard: stay
            if B[0] is self.target and abs(f - B[0].f) < 2.5 and rx.state == LIVE and rx.snr(rx.f) >= 11:
                return lua('/da/say', 'NOBODY ELSE ON AIR', 'THIS IS THE ONLY ONE HERE NOW')
            return self.hunt(B[0])
        # this place has told us everything: somewhere else
        far = [q for q in sites if q.bad < now and (not s or dist(q.lat, q.lon, s.lat, s.lon) > 2500)]
        if far:
            q = max(random.sample(far, min(6, len(far))), key=lambda q: q.snr)
            if self.stay:
                # travelling: fair to the whole world, not only to where the receivers are many
                la, lo = random.choice(WORLD)
                far = [q for q in far if q.snr > 12 and q.name not in self.been] or far
                q = min(random.sample(far, min(60, len(far))), key=lambda q: dist(la, lo, q.lat, q.lon))
                self.been = (self.been + [q.name])[-6:]
            # travelling, we go on along the dial; if it had ended, from the beginning
            f = f if tired or hops and self.stay else 2300.0 if way > 0 else 22000.0
            self.target, g = None, self.gen
            lua('/da/say', 'MOVING ON', q.name)
            rx.go(q.lat, q.lon, q)
            if not self.stay or not tired and not hops: lua('/da/wrap', f)
            if hops > 2: return lua('/da/found', '', 0.0)
            lua('/da/try', q.name, hops + 1)
            t0 = clock()
            while clock() - t0 < 7 and g == self.gen and not (rx.state == LIVE and rx.site is q):
                if rx.state == FAIL: break
                time.sleep(.1)
            if g == self.gen: self.next(f, way, False, hops + 1)
    # what is really arriving where we are, strongest first
    def arriving(self, scoped=False, least=13):
        s = rxs[0].site
        if not s or clock() - s.cent > 900: return []
        L = AIR.stations(self.cont, self.sub) if scoped else AIR.onair()
        L = [(s.cen.get(r, 0), r) for r in L]
        L = [x for x in L if x[0] >= least and (x[1].radio() or scoped and x[1].kind != 2)]
        return sorted(L, key=lambda x: -x[0])
    def listen_around(self, g, t=11):
        rx = rxs[0]
        if not rx.site or rx.state != LIVE: return False
        if clock() - rx.site.cent < 600: return True
        rx.census = True
        self.busy = False
        t0 = clock()
        while clock() - t0 < t and g == self.gen:
            if rx.site and clock() - rx.site.cent < 600: return g == self.gen
            time.sleep(.2)
        return False
    # somewhere, somebody is speaking: land anywhere, listen, choose one who can be heard
    def surprise(self):
        if not NET.ok: return lua('/da/say', 'NO INTERNET', 'WAITING FOR IT TO COME BACK')
        self.gen += 1
        g = self.gen
        rx = rxs[0]
        self.busy, self.target = True, None
        S = [q for q in sites if q.bad < clock() and q.snr > 12 and not (self.stay and q.name in self.been) and (not rx.site or dist(q.lat, q.lon, rx.site.lat, rx.site.lon) > 1800)]
        for n in range(4):
            if not S or g != self.gen: break
            # fair to the whole world, not only to where the receivers are many
            la, lo = random.choice(WORLD)
            q = min(random.sample(S, min(60, len(S))), key=lambda q: dist(la, lo, q.lat, q.lon))
            S.remove(q)
            lua('/da/try', q.name, n + 1)
            rx.go(q.lat, q.lon, q)
            t0 = clock()
            while clock() - t0 < 5 and g == self.gen and not (rx.state == LIVE and rx.site is q):
                if rx.state == FAIL: break
                time.sleep(.1)
            if not NET.ok: break
            if not (rx.state == LIVE and rx.site is q): continue
            if not self.listen_around(g): continue
            L = self.arriving(least=20)
            if not L: continue
            # one voice for each language, then chance
            by = {}
            for v, r in L: by.setdefault(r.lang, (v, r))
            v, r = random.choice(list(by.values()))
            self.set(r)
            return self.done(r, v)
        if g == self.gen: self.busy = False; lua('/da/found', '', 0.0)
    # a second ear: something real, somewhere else, that has good chances
    def wander(self, i):
        now = clock()
        L = [r for r in random.sample(AIR.onair(), min(50, len(AIR.onair()))) if r.where() and (r.radio() or r.kind in (1, 9))]
        best = None
        for r in L[:12]:
            for s in random.sample(sites, min(25, len(sites))):
                if s.bad > now: continue
                v = promise(s, r, now)
                if not best or v > best[0]: best = (v, r, s)
        if best:
            _v, r, s = best
            rx = rxs[i]
            m = mode(r)
            rx.f, rx.mod = r.f, 'usb' if m == 'cw' else m
            rx.lo, rx.hi = (-4300, 4300) if m == 'am' else (200, 2800)
            rx.go(s.lat, s.lon, s)
            lua('/da/wander', i, float(r.f), r.name, m)

def mode(r):
    if r.kind in (3, 5, 6): return 'usb'
    if r.kind == 8 or r.lang == 'TELETYPE': return 'usb'
    if r.kind == 7: return 'cw'
    if r.kind == 1 and r.f in (4625.0, 5448.0, 3756.0, 5367.0, 3363.5): return 'usb'
    if r.kind == 9 and r.f in (27555.0, 6925.0): return 'usb'
    if r.kind == 4 and r.lang == 'MORSE': return 'cw'
    if r.kind == -1 and not air.broadcast(r.f) and r.src == 'E' and 'SOUND OF HOPE' not in r.name: return 'usb'
    if r.kind == 1 and r.name[:3] in ('E11', 'S11', 'M01', 'E07', 'S06', 'E06', 'G06'): return 'usb'
    return 'am'

def tell(r, f=0.0, snr=0.0, sure=0):
    if not r: return lua('/da/id', float(f), '', '', '', '', '', 999.0, 999.0, float(snr), -2, '', 0)
    c = air.COUNTRY.get(r.itu)
    t = air.TARGET.get(r.target)
    tg = t[0] if t else (air.COUNTRY[r.target][0] if r.target in air.COUNTRY else '')
    lua('/da/id', float(r.f), r.name, r.lang, c[0] if c else '', tg, r.site, float(r.lat if r.where() else 999), float(r.lon if r.where() else 999), float(snr), r.kind, r.src, sure)

AIR = air.Air()
HUNT = Hunter()
def almanac():
    p = os.path.join(DATA, 'air.tsv')
    AIR.use(air.load(p if os.path.exists(p) else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'air.tsv')))
    lua('/da/air', len(AIR.rows), len(AIR.onair()), time.strftime('%d %b').upper() if not os.path.exists(p) else time.strftime('%d %b', time.gmtime(os.path.getmtime(p))).upper())
    while running:
        try:
            p, new = air.refresh(DATA, lambda n: print('registers', n, flush=True))
            if new and p:
                AIR.use(air.load(p))
                for s in sites: s.cent = 0      # what was counted belonged to the old timetable
            if p: lua('/da/air', len(AIR.rows), len(AIR.onair()), time.strftime('%d %b', time.gmtime(os.path.getmtime(p))).upper())
        except Exception as e: print('almanac', repr(e), flush=True)
        t = clock()
        while running and clock() - t < 3600: time.sleep(1)

# the atlas: continents, countries, stations
HOPE = {}
def hope(r):
    h = HOPE.get(r)
    now = clock()
    if h and now - h[1] < 900: return h[0]
    S = sites[::max(1, len(sites) // 45)]
    if r.where():
        S = S + sorted(sites, key=lambda q: (q.lat - r.lat) ** 2 + (q.lon - r.lon) ** 2)[:6]
    v = max([promise(q, r, now, False) for q in S] or [0])
    HOPE[r] = (v, now)
    return v
def listing(cont, sub):
    L = []
    if not cont: L = [(k, {'SECRET': 'SECRET', 'NORTH AMERICA': 'N. AMERICA', 'SOUTH AMERICA': 'S. AMERICA'}.get(k, k), '', n, 999.0, 999.0, 0.0) for k, n in AIR.tree()]
    elif not sub: L = [(k, nm, '', n, float(la), float(lo), 0.0) for k, nm, n, la, lo in AIR.countries(cont)]
    else:
        s = rxs[0].site
        R = AIR.stations(cont, sub)
        ix = {id(r): i for i, r in enumerate(AIR.rows)}
        q = lambda r: (s.cen.get(r, 0) if s else 0) or (r.snr or 0 if r.heard > 0 else 0)
        R.sort(key=lambda r: (-(q(r) > 11), not r.radio() and r.kind < 1, r.heard < 0, r.kind == 2, -(q(r) if q(r) > 11 else hope(r))))
        for r in R[:90]:
            la, lo = (r.lat, r.lon) if r.where() else (999.0, 999.0)
            L.append((str(ix.get(id(r), -1)), r.name, r.lang, int(r.f), float(la), float(lo), float(q(r))))
    key = '%s/%s' % (cont or '', sub or '')
    lua('/da/lb', key, len(L))
    for i, x in enumerate(L):
        lua('/da/li', key, i + 1, x[0], x[1], x[2], x[3], x[4], x[5], x[6])
        if i % 12 == 11: time.sleep(.004)
    lua('/da/le', key, len(L))

rxs = [Rx(i) for i in range(3)]

# the last ten seconds exactly as the antenna sent them, before anything of ours
def raw(name):
    try:
        r = rxs[0]
        a = array.array('h')
        for p in list(r.tape)[-234:]: a.frombytes(p[:len(p) // 2 * 2])
        if r.big != (sys.byteorder == 'big'): a.byteswap()
        w = wave.open(os.path.join(DATA, name), 'wb')
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(r.sr))
        w.writeframes(a.tobytes())
        w.close()
        print(time.strftime('%H:%M:%S'), 'kept', name, r.site.name if r.site else '-', r.f, r.mod, flush=True)
    except Exception as e: print('raw', repr(e), flush=True)
# one line of diary now and then
def diary(note):
    r = rxs[0]
    print(time.strftime('%H:%M:%S'), r.site.name if r.site else '-', 'f %.1f %s' % (r.f, r.mod), 'state', r.state, 'packets', r.packets, 'latest by %d ms' % (r.late * 1000), 'gain %.2f' % r.gain, '|', note, flush=True)
    r.packets, r.late = 0, 0.0

# a message that has never been sent before
def make(n, what):
    try:
        path, dur, title, where, lines = babel.make(DATA, n, what)
        lua('/da/made', n, path, float(dur), title, where, '\n'.join('%.2f|%.2f|%d|%s' % l for l in lines))
    except Exception as e: print('babel', repr(e), flush=True)

def report(r):
    s = r.site
    lua('/da/rx', r.n, r.state, s.name if s else '', float(s.lat if s else 0), float(s.lon if s else 0), float(r.sm), float(clock() - r.born if r.state == LIVE else 0))

def status():
    held, heldt = None, 0
    while running:
      try:
        for r in rxs: report(r)
        r = rxs[0]
        v = [x[2] for x in getattr(r, 'snrs', [])[-3:]]
        v = sum(v) / len(v) if v else 0
        try: who, sure = identify(r, v)
        except Exception as e: who, sure = None, 0; print('identify', repr(e), flush=True)
        # waves fade: a station heard a moment ago, from here, is still that station
        k = (who and who.name, round(r.f), r.site)
        if sure == 2: held, heldt = k, clock()
        elif who and k == held and r.state == LIVE and (v >= 6 or clock() - heldt < 8): sure = 2
        tell(who, r.f, v, sure)
      except Exception as e: print('status', repr(e), flush=True)
      time.sleep(.4)

def main():
    global alive, running, ZOOM
    srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    # a bridge that is leaving needs a moment; one that stays will do the work
    for n in range(30):
        try: srv.bind(('127.0.0.1', PORT)); break
        except OSError: time.sleep(.3)
    else: sys.exit(0)
    srv.settimeout(1)
    threading.Thread(target=directory, daemon=True).start()
    threading.Thread(target=almanac, daemon=True).start()
    threading.Thread(target=status, daemon=True).start()
    threading.Thread(target=NET.watch, daemon=True).start()
    lua('/da/hello', PORT)
    while running:
        try: d = srv.recvfrom(65536)[0]
        except socket.timeout: d = None
        # nobody is asking any more: leave
        if clock() - alive > 60: print('nobody is asking, leaving', flush=True); break
        if not d: continue
        try:
            p, a = parse(d)
            alive = clock()
            if p == '/ring':
                r = rxs[int(a[0])]
                r.buf, r.bus, r.sc = int(a[1]), int(a[2]), ('127.0.0.1', int(a[3]))
            elif p == '/go': rxs[int(a[0])].go(float(a[1]), float(a[2]))
            elif p == '/off': rxs[int(a[0])].off()
            elif p == '/tune':
                r = rxs[int(a[0])]
                r.mod, r.lo, r.hi, r.f = str(a[2]), int(a[3]), int(a[4]), float(a[1])
            elif p == '/seek':
                f = rxs[0].seek(1 if a[0] > 0 else -1, float(a[1]))
                lua('/da/seek', float(f or 0), float(a[0]))
            elif p == '/zoom': ZOOM = int(a[0])
            elif p == '/list': threading.Thread(target=listing, args=(str(a[0]) or None, str(a[1]) or None), daemon=True).start()
            elif p == '/scope': HUNT.scope(str(a[0]) or None, str(a[1]) or None)
            elif p == '/hunt':
                i = int(a[0])
                if 0 <= i < len(AIR.rows): HUNT.hunt(AIR.rows[i], 'place' if len(a) > 1 and a[1] > 0 else 'hunt')
            elif p == '/next': threading.Thread(target=HUNT.next, args=(float(a[0]), 1 if a[1] > 0 else -1), daemon=True).start()
            elif p == '/stop': HUNT.gen += 1; HUNT.busy = False
            elif p == '/wander': threading.Thread(target=HUNT.wander, args=(int(a[0]),), daemon=True).start()
            elif p == '/raw': threading.Thread(target=raw, args=(os.path.basename(str(a[0])),), daemon=True).start()
            elif p == '/note': diary(str(a[0]))
            elif p == '/stay': HUNT.stay = int(a[0])
            elif p == '/surprise': threading.Thread(target=HUNT.surprise, daemon=True).start()
            elif p == '/census': rxs[0].census = True
            elif p == '/make': threading.Thread(target=make, args=(int(a[0]), str(a[1])), daemon=True).start()
            elif p == '/quit': break
        except Exception: pass
    running = False
    time.sleep(.3)

if __name__ == '__main__': main()
