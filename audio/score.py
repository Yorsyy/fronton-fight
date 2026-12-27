"""FRIENDS COMBAT - partitura original (12 temas en bucle y 3 remates).

Todo se mide en semicorcheas; un compás = 16. Cada tema tiene 32 compases:
A - B - A' (con segunda voz) - C (puente que empuja de vuelta al principio).
`tracks()` devuelve las notas; fetch_audio.py las graba con instrumentos muestreados
y también escribe la versión reducida que index.html toca si faltan los archivos.
"""
import random

NOTE = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
KINDS = {'': (0, 4, 7), 'm': (0, 3, 7), '7': (0, 4, 7, 10), 'm7': (0, 3, 7, 10), 'M7': (0, 4, 7, 11), '5': (0, 7, 12)}
DRUM = {'k': 36, 's': 38, 'c': 39, 'h': 42, 'o': 46, 'p': 44, 'r': 51, 'y': 49, 't': 45, 'T': 48, 'l': 41, 'g': 37,
        'b': 54, 'w': 56, 'x': 70, 'q': 63, 'Q': 64, 'v': 62}


def pc(name):
    n = NOTE[name[0]]
    return n + name.count('#') - name[1:].count('b')


def pitch(name):                       # 'F#5' -> midi
    return pc(name[:-1]) + 12 * (int(name[-1]) + 1)


def chord(name):
    cut = 2 if len(name) > 1 and name[1] in '#b' else 1
    return pc(name[:cut]), KINDS[name[cut:]]


def voicing(name, center):             # inversión más cercana al centro
    root, kind = chord(name)
    out = []
    for i in kind:
        p = (root + i) % 12
        while p < center - 6:
            p += 12
        out.append(p)
    return sorted(set(out))


