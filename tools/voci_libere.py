#!/usr/bin/env python3
# the free voice pack: the same stories and the same fragments, spoken by
# eSpeak NG (https://github.com/espeak-ng/espeak-ng) instead of system voices.
# usage: voci_libere.py <lib dir to write into> [work dir]
# writes <lib>/voci/*.wav, <lib>/scene.lua, <lib>/babel/*
import os, re, subprocess, sys, hashlib, wave
H = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.abspath(sys.argv[1]); WORK = sys.argv[2] if len(sys.argv) > 2 else '/tmp/voci_libere'
os.makedirs(LIB, exist_ok=True); os.makedirs(WORK, exist_ok=True)
CODE = {'it': 'it', 'fr': 'fr-fr', 'de': 'de', 'zh': 'cmn', 'es': 'es', 'en': 'en-gb', 'pt': 'pt-br', 'ja': 'ja', 'ko': 'ko'}
# character: variant, pitch 0-99, words per minute
KIND = {'Reed': ('m3', 38, 150), 'Rocko': ('m7', 26, 165), 'Grandpa': ('grandpa', 30, 135), 'Eddy': ('m1', 48, 150), 'Flo': ('f4', 62, 155), 'Grandma': ('grandma', 50, 130), 'Sandy': ('f5', 55, 150)}
ONE = {'Daniel': ('en-gb', 'm4', 40, 150), 'Moira': ('en-gb-scotland', 'f3', 50, 140), 'Samantha': ('en-us', 'f2', 52, 165), 'Fred': ('en-us', 'm7', 22, 165), 'Karen': ('en-gb-x-rp', 'f1', 50, 150), 'Tessa': ('en-029', 'f3', 45, 145),
 'Rishi': ('en-gb-x-gbclan', 'm2', 50, 160), 'Tara': ('en-gb-x-gbcwmd', 'f4', 55, 160), 'Thomas': ('fr-fr', 'm2', 40, 150), 'Alice': ('it', 'f2', 56, 150), 'Milena': ('ru', 'f1', 48, 145), 'Anna': ('de', 'f2', 55, 140), 'Luciana': ('pt-br', 'f3', 52, 150),
 'Joana': ('pt', 'f2', 50, 150), 'Paulina': ('es-419', 'f3', 52, 150), 'Majed': ('ar', 'm3', 40, 140), 'Kyoko': ('ja', 'f4', 58, 140), 'Tingting': ('cmn', 'f2', 58, 140), 'Meijia': ('cmn', 'f4', 66, 145), 'Sinji': ('yue', 'f3', 56, 140), 'Yuna': ('ko', 'f2', 56, 140),
 'Zarvox': ('en-gb', 'robosoft3', 20, 135), 'Trinoids': ('en-gb', 'robosoft7', 70, 150), 'Whisper': ('en-gb', 'whisper', 30, 130)}
KEEP = set('it fr de zh es en pt ja ko'.split())
LANGS = {'ca': 'ca', 'nl': 'nl', 'sv': 'sv', 'nb': 'nb', 'da': 'da', 'fi': 'fi', 'ru': 'ru', 'uk': 'uk', 'pl': 'pl', 'cs': 'cs', 'sk': 'sk', 'hr': 'hr', 'sl': 'sl', 'hu': 'hu', 'ro': 'ro', 'bg': 'bg', 'el': 'el', 'tr': 'tr', 'ar': 'ar', 'hi': 'hi', 'bn': 'bn', 'ta': 'ta', 'vi': 'vi', 'id': 'id', 'ms': 'ms', 'yue': 'yue',
 # no voice of their own: read by swahili, the nearest there is
 'sw': 'sw', 'ha': 'sw', 'yo': 'sw', 'zu': 'sw'}
# these it cannot pronounce well enough to be understood
SKIP = ('he', 'th')
# it does not read kanji: the same sentences, in kana
KANA = dict(zip('''船長は;猫は;兄は;灯台守は;大臣は;子供は;見知らぬ人は;駅で待っています。;もう牛乳を飲みません。;答えを知っています。;橋の下で眠っています。;影がありません。;明日三時に着きます。;家にいません。;海と話しています。;すべて覚えています。;もしもし。誰かいますか。;聞こえますか。;誰が話していますか。;そちらはまだ夜ですか。;私の名前を言わないで。;ここにいます。静かに話して。;彼らが聞いています。;ここには雪しかありません。;もう呼ばないで。;お知らせします。友人たちへの伝言です。;繰り返します。;放送を終わります。;私は三十年前に録音された声です。まだ誰か、聞いていますか。'''.split(';'),
 '''せんちょうわ;ねこわ;あにわ;とうだいもりわ;だいじんわ;こどもわ;みしらぬひとわ;えきで まっています。;もう ぎゅうにゅうお のみません。;こたえお しっています。;はしの したで ねむっています。;かげが ありません。;あした さんじに つきます。;いえに いません。;うみと はなしています。;すべて おぼえています。;もしもし。だれか いますか。;きこえますか。;だれが はなしていますか。;そちらわ まだ よるですか。;わたしの なまえお いわないで。;ここに います。しずかに はなして。;かれらが きいています。;ここにわ ゆきしか ありません。;もう よばないで。;おしらせします。ゆうじんたちえの でんごんです。;くりかえします。;ほうそうお おわります。;わたしわ さんじゅうねん まえに ろくおんされた こえです。まだ だれか、きいていますか。'''.split(';')))
