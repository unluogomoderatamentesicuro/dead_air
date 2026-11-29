#!/usr/bin/env python3
# records the interceptions: macOS voices, then a radio destroys them a little.
# writes ../lib/voci/*.wav (12 kHz mono) and ../lib/scene.lua
import os, re, subprocess, sys, unicodedata, wave, hashlib
import numpy as np
from scipy.signal import resample_poly, butter, sosfilt, hilbert
SR = 12000
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '../lib/voci')
TMP = sys.argv[1] if len(sys.argv) > 1 else '/tmp/voci'
os.makedirs(OUT, exist_ok=True); os.makedirs(TMP, exist_ok=True)

L = {'it': 'Italiano (Italia)', 'fr': 'Francese (Francia)', 'de': 'Tedesco (Germania)', 'zh': 'Cinese (Cina continentale)', 'es': 'Spagnolo (Spagna)', 'en': 'Inglese (UK)', 'pt': 'Portoghese (Brasile)', 'ja': 'Giapponese (Giappone)', 'ko': 'Coreano (Corea del Sud)'}
def V(n): 
    m = re.match(r'(\w+)\.(\w\w)$', n)
    return '%s (%s)' % (m.group(1), L[m.group(2)]) if m else n

def say(voice, text, rate=None):
    k = hashlib.md5(('%s|%s|%s' % (voice, text, rate)).encode()).hexdigest()
    p = os.path.join(TMP, k + '.wav')
    if not os.path.exists(p):
        c = ['say', '-v', V(voice), '-o', p, '--data-format=LEI16@24000']
        if rate: c += ['-r', str(rate)]
        subprocess.run(c + [text], check=True, timeout=60)
    w = wave.open(p); a = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2') / 32768.0
    a = resample_poly(a, 1, 2)
    nz = np.nonzero(np.abs(a) > .012)[0]
    if len(nz) < 100: raise SystemExit('empty: %s %s' % (voice, text))
    return a[max(0, nz[0] - 300):nz[-1] + 900]

rng = np.random.default_rng(7)
def bp(x, lo, hi, n=2): return sosfilt(butter(n, [lo, hi], 'bandpass', fs=SR, output='sos'), x)
def norm(x, v=.22): return x * v / (np.sqrt((x ** 2).mean()) + 1e-9)
def pitch(x, r):   # faster and higher, or slower and lower
    n = int(len(x) / r); return np.interp(np.arange(n) * r, np.arange(len(x)), x)
def shiftf(x, f): return np.real(hilbert(x) * np.exp(2j * np.pi * f * np.arange(len(x)) / SR))
def invert(x, f=2900):   # speech inversion: the old scrambler
    y = bp(x, 250, 2700, 4); return bp(y * np.cos(2 * np.pi * f * np.arange(len(y)) / SR) * 2, 200, 2800, 4)
def comb(x, d, g):
    y = x.copy(); n = int(d * SR)
    for i in range(n, len(y)): y[i] += g * y[i - n]
    return y
def sil(t): return np.zeros(int(round(t * SR)))
def noise(t, v=.05): return bp(rng.standard_normal(int(round(t * SR))), 400, 2600) * v
def tone(f, t, v=.2):
    n = int(round(t * SR)); e = np.minimum(1, np.minimum(np.arange(n), np.arange(n)[::-1]) / 60); return np.sin(2 * np.pi * f * np.arange(n) / SR) * v * e
def squelch(): n = int(.16 * SR); return bp(rng.standard_normal(n), 500, 3200) * .3 * np.exp(-np.arange(n) / (n * .35)) 
def key(): return np.concatenate([sil(.02), rng.standard_normal(40) * .25, sil(.05)])
def roger(k): return np.concatenate([tone([1050, 780, 1320][k % 3], .07, .16), tone([1400, 1040, 990][k % 3], .09, .16)])

def music(notes, beat, kind):
    tot = sum(d for _, d in notes) * beat + 1.2
    y = np.zeros(int(tot * SR)); t = 0
    for n, d in notes:
        if n is not None:
            f = 440 * 2 ** ((n - 69) / 12); m = int((d * beat + .9) * SR); x = np.arange(m) / SR
            if kind == 'box': s = (np.sin(2 * np.pi * f * x) + .35 * np.sin(2 * np.pi * f * 2.76 * x) * np.exp(-x * 9) + .18 * np.sin(2 * np.pi * f * 5.4 * x) * np.exp(-x * 16)) * np.exp(-x * 4.2)
            elif kind == 'organ': s = sum(np.sin(2 * np.pi * f * h * x * (1 + .0006 * np.sin(x * 34))) * a for h, a in ((1, .6), (2, .3), (3, .14), (4, .1))) * np.minimum(1, x * 40) * np.where(x < d * beat * .95, 1, np.exp(-(x - d * beat * .95) * 30))
            elif kind == 'flute': s = np.sin(2 * np.pi * f * x + .5 * np.sin(2 * np.pi * f * x) + .12 * np.sin(x * 33)) * np.minimum(1, x * 16) * np.where(x < d * beat * .9, 1, np.exp(-(x - d * beat * .9) * 22))
            else: s = np.sign(np.sin(2 * np.pi * f * x)) * .4 * np.where(x < d * beat * .85, 1, 0)
            i = int(t * SR); e = min(len(y), i + m); y[i:e] += s[:e - i] * .2
        t += d * beat
    return y

def ascii(s):
    s = s.replace('à', "a'").replace('è', "e'").replace('é', "e'").replace('ì', "i'").replace('ò', "o'").replace('ù', "u'").replace('È', "E'")
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().upper()
    return re.sub(r'[^A-Z0-9 .,:\'?!-]', '', s.replace(';', ',')).strip()

SCENES = []
# style: how the two ends of the conversation reach us
def scene(id, story, ep, title, freq, mode, lines, style='ham', **o): SCENES.append(dict(id=id, story=story, ep=ep, title=title, f=freq, mode=mode, lines=lines, style=style, o=o))