class Track:
    def __init__(self, name, bpm, chords, melody, kit, swing=0, bars=32, sections=None):
        self.name, self.bpm, self.kit, self.swing, self.bars = name, bpm, kit, swing, bars
        a, b = [c.split() for c in chords]
        self.A, self.B = a, b
        self.plan = sections or [('A', a, 0), ('B', b, 1), ('A', a, 0), ('C', b, 1)]
        self.melody = [self.parse(m) for m in melody]
        self.parts = {}

    @staticmethod
    def parse(text):
        t, out = 0, []
        for tok in text.replace('|', ' ').split():
            n, d = tok.rsplit('.', 1)
            if n != '-':
                out.append((t, int(d), pitch(n)))
            t += int(d)
        assert t % 16 == 0, (text[:40], t)
        return out

    def part(self, name, prog, role, pan=0.0, rev=0.15, syn=None, bank=0):
        self.parts[name] = dict(prog=prog, bank=bank, role=role, pan=pan, rev=rev, syn=syn, notes=[])
        return self.parts[name]['notes']

    def on(self, sections):
        for i, (tag, chords, mel) in enumerate(self.plan):
            if i in sections:
                yield i, i * 128, chords, mel

    # Melodía de la sección (transportada y, si se pide, armonizada por terceras del acorde)
    def lead(self, notes, sections, shift=0, vel=104, gate=0.92, harmony=False, first=0, last=128):
        for i, t0, chords, mel in self.on(sections):
            for t, d, p in self.melody[mel]:
                if not first <= t < last:
                    continue
                q = p + shift
                if harmony:
                    root, kind = chord(chords[t // 16])
                    tones = {(root + k) % 12 for k in kind}
                    q -= 3
                    while q % 12 not in tones:
                        q -= 1
                notes.append((t0 + t, d * gate, q, vel + (8 if t % 16 == 0 else 0) - (6 if t % 4 else 0)))

    # Patrón de bajo: R raíz, 3, 5, 7, 8 octava, '.' silencio, '-' sigue sonando
    def bass(self, notes, sections, pattern, octave=2, vel=104, gate=0.9):
        step = 16 // len(pattern)
        for i, t0, chords, mel in self.on(sections):
            for bar, name in enumerate(chords):
                root, kind = chord(name)
                base = root + 12 * (octave + 1)
                if base > 43 + 12 * (octave - 2):
                    base -= 12
                k = 0
                while k < len(pattern):
                    c, n = pattern[k], 1
                    while k + n < len(pattern) and pattern[k + n] == '-':
                        n += 1
                    if c not in '.-':
                        add = {'R': 0, '3': kind[1], '5': 7, '7': 10, '8': 12, '4': 5, '2': 2}[c]
                        notes.append((t0 + bar * 16 + k * step, n * step * gate, base + add, vel - (8 if k % 4 else 0)))
                    k += n

    def comp(self, notes, sections, pattern, center=62, vel=88, gate=0.8, strum=0.0, power=False):
        for i, t0, chords, mel in self.on(sections):
            for bar, name in enumerate(chords):
                if power:
                    r = chord(name)[0] + 36
                    r += 12 if r < 40 else 0
                    v = [r, r + 7, r + 12]
                else:
                    v = voicing(name, center)
                k = 0
                while k < 16:
                    c, n = pattern[k], 1
                    while k + n < 16 and pattern[k + n] == '-':
                        n += 1
                    if c in 'xX':
                        for j, p in enumerate(v):
                            notes.append((t0 + bar * 16 + k + j * strum, n * gate, p, vel + (14 if c == 'X' else 0)))
                    k += n

    def arp(self, notes, sections, order='0121', step=2, center=67, vel=76, gate=0.8, octaves=1):
        for i, t0, chords, mel in self.on(sections):
            for bar, name in enumerate(chords):
                v = voicing(name, center)
                v = v + [p + 12 for p in v] * octaves
                for k in range(16 // step):
                    p = v[int(order[k % len(order)]) % len(v)]
                    notes.append((t0 + bar * 16 + k * step, step * gate, p, vel + (10 if k % 4 == 0 else 0)))

    def drums(self, notes, sections, pats, fill=True, vel=100):
        for i, t0, chords, mel in self.on(sections):
            for bar in range(8):
                last = fill and bar == 7
                for key, pat in pats.items():
                    for k, c in enumerate(pat[(bar * 16) % len(pat):(bar * 16) % len(pat) + 16]):
                        if c == '.' or (last and k >= 8 and key in 'sckgtT'):
                            continue
                        notes.append((t0 + bar * 16 + k, 1, DRUM[key], {'X': vel + 16, 'x': vel, 'o': vel - 34}[c]))
                if last:
                    for k, key in enumerate('ssTTttll' if fill is True else fill):
                        if key != '.':
                            notes.append((t0 + bar * 16 + 8 + k, 1, DRUM[key], vel - 14 + k * 4))
                    notes.append((t0 + bar * 16 + 8, 1, 36, vel)); notes.append((t0 + bar * 16 + 12, 1, 36, vel))
            notes.append((t0, 4, DRUM['y'], vel))


ALL = (0, 1, 2, 3)


def menu():
    s = Track('menu', 140, ('Em C G D Em C Am B7', 'C D Em G C D B7 B7'), (
        '''E5.3 B4.1 E5.2 F#5.2 G5.4 F#5.2 E5.2 | G5.6 E5.2 C5.4 D5.2 E5.2 | D5.3 B4.1 D5.2 E5.2 G5.4 A5.2 B5.2 | A5.8 F#5.4 D5.4 |
           E5.3 B4.1 E5.2 F#5.2 G5.4 A5.2 B5.2 | C6.6 B5.2 G5.4 A5.2 G5.2 | A5.4 C6.4 B5.4 A5.4 | B5.8 D#5.4 F#5.4''',
        '''G5.6 A5.2 G5.2 E5.6 | F#5.6 G5.2 F#5.2 D5.6 | E5.4 G5.4 B5.6 A5.2 | G5.8 D5.4 B4.4 |
           E5.4 G5.4 C6.4 E6.4 | D6.6 A5.2 F#5.4 A5.4 | B5.4 A5.4 F#5.4 D#5.4 | B4.4 D#5.4 F#5.2 A5.2 B5.4'''), 16)
    s.lead(s.part('lead', 81, 'lead', 0.0, 0.25, 'lead'), (0, 1, 2)); s.lead(s.parts['lead']['notes'], (3,), first=64)
    s.lead(s.part('second', 61, 'second', -0.35, 0.3), (2,), harmony=True); s.lead(s.parts['second']['notes'], (1,), shift=-12, vel=90)
    g = s.part('guitar', 30, 'chords', 0.3, 0.1, 'comp'); s.comp(g, (0, 2), 'X.xxX.xxX.xxX.xx', power=True, gate=0.7); s.comp(g, (1, 3), 'X-----X-----X---', power=True, gate=0.95)
    b = s.part('bass', 34, 'bass', 0, 0.03, 'bass'); s.bass(b, ALL, 'RRRRRRR5')
    s.comp(s.part('strings', 48, 'pad', -0.2, 0.4), ALL, 'x---------------', 66, 84, 1.0)
    s.arp(s.part('arp', 80, 'arp', 0.45, 0.3), (0, 2, 3), '01230123', 1, 72, 70, 0.6)
    d = s.part('drums', 16, 'drums', 0, 0.08, 'drums', 128)
    s.drums(d, (0, 2), dict(k='X..xx...X.x.x...', s='....X.......X...', h='x.o.x.o.x.o.x.o.', o='..............x.'))
    s.drums(d, (1,), dict(k='X.....x.X.x.....', s='....X.......X..o', r='x...x...x...x...', o='..x...x...x...x.'))
    s.drums(d, (3,), dict(k='X...X...X...X...', s='............X.xx', h='x.x.x.x.x.x.x.x.'), 'ssssssss')
    return s


def select():
    s = Track('select', 114, ('Dm7 G7 Dm7 G7 BbM7 C Dm7 A7', 'Gm7 C7 FM7 BbM7 Gm7 A7 Dm7 A7'), (
        '''-.2 A4.1 C5.1 D5.3 F5.1 D5.2 C5.2 A4.4 | -.2 G4.1 A4.1 B4.3 D5.1 B4.2 A4.2 G4.4 | -.2 A4.1 C5.1 D5.3 F5.1 G5.2 F5.2 D5.4 | F5.2 D5.2 B4.4 -.8 |
           -.2 F5.1 G5.1 A5.3 F5.1 D5.4 F5.4 | -.2 E5.1 F5.1 G5.3 E5.1 C5.4 E5.4 | F5.3 E5.1 D5.4 A4.2 C5.2 D5.4 | C#5.4 E5.4 G5.2 E5.2 A4.4''',
        '''Bb4.2 D5.2 F5.4 D5.2 Bb4.2 G4.4 | E5.2 G5.2 Bb5.4 G5.2 E5.2 C5.4 | A5.6 G5.2 F5.4 C5.4 | D5.6 C5.2 Bb4.4 D5.4 |
           G5.4 F5.2 D5.2 Bb4.4 D5.4 | E5.4 C#5.4 A4.4 C#5.4 | D5.6 F5.2 A5.4 F5.4 | E5.8 -.8'''), 8, 0.14)
    s.lead(s.part('lead', 59, 'lead', 0.1, 0.25, 'lead'), (0, 1, 2)); s.lead(s.parts['lead']['notes'], (3,), last=64)
    s.lead(s.part('second', 11, 'second', -0.4, 0.3), (2, 3), harmony=True, vel=92)
    s.comp(s.part('clav', 7, 'chords', 0.4, 0.08, 'comp'), ALL, 'x..x.xx...x..x.x', 62, 84, 0.45)
    s.comp(s.part('rhodes', 4, 'pad', -0.3, 0.2), ALL, 'x-----x---------', 60, 82, 0.95)
    b = s.part('bass', 36, 'bass', 0, 0.02, 'bass'); s.bass(b, (0, 2), 'R..8.R7.R..5.78.', gate=0.7); s.bass(b, (1, 3), 'R--R..5.8..7.5R.', gate=0.75)
    s.comp(s.part('brass', 61, 'arp', 0.2, 0.2), (1, 3), '......X.......x.', 67, 90, 0.6)
    d = s.part('drums', 8, 'drums', 0, 0.08, 'drums', 128)
    s.drums(d, (0, 2), dict(k='X..x..x...x..x..', s='....X..o.o..X..o', h='xoxoxoxoxoxoxoxo', c='....x.......x...'))
    s.drums(d, (1, 3), dict(k='X..x......x..x..', s='....X..o.o..X...', h='xoxoxo.oxoxoxo.o', o='......x.......x.', b='..x...x...x...x.'))
    return s


def fronton():                          # triki-rock de cancha
    s = Track('fronton', 160, ('G D Em C G D C D', 'Em C G D Em C D D'), (
        '''G5.2 B5.2 D6.2 B5.2 G5.2 A5.2 B5.4 | A5.2 F#5.2 D5.2 F#5.2 A5.2 B5.2 A5.4 | G5.2 B5.2 E6.2 B5.2 G5.2 F#5.2 E5.4 | E5.2 G5.2 C6.2 G5.2 E5.4 G5.4 |
           G5.2 B5.2 D6.2 B5.2 G5.2 A5.2 B5.4 | A5.2 F#5.2 A5.2 C6.2 B5.2 A5.2 F#5.4 | E5.2 G5.2 C6.2 E6.2 D6.2 C6.2 A5.4 | D6.4 C6.2 A5.2 F#5.4 D5.4''',
        '''E5.4 G5.4 B5.6 A5.2 | G5.4 E5.4 C5.6 E5.2 | D5.4 G5.4 B5.6 C6.2 | A5.12 F#5.4 | E5.4 G5.4 B5.4 E6.4 | D6.4 C6.4 G5.4 E5.4 | F#5.4 A5.4 D6.4 F#6.4 | A5.4 F#5.4 D5.8'''), 0)
    s.lead(s.part('lead', 21, 'lead', -0.1, 0.18, 'lead'), (0, 1, 2)); s.lead(s.parts['lead']['notes'], (3,), first=64)
    s.lead(s.part('second', 72, 'second', 0.35, 0.25), (2, 3), shift=0, vel=88)
    g = s.part('guitar', 29, 'chords', 0.35, 0.08, 'comp'); s.comp(g, (0, 2), 'x.X.x.X.x.X.x.X.', power=True, gate=0.6); s.comp(g, (1, 3), 'X---x-x-X---x-x-', power=True, gate=0.9)
    s.comp(s.part('acoustic', 25, 'pad', -0.4, 0.12), ALL, 'x.xxx.xxx.xxx.xx', 60, 80, 0.8, 0.06)
    s.bass(s.part('bass', 33, 'bass', 0, 0.02, 'bass'), ALL, 'R.R.5.5.', gate=0.95)
    d = s.part('drums', 0, 'drums', 0, 0.08, 'drums', 128)
    s.drums(d, (0, 2), dict(k='X.......X.......', s='....X.......X...', h='x.x.x.x.x.x.x.x.', b='x.xxx.xxx.xxx.xx'))
    s.drums(d, (1,), dict(k='X.....x.X.......', s='....X.......X...', r='x.x.x.x.x.x.x.x.', b='....x.......x...'))
    s.drums(d, (3,), dict(k='X...X...X...X...', s='..o...o.X.o...oo', c='....x.......x...'), 'ssssssss')
    return s


def calle():                            # Santa Isabel: ritmo de barrio con guitarra española
    s = Track('calle', 106, ('Am G F E Am G F E', 'Dm Am E Am Dm Am F E'), (
        '''A4.2 B4.1 C5.1 E5.4 D5.1 C5.1 B4.2 C5.4 | B4.2 C5.1 D5.1 G5.4 F5.1 E5.1 D5.2 B4.4 | A4.2 C5.1 F5.1 A5.4 G5.1 F5.1 E5.2 C5.4 | G#4.2 B4.1 E5.1 F5.2 E5.2 D5.2 B4.2 G#4.4 |
           C5.2 E5.2 A5.4 G5.2 E5.2 C5.4 | B4.2 D5.2 G5.4 F5.2 D5.2 B4.4 | A5.3 G5.1 F5.2 E5.2 F5.4 A5.4 | G#5.4 F5.2 E5.2 B4.4 E5.4''',
        '''F5.6 E5.2 D5.4 A4.4 | E5.6 D5.2 C5.4 A4.4 | D5.4 B4.4 G#4.4 B4.4 | C5.4 B4.2 C5.2 A4.8 | F5.4 A5.4 D6.6 C6.2 | C6.4 A5.4 E5.8 | A5.4 G5.2 F5.2 C5.4 F5.4 | E5.4 F5.4 G#5.4 B5.4'''), 25, 0.1)
    s.lead(s.part('lead', 24, 'lead', 0.05, 0.22, 'pluck'), (0, 1, 2)); s.lead(s.parts['lead']['notes'], (3,), last=64)
    s.lead(s.part('second', 48, 'second', -0.3, 0.35), (1, 3), vel=92, gate=1.0); s.lead(s.parts['second']['notes'], (2,), harmony=True, vel=88)
    s.comp(s.part('stabs', 4, 'chords', 0.35, 0.18, 'comp'), ALL, 'X..x..x...x.....', 60, 86, 0.6)
    s.comp(s.part('strings', 49, 'pad', -0.2, 0.35), ALL, 'x---------------', 60, 80, 1.0)
    s.arp(s.part('guitar', 24, 'arp', -0.45, 0.2), (0, 2, 3), '02132132', 2, 57, 78, 0.9)
    b = s.part('bass', 38, 'bass', 0, 0.02, 'bass'); s.bass(b, (0, 2), 'R--R..R...5.7.8.', gate=0.85); s.bass(b, (1, 3), 'R-----R.R---5.R.', gate=0.9)
    d = s.part('drums', 25, 'drums', 0, 0.08, 'drums', 128)
    s.drums(d, (0, 2), dict(k='X..x..x...X..x..', s='....X.......X..o', c='....x.......x...', h='x.xxx.x.x.xxx.xo'))
    s.drums(d, (1, 3), dict(k='X.....x...X.x...', s='....X..o.o..X...', h='x.x.x.xxx.x.x.xx', o='..............x.', w='...x..x....x..x.'))
    return s


def villa():                            # Villa Cuelebre: epopeya del dragón
    s = Track('villa', 148, ('Dm Bb C Dm Dm Bb Gm A', 'F C Gm Dm Bb F Gm A'), (
        '''D5.6 E5.2 F5.4 A5.4 | Bb5.6 A5.2 F5.4 D5.4 | G5.6 F5.2 E5.4 C5.4 | D5.4 E5.4 F5.4 E5.4 | D5.6 E5.2 F5.4 A5.4 | D6.6 C6.2 Bb5.4 F5.4 | G5.4 Bb5.4 D6.4 Bb5.4 | A5.8 C#5.4 E5.4''',
        '''A5.8 C6.4 A5.4 | G5.8 E5.4 G5.4 | Bb5.6 A5.2 G5.4 D5.4 | A5.8 F5.4 D5.4 | F5.4 Bb5.4 D6.8 | C6.4 A5.4 F5.8 | G5.4 A5.4 Bb5.4 G5.4 | E5.4 A5.4 C#6.4 E6.4'''), 48)
    s.lead(s.part('lead', 60, 'lead', -0.1, 0.35, 'lead'), (0, 1, 2), shift=-12); s.lead(s.parts['lead']['notes'], (3,), first=64, shift=-12)
    s.lead(s.part('second', 56, 'second', 0.25, 0.35), (1, 2, 3), vel=96)
    s.arp(s.part('ostinato', 48, 'arp', 0.4, 0.3), ALL, '0102010301020103', 1, 62, 82, 0.7)
    s.comp(s.part('choir', 52, 'pad', -0.2, 0.45), ALL, 'x---------------', 64, 88, 1.0)
    s.comp(s.part('low', 30, 'chords', 0.3, 0.1, 'comp'), ALL, 'X..x..x.X..x..x.', power=True, gate=0.6)
    s.bass(s.part('bass', 34, 'bass', 0, 0.03, 'bass'), ALL, 'R..R..R.R..R..5.', gate=0.9)
    t = s.part('taiko', 116, 'second', 0, 0.3)
    for sec in range(4):
        for bar in range(8):
            for k, v in ((0, 118), (3, 90), (6, 100), (8, 112), (11, 90), (14, 100)):
                t.append((sec * 128 + bar * 16 + k, 2, 45 if k in (0, 8) else 52, v))
    bell = s.part('bell', 14, 'arp', 0.1, 0.4); s.comp(bell, (0, 2), 'x...............', 62, 86, 6)
    d = s.part('drums', 16, 'drums', 0, 0.12, 'drums', 128)
    s.drums(d, (0, 2), dict(k='X..x..x.X..x..x.', s='....X.......X...', h='x.x.x.x.x.x.x.x.'))
    s.drums(d, (1,), dict(k='X..x..x.X..x..x.', s='....X.......X..x', r='x.x.x.x.x.x.x.x.'))
    s.drums(d, (3,), dict(k='X.......X.......', s='........X.......', l='...x..x....x..x.'), 'ssssssss')
    return s


def pino():                             # La parcela: rumba con palmas
    s = Track('pino', 116, ('Bm A G F# Bm A G F#', 'D A Em Bm G D Em F#'), (
        '''F#5.3 F#5.1 G5.2 F#5.2 E5.2 D5.2 B4.4 | E5.3 E5.1 F#5.2 E5.2 D5.2 C#5.2 A4.4 | D5.3 D5.1 E5.2 D5.2 B4.2 D5.2 G5.4 | F#5.4 E5.2 C#5.2 A#4.8 |
           B5.3 B5.1 C#6.2 B5.2 A5.2 F#5.2 D5.4 | A5.3 A5.1 B5.2 A5.2 G5.2 E5.2 C#5.4 | G5.3 F#5.1 E5.2 D5.2 B4.4 D5.4 | C#5.4 E5.2 F#5.2 A#5.8''',
        '''F#5.4 A5.4 F#5.4 D5.4 | E5.6 C#5.2 A4.4 E5.4 | G5.4 B5.4 G5.4 E5.4 | F#5.6 D5.2 B4.8 | B5.4 D6.4 B5.4 G5.4 | A5.6 F#5.2 D5.8 | G5.4 F#5.4 E5.4 G5.4 | F#5.4 A#5.4 C#6.8'''), 0)
    s.lead(s.part('lead', 56, 'lead', 0.05, 0.22, 'lead'), (0, 1)); s.lead(s.parts['lead']['notes'], (3,), first=64)
    s.lead(s.part('solo', 24, 'lead', -0.15, 0.2), (2, 3), vel=112)
    s.lead(s.part('second', 57, 'second', 0.35, 0.25), (1, 2), harmony=True, vel=90)
    s.comp(s.part('strum', 24, 'chords', 0.35, 0.1, 'comp'), ALL, 'X.xxX.xxX.x.X.xx', 59, 88, 0.8, 0.07)
    s.comp(s.part('strum2', 25, 'pad', -0.45, 0.1), ALL, 'x.x.xxx.x.xxx.x.', 64, 78, 0.7, 0.05)
    s.bass(s.part('bass', 32, 'bass', 0, 0.03, 'bass'), ALL, 'R--5..8.R--5..5.', gate=0.85)
    d = s.part('drums', 0, 'drums', 0, 0.1, 'drums', 128)
    pal = 'x..x..x.x.x.x.x.'
    s.drums(d, (0, 2), dict(k='X......xX......x', c=pal, v='..x...x...x...x.', Q='x.....x.....x...', x='xoxoxoxoxoxoxoxo', g='....x.......x...'))
    s.drums(d, (1, 3), dict(k='X.....x.X.....x.', s='....X.......X...', c=pal, v='..x..xx...x..xx.', x='xoxoxoxoxoxoxoxo', w='x...x...x...x...'))
    return s


def playa():                            # surf de paseo marítimo
    s = Track('playa', 168, ('A D A E A D E A', 'F#m D A E F#m D E E'), (
        '''A4.2 C#5.2 E5.2 A5.4 E5.2 F#5.2 E5.2 | D5.2 F#5.2 A5.2 D6.4 A5.2 B5.2 A5.2 | C#6.4 B5.2 A5.4 E5.2 C#5.4 | E5.2 G#5.2 B5.2 G#5.4 F#5.2 E5.4 |
           A4.2 C#5.2 E5.2 A5.4 E5.2 F#5.2 E5.2 | D5.2 F#5.2 A5.2 D6.4 A5.2 B5.2 A5.2 | B5.2 B5.2 A5.2 G#5.4 F#5.2 E5.2 G#5.2 | A5.8 E5.4 A4.4''',
        '''A5.6 G#5.2 F#5.4 C#5.4 | F#5.6 E5.2 D5.4 A4.4 | E5.4 A5.4 C#6.6 B5.2 | B5.12 G#5.4 | A5.4 C#6.4 F#6.6 E6.2 | D6.4 A5.4 F#5.8 | E5.4 G#5.4 B5.4 D6.4 | E6.8 B5.4 G#5.4'''), 0)
    s.lead(s.part('lead', 27, 'lead', -0.05, 0.4, 'lead'), (0, 1, 2)); s.lead(s.parts['lead']['notes'], (3,), first=64)
    s.lead(s.part('second', 114, 'second', 0.35, 0.3), (1, 2, 3), vel=94)
    s.comp(s.part('organ', 16, 'pad', -0.35, 0.2), ALL, 'x-------x-------', 64, 78, 0.95)
    s.comp(s.part('guitar', 27, 'chords', 0.4, 0.25, 'comp'), ALL, '..X...X...X...X.', 62, 88, 0.5, 0.05)
    s.bass(s.part('bass', 34, 'bass', 0, 0.03, 'bass'), ALL, 'R.R.3.5.', gate=0.9); 
    d = s.part('drums', 0, 'drums', 0, 0.12, 'drums', 128)
    s.drums(d, (0, 2), dict(k='X.....x.X.......', s='....X.x.....X...', r='x.x.x.x.x.x.x.x.'))
    s.drums(d, (1,), dict(k='X.....x.X.....x.', s='....X.......X...', h='x.x.x.x.x.x.x.x.', b='..x...x...x...x.'))
    s.drums(d, (3,), dict(k='X.......X.......', T='x..x..x.x..x..x.', l='....x.......x...', s='....x.......x...'), 'ssssssss')
    return s


def zurich():                           # trance de reloj suizo
    s = Track('zurich', 138, ('Cm Ab Eb Bb Cm Ab Eb Bb', 'Fm Cm Ab Bb Fm Cm G G'), (
        '''C5.2 Eb5.2 G5.4 F5.2 Eb5.2 D5.4 | C5.2 Eb5.2 Ab5.4 G5.2 F5.2 Eb5.4 | Bb4.2 Eb5.2 G5.4 Bb5.4 G5.4 | F5.8 D5.4 Bb4.4 |
           C5.2 Eb5.2 G5.4 C6.4 Bb5.4 | Ab5.6 G5.2 Eb5.4 C5.4 | G5.4 Bb5.4 Eb6.4 D6.4 | Bb5.8 F5.4 D5.4''',
        '''Ab5.4 G5.4 F5.4 C5.4 | G5.4 Eb5.4 C5.8 | Eb5.4 Ab5.4 C6.6 Bb5.2 | D6.8 Bb5.8 | C6.4 Ab5.4 F5.4 Ab5.4 | Eb6.4 C6.4 G5.8 | B5.4 D6.4 G6.4 F6.4 | D6.8 B5.4 G5.4'''), 26)
    s.lead(s.part('lead', 81, 'lead', 0, 0.35, 'lead'), (0, 1, 2)); s.lead(s.parts['lead']['notes'], (3,), first=64)
    s.lead(s.part('second', 9, 'second', 0.3, 0.4), (1, 2, 3), vel=92)
    s.arp(s.part('arp', 80, 'arp', -0.4, 0.3), ALL, '0213021302130214', 1, 67, 78, 0.55)
    s.comp(s.part('pad', 90, 'pad', 0.2, 0.4), ALL, 'x---------------', 62, 84, 1.0)
    s.comp(s.part('stab', 62, 'chords', 0.35, 0.2, 'comp'), ALL, '..X...X...X...X.', 62, 88, 0.6)
    s.bass(s.part('bass', 38, 'bass', 0, 0.02, 'bass'), ALL, '.RRR.RRR.RRR.R5R', gate=0.7)
    clock = s.part('clock', 115, 'arp', 0.1, 0.15)
    for k in range(32 * 4):
        clock.append((k * 4, 1, 88 if k % 2 else 84, 90))
    d = s.part('drums', 26, 'drums', 0, 0.06, 'drums', 128)
    s.drums(d, (0, 1, 2), dict(k='X...X...X...X...', c='....x.......x...', o='..x...x...x...x.', h='xoxoxoxoxoxoxoxo'))
    s.drums(d, (3,), dict(k='X...X...X...X.x.', s='............x.x.', h='x.x.x.x.x.x.x.x.'), 'ssssssss')
    return s


def guadaiza():                         # Guadaiza: ska de recreo
    s = Track('guadaiza', 156, ('F Dm Bb C F Dm Gm C', 'Bb C Am Dm Bb C F C'), (
        '''C5.2 F5.2 A5.3 G5.1 F5.2 A5.2 C6.4 | A5.3 G5.1 F5.2 D5.2 F5.4 A4.4 | Bb4.2 D5.2 F5.3 G5.1 F5.2 D5.2 Bb4.4 | C5.2 E5.2 G5.4 Bb5.2 A5.2 G5.4 |
           C5.2 F5.2 A5.3 G5.1 F5.2 A5.2 C6.4 | D6.3 C6.1 A5.2 F5.2 D5.4 F5.4 | G5.2 Bb5.2 D6.3 C6.1 Bb5.4 G5.4 | E5.2 G5.2 C6.4 Bb5.2 G5.2 E5.4''',
        '''D6.6 C6.2 Bb5.4 F5.4 | E5.4 G5.4 C6.6 Bb5.2 | A5.6 G5.2 E5.4 C5.4 | D5.4 F5.4 A5.8 | Bb5.4 D6.4 F6.6 D6.2 | E6.4 C6.4 G5.4 E5.4 | F5.4 A5.4 C6.4 F6.4 | E6.6 D6.2 C6.4 G5.4'''), 57, 0.08)
    s.lead(s.part('lead', 56, 'lead', 0.05, 0.2, 'lead'), (0, 1, 2)); s.lead(s.parts['lead']['notes'], (3,), first=64)
    s.lead(s.part('second', 66, 'second', -0.35, 0.22), (1, 2, 3), harmony=True, vel=92)
    s.lead(s.part('bone', 57, 'second', 0.35, 0.22), (3,), shift=-12, vel=90)
    s.comp(s.part('skank', 27, 'chords', 0.4, 0.08, 'comp'), ALL, '..X...X...X...X.', 64, 90, 0.4, 0.05)
    s.comp(s.part('organ', 17, 'pad', -0.4, 0.15), ALL, '..xx..xx..xx..xx', 60, 78, 0.6)
    b = s.part('bass', 33, 'bass', 0, 0.02, 'bass'); s.bass(b, (0, 2), 'R.3.5.8.R.5.3.5.', gate=0.95); s.bass(b, (1, 3), 'R.R.5.5.8.8.5.3.', gate=0.95)
    d = s.part('drums', 0, 'drums', 0, 0.08, 'drums', 128)
    s.drums(d, (0, 2), dict(k='....X.......X...', s='....X.......X..o', h='x.x.x.x.x.x.x.x.', o='..............x.'))
    s.drums(d, (1,), dict(k='X...X...X...X...', s='....X..o....X.o.', r='x.x.x.x.x.x.x.x.', b='..x...x...x...x.'))
    s.drums(d, (3,), dict(k='X...X...X...X...', s='....X.......X...', c='....x.......x...', h='x.x.x.x.x.x.x.x.', w='x..x..x...x.x...'), 'ssssssss')
    return s


def fuente():                           # Fuentenueva: rock de fin de curso con sintetizador
    s = Track('fuente', 132, ('Em C G D Em C Am B7', 'C D Bm Em C D Am B7'), (
        '''-.2 B4.2 E5.2 F#5.2 G5.4 F#5.2 E5.2 | E5.6 D5.2 C5.4 G4.4 | -.2 B4.2 D5.2 G5.2 B5.4 A5.2 G5.2 | A5.6 G5.2 F#5.4 D5.4 |
           -.2 B4.2 E5.2 F#5.2 G5.4 A5.2 B5.2 | C6.6 B5.2 G5.4 E5.4 | A5.4 C6.2 B5.2 A5.4 E5.4 | F#5.6 D#5.2 B4.8''',
        '''E5.4 G5.4 C6.6 B5.2 | A5.4 F#5.4 D5.4 A5.4 | B5.6 A5.2 F#5.4 D5.4 | E5.4 G5.4 B5.8 | C6.4 E6.4 D6.4 C6.4 | D6.6 C6.2 A5.4 F#5.4 | E5.4 A5.4 C6.4 E6.4 | D#6.6 B5.2 A5.4 F#5.4'''), 16)
    s.lead(s.part('lead', 81, 'lead', -0.05, 0.28, 'lead'), (0, 1, 2)); s.lead(s.parts['lead']['notes'], (3,), first=64)
    s.lead(s.part('second', 29, 'second', 0.3, 0.25), (1, 2, 3), harmony=True, vel=92)
    s.comp(s.part('piano', 1, 'chords', -0.35, 0.18, 'comp'), ALL, 'X..x..x.X..x..x.', 64, 86, 0.8)
    g = s.part('guitar', 28, 'arp', 0.45, 0.12); s.arp(g, (0, 2), '0.1.2.1.'.replace('.', '0'), 1, 57, 74, 0.45); s.arp(g, (1, 3), '01232123', 2, 64, 80, 0.8)
    s.comp(s.part('pad', 89, 'pad', 0.15, 0.4), ALL, 'x---------------', 62, 84, 1.0)
    b = s.part('bass', 34, 'bass', 0, 0.02, 'bass'); s.bass(b, (0, 2), 'R.RR..R.R.RR5.7.', gate=0.8); s.bass(b, (1, 3), 'RRRRRRR5', gate=0.85)
    d = s.part('drums', 16, 'drums', 0, 0.08, 'drums', 128)
    s.drums(d, (0, 2), dict(k='X..x..x...X.x...', s='....X..o....X..o', h='x.xxx.xxx.xxx.xx'))
    s.drums(d, (1,), dict(k='X.....x.X.x.....', s='....X.......X...', r='x.x.x.x.x.x.x.x.', b='....x.......x...'))
    s.drums(d, (3,), dict(k='X...X...X...X...', c='....x.......x...', s='....x..o....x.xx', o='..x...x...x...x.'), 'ssssssss')
    return s


def tresb():                            # 3B: latin house de fiesta en casa
    s = Track('tresb', 126, ('Am F C G Am F Dm E7', 'F G Em Am Dm G C E7'), (
        '''A5.3 C6.3 E6.2 D6.4 C6.4 | A5.3 C6.3 F5.2 A5.8 | G5.3 C6.3 E6.2 D6.4 C6.4 | B5.6 G5.2 D5.4 G5.4 |
           A5.3 C6.3 E6.2 G6.4 E6.4 | F6.3 E6.3 C6.2 A5.8 | D6.3 C6.3 A5.2 F5.4 A5.4 | G#5.4 B5.4 E6.8''',
        '''C6.6 A5.2 F5.4 A5.4 | B5.6 G5.2 D6.4 B5.4 | G5.6 B5.2 E6.4 D6.4 | C6.8 A5.4 E5.4 | F5.4 A5.4 D6.6 C6.2 | B5.4 D6.4 G5.4 B5.4 | C6.6 D6.2 E6.4 G6.4 | G#5.6 B5.2 E6.4 D6.4'''), 16)
    s.lead(s.part('lead', 56, 'lead', 0.05, 0.25, 'lead'), (0, 1, 2)); s.lead(s.parts['lead']['notes'], (3,), first=64)
    s.lead(s.part('second', 66, 'second', 0.35, 0.25), (1, 2, 3), harmony=True, vel=90)
    s.comp(s.part('piano', 1, 'chords', -0.3, 0.16, 'comp'), ALL, 'X..X..X..X.X..X.', 67, 88, 0.6)
    s.arp(s.part('steel', 114, 'arp', 0.45, 0.25), (1, 3), '01232123', 2, 69, 74, 0.6)
    s.comp(s.part('pad', 89, 'pad', 0.15, 0.4), ALL, 'x---------------', 62, 80, 1.0)
    b = s.part('bass', 38, 'bass', 0, 0.02, 'bass'); s.bass(b, (0, 2), '..R...R...R...8.', gate=0.8); s.bass(b, (1, 3), 'R..R..5.R..R..8.', gate=0.85)
    d = s.part('drums', 24, 'drums', 0, 0.08, 'drums', 126)
    s.drums(d, (0,), dict(k='X...X...X...X...', o='..x...x...x...x.', c='....x.......x...', h='x.xxx.xxx.xxx.xx'))
    s.drums(d, (1, 2), dict(k='X...X...X...X...', o='..x...x...x...x.', c='....X.......X...', w='x..x..x...x.x...', h='x.xxx.xxx.xxx.xx'))
    s.drums(d, (3,), dict(k='X...X...X...X...', o='..X...X...X...X.', c='....X.......X..x', w='x..x..x...x.x...', r='x.x.x.x.x.x.x.x.'), 'ssssssss')
    return s


def victory():
    s = Track('victory', 126, ('C G Am F C G F G', 'C G Am F C G F G'), (
        '''E5.3 E5.1 F5.2 G5.2 C6.4 G5.4 | D5.3 D5.1 E5.2 G5.2 B5.4 G5.4 | C6.4 B5.2 A5.2 E5.8 | A5.4 G5.2 F5.2 C5.4 F5.4 |
           E5.3 E5.1 F5.2 G5.2 C6.4 E6.4 | D6.6 B5.2 G5.8 | A5.4 C6.4 F6.4 C6.4 | D6.4 B5.4 G5.8''',) * 2, 0, bars=16)
    s.plan = s.plan[:2]
    s.lead(s.part('lead', 61, 'lead', 0, 0.3, 'lead'), (0, 1))
    s.lead(s.part('second', 56, 'second', 0.3, 0.3), (1,), harmony=True, vel=92)
    s.comp(s.part('piano', 0, 'chords', -0.3, 0.15, 'comp'), (0, 1), 'x..x..x.x..x..x.', 64, 86, 0.7)
    s.comp(s.part('strings', 48, 'pad', 0.2, 0.35), (0, 1), 'x---------------', 66, 84, 1.0)
    s.bass(s.part('bass', 33, 'bass', 0, 0.03, 'bass'), (0, 1), 'R.R.5.R.', gate=0.9)
    d = s.part('drums', 16, 'drums', 0, 0.1, 'drums', 128)
    s.drums(d, (0, 1), dict(k='X..x..x.X..x....', s='....X.......X...', h='x.x.x.x.x.x.x.x.', b='....x.......x...'))
    return s


def tracks():
    return [f() for f in (menu, select, fronton, calle, villa, pino, playa, zurich, guadaiza, fuente, tresb, victory)]


# Remates sueltos: (bpm, semicorcheas, [(programa, banco, volumen, paneo, [(t, dur, notas, vel)])])
STINGS = {
    'sting_ko': (120, 20, [
        (55, 0, -14, 0, [(0, 4, 'E4 B3 E3', 120)]), (47, 0, -13, 0, [(0, 4, 'E2', 124), (3, 1, 'E2', 90), (4, 6, 'B1', 118)]),
        (30, 0, -17, 0.2, [(0, 12, 'E2 B2 E3', 116)]), (61, 0, -17, -0.2, [(0, 2, 'E4 G4 B4', 112), (4, 8, 'D#4 F#4 B4', 116)]), (49, 128, -20, 0, [])]),
    'sting_victory': (126, 32, [
        (61, 0, -13, 0, [(0, 2, 'C4 E4 G4', 110), (3, 1, 'C4 E4 G4', 100), (4, 4, 'E4 G4 C5', 116), (8, 4, 'F4 A4 C5', 112), (12, 4, 'G4 B4 D5', 114), (16, 14, 'G4 C5 E5', 122)]),
        (56, 0, -17, 0.3, [(16, 2, 'G5', 110), (18, 2, 'A5', 110), (20, 10, 'C6', 118)]),
        (48, 0, -19, -0.2, [(0, 8, 'C3 G3 E4', 100), (8, 4, 'F3 C4 A4', 100), (12, 4, 'G3 D4 B4', 104), (16, 14, 'C3 G3 C4 E4', 112)]),
        (47, 0, -16, 0, [(0, 3, 'C3', 116), (4, 3, 'C3', 116), (8, 3, 'F2', 114), (12, 3, 'G2', 116), (16, 12, 'C2', 124)])]),
    'sting_round': (140, 10, [
        (55, 0, -14, 0, [(0, 4, 'E3 B3 E4', 116)]), (116, 0, -15, 0, [(0, 4, 'E2', 120), (2, 1, 'E3', 92), (3, 1, 'E3', 100), (4, 4, 'E2', 122)]),
        (30, 0, -19, 0, [(0, 3, 'E2 B2 E3', 110), (4, 5, 'E2 B2 E3', 116)])]),
}
