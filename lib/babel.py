# BABEL
# composes messages that nobody has ever sent: fragments in forty languages,
# put together by chance, with the breath, keys and squelch of a radio.
# also crossed lines, where conversations that have nothing to do with each
# other meet on the same frequency, and endless numbers stations.

import array, json, math, os, random, wave
try: import audioop
except ImportError: audioop = None
HERE = os.path.dirname(os.path.abspath(__file__))
SR = 12000
IDX = None
R = random.Random()
TABLE = array.array('h', [int(math.copysign((256 ** abs(i / 127.5 - 1) - 1) / 255, i / 127.5 - 1) * 32000) for i in range(256)])

def index():
    global IDX
    if IDX is None:
        with open(os.path.join(HERE, 'babel', 'index.json'), encoding='utf8') as f: IDX = json.load(f)
    return IDX

def piece(code, k, n):
    p = index()['packs'][code]
    a, l = p['i'][k][n]
    with open(os.path.join(HERE, 'babel', code + '.ul'), 'rb') as f:
        f.seek(a)
        d = f.read(l)
    return array.array('h', [TABLE[c] for c in d])

NOISE = None
def noise(t, v):
    global NOISE
    if NOISE is None:
        x, NOISE = 0.0, array.array('h')
        for i in range(SR):
            w = R.uniform(-1, 1)
            x += (w - x) * .45
            NOISE.append(int((w - x) * 14000))
    n = int(t * SR)
    i = R.randrange(SR)
    z = (NOISE[i:] + NOISE * (n // SR + 2))[:n]
    return gain(z, v)
def gain(a, g):
    if audioop: return array.array('h', audioop.mul(a.tobytes(), 2, g))
    return array.array('h', [max(-32767, min(32767, int(x * g))) for x in a])
def speed(a, r):
    n = int(len(a) / r) - 1
    if audioop:
        return array.array('h', audioop.ratecv(a.tobytes(), 2, 1, int(SR * r), SR, None)[0])
    return array.array('h', [a[int(i * r)] for i in range(max(0, n))])
def sil(t): return array.array('h', bytes(2 * int(t * SR)))
def tone(f, t, v=.16):
    n = int(t * SR)
    return array.array('h', [int(32000 * v * min(1, i / 60., (n - i) / 60.) * math.sin(6.2832 * f * i / SR)) for i in range(n)])
def bell(f, t, v=.2):
    n = int(t * SR)
    return array.array('h', [int(32000 * v * math.exp(-4.5 * i / SR) * min(1, i / 30.) * (math.sin(6.2832 * f * i / SR) + .4 * math.sin(6.2832 * f * 2.76 * i / SR) * math.exp(-9. * i / SR))) for i in range(n)])
def squelch():
    a = noise(.15, .8)
    n = len(a)
    return array.array('h', [int(x * (1 - i / n) ** 2) for i, x in enumerate(a)])

class Tape:
    def __init__(self): self.a, self.lines = array.array('h'), []
    def t(self): return len(self.a) / float(SR)
    def put(self, x): self.a += x
    def say(self, x, who, text):
        t = self.t()
        self.a += x
        self.lines.append((round(t, 2), round(len(x) / float(SR), 2), who, text.upper()))

TUNES = [[0, 3, 7, 12], [0, 4, 7, 11, 7], [0, 2, 3, 7, 8], [0, 5, 7, 12, 10], [0, 1, 5, 7], [0, 7, 3, 10, 5], [12, 7, 4, 0], [0, 4, 5, 9, 12, 9]]
def jingle(T):
    tune, base, d = R.choice(TUNES), 300 * 2 ** R.random(), .22 + .2 * R.random()
    for rep in range(R.choice((1, 2, 2))):
        for n in tune: T.put(bell(base * 2 ** (n / 12.), d if n is not tune[-1] else d * 2.6))

def pack(langs=None):
    P = index()['packs']
    K = [k for k in P if not langs or P[k]['lang'] in langs]
    return R.choice(K or list(P))

# personal messages: the aunt, the cat, the lighthouse keeper
def messages(T):
    c = pack()
    P = index()
    S, Pr, Q, A, X = P['en']
    if R.random() < .6: jingle(T); T.put(sil(.4))
    T.say(piece(c, 4, 0), 1, X[0])
    T.put(sil(.7))
    for k in range(R.choice((2, 3, 3, 4))):
        s, p = R.randrange(8), R.randrange(9)
        for rep in range(2 if R.random() < .45 else 1):
            if rep: T.say(piece(c, 4, 1), 1, X[1]); T.put(sil(.15))
            T.say(piece(c, 0, s), 1, S[s] + ' ' + Pr[p]); T.put(sil(.05))
            T.put(piece(c, 1, p)); T.put(sil(.45))
        T.put(sil(.5))
    T.say(piece(c, 4, 2), 1, X[2])
    return 'PERSONAL MESSAGES', P['packs'][c]['lang']

# two people who should not be talking, sometimes in two languages
def dialogue(T):
    P = index()
    S, Pr, Q, A, X = P['en']
    c = pack()
    d = pack() if R.random() < .45 else c
    rp = 1.0 if d != c or P['packs'][c]['two'] else .84
    style = R.choice(('cb', 'ham', 'near'))
    for n in range(R.choice((2, 3, 3, 4))):
        q, a = R.randrange(5), R.randrange(5)
        x = piece(c, 2, q)
        if style == 'cb': T.put(noise(.06, .5))
        T.say(x, 1, Q[q])
        if style == 'cb': T.put(tone(R.choice((1050, 1320, 780)), .07)); T.put(squelch())
        elif style == 'ham': T.put(squelch())
        T.put(sil(.35 + R.random() * (1.6 if style == 'near' else .5)))
        if R.random() < .28:
            s, p = R.randrange(8), R.randrange(9)
            y = piece(d, 0, s) + sil(.05) + piece(d, 1, p)
            tx = S[s] + ' ' + Pr[p]
        else: y, tx = piece(d, 3, a), A[a]
        if rp != 1.0: y = speed(y, rp)
        T.say(gain(y, .75), 2, tx)
        T.put(squelch() if style != 'near' else sil(.2))
        T.put(sil(.4 + R.random() * .8))
    l1, l2 = P['packs'][c]['lang'], P['packs'][d]['lang']
    return R.choice(('STOLEN CONVERSATION', 'TWO VOICES', 'PRIVATE LINE', 'SOMEONE CALLING')), l1 if l1 == l2 else l1 + '/' + l2

def numbers(T):
    P = index()
    c = pack()
    X = P['en'][4]
    r = R.choice((1, 1, 1, 1.22, .86))
    f = (lambda x: speed(x, r)) if r != 1 else (lambda x: x)
    jingle(T); T.put(sil(.4))
    if R.random() < .5: T.say(f(piece(c, 4, 0)), 1, X[0]); T.put(sil(.5))
    n, gap = R.choice((4, 5, 5, 5)), .08 + R.random() * .25
    for g in range(R.choice((3, 4, 5))):
        d = [R.randrange(10) for _ in range(n)]
        x = array.array('h')
        for q in d: x += f(piece(c, 5, q)) + sil(gap)
        for rep in range(2 if R.random() < .4 else 1): T.say(x, 1, ' '.join(map(str, d))); T.put(sil(.5))
    if R.random() < .6: T.say(f(piece(c, 4, 2)), 1, X[2])
    return R.choice(('THE GROUPS', 'NUMBERS STATION', 'THE COUNTER', 'SHE READS', 'FIVE FIGURES')), P['packs'][c]['lang']

# everyone answers someone else
def crossed(T, base):
    import re
    L, cur = [], None
    with open(os.path.join(base, 'scene.lua'), encoding='utf8') as f:
        for l in f:
            m = re.match(r'  \{ id = "(\w+)"', l)
            if m: cur = m.group(1); continue
            m = re.match(r'    \{ ([\d.]+), ([\d.]+), (\d), "(.*)" \}', l)
            if m and cur and not cur.startswith('numeri'): L.append((cur, float(m.group(1)), float(m.group(2)), m.group(4)))
    for k in range(R.choice((4, 5, 6, 7))):
        i, a, d, tx = R.choice(L)
        w = wave.open(os.path.join(base, 'voci', i + '.wav'))
        w.setpos(int(a * SR))
        x = array.array('h', w.readframes(min(int((d + .1) * SR), w.getnframes() - int(a * SR))))
        w.close()
        if R.random() < .2: x = speed(x, R.choice((.8, 1.15)))
        T.say(x, 1 + k % 2, tx)
        T.put(squelch()); T.put(sil(.2 + R.random() * .9))
    return 'CROSSED LINES', ''

# someone learning to speak by listening to us
def learner(T):
    P = index()
    S, Pr, Q, A, X = P['en']
    for k in range(R.choice((3, 4, 5))):
        c = pack()
        b = R.choice((2, 3))
        n = R.randrange(5)
        x = speed(piece(c, b, n), R.choice((.62, .7, .78, 1.35)))
        if R.random() < .5: x.reverse()
        m = R.choice((31, 47, 73, 110))
        x = array.array('h', [int(v * (.55 + .45 * math.sin(6.2832 * m * i / SR))) for i, v in enumerate(x)])
        T.say(x, 1, (Q if b == 2 else A)[n])
        T.put(sil(.15)); T.put(tone(R.choice((180, 240, 310, 420)), .1 + .3 * R.random(), .1)); T.put(sil(.3 + R.random()))
    return R.choice(('IT IS LEARNING', 'ALMOST HUMAN', 'THE IMITATOR')), 'UNKNOWN'

def make(data, n, what=''):
    T = Tape()
    T.put(sil(.2))
    k = what or R.choices(('messages', 'dialogue', 'numbers', 'crossed', 'learner'), (32, 30, 16, 13, 9))[0]
    if k == 'crossed': title, where = crossed(T, HERE)
    else: title, where = {'messages': messages, 'dialogue': dialogue, 'numbers': numbers, 'learner': learner}[k](T)
    T.put(sil(.4))
    p = os.path.join(data, 'live%d.wav' % n)
    w = wave.open(p + '.tmp', 'wb')
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(T.a.tobytes())
    w.close()
    os.replace(p + '.tmp', p)      # whoever is still reading the old one keeps it
    story = {'numbers': 'NUMBERS', 'learner': 'THE OTHERS'}.get(k, 'SECRETS')
    return p, T.t(), title, where + '|' + story, T.lines

if __name__ == '__main__':
    import sys, time
    for k in ('messages', 'dialogue', 'numbers', 'crossed', 'learner'):
        t = time.time()
        r = make('/tmp/', 9, k)
        print(round(time.time() - t, 2), 's', r[0], round(r[1], 1), r[2], r[3], r[4][:4])