def build(s):
    st, out, subs, t = s['style'], [], [], 0.0
    def put(x):
        nonlocal t
        out.append(x); t += len(x) / SR
    put(sil(.3))
    if st == 'secure':
        # the scrambler takes a moment to synchronise
        put(tone(1200, .18, .12)); put(tone(2100, .18, .12)); put(sil(.15))
    whos = []
    for q, ln in enumerate(s['lines']):
        voice, text = ln[0], ln[1]
        sub = ln[2] if len(ln) > 2 and ln[2] else text
        o = ln[3] if len(ln) > 3 else {}
        if voice == 'pausa': put(noise(text, .015)); continue
        if voice not in whos: whos.append(voice)
        k = whos.index(voice)
        x = norm(say(voice, text, o.get('rate')))
        if 'pitch' in o: x = pitch(x, o['pitch'])
        g = 1.0
        if st == 'cb':
            x = np.tanh(bp(x, 350, 2700) * (5 + 2 * k)) * .3 ; g = [1, .8, .62, .9][k % 4]
            x = x + noise(len(x) / SR, .012 + .012 * k)[:len(x)]
            put(key()); 
        elif st == 'secure':
            x = np.tanh(bp(x, 300, 2500, 3) * 2.2) * .26; g = [.95, 1, .8, .9, .75, .85][k % 6]
            if q == 0: n = min(len(x), int(1.1 * SR)); x = np.concatenate([invert(x[:n]) * .9, x[n:]])
            elif rng.random() < .22: n = len(x) - min(len(x), int(.5 * SR)); x = np.concatenate([x[:n], invert(np.concatenate([x[n:], sil(.02)]))[:len(x) - n]])
        elif st == 'lovers':
            x = bp(x, 220, 2900) * 1.1; g = [1, .72][k % 2]
            if k == 1: x = comb(x, .031, .22) * .85
        elif st == 'ice':
            x = comb(bp(x, 300, 2400), .047, .42) * .8; x = shiftf(x, -18 + 11 * k)
        elif st == 'alien':
            m = o.get('m', 1)
            x = bp(x, 200, 3200)
            if m == 1: x = x * (1 + np.sin(2 * np.pi * 47 * np.arange(len(x)) / SR)) ; x = comb(x, .009, .55) * .5
            elif m == 2: y = shiftf(x, 140); z = pitch(x, .75)[:len(x)]; z = np.pad(z, (0, len(x) - len(z))); x = comb(y * .6 + shiftf(z, -60) * .5, .021, .5) * .7
            elif m == 3: x = shiftf(x, 90) * .6 + np.roll(shiftf(x, -130), 900) * .5 + np.roll(x, 1700) * .4
            x = x + tone(61 * (1 + k), len(x) / SR, .03)[:len(x)]
        elif st == 'ham': x = np.tanh(bp(x, 300, 2700) * 2.6) * .28; x = shiftf(x, [0, 26, -20][k % 3])
        elif st == 'cast': x = bp(x, 180, 3600) * 1.0
        x = norm(x, .2) * g * o.get('g', 1)
        t0 = t
        put(x)
        subs.append((round(t0, 2), round(t - t0, 2), k + 1, ascii(sub)))
        if st == 'cb': put(roger(k)); put(squelch()); put(sil(.12 + .25 * rng.random()))
        elif st == 'ham': put(squelch() * .7); put(sil(.3 + .4 * rng.random()))
        elif st == 'secure': put(sil(.35 + .3 * rng.random()))
        elif st == 'lovers': put(sil(.55 + .7 * rng.random()))
        elif st == 'ice': put(noise(.5, .02))
        elif st == 'alien': put(sil(.4))
        else: put(sil(o.get('gap', .45)))
    put(sil(.4))
    return np.concatenate(out), subs

def numbers(s):
    o = s['o']; v = o['voice']; W = o['digits']; p = o.get('pitch', 1); rate = o.get('rate', 150); gap = o.get('gap', .28)
    out, subs, t = [], [], 0.0
    def put(x):
        nonlocal t
        out.append(x); t += len(x) / SR
    def word(w): 
        x = norm(say(v, w, rate), .2); x = pitch(x, p) if p != 1 else x
        return bp(np.tanh(x * 1.6) * .8, 250, 3300)
    m = music(o['tune'], o['beat'], o['kind'])
    put(sil(.2)); 
    for _ in range(o.get('reps', 1)): t0 = t; put(m * 1.0); subs.append((round(t0, 2), round(t - t0, 2), 0, '* ' + ascii(s['title']) + ' *'))
    if o.get('intro'): t0 = t; put(word(o['intro'])); subs.append((round(t0, 2), round(t - t0, 2), 1, ascii(o.get('isub', o['intro'])))); put(sil(.7))
    r = np.random.default_rng(o['seed'])
    for g in range(o.get('groups', 4)):
        d = [int(q) for q in r.integers(0, 10, o.get('n', 5))]
        for rep in range(o.get('twice', 1)):
            t0 = t
            for q in d: put(word(W[q])); put(sil(gap))
            subs.append((round(t0, 2), round(t - t0, 2), 1, ' '.join(map(str, d))))
            put(sil(.55))
    if o.get('outro'): t0 = t; put(word(o['outro'])); subs.append((round(t0, 2), round(t - t0, 2), 1, ascii(o.get('osub', o['outro']))))
    put(sil(.5))
    return np.concatenate(out), subs