KANA['おばさんは'] = 'おばさんわ'
def voice(name):
    if name in ONE: return ONE[name]
    if ':' in name: c, g = name.split(':'); return (LANGS[c], {'0': 'f2', '1': 'm3'}[g], {'0': 50, '1': 40}[g], 145)
    m = re.match(r'(\w+)\.(\w\w)$', name)
    if m: v = KIND[m.group(1)]; return (CODE[m.group(2)],) + v
    return (OTHER[name], 'f2', 50, 145)
OTHER = {'Zosia': 'pl', 'Mónica': 'es', 'Xander': 'nl', 'Melina': 'el', 'Yelda': 'tr', 'Zuzana': 'cs'}
BAD = []
NEW = '''
def say(voice, text, rate=None):
    lang, var, pit, spd = VOICE(voice)
    text = KANA_.get(text, text)
    spd = int((rate or 160) / 160. * spd)
    k = hashlib.md5(('%s|%s|%s|%s|%s' % (lang, var, pit, spd, text)).encode()).hexdigest()
    p = os.path.join(TMP, k + '.wav')
    if not os.path.exists(p):
        ph = subprocess.run(['espeak-ng', '-q', '-x', '-v', lang, text], capture_output=True, text=True).stdout
        if '(en)' in ph and not lang.startswith('en'): BAD.append((lang, text, ph.strip()))
        subprocess.run(['espeak-ng', '-v', '%s+%s' % (lang, var), '-p', str(pit), '-s', str(spd), '-w', p, text], check=True, timeout=60)
    w = wave.open(p); sr = w.getframerate(); a = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2') / 32768.0
    a = resample_poly(a, 160, int(round(sr * 160 / 12000.)))
    a = a / (np.abs(a).max() + 1e-9) * .8
    nz = np.nonzero(np.abs(a) > .012)[0]
    if len(nz) < 100: raise SystemExit('empty: %s %s' % (voice, text))
    return a[max(0, nz[0] - 300):nz[-1] + 900]
'''
def patched(src):
    a = src.index('def say('); b = src.index('rng = np.random')
    return src[:a] + NEW + src[b:]
env = {'__name__': 'x', '__file__': os.path.join(H, 'voci.py'), 'VOICE': voice, 'KANA_': KANA, 'BAD': BAD}
only = os.environ.get('ONLY', '')
av = sys.argv
if only != 'babel':
    sys.argv = ['x', WORK]
    s = patched(open(os.path.join(H, 'voci.py'), encoding='utf8').read())
    s, n1 = re.subn(r"^OUT = .*$", "OUT = %r" % os.path.join(LIB, 'voci'), s, flags=re.M)
    s, n2 = re.subn(r"open\(os\.path\.join\(HERE, '[^']*scene\.lua'\)", "open(%r" % os.path.join(LIB, 'scene.lua'), s)
    assert n1 == 1 and n2 == 1
    exec(compile(s, 'voci', 'exec'), dict(env))
if only != 'stories':
    sys.argv = ['x', WORK]
    b = open(os.path.join(H, 'babele.py'), encoding='utf8').read()
    b = re.sub(r"^src = .*$", "src = SRC", b, flags=re.M)
    b, n = re.subn(r"^OUTB = .*$", "OUTB = %r; os.makedirs(OUTB, exist_ok=True)" % os.path.join(LIB, 'babel'), b, flags=re.M); assert n == 1
    # voices by language, two for each
    def fix(m):
        c = m.group(1)
        return m.group(0) if c not in LANGS else '%s|%s|%s|%s:0,%s:1' % (c, m.group(2), m.group(3), c, c)
    b = re.sub(r'^([a-z]{2,3}(?:-[A-Z]{2})?)\|([A-Z]+)\|([-\d.,]+)\|(.*)$', fix, b, flags=re.M)
    b = b.replace("index, tot = {}, 0\n", "for _c in SKIP: packs.pop(_c)\nindex, tot = {}, 0\n")
    s = patched(open(os.path.join(H, 'voci.py'), encoding='utf8').read()).split('SCENES = []')[0]
    s = re.sub(r"^OUT = .*$", "OUT = %r" % os.path.join(LIB, 'voci'), s, flags=re.M)
    e = dict(env); e.update(SRC=s, SKIP=SKIP); e['__file__'] = os.path.join(H, 'babele.py')
    exec(compile(b, 'babele', 'exec'), e)
for x in BAD: print('NOT READ PROPERLY', x)