IT1, IT2, IT3, IT4 = 'Reed.it', 'Rocko.it', 'Grandpa.it', 'Eddy.it'
# ---------------------------------------------------------------- IL VERTICE
p = lambda e, t, f, l: scene('vertice%d' % e, 'VERTICE', e, t, f, 'USB', l, 'secure')
p(1, 'LINEA SICURA', 11226, [('Daniel', 'Is this line secure?', 'La linea è sicura?'), (IT1, 'Nessuna linea è sicura. Parliamo lo stesso.'), ('Milena', 'Мы решили. Отключаем в полночь.', 'Abbiamo deciso. Si spegne a mezzanotte.'), ('Thomas', 'Et la mer? Qui prend la mer?', 'E il mare? Chi si prende il mare?'), (IT1, 'Il mare non è in discussione. Il mare è già stato venduto.')])
p(2, 'IL GIORNO TOLTO', 8993, [('Grandpa.de', 'Ein Tag muss verschwinden. Aus allen Kalendern.', 'Un giorno deve sparire. Da tutti i calendari.'), ('Daniel', 'Which one?', 'Quale?'), (IT1, 'Quello in cui ci hanno risposto.'), ('Milena', 'А люди? Люди вспомнят.', 'E la gente? La gente se ne ricorderà.'), (IT1, 'La gente ricorda quello che trova scritto.')])
p(3, 'CHI SI PRENDE IL BUIO', 13927, [('Thomas', 'La nuit, de trois heures à quatre heures, sera à vous.', 'La notte, dalle tre alle quattro, sarà vostra.'), ('Reed.zh', '我们要的是沉默，不是夜晚。', 'Noi vogliamo il silenzio, non la notte.'), ('Daniel', 'Then take the silence. Everything above ten megahertz.', 'Allora prendete il silenzio. Tutto, sopra i dieci megahertz.'), (IT1, 'Accettato. Mettetelo a verbale. Anzi, no.')])
p(4, 'LA SEDIA VUOTA', 6739, [('Daniel', 'There are four of us on this call.', 'Siamo in quattro in questa chiamata.'), ('Thomas', "J'entends cinq respirations.", 'Io sento cinque respiri.'), ('Milena', 'Кто здесь?', "Chi c'è?"), ('pausa', 1.6), ('Whisper', 'Go on. I was only listening.', 'Continuate. Stavo solo ascoltando.', {'g': .8})])
p(5, 'GLI OROLOGI', 15041, [('Daniel', 'What do they know, at Base Nine?', 'Cosa sanno, alla Base Nove?'), (IT1, 'Sanno che il ghiaccio fa rumore. Non sanno ancora che risponde.'), ('Grandpa.de', 'Schickt ihnen neue Musik. Und neue Uhren.', 'Mandate musica nuova. E orologi nuovi.'), ('Thomas', 'Des montres?', 'Orologi?'), (IT1, 'Che vadano indietro.')])
p(6, 'LA DOMANDA', 8968, [('Reed.zh', '它又问了。同一个问题。', 'Ha chiesto di nuovo. La stessa domanda.'), ('Daniel', 'And what do we answer?', 'E cosa rispondiamo?'), ('Milena', 'Ничего. Пусть думает, что мы вымерли.', 'Niente. Che ci creda estinti.'), (IT1, 'Troppo tardi. Stanotte qualcuno ha risposto. Da un camion.')])
p(7, 'VERBALE FINALE', 11175, [(IT1, 'Dunque si chiude. Nessuno ha detto niente. Nessuno era qui.'), ('Thomas', 'Et celui qui écoute?', 'E quello che ascolta?'), (IT1, 'Chi?'), ('Daniel', 'The one who is listening now. On the little box, with the small screen.', 'Quello che ascolta adesso. Con la scatoletta, con lo schermo piccolo.'), ('pausa', 2.2), (IT1, 'Buonasera. Spenga, per favore.', None, {'rate': 140})])
# ---------------------------------------------------------------- GLI AMANTI
M, E = 'Alice', IT4
a = lambda e, t, f, l: scene('amanti%d' % e, 'AMANTI', e, t, f, 'LSB', [(v, x, None, {'rate': 165}) if v != 'pausa' else (v, x) for v, x in l], 'lovers')
a(1, 'QUATTRO MINUTI', 6887, [(M, 'Elio, ci sei? Ho solo quattro minuti. Il guardiano è salito a pulire la lanterna.'), (E, 'Ci sono. Parla piano. Qui dormono tutti.'), (M, 'Da te che ore sono?'), (E, 'Qui non ci sono ore. Qui è sempre.'), (M, 'Allora dimmi sempre qualcosa.')])
a(2, "UN'ALTRA FREQUENZA", 6912, [(M, "Ti ho sentito ridere, ieri. Su un'altra frequenza."), (E, 'Non ero io.'), (M, 'Era la tua risata, Elio. La conosco a memoria.'), (E, 'Marta. Ieri la radio era spenta. Tutta la notte.')])
a(3, 'IL BOLLETTINO DEL MARE', 5371, [('Flo.fr', "Si mon mari demande, j'écoute la météo marine."), ('Thomas', 'Et la mer, comment est-elle?'), ('Flo.fr', 'Agitée. Très agitée. Continue de parler.')])
a(4, 'UNDICI SECONDI', 6897, [(M, 'Ho contato i secondi, fra quando parlo e quando mi rispondi.'), (E, 'E quanti sono?'), (M, 'Prima erano due. Adesso sono undici. Ti stai allontanando?'), ('pausa', 3), (E, 'No. Io sono fermo.')])
a(5, 'LA SEDIA SPOSTATA', 4637, [('Luciana', 'Me conta do gelo.'), ('Eddy.pt', 'De noite ele faz um som. Como uma cadeira arrastada em outro quarto.'), ('Luciana', 'E quem arrasta?'), ('Eddy.pt', 'Não sei. Mas ultimamente arrasta quando eu falo de você.')])
a(6, 'INTERFERENZA', 6903, [(M, 'Mi ha scritto il comando. Dicono che alla Base Nove non c’è nessun Elio.'), ('pausa', 1.5), (E, 'E tu cosa gli hai detto?'), (M, "Che allora sono innamorata di un'interferenza."), (E, 'È un bel nome. Chiamami così.')])
a(7, 'DOMANI', 6879, [(E, 'Questa cosa me l’hai già detta.'), (M, 'Quando?'), (E, 'Domani. L’ho sentita domani, Marta.'), (M, 'E cosa dico, domani?'), ('pausa', 1.4), (E, 'Addio.')])
a(8, 'LASCIA ACCESA LA RADIO', 6887, [(M, 'Addio, Elio.'), (E, 'Lo sapevo. Te l’avevo detto.'), (M, 'Lascia accesa la radio.'), (E, 'È sempre accesa. Sono io, la radio.')])
# ---------------------------------------------------------------- I CAMIONISTI
F, N, D, Z = IT2, IT3, 'Sandy.it', 'Zosia'
c = lambda e, t, f, l: scene('camion%d' % e, 'CAMIONISTI', e, t, f, 'AM', l, 'cb')
c(1, 'IL PARCHEGGIO', 27185, [(F, 'Falco Nero a Nebbia. Ti sei messo nel mio posto!'), (N, 'Il posto è di chi arriva, Falco.'), (F, "C'era scritto il mio nome!"), (N, "Sull'asfalto? Col gesso? Ha piovuto, Falco. Ha piovuto."), (F, 'Io adesso scendo!'), (N, "Scendi, scendi. Porta l'ombrello.")])
c(2, 'IL SALAME', 27175, [(F, 'Chi ha mangiato il mio salame?'), (N, 'Era sul cruscotto da Bologna, Falco. Era caduto in prescrizione.'), (F, 'Quello era il salame di mia madre!'), (N, 'E salutami tua madre. Ottimo salame.'), (F, 'Nebbia, io ti cerco. Io ti trovo.'), (N, 'Cercami, cercami. Ho la pancia piena.')])
c(3, 'LA RAGAZZA BIANCA', 27205, [(F, 'Ragazzi, ho caricato una ragazza a Roncobilaccio. Vestita di bianco. Non parla.'), (N, "Falco. Ce l'ho io, la ragazza. L'ho caricata a Roncobilaccio."), (F, 'Ma se siamo a duecento chilometri.'), (N, "Allora guarda se ce l'hai ancora."), ('pausa', 1.8), (F, 'Non c’è.'), (N, 'Neanche da me.')])
c(4, 'IL POLACCO', 27165, [(Z, 'Ty! Włoski kierowca! Nie umiesz jeździć!', 'Tu! Autista italiano! Non sai guidare!'), (F, 'Cosa ha detto?'), (N, 'Ha detto che guidi bene.'), (F, 'Non era il tono.'), (Z, 'Twoja ciężarówka jedzie tyłem!', "Il tuo camion va all'indietro!"), (F, 'E adesso?'), (N, 'Falco. Guarda fuori dal finestrino.')])
c(5, "L'AUTOSTRADA E' FINITA", 27225, [('Samantha', 'Breaker one nine, Lady Diesel here. The highway is finished.'), ('Fred', 'What do you mean, finished?'), ('Samantha', "Finished. There's the sea."), ('Fred', "There ain't no sea in Nebraska!"), ('Samantha', 'You tell it that.')])
c(6, 'IVANA', 27195, [('Reed.es', '¡Niebla, tú le debes dinero a mi hermana!'), ('Grandpa.es', '¡Tu hermana me debe a mí seis años de mi vida!'), ('Reed.es', '¿Te la paso?'), ('Grandpa.es', '¿Está ahí contigo?'), ('Reed.es', 'Siempre ha estado aquí. Di algo, Ivana.'), ('Mónica', 'Frena, idiota. Viene la curva.')])
c(7, 'QUANTI', 27185, [(F, 'Ragazzi. Stanotte, sul diciannove, uno mi ha chiesto: che cosa siete?'), (N, 'E tu?'), (F, 'Ho detto: camionisti.'), (N, 'E lui?'), (F, 'Ha detto: quanti?'), (N, 'E tu cosa hai risposto, Falco?'), ('pausa', 1.2), (F, 'Abbastanza.')])
c(8, "QUI E' PIENO DI POSTO", 27405, [(F, 'Falco Nero a Nebbia. Ti perdono per il parcheggio.'), (N, 'Cosa ti è successo, Falco?'), (F, "Niente. È che qui è pieno di posto. Non finisce mai. Ci siete tutti. C'è anche il mio salame.")])
# ---------------------------------------------------------------- BASE NOVE
b = lambda e, t, f, l: scene('base%d' % e, 'BASE NOVE', e, t, f, 'USB', l, 'ice')
b(1, 'LE ORME', 15476, [(IT4, 'Base Nove, bollettino. Temperatura, meno sessantuno. Vento, zero. Nessuno è uscito. Ma ci sono orme.')])
b(2, 'SETTE POSTI', 11553, [('Karen', 'Base Nine, to anyone. We are six people. This morning, the table was laid for seven. Nobody remembers doing it.', 'Base Nove, a chiunque. Siamo in sei. Stamattina la tavola era apparecchiata per sette. Nessuno ricorda di averlo fatto.')])
b(3, 'LA TROMBA', 15463, [(IT4, 'Base Nove. Alle tre il ghiaccio ha fatto tre note. Abbiamo risposto con la tromba di Luca.'), ('pausa', 1.2), (IT4, 'Non fatelo mai.')])
b(4, 'LA LUCE SOTTO', 9106, [('Paulina', 'Aquí la base del sur. Vemos una luz, debajo del hielo. Se mueve cuando hablamos. Si hablamos más bajo, se acerca.', 'Qui la base del sud. Vediamo una luce sotto il ghiaccio. Si muove quando parliamo. Se parliamo più piano, si avvicina.')])
b(5, 'CORREZIONE', 15476, [('Milena', 'База Девять. Поправка к вчерашней сводке. Вчера не было. Переходим сразу к завтрашнему дню.')])
b(6, 'TRASMETTO DA SOLO', 4719, [(IT4, 'Qui Base Nove. Trasmetto da solo. Gli altri sono andati a vedere.', None, {'rate': 145}), (IT4, 'Sento le loro voci alla radio. Ma la radio è staccata.', None, {'rate': 145}), (IT4, 'Dicono che si sta bene. Dicono di portare la tromba.', None, {'rate': 135})])
# ---------------------------------------------------------------- GLI ALTRI
x = lambda e, t, f, l: scene('altri%d' % e, 'ALTRI', e, t, f, '?', l, 'alien')
x(1, 'IN RITARDO', 14204, [('Zarvox', 'two. three. five. seven. eleven. thirteen. seventeen.', '2 3 5 7 11 13 17', {'m': 1}), ('Zarvox', 'You are late.', 'Siete in ritardo.', {'m': 1})])
x(2, 'LA SUA VOCE', 21113, [('Trinoids', 'Where is the one called Falco Nero? We liked his voice.', "Dov'è quello chiamato Falco Nero? Ci piaceva la sua voce.", {'m': 2})])
x(3, 'METEO E PREGHIERE', 17420, [('Whisper', 'We have received your weather. We have received your prayers. We cannot tell them apart.', 'Abbiamo ricevuto il vostro meteo. Abbiamo ricevuto le vostre preghiere. Non sappiamo distinguerli.', {'m': 3})])
x(4, 'IMITAZIONE', 6887.5, [('Trinoids', 'elly oh. mee sentee? elly oh. sone oh eeoh.', 'Elio. Mi senti? Elio. Sono io. (imitazione)', {'m': 2}), ('Alice', 'Elio. Mi senti? Elio. Sono io.', 'Elio. Mi senti? Elio. Sono io.', {'m': 1, 'pitch': .86})])
x(5, 'FRA LE STAZIONI', 9418, [('Zarvox', 'We are the noise between the stations. Please, do not tune us out.', 'Siamo il rumore fra le stazioni. Per favore, non ci togliete.', {'m': 3})])
x(6, 'DOMANDE', 18140, [('Zarvox', 'Question. What is a truck driver?', "Domanda. Che cos'è un camionista?", {'m': 1}), ('Zarvox', 'Question. What is a Sunday?', "Domanda. Che cos'è una domenica?", {'m': 2}), ('Zarvox', 'Question. Why do you turn off the light, to sleep?', 'Domanda. Perché spegnete la luce, per dormire?', {'m': 3})])
x(7, 'SOLTANTO LENTI', 14205, [('Whisper', 'We are not far. We are only slow. This message was sent before your sea.', 'Non siamo lontani. Siamo soltanto lenti. Questo messaggio è partito prima del vostro mare.', {'m': 2})])
# ---------------------------------------------------------------- I SEGRETI
s1 = lambda e, t, f, m, l, st='ham', **k: scene('segreto%02d' % e, 'SEGRETI', e, t, f, m, l, st, **k)
s1(1, 'MESSAGGI PARTICOLARI', 6195, 'AM', [(IT1, 'E adesso, i messaggi particolari.'), (IT1, 'La zia ha cambiato le tende. Ripeto: la zia ha cambiato le tende.'), (IT1, 'Il gatto di Trieste non beve più latte.'), (IT1, 'Felice non è felice.'), (IT1, 'Le mele sono tutte sul tavolo. Ripeto: tutte.')], 'cast')
s1(2, 'PARTITA A SCACCHI', 7042, 'LSB', [(IT3, 'Cavallo in effe tre.'), ('Grandpa.de', 'Springer nach C sechs.', 'Cavallo in C sei.'), (IT3, "Sono trent'anni che giochiamo. E non ho mai visto la tua faccia."), ('Grandpa.de', 'Ich auch nicht. Dame nach H vier. Schach.', "Nemmeno io. Donna in H quattro. Scacco.")])
s1(3, "NELL'ARMADIO", 3655, 'AM', [('Flo.it', "Pronto? C'è qualcuno? Sono nell'armadio, con la radio del nonno.", None, {'pitch': 1.28}), ('Flo.it', 'Il nonno dice che se conto fino a cento, qualcuno risponde.', None, {'pitch': 1.28}), ('Flo.it', 'Novantotto. Novantanove.', None, {'pitch': 1.28})], 'lovers')
s1(4, 'AVVISO AI NAVIGANTI', 8414, 'USB', [(M, 'Avviso ai naviganti. Mare di Alabastro: forza sette.'), (M, 'Golfo dei Perduti: assente.'), (M, 'Stretto di Nessuno: chiuso per lutto.'), (M, 'Isola Quindici: si è spostata. Prudenza.')], 'cast')
s1(5, 'LA LETTERA NEL PIANOFORTE', 5731, 'AM', [('Grandpa.fr', "J'ai caché la lettre dans le piano. Personne ne joue plus de piano.", 'Ho nascosto la lettera nel pianoforte. Nessuno suona più il pianoforte.')], 'lovers')
s1(6, "L'APPELLO", 7391, 'AM', [('Grandma.es', 'Aurelio Montes.', 'Aurelio Montes.'), ('Whisper', 'present.', 'Presente.'), ('Grandma.es', 'Inés Duarte.', 'Ines Duarte.'), ('Whisper', 'present.', 'Presente.'), ('Grandma.es', 'El que está escuchando.', 'Quello che sta ascoltando.'), ('pausa', 2.5)], 'cast')
s1(7, 'LA RICETTA', 4885, 'AM', [('Grandma.it', 'Tre uova. Due uova. Una.'), ('Grandma.it', 'Zucchero, quanto basta a coprire il rumore.'), ('Grandma.it', 'Cuocere, finché non smettono di chiamare.')], 'cast')
s1(8, 'NAVE IN UN CAMPO', 8291, 'USB', [('Xander', 'Hier is het schip Aurora. Onze positie is midden in een veld. De koeien kijken.', 'Qui nave Aurora. Siamo in mezzo a un campo. Le mucche guardano.')])
s1(9, 'MI STO SALUTANDO', 8891, 'USB', [('Karen', "Control, there is another aircraft beside me. It's my aircraft. I'm waving at me.", "Controllo, c'è un altro aereo accanto a me. È il mio aereo. Mi sto salutando.")])
s1(10, "TRENT'ANNI FA", 9595, 'AM', [('Kyoko', '私は三十年前に録音された声です。まだ誰か、聞いていますか。', "Sono una voce registrata trent'anni fa. Qualcuno ascolta ancora?")], 'cast')
s1(11, 'NELLE RETI', 4417, 'LSB', [('Melina', 'Έπιασα στα δίχτυα ένα ραδιόφωνο. Παίζει ακόμα.', 'Ho pescato una radio con le reti. Suona ancora.')])
s1(12, "L'ULTIMA STAZIONE", 2182, 'USB', [('Moira', 'This is the last coast station. After this message, there will be only the sea.', "Questa è l'ultima stazione costiera. Dopo questo messaggio ci sarà solo il mare.")])
s1(13, 'SPIA STANCA', 5779, 'USB', [('Daniel', 'For eleven years I have been sending you the weather of a city that does not exist. Nobody noticed. I would like to come home.', 'Da undici anni vi mando il meteo di una città che non esiste. Nessuno se n’è accorto. Vorrei tornare a casa.')])
s1(14, 'MIO PADRE', 6973, 'LSB', [('Luciana', 'Meu pai transmitia daqui. Ele morreu em março. Ontem à noite, ele respondeu.', 'Mio padre trasmetteva da qui. È morto a marzo. Ieri notte ha risposto.')], 'lovers')
s1(15, 'NINNA NANNA', 4009, 'AM', [('Yelda', 'Uyu. Uyu. Deniz uyudu, gemiler uyudu. Yalnız radyo uyumadı.', 'Dormi. Dormi. Il mare dorme, le navi dormono. Solo la radio non dorme.', {'rate': 120})], 'lovers')
s1(16, 'ESTRAZIONE', 6285, 'AM', [('Paulina', 'Sorteo de mañana. Cuatro. Diecinueve. Treinta y uno. Cincuenta. Setenta y siete.'), ('Paulina', 'Se ruega al ganador no presentarse.')], 'cast')
s1(17, 'IL DESERTO', 11945, 'AM', [('Majed', 'هنا الصحراء. لا أحد هنا. من يتكلم إذن؟', "Qui è il deserto. Qui non c'è nessuno. Allora chi parla?")], 'cast')
s1(18, 'IL MINATORE', 3817, 'LSB', [('Zuzana', 'Jsme pod zemí čtyřicet let. Válka už skončila?', 'Siamo sottoterra da quarant’anni. La guerra è finita?')])
s1(19, 'CITOFONO', 5060, 'AM', [(IT3, 'Scusate, ho sbagliato numero.'), ('Whisper', 'No. stay.', 'No. Resti.'), (IT3, 'Ma questa è una radio?')], 'lovers')
# ---------------------------------------------------------------- I NUMERI
n = lambda e, t, f, m, **o: scene('numeri%02d' % e, 'NUMERI', e, t, f, m, None, 'num', seed=40 + e, **o)
DE = ['null', 'eins', 'zwo', 'drei', 'vier', 'fünf', 'sechs', 'sieben', 'acht', 'neun']
n(1, 'IL CARILLON', 6853, 'AM', voice='Anna', digits=DE, pitch=1.24, intro='Achtung!', isub='Attenzione!', outro='Ende.', osub='Fine.', kind='box', beat=.34, tune=[(76, 1), (72, 1), (79, 2), (74, 1), (71, 1), (76, 2), (72, 3)], groups=4)
n(2, 'TRE FISCHI', 5426, 'USB', voice='Milena', digits=['ноль', 'один', 'два', 'три', 'четыре', 'пять', 'шесть', 'семь', 'восемь', 'девять'], kind='sq', beat=.3, tune=[(81, 1), (None, 1), (81, 1), (None, 1), (86, 2), (None, 1)], groups=4, reps=2)
n(3, 'LA BALLERINA', 9063, 'AM', voice='Mónica', digits=['cero', 'uno', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve'], intro='¡Atención!', isub='Attenzione!', outro='Final. Final.', osub='Fine. Fine.', kind='organ', beat=.3, tune=[(69, 1), (72, 1), (76, 1), (74, 2), (72, 1), (71, 3), (64, 3)], groups=4)
n(4, 'IL GIARDINIERE', 11545, 'USB', voice='Daniel', digits=['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'], kind='flute', beat=.28, tune=[(74, 1), (77, 1), (81, 2), (79, 1), (77, 1), (74, 2), (72, 1), (74, 3)], groups=3, twice=2)
n(5, 'LA LANTERNA', 8300, 'AM', voice='Tingting', digits=['零', '一', '二', '三', '四', '五', '六', '七', '八', '九'], kind='flute', beat=.36, tune=[(79, 1), (76, 1), (74, 2), (72, 1), (69, 1), (72, 3)], groups=5, n=4)
n(6, 'LA GIOSTRA', 5301, 'AM', voice='Zuzana', digits=['nula', 'jedna', 'dva', 'tři', 'čtyři', 'pět', 'šest', 'sedm', 'osm', 'devět'], kind='organ', beat=.24, tune=[(72, 1), (76, 1), (79, 1), (84, 1), (83, 1), (79, 1), (77, 1), (74, 1), (71, 2)], groups=4)
n(7, 'NONNA', 4790, 'AM', voice='Grandma.it', digits=['zero', 'uno', 'due', 'tre', 'quattro', 'cinque', 'sei', 'sette', 'otto', 'nove'], intro='Attenzione. Nipotini, scrivete.', outro='Ho finito. Bravi.', kind='box', beat=.4, tune=[(67, 1), (71, 1), (74, 2), (72, 1), (69, 1), (67, 3)], groups=4, rate=130)
n(8, 'LA NEVE', 6840, 'USB', voice='Zosia', digits=['zero', 'jeden', 'dwa', 'trzy', 'cztery', 'pięć', 'sześć', 'siedem', 'osiem', 'dziewięć'], kind='box', beat=.5, tune=[(84, 1), (79, 1), (83, 1), (76, 3)], groups=4, reps=2)
n(9, 'IL PESCATORE', 10375, 'AM', voice='Kyoko', digits=['ぜろ', 'いち', 'に', 'さん', 'よん', 'ご', 'ろく', 'なな', 'はち', 'きゅう'], kind='flute', beat=.42, tune=[(69, 2), (70, 1), (74, 1), (76, 2), (74, 1), (70, 1), (69, 3)], groups=4)
n(10, 'IL POZZO', 14487, 'AM', voice='Majed', digits=['صفر', 'واحد', 'اثنان', 'ثلاثة', 'أربعة', 'خمسة', 'ستة', 'سبعة', 'ثمانية', 'تسعة'], kind='organ', beat=.3, tune=[(62, 2), (63, 1), (66, 1), (67, 2), (66, 1), (63, 1), (62, 3)], groups=4)
n(11, 'LA BAMBINA E IL TRENO', 3820, 'AM', voice='Flo.it', digits=['zero', 'uno', 'due', 'tre', 'quattro', 'cinque', 'sei', 'sette', 'otto', 'nove'], pitch=1.3, intro='Uno, due, tre, si parte.', outro='Siamo arrivati. Scendete. Scendete. Scendete.', kind='sq', beat=.2, tune=[(72, 1), (72, 1), (76, 1), (72, 1), (79, 2), (None, 2)], groups=4, reps=2)
n(12, 'SENZA FINE', 12365, 'USB', voice='Grandpa.de', digits=DE, kind='organ', beat=.6, tune=[(57, 2), (60, 1), (56, 3)], groups=5, rate=110, outro='Noch einmal.', osub='Ancora una volta.')

ST = {'VERTICE': 'SUMMIT', 'AMANTI': 'LOVERS', 'CAMIONISTI': 'TRUCKERS', 'BASE NOVE': 'BASE NINE', 'ALTRI': 'THE OTHERS', 'NUMERI': 'NUMBERS', 'SEGRETI': 'SECRETS'}
EN = {}
for l in """
vertice1|A SECURE LINE|Is this line secure?|No line is secure. Let us talk anyway.|We have decided. We switch off at midnight.|And the sea? Who takes the sea?|The sea is not under discussion. The sea has already been sold.
vertice2|THE MISSING DAY|One day must disappear. From every calendar.|Which one?|The one on which they answered us.|And the people? The people will remember.|People remember what they find written.
vertice3|WHO GETS THE DARK|The night, from three to four, will be yours.|We want the silence, not the night.|Then take the silence. Everything above ten megahertz.|Accepted. Put it in the minutes. No, do not.
vertice4|THE EMPTY CHAIR|There are four of us on this call.|I hear five people breathing.|Who is there?|Go on. I was only listening.
vertice5|THE CLOCKS|What do they know, at Base Nine?|They know the ice makes noise. They do not know yet that it answers.|Send them new music. And new clocks.|Clocks?|Ones that run backwards.
vertice6|THE QUESTION|It asked again. The same question.|And what do we answer?|Nothing. Let it believe we are extinct.|Too late. Last night somebody answered. From a truck.
vertice7|FINAL MINUTES|So we close. Nobody said anything. Nobody was here.|And the one who is listening?|Who?|The one who is listening now. On the little box, with the small screen.|Good evening. Switch it off, please.
amanti1|FOUR MINUTES|Elio, are you there? I have four minutes. The keeper has gone up to clean the lantern.|I am here. Speak softly. Everyone is asleep.|What time is it there?|There is no time here. Here it is always.|Then tell me something always.
amanti2|ANOTHER FREQUENCY|I heard you laugh, yesterday. On another frequency.|That was not me.|It was your laugh, Elio. I know it by heart.|Marta. Yesterday the radio was off. All night.
amanti3|THE SEA BULLETIN|If my husband asks, I am listening to the sea bulletin.|And how is the sea?|Rough. Very rough. Keep talking.
amanti4|ELEVEN SECONDS|I counted the seconds between when I speak and when you answer.|How many are they?|They were two. Now they are eleven. Are you moving away?|No. I am standing still.
amanti5|THE MOVED CHAIR|Tell me about the ice.|At night it makes a sound. Like a chair dragged in another room.|And who drags it?|I do not know. But lately it happens when I talk about you.
amanti6|INTERFERENCE|Command wrote to me. They say there is no Elio at Base Nine.|And what did you tell them?|That I must be in love with an interference.|It is a nice name. Call me that.
amanti7|TOMORROW|You have already told me this.|When?|Tomorrow. I heard it tomorrow, Marta.|And what do I say, tomorrow?|Goodbye.
amanti8|LEAVE THE RADIO ON|Goodbye, Elio.|I knew. I had told you.|Leave the radio on.|It is always on. I am the radio.
camion1|THE PARKING SPOT|Black Falcon to Fog. You are parked in my spot!|The spot belongs to whoever gets there, Falcon.|It had my name written on it!|On the asphalt? In chalk? It rained, Falcon. It rained.|I am coming down!|Come, come. Bring an umbrella.
camion2|THE SALAMI|Who ate my salami?|It had been on the dashboard since Bologna, Falcon. It had expired by law.|That was my mother's salami!|Say hello to your mother. Excellent salami.|Fog, I will look for you. I will find you.|Look, look. My belly is full.
camion3|THE GIRL IN WHITE|Boys, I picked up a girl at Roncobilaccio. Dressed in white. She does not speak.|Falcon. I have the girl. I picked her up at Roncobilaccio.|But we are two hundred kilometres apart.|Then look if you still have her.|She is gone.|Gone here too.
camion4|THE POLE|You! Italian driver! You cannot drive!|What did he say?|He says you drive well.|That was not the tone.|Your truck is going backwards!|And now?|Falcon. Look out of the window.
camion5|THE HIGHWAY IS FINISHED|Breaker one nine, Lady Diesel here. The highway is finished.|What do you mean, finished?|Finished. There's the sea.|There ain't no sea in Nebraska!|You tell it that.
camion6|IVANA|Fog, you owe my sister money!|Your sister owes me six years of my life!|Shall I put her on?|She is there with you?|She has always been here. Say something, Ivana.|Slow down, idiot. The bend is coming.
camion7|HOW MANY|Boys. Last night, on nineteen, someone asked me: what are you?|And you?|I said: truckers.|And him?|He said: how many?|And what did you answer, Falcon?|Enough.
camion8|PLENTY OF ROOM HERE|Black Falcon to Fog. I forgive you for the parking spot.|What happened to you, Falcon?|Nothing. It is just that here there is plenty of room. It never ends. You are all here. Even my salami.
base1|THE FOOTPRINTS|Base Nine, bulletin. Temperature minus sixty one. Wind, zero. Nobody went out. But there are footprints.
base2|SEVEN PLACES|Base Nine, to anyone. We are six people. This morning, the table was laid for seven. Nobody remembers doing it.
base3|THE TRUMPET|Base Nine. At three the ice played three notes. We answered with Luca's trumpet.|Never do that.
base4|THE LIGHT BELOW|This is the southern base. We see a light under the ice. It moves when we speak. If we speak more softly, it comes closer.
base5|CORRECTION|Base Nine. Correction to yesterday's bulletin. Yesterday did not happen. We go straight to tomorrow.
base6|TRANSMITTING ALONE|This is Base Nine. I am transmitting alone. The others went to see.|I hear their voices on the radio. But the radio is unplugged.|They say it is nice there. They say to bring the trumpet.
altri1|LATE|2 3 5 7 11 13 17|You are late.
altri2|HIS VOICE|Where is the one called Falco Nero? We liked his voice.
altri3|WEATHER AND PRAYERS|We have received your weather. We have received your prayers. We cannot tell them apart.
altri4|IMITATION|Elio. Can you hear me? Elio. It is me. (imitation)|Elio. Can you hear me? Elio. It is me.
altri5|BETWEEN STATIONS|We are the noise between the stations. Please, do not tune us out.
altri6|QUESTIONS|Question. What is a truck driver?|Question. What is a Sunday?|Question. Why do you turn off the light, to sleep?
altri7|ONLY SLOW|We are not far. We are only slow. This message was sent before your sea.
segreto01|PERSONAL MESSAGES|And now, the personal messages.|The aunt has changed the curtains. I repeat: the aunt has changed the curtains.|The cat of Trieste no longer drinks milk.|Felix is not happy.|The apples are all on the table. I repeat: all of them.
segreto02|A GAME OF CHESS|Knight to F three.|Knight to C six.|We have been playing for thirty years. I have never seen your face.|Nor I yours. Queen to H four. Check.
segreto03|IN THE WARDROBE|Hello? Is anyone there? I am in the wardrobe, with grandpa's radio.|Grandpa says if I count to one hundred, someone answers.|Ninety eight. Ninety nine.
segreto04|NOTICE TO MARINERS|Notice to mariners. Sea of Alabaster: force seven.|Gulf of the Lost: absent.|Strait of Nobody: closed for mourning.|Island Fifteen: it has moved. Caution.
segreto05|THE LETTER IN THE PIANO|I hid the letter in the piano. Nobody plays the piano any more.
segreto06|ROLL CALL|Aurelio Montes.|Present.|Ines Duarte.|Present.|The one who is listening.
segreto07|THE RECIPE|Three eggs. Two eggs. One.|Sugar, enough to cover the noise.|Cook until they stop calling.
segreto08|SHIP IN A FIELD|This is the ship Aurora. Our position is in the middle of a field. The cows are watching.
segreto09|WAVING AT ME|Control, there is another aircraft beside me. It's my aircraft. I'm waving at me.
segreto10|THIRTY YEARS AGO|I am a voice recorded thirty years ago. Is anyone still listening?
segreto11|IN THE NETS|I caught a radio in my nets. It is still playing.
segreto12|THE LAST STATION|This is the last coast station. After this message, there will be only the sea.
segreto13|TIRED SPY|For eleven years I have been sending you the weather of a city that does not exist. Nobody noticed. I would like to come home.
segreto14|MY FATHER|My father used to transmit from here. He died in March. Last night he answered.
segreto15|LULLABY|Sleep. Sleep. The sea is asleep, the ships are asleep. Only the radio is not.
segreto16|THE DRAW|Tomorrow's draw. Four. Nineteen. Thirty one. Fifty. Seventy seven.|The winner is kindly asked not to show up.
segreto17|THE DESERT|This is the desert. There is nobody here. Then who is speaking?
segreto18|THE MINER|We have been underground for forty years. Is the war over?
segreto19|WRONG NUMBER|Excuse me, wrong number.|No. Stay.|But is this a radio?
numeri01|THE MUSIC BOX
numeri02|THREE WHISTLES
numeri03|THE DANCER
numeri04|THE GARDENER
numeri05|THE LANTERN
numeri06|THE CAROUSEL
numeri07|GRANDMOTHER
numeri08|THE SNOW
numeri09|THE FISHERMAN
numeri10|THE WELL
numeri11|THE GIRL AND THE TRAIN
numeri12|WITHOUT END
""".strip().split('\n'):
    k = l.split('|'); EN[k[0]] = k[1:]
def q(s): return '"' + s.replace('\\', '').replace('"', "'") + '"'
tot = 0
lua = ['-- written by dev/voci.py', 'return {']
for s in SCENES:
    it = s['title']
    s['title'] = EN[s['id']][0]
    if s['style'] == 'num':
        x, subs = numbers(s)
        W = {'ATTENZIONE!': 'ATTENTION!', 'FINE.': 'END.', 'FINE. FINE.': 'END. END.', 'ATTENZIONE. NIPOTINI, SCRIVETE.': 'ATTENTION. GRANDCHILDREN, WRITE.', 'HO FINITO. BRAVI.': 'I HAVE FINISHED. WELL DONE.', 'UNO, DUE, TRE, SI PARTE.': 'ONE, TWO, THREE, WE ARE LEAVING.', 'SIAMO ARRIVATI. SCENDETE. SCENDETE. SCENDETE.': 'WE HAVE ARRIVED. GET OFF. GET OFF. GET OFF.', 'ANCORA UNA VOLTA.': 'ONCE MORE.'}
        subs = [(a, b, c, W.get(d, d)) for a, b, c, d in subs]
    else:
        E, n = EN[s['id']][1:], 0
        for z in s['lines']:
            if z[0] == 'pausa': continue
        x, subs = build(s)
        assert len(subs) == len(E), (s['id'], len(subs), len(E))
        subs = [(a, b, c, ascii(e)) for (a, b, c, _d), e in zip(subs, E)]
    x = np.clip(x * .95, -1, 1)
    w = wave.open(os.path.join(OUT, s['id'] + '.wav'), 'wb'); w.setparams((1, 2, SR, 0, 'NONE', '')); w.writeframes((x * 32000).astype('<i2').tobytes()); w.close()
    tot += len(x) / SR
    lua.append('  { id = %s, story = %s, ep = %d, title = %s, f = %s, mode = %s, dur = %.2f, lines = {' % (q(s['id']), q(ST[s['story']]), s['ep'], q(ascii(s['title'])), s['f'], q(s['mode']), len(x) / SR))
    for l in subs: lua.append('    { %.2f, %.2f, %d, %s },' % (l[0], l[1], l[2], q(l[3])))
    lua.append('  } },')
lua.append('}')
open(os.path.join(HERE, '../lib/scene.lua'), 'w').write('\n'.join(lua) + '\n')
print(len(SCENES), 'scenes', round(tot / 60, 1), 'minutes', round(sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT)) / 1e6, 1), 'MB')
