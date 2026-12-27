"""Build the chip score, drum player and visual cues for UNDERTOW."""
import argparse
import math
from pathlib import Path

import patches as p
from synth import Song, midi, L, R, C, END


def chord(text):
    return tuple(map(midi, text.split()))


# The pedal, middle voices and upper extensions sit in different registers.
# Their order here also gives the rising and falling arpeggio inversions.
Fsm = chord('F#1 A3 C#4 E4 F#4 G#4')
D = chord('D2 A3 C#4 D4 E4 F#4')
A = chord('A1 E3 A3 B3 C#4 E4')
E = chord('E2 G#3 B3 E4 F#4 B4')
Bm = chord('B1 F#3 A3 B3 C#4 D4')
Cs = chord('C#2 G#3 B3 C#4 F4 G#4')
Csm = chord('C#2 G#3 B3 C#4 E4 G#4')
Fs = chord('F#1 A#3 C#4 F4 F#4 G#4')
G = chord('G1 G3 B3 D4 F#4 A4')
Ac = chord('C#2 A3 B3 C#4 E4 A4')
Ed = chord('D2 G#3 B3 D4 E4 F#4')
Ad = chord('D2 A3 C#4 E4 F#4 A4')
HOME = Fsm, D, A, E, Fsm, D, Bm, Cs


def up(harmony, shift):
    return tuple(note + shift for note in harmony)


def beat(song, bar, style, *, end=16, fill=0, crash=False, swing=0):
    """Broken kick cells. A hat can move a tick late without moving the snare."""
    i = bar % 4
    start = bar * 96
    kicks, snares, ghost, loudness = {
        'rush': (((0, 7, 10), (0, 3, 7, 10), (0, 6, 9), (0, 3, 7, 10, 14)),
                 (4, 12), (15,), 6),
        'hero': (((0, 4, 8, 12), (0, 4, 8, 12, 15), (0, 4, 8, 12), (0, 4, 8, 11)),
                 (4, 12), (), 5),
        'ghost': (((0, 11), (0, 6, 10), (0, 10), (0, 3, 11)),
                  (8,), (15,), 9),
        'mirror': (((0, 3, 10), (0, 6, 9, 14), (0, 7, 10), (0, 6, 10, 13)),
                   (4, 12), (7, 15), 6),
        'gallop': (((0, 2, 6, 10), (0, 3, 6, 9, 14), (0, 2, 7, 10), (0, 6, 8, 10)),
                   (4, 12), (11,), 6),
        'peak': (((0, 4, 8, 12), (0, 4, 8, 12, 15), (0, 4, 8, 12), (0, 4, 8, 10, 12)),
                 (4, 12), (7,), 5)
    }[style]
    for step in range(end):
        t = start + step * 6
        late = t + (swing if step & 1 else 0)
        if step in kicks[i]:
            song.drum(t, 'kick')
        if step in snares:
            song.drum(t, 'snare')
        elif step in ghost and (step % 4 != 3 or i in (0, 2)):
            song.drum(late, 'ghost')
        if getattr(song, 'airy', False):
            # Open hats between the beats, a splash behind the backbeat and
            # light sixteenths. The accents below still drive the pictures.
            if step in snares:
                song.hat(t, 9, loudness-3, 12, period=7)
            elif step % 4 == 2:
                song.hat(t, 12 if style in ('hero', 'peak') else 8, loudness-3, 10)
            elif step % 4 == 0:
                song.hat(t, 4, loudness, 9)
            elif (step + i) % 4 == 1 or style in ('peak', 'rush'):
                song.hat(late, 3, loudness+1, 7)
            if step % 4 == 2:
                song.accent(t, 6, 7)
        elif step % 4 == 2:
            song.hiss(t, 9 if style in ('hero', 'peak') else 6, loudness, 8)
            song.accent(t, 6, 7)
        elif step % 4 == 0:
            song.hiss(t, 5, loudness + 2, 7, 0xe5 if step in snares else 0xe4)
        elif (step + i) % 4 == 1 or style in ('peak', 'rush'):
            song.hiss(late, 3, loudness + 4, 5)
    if crash:
        if getattr(song, 'airy', False):
            song.hat(start, 12, 0, 5, period=4)
        else:
            song.hiss(start, 30, 2, 11)
        song.accent(start, 15, 23)
    if fill:
        hits = {
            1: ((12, 'snare'), (13, 'knock'), (14, 'snare'), (15, 'rim')),
            2: ((10, 'snare'), (11.5, 'ghost'), (12, 'kick'), (13, 'snare'), (14, 'snare')),
            3: ((12, 'knock'), (13, 'rim'), (14, 'knock'), (14.5, 'rim'), (15, 'knock')),
            4: ((8, 'snare'), (10, 'snare'), (11, 'kick'), (12, 'ghost'), (13, 'snare')),
        }
        for step, kit in hits[fill]:
            song.drum(start + round(step*6), kit)


def pads(song, bar, notes, patch=p.air, level=0, length=94, duck=0, wide=True):
    for i, n in enumerate(notes):
        t = bar * 96
        song.note(1+i, t, length, n + (.027 if i else -.027), patch, level,
                  (L, R)[i] if wide else C, duck=duck, lfo=2)


def run(song, bar, harmony, pattern, *, voice=p.prism, level=3, ch=3, octave=0,
        step=6, offset=0, length=5, width=True, swing=0, duck=.2, echo=False):
    """A cross-pan sequencer. An uppercase step adds an octave."""
    # Leave space for the lead in the denser sections. These backing
    # notes do not carry the attack envelopes used by the visuals.
    sparse = song.mix == 'B' and (8 <= bar < 24 or 104 <= bar < 118)
    for i, token in enumerate(pattern):
        if token == '.' or (sparse and i % 8 == 7):
            continue
        t = 96*bar + offset + i*step + (swing if i & 1 else 0)
        n = harmony[int(token, 16) if token.isdigit() else ord(token)-64] + octave
        if token.isupper():
            n += 12
        pan = (L, R, R, L)[(i + bar) % 4] if width else C
        shade = {'original': 0, 'A': 1, 'B': 3}[song.mix] - 2*(song.shiny)
        song.note(ch, t, length, n, voice, level + (1, 4, 0, 3)[i % 4] + shade, pan,
                  duck=duck, color=shade)
        if echo:
            song.tone(1, t + 18, 8, n, 13, 3)


def riff(song, bar, harmony, pattern, *, voice=p.drive, level=0, spring=1, duck=.8,
         length=5, tight=False, shade=0):
    """R is the root, o the octave, f a fifth, and a dash ties the note."""
    steps = {'R': 0, 'r': 0, 'o': 12, 'O': 12, 'f': 7, 'u': 10, 'a': 11,
             'd': -2, 'c': -1, 't': 3, 'h': 5, 'm': 1}
    for i, tag in enumerate(pattern):
        if tag in '.-':
            continue
        t = 96*bar + i*6
        hold = 0
        while i + hold + 1 < len(pattern) and pattern[i + hold + 1] == '-':
            hold += 1
        n = harmony[0] + steps[tag]
        if n < 28:
            n += 12
        song.note(0, t, length + 6*hold, n, voice, level + (0 if tag.isupper() else 2),
                  bend=spring if tag.isupper() else 0, slide=2, duck=duck,
                  breath=1, color=shade + (3 if tight and i & 1 else 0))
        song.accent(t, 6 if tag.isupper() else 4, 10, True)


def phrase(song, bar, melody, *, voice=p.crest, level=0, ch=4, pan=C, shift=0,
           speed=6, delay=0, echo=True, scoop=0, vibrato=.13, double=False):
    """A compact monophonic part in sixteenths (start, length, pitch, bend)."""
    soften = {'original': 0, 'A': 2, 'B': 5}[song.mix]
    delay_level = {'original': 12, 'A': 13, 'B': 14}[song.mix]
    if song.bright:
        delay_level = 13
    if song.shiny:
        soften = 2
    for event in melody:
        step, beats, name, *ornament = event
        t = bar * 96 + round(step * speed) + delay
        n = midi(name) + shift
        bend = ornament[0] if ornament else scoop
        length = max(2, round(beats * speed) - 1)
        att = level + (1 if beats < 3 else 0)
        song.note(ch, t, length, n, voice, att, pan, bend=bend,
                  slide=min(5, max(2, length//3)), vib=vibrato, duck=.22, breath=1,
                  color=soften)
        song.accent(t, 10 if beats >= 3 else 7, 13 if beats >= 3 else 7)
        if echo:
            song.tone(0, t+18, min(18, length), n, delay_level, 4, vibrato=.06)
        if double and (song.mix != 'B' or beats >= 3):
            song.tone(2, t, min(15, length), n+12, delay_level, 4, vibrato=.04)


# The crest rises a fourth, falls in two steps, then hangs on a ninth over D.
# The opening exposes just the first half, stretched to twice its length.
CREST = (
    ((0, 4, 'C#5', -2), (5, 2, 'F#5', -1), (8, 3, 'E5'), (11, 2, 'C#5'), (14, 2, 'A4')),
    ((0, 3, 'B4'), (3, 2, 'A4'), (6, 5, 'F#4', 1), (12, 2, 'G#4'), (14, 2, 'A4')),
    ((0, 4, 'C#5', -.5), (5, 2, 'E5'), (8, 3, 'B4'), (11, 2, 'A4'), (14, 2, 'C#5')),
    ((0, 5, 'B4'), (6, 2, 'G#4'), (9, 2, 'B4'), (12, 2, 'G#4'), (14, 2, 'E4')),
    ((0, 4, 'C#5', -2), (5, 2, 'F#5'), (8, 3, 'E5'), (11, 2, 'C#5'), (14, 2, 'E5')),
    ((0, 7, 'F#5', -1), (8, 2, 'A5', -2), (11, 2, 'G#5'), (14, 2, 'F#5')),
    ((0, 3, 'E5'), (4, 2, 'D5'), (6, 3, 'B4'), (10, 3, 'A4'), (14, 2, 'F#4')),
    ((0, 3, 'G#4'), (3, 2, 'B4'), (6, 3, 'C#5', -1), (9, 2, 'D#5'), (12, 3, 'F5')),
)


def surf(s, start, end, level, span=192):
    """Slow waves of bright noise in the gaps of a quiet scene."""
    if not s.airy:
        return
    for t in range(start*96, end*96, span):
        if s.free(s.noise, t, span-6) and s.free(s.hats, t, span-6):
            s.hat(t, span-6, level, 14-level, rise=span*2//5, period=6)


def shaker(s, bar, pattern, level):
    """Soft bright ticks on an eighth-note grid. No visual accents."""
    if not s.airy:
        return
    for i, mark in enumerate(pattern):
        t = bar*96 + i*12
        if mark != '.' and s.free(s.noise, t, 6):
            s.hat(t, 6, level - 2*(mark == 'X'), 5)


def twinkle(s, bar, harmony, pattern, level=12):
    """Quiet square-wave stars two octaves over the chord, with an echo."""
    if not s.shiny:
        return
    for i, mark in enumerate(pattern):
        if mark == '.':
            continue
        n = harmony[int(mark)] + 24
        for delay, soft in ((0, 0), (18, 2)):
            t = bar*96 + i*12 + delay
            if t < END and s.free(s.tones[2], t, 9):
                s.tone(2, t, 9, n, level+soft, 3)


def horizon(s):
    """0..7, reflected sky. Left and right answer a single clear strike."""
    for b, h in enumerate((Fsm, Fsm, D, D, A, A, E, Cs)):
        t = b * 96
        if b % 2 == 0 or b == 7:
            size = 184 if b < 6 else (92 if b == 6 else 72)
            s.note(0, t, size, h[0], p.sub, 2 if b else 6, bend=5 if not b else 0, slide=18)
            pads(s, b, (h[1], h[2]), p.air, -1, size)
            s.accent(t, 12, 43, True)
        if b < 4:
            run(s, b, h, ('..134.25', '.2.43.15')[b % 2], voice=p.keys, step=12,
                length=10, level=2, width=True)
        else:
            run(s, b, h, ('1.2.3.4B5..4.2..', '1..23..45B4..2..')[b % 2],
                voice=p.prism, length=9, level=3, width=True, echo=True)
        if b in (3, 5):
            s.drum(t+72, 'soft')
            s.drum(t+84, 'soft')
        if b in (4, 6):
            s.drum(t, 'kick')
            s.drum(t+48, 'soft')
        if b == 7:
            for off, drum in ((0, 'kick'), (18, 'rim'), (24, 'snare'), (42, 'kick'),
                              (60, 'snare'), (66, 'ghost'), (72, 'knock'), (78, 'rim')):
                s.drum(t+off, drum)
            s.hiss(t, 85, 3, 9, 0xe5, 76)
    s.hiss(0, 109, 6, 9, 0xe5, 48)
    s.hiss(96*3, 89, 5, 8, 0xe4, 78)
    s.hiss(96*5, 89, 7, 7, 0xe4, 76)
    phrase(s, 0, CREST[0], voice=p.ping, speed=12, vibrato=.03)
    phrase(s, 2, CREST[1], voice=p.ping, speed=12, vibrato=.04)
    phrase(s, 4, CREST[2], voice=p.reed, speed=12, level=3, vibrato=.10)
    phrase(s, 6, CREST[3], voice=p.reed, level=2)
    phrase(s, 7, CREST[7][:-1], voice=p.laser)
    surf(s, 0, 7, 6)
    for b, h in enumerate((Fsm, Fsm, D, D, A, A, E)):
        twinkle(s, b, h, ('...4..3.', '.5....4.')[b % 2])


def flight(s):
    """8..15, skip across the surface. Breakbeat and syncopated filter bass."""
    hooks = (
        ((0, 2, 'F#4', -3), (3, 3, 'C#5'), (7, 2, 'A4'), (10, 4, 'E5', -2)),
        ((2, 2, 'C#5'), (5, 2, 'A4'), (8, 3, 'F#4'), (11, 2, 'A4'), (14, 2, 'B4')),
        ((0, 4, 'C#5', -3), (6, 2, 'E5'), (9, 3, 'B4'), (12, 2, 'C#5')),
        ((0, 3, 'B4'), (3, 2, 'G#4'), (6, 4, 'E4'), (12, 3, 'B4', -5)),
    )
    for i, h in enumerate(HOME):
        b = 8+i
        beat(s, b, 'rush', crash=i in (0, 4), end={3: 12, 7: 10}.get(i, 16),
             fill={3: 1, 7: 2}.get(i, 0), swing=1)
        riff(s, b, h, ('R-.o.r.R--.o.r.f', 'R-.r-o.R-.fo.r-o',
                       'R-.o.rR-.R.o.r.u', 'R-.ro..R-.R-.o.f')[i % 4],
             voice=p.wire, level=-1, spring=2, tight=True)
        for k in ((0, 6, 11) if i % 2 == 0 else (2, 5, 10, 14)):
            s.note(1, b*96+k*6, 10, h[1], p.stab, -1, L, duck=.45, lfo=1)
            s.note(2, b*96+k*6, 10, h[2], p.pick, -2, R, duck=.45, lfo=2)
        run(s, b, h, '.4.2.3.4.B.5.3.2', length=7, level=4, swing=1)
        phrase(s, b, hooks[i] if i < 4 else CREST[i], voice=p.anvil, level=-1)
    s.hiss(96*15+36, 54, 2, 10, 0xe4, 45)


def wings(s):
    """16..27, first full statement and a suspended response."""
    for i, h in enumerate(HOME):
        b = 16+i
        beat(s, b, 'hero', crash=i in (0, 4), end=12 if i in (3, 7) else 16,
             fill={3: 3, 7: 1}.get(i, 0))
        riff(s, b, h, ('R-r.o-r.R-rof-r.', 'R-r.o-r.R-r.o-f.',
                       'R-r.o-f.R-r.o-r.', 'R-f.o-r.R-.f.o.r')[i % 4],
             voice=p.drive, level=-1, duck=1)
        pads(s, b, (h[1], h[2]), p.strings, -2, duck=1)
        if i < 4:
            run(s, b, h, ('..2...345..B..4.', '..5...4B..3..2..')[i%2],
                voice=p.prism, level=3, length=8)
        else:
            # A second voice enters two ticks behind the solo. It follows
            # the changes under the melody, including the dominant in bar 23.
            harmony = (
                ('A4', 'D5', 'C#5', 'A4', 'C#5'),
                ('D5', 'F#5', 'E5', 'D5'),
                ('C#5', 'B4', 'G#4', 'F#4', 'D4'),
                ('E4', 'G#4', 'A4', 'B4', 'C#5'),
            )[i-4]
            for j, (event, n) in enumerate(zip(CREST[i], harmony, strict=True)):
                pos, length = event[:2]
                s.note(3, b*96+pos*6+2, length*6-1, n, p.crystal, 3,
                       R if (j+b)%2 else L, duck=.4, vib=.08)
        phrase(s, b, CREST[i], level=-1, double=i >= 4)
    for i, h in enumerate((D, E, Csm, Fsm)):
        b = 24+i
        beat(s, b, 'ghost', crash=i == 0)
        riff(s, b, h, 'R-----.oR--.f.r.', voice=p.growl, shade=2)
        pads(s, b, (h[1], h[4]), p.brass, -1, duck=.6)
        run(s, b, h, '1.2.3.4.5.C.D.E.', voice=p.glass, level=4, length=10)
        phrase(s, b, (((0, 8, 'F#5', -1), (9, 3, 'E5'), (12, 3, 'C#5')),
                      ((0, 4, 'B4'), (5, 4, 'E5', -2), (10, 5, 'G#5')),
                      ((0, 7, 'E5'), (8, 4, 'C#5'), (13, 2, 'B4')),
                      ((0, 11, 'C#5', -2), (12, 3, 'F#5', -1)))[i], voice=p.arc)


def vortex(s):
    """28..31, a falling helix. The last two beats collapse into a breath."""
    for i, h in enumerate((Fsm, E, D, Cs)):
        b = 28+i
        t = 96*b
        s.drum(t, 'kick')
        depth = {'original': 6, 'A': 3, 'B': 1}[s.mix]
        s.note(0, t, 80, h[0], p.drive if s.mix == 'B' else p.growl, -1, sweep=-2, duck=1,
               color=6-depth, motion=lambda j: depth*math.sin(j*.24))
        pads(s, b, (h[2], h[4]), p.strings, -1, 78)
        bell = {'original': p.laser, 'A': p.glass, 'B': p.keys}[s.mix]
        run(s, b, h, 'EDCB54321...' if i < 3 else 'DCB543......',
            voice=bell, length=7 if s.mix == 'original' else 11, level=1, step=8)
        span = 80 if i < 3 else 47
        if s.mix == 'original':
            s.note(4, t, span, h[5]+12, p.reed, 3, sweep=-12, breath=12)
        else:
            # Keep the spiral's octave drop. Swell in below the first
            # arpeggio note, then let the tail disappear into the roll.
            low = s.mix == 'B'
            s.note(4, t, span, h[5]+(0 if low else 12), p.swell if low else p.undertone,
                   6 if low else 7, sweep=-12, breath=5,
                   shape=lambda j, n=span: max(0, 12-j) + max(0, j-n+15)**2 / 10)
        spacing = (24, 16, 8, 4)[i]
        for off in range(spacing, 83 if i < 3 else 52, spacing):
            s.drum(t+off, 'knock' if off % 3 else 'snare')
        if s.mix == 'original':
            s.hiss(t, 83, 4, 10, 0xe5, 58)
        else:
            wash(s, t, 83, 99, 66 if s.mix == 'A' else 59, 6, 48)
    s.drum(31*96+56, 'kick')
    s.hiss(31*96+56, 38, 2, 13, 0xe6)


def wash(s, t, length, low, high, level, rise=0):
    """Sweep the noise clock with the muted third PSG oscillator."""
    s.tone(2, t, length, low, 15, 0, high - low)
    s.hiss(t, length, level, 12, 0xe7, rise)


def medusa(s):
    """32..39, submersion. Slow chords grow out of four moving partials."""
    roots = (Fsm, Ad, Ac, Csm, Bm, Fsm, G, Cs)
    theme = (
        ((0, 7, 'F#5', 2), (10, 4, 'C#5', -1)),
        ((2, 4, 'E5'), (7, 7, 'A4')),
        ((0, 6, 'C#5', -2), (9, 3, 'B4'), (12, 3, 'A4')),
        ((0, 11, 'G#4', 1),),
        ((0, 5, 'F#4'), (7, 3, 'A4'), (11, 5, 'D5', -2)),
        ((0, 6, 'C#5'), (8, 6, 'E5', -1)),
        ((0, 6, 'F#5', -1), (10, 3, 'D5'), (13, 3, 'B4')),
        ((0, 4, 'G#4'), (6, 3, 'C#5'), (10, 4, 'F5', -2)),
    )
    call = 0
    for i, h in enumerate(roots):
        b, t = i+32, (i+32)*96
        s.note(0, t, 89, h[0], p.sub, 3, bend=-5 if i == 0 else -.25, slide=24)
        s.accent(t, 11, 41, True)
        s.split(t, 92, h[1:5], delays=(0, 5, 12, 18), attack=14, release=7,
                levels=(20, 22, 23, 24), glide=(-.26, .19, -.22, .31), slide=31)
        phrase(s, b, theme[i], voice=p.ping if i < 4 else p.crystal, level=2,
               vibrato=.05, echo=False)
        # Two detuned reflections bend toward each other across the stereo field.
        for step, _, n, *_ in theme[i]:
            start = t + step*6
            for delay, ch in ((18, 1), (29, 3)):
                if start + delay >= 40*96:
                    continue
                pan = L if (call+ch//2)%2 else R
                s.note(ch, start+delay, 25, midi(n)+(.04 if ch == 1 else -.04),
                       p.ping, 4 if ch == 1 else 7, pan,
                       bend=.30 if ch == 1 else -.27, slide=8, vib=.16, breath=8)
            if start+42 < 40*96:
                s.tone(1, start+42, 12, midi(n)+12, 14, 2, vibrato=.05)
            call += 1
        if i >= 4:
            s.drum(t, 'soft')
            s.drum(t+11, 'soft')
            s.drum(t+48, 'rim')
            s.hiss(t+48, 23, 9, 6, 0xe6)
    wash(s, 32*96, 93, 106, 57, 4)
    wash(s, 34*96, 146, 57, 109, 6, 118)
    wash(s, 39*96, 93, 66, 116, 3, 83)
    for i, h in enumerate(roots[:7]):
        shaker(s, 32+i, '.x.x.x.x' if i < 4 else '.x.X.x.X', 9)
        twinkle(s, 32+i, h, ('..4...3.', '.3...5..')[i % 2], 13)


def bloom(s):
    """40..47, triplet ripples giving way to regular sixteenths."""
    for i, h in enumerate((Fsm, E, Bm, D, Fsm, A, E, Cs)):
        b, t = 40+i, (40+i)*96
        beat(s, b, 'ghost' if i < 4 else 'mirror', crash=i in (0, 4),
             end=10 if i == 7 else 16, fill=2 if i == 7 else 0)
        riff(s, b, h, ('R-----.r..R--.o.', 'R--.r-o.R-r..o.f')[i >= 4],
             voice=p.drive, level=0, shade=7-i, duck=.55)
        s.split(t, 85, h[1:5], delays=(0, 8, 16, 24) if i < 4 else (0, 0, 0, 0),
                levels=(22, 23, 24, 23), duck=.6, attack=20, release=9)
        if i < 4:
            run(s, b, h, '1245B5.345B4', ch=1, voice=p.keys, level=3, length=7, step=8)
            run(s, b, h, '.4.B.4.5.C.3', ch=3, voice=p.glass, level=4, length=8, step=8)
        else:
            run(s, b, h, '1.2.3.4B5..4.2..', ch=1, voice=p.pick, level=2, length=8)
            run(s, b, h, '.4.B.4.5.C.3..4.', ch=3, voice=p.prism, level=2, length=7)
        phrase(s, b, (
            ((0, 7, 'A4', -1), (9, 3, 'B4'), (12, 3, 'C#5')),
            ((0, 9, 'G#4'), (11, 5, 'B4')),
            ((0, 8, 'F#4', -1), (11, 4, 'D5')),
            ((0, 13, 'A4', -2),),
            ((0, 3, 'C#5'), (3, 2, 'E5'), (6, 5, 'F#5'), (12, 4, 'C#5')),
            ((0, 4, 'E5'), (6, 4, 'B4'), (11, 5, 'C#5', -2)),
            ((0, 5, 'G#4'), (7, 2, 'B4'), (10, 5, 'E5')),
            ((0, 3, 'F5'), (3, 2, 'G#5'), (6, 4, 'C#6', -3)),
        )[i], voice=p.voice if i < 4 else p.crest, level=1 if i < 4 else 0)
    wash(s, 47*96+49, 39, 84, 119, 3, 29)


def mirrors(s):
    """48..59, paired reflections. A line is answered, inverted, then doubled."""
    cells = (
        ((0, 'F#4'), (3, 'A4'), (6, 'C#5'), (10, 'E5')),
        ((0, 'F#5'), (3, 'E5'), (6, 'C#5'), (10, 'A4')),
        ((0, 'B4'), (3, 'D5'), (6, 'C#5'), (10, 'F#4')),
        ((0, 'G#4'), (3, 'B4'), (6, 'C#5'), (10, 'F5')),
    )
    for i in range(12):
        b, t = 48+i, (48+i)*96
        h = (Fsm, D, Bm, Cs)[i % 4]
        beat(s, b, 'mirror', crash=i % 4 == 0, swing=1,
             end=8 if i == 11 else 12 if i in (3, 7) else 16,
             fill={3: 1, 7: 3, 11: 4}.get(i, 0))
        bass = ('R--.r..oR-..R-f.', 'R..fo.r.R-.o..f.', 'R.r.o..R--.f.r.o', 'R..ro.R--.R.f.or')[i%4]
        riff(s, b, h, bass if i < 11 else 'R..ro.R-', voice=p.squelch,
             level=-2, spring=4, duck=.4, tight=True, shade=(5, 3, 1)[i//4])
        s.split(t, 85 if i < 11 else 47, h[1:5], levels=(23, 21, 21, 23),
                attack=25, decay=9, delays=(0, 0, 18, 36), duck=.9)
        if i < 8:
            notes = cells[i%4]
            for j, (pos, n) in enumerate(notes):
                time = t + pos*6
                s.note(1, time, 15, n, p.glass if i < 4 else p.laser,
                       -2, L if i < 4 else R, bend=-.5 if not j else 0, slide=3)
                s.note(3, time+(18 if i < 4 else 9), 13,
                       n if i < 4 else notes[-j-1][1], p.glass, 1 if i < 4 else -2,
                       R if i < 4 else L)
                s.accent(time, 11, 10)
                s.accent(time+(18 if i < 4 else 9), 7, 7)
                s.tone(0, time+27, 8, n, 13, 3)
            # The central answer is in half notes, above the broken ostinato.
            if i > 1:
                s.note(4, t+6, 39, h[5]+12, p.shiver, 3, bend=-2, slide=5, vib=.115, breath=2)
                s.note(4, t+52, 30, h[3]+12, p.shiver, 4, vib=.10, breath=2)
        else:
            for j in range(16 if i < 11 else 8):
                n = h[(1, 3, 5, 4, 2, 4, 5, 3)[j%8]] + (12 if j%8 in (2, 5, 6) else 0)
                s.note(1 if j % 2 else 3, t+j*6, 10, n, p.prism, 1,
                       L if j % 2 else R, color=-3, duck=.4)
                s.accent(t+j*6, 7, 6)
            line = (CREST[4], CREST[5], CREST[6], CREST[7][:2])[i-8]
            phrase(s, b, line, voice=p.arc, level=-1, vibrato=.08)
    # Local tick 1104, the last response breaks into the next scene.
    for i, name in enumerate(('snare', 'knock', 'rim', 'ghost', 'kick', 'snare')):
        s.drum(59*96+48+i*6, name)
    wash(s, 59*96+48, 36, 110, 63, 2)


def fracture(s):
    """60..63, a deliberately broken buffer built from live retriggers."""
    for i in range(4):
        b, t = 60+i, (60+i)*96
        h = (Fsm, Fsm, D, Cs)[i]
        speed = (12, 6, 4, 3)[i]
        end = 78 if i == 3 else 96
        for j, pos in enumerate(range(0, end, speed)):
            if pos in (0, 24, 48, 72):
                s.drum(t+pos, 'kick' if pos % 48 == 0 else 'snare')
            elif (j % 4) + i >= 3:
                s.drum(t+pos, 'rim' if j % 2 else 'knock')
            if i < 3 or j % 8 <= 5:
                s.note(0, t+pos, speed-1, h[0] + (12 if j % 4 == 3 else 0), p.growl,
                       -2, bend=5 if pos % 12 == 0 else 0, slide=3, color=-3 + 2*(j % 4))
                n = h[3] + (0, 7, 12, 0, 12, -5, 0, 12)[j % 8]
                s.note(1 if j % 2 else 3, t+pos, speed, n, p.laser, 1,
                       L if j % 2 else R, sweep=-3 if j % 4 == 3 else 0)
                s.accent(t+pos, 9, 5)
        s.split(t, end-4, h[1:5], attack=30, decay=7, levels=(22, 22, 23, 24),
                glide=(5, -5, 7, -7), slide=end-4,
                shape=lambda k, speed=speed: 12 if k % speed >= speed//2 else 0)
        n, voice, fall = (('C#6', p.arc, -12), ('F#4', p.lime, 17),
                          ('A5', p.grind, -19), ('C#6', p.arc, -27))[i]
        s.note(4, t, end-4, n, voice, 6, sweep=fall, breath=7)
        wash(s, t, end-2, 72+i*3, 115, 3, end-13)
    s.drum(63*96+76, 'mute1')
    s.drum(63*96+76, 'mute2')


def siren(s):
    """64..71, four partials form the melody against a low, breathing choir."""
    guide = (
        ((0, 10, 'C#4', -3), (11, 5, 'E4', -1)),
        ((0, 13, 'F#4', -2),),
        ((0, 6, 'E4', .75), (8, 8, 'B3', 1)),
        ((0, 11, 'G#3', -.6), (12, 4, 'B3', -1)),
        ((0, 10, 'D4', -2), (10, 5, 'C#4', .5)),
        ((0, 7, 'A3', 1), (8, 7, 'E4', -2)),
        ((0, 10, 'F#4', -2), (11, 4, 'D4', .6)),
        ((0, 5, 'B3', 1), (6, 4, 'G#3', .5), (10, 5, 'C#4', -2)),
    )
    for i, h in enumerate((Fsm, D, A, E, Bm, Ac, G, Cs)):
        b, t = 64+i, (64+i)*96
        s.note(0, t, 89, h[0], p.sub, 2, bend=-7 if i == 0 else -.28, slide=28)
        s.accent(t, 12, 50, True)
        s.note(1, t, 91, h[1]-.035, p.air, -1, L, lfo=3)
        s.note(3, t, 91, h[2]+.035, p.air, -1, R, lfo=3)
        for position, length, n, bend in guide[i]:
            start = t + position*6
            s.siren(start, length*6-1, n, bend=bend)
            s.note(4, start+7, length*6-5, midi(n)+12.035, p.voice, 6, C,
                   bend=bend/2, slide=5, vib=.11)
            s.tone(0, start+18, 19, midi(n)+12, 14, 2, vibrato=.1)
        if i >= 4:
            s.drum(t, 'kick')
            s.drum(t+11, 'soft')
            s.drum(t+48, 'ghost')
            s.drum(t+66, 'rim')
            s.hiss(t+48, 28, 8, 6, 0xe6)
            for step in (0, 3, 5, 6):
                s.tone(1, t+step*12, 8, h[3 + (step & 1)]+12, 12, 4)
        if i in (0, 1, 3, 7):
            wash(s, t+48 if i else t, 48 if i else 79, 74, 105, 6, 32)
    # Breath before each phrase, then a light pulse with the heartbeat.
    surf(s, 64, 72, 6, 48)
    for i, h in enumerate((Fsm, D, A, E, Bm, Ac, G, Cs)):
        twinkle(s, 64+i, h, ('.4...5..', '..3...4.')[i % 2])


def trench(s):
    """72..79, clipped low sixteenths under an irregular brass answer."""
    for i, h in enumerate((Fsm, G, Fsm, E, Bm, D, G, Cs)):
        b, t = 72+i, (72+i)*96
        beat(s, b, 'gallop', crash=i in (0, 4), end=12 if i in (3, 7) else 16,
             fill={3: 1, 7: 3}.get(i, 0))
        riff(s, b, h, ('Rr.Rr.R.Rr.Rr.o.', 'R.rR.rR.R-.ro.r.', 'Rr.Rr.f.Rr.Rr.o.',
                       'R-.r.RfoR.r.Rm.r')[i%4], voice=p.growl, duck=.6, level=-1,
             spring=1, length=4, tight=True, shade=(2, 1, 0, 1)[i%4])
        for step in (0, 3, 6, 8, 11, 14):
            s.note(1, t+step*6, 10, h[1]+.05, p.grind, 1, L, color=4, duck=.4)
            s.note(2, t+step*6, 10, h[2]-.05, p.stab, -1, R, color=-4, duck=.4)
        run(s, b, h, '..1..2.3..1..2.4', voice=p.pick, length=5, level=0, octave=12)
        phrase(s, b, (
            ((0, 3, 'C#4'), (3, 2, 'F#4'), (6, 4, 'A4', -2), (11, 4, 'C#5')),
            ((0, 6, 'D5', -1), (8, 2, 'B4'), (11, 4, 'G4')),
            ((0, 3, 'F#4'), (3, 2, 'A4'), (6, 4, 'C#5'), (11, 4, 'E5')),
            ((0, 7, 'B4', 2), (8, 3, 'G#4'), (12, 3, 'B4')),
            ((0, 3, 'D5'), (3, 3, 'C#5'), (6, 5, 'B4'), (11, 4, 'F#4')),
            ((0, 6, 'A4', -2), (8, 2, 'C#5'), (11, 4, 'D5')),
            ((0, 3, 'G4'), (3, 3, 'B4'), (6, 5, 'D5'), (11, 4, 'F#5', -2)),
            ((0, 5, 'F5'), (6, 3, 'C#5'), (9, 3, 'B4'), (12, 3, 'G#4')),
        )[i], voice=p.forge, level=1)
    wash(s, 79*96+60, 33, 118, 66, 4)


def temple(s):
    """80..87, a gong at the far end of a stone hall. The bells drift in 3."""
    for i, h in enumerate((Fsm, G, Bm, D, Fsm, G, D, Cs)):
        b, t = i+80, (i+80)*96
        s.note(0, t, 91, h[0], p.sub, 1, bend=5 if i % 2 == 0 else .2, slide=9)
        s.accent(t, 14, 40, True)
        if i % 2 == 0:
            # Inharmonic overtones, each independently settling after impact.
            n = h[0]+24
            s.split(t, 93, (n, n+12.05, n+18.47, n+26.29), attack=27, decay=10,
                    levels=(12, 19, 25, 30), glide=(.2, .4, .9, 2.4), slide=16, breath=18)
            s.drum(t, 'kick')
            wash(s, t, 51, 101, 57, 6)
        else:
            s.split(t, 91, h[1:5], levels=(23, 24, 21, 22), delays=(0, 6, 12, 18))
        # A dotted-quarter bell pulse walks through the bar line.
        for pos in range((-i*96)%36, 96, 36):
            k = (i*96 + pos)//36
            n = h[(3, 5, 4, 2)[k%4]]
            s.note(1, t+pos, 29, n, p.copper, 2, R if k%2 else L, vib=.04)
            s.note(3, t+pos+16, 20, n+12, p.glass, 6, L if k%2 else R)
            s.accent(t+pos, 10, 21)
        phrase(s, b, (
            ((4, 8, 'C#5', -1),), ((0, 7, 'B4'), (10, 6, 'G4')),
            ((0, 8, 'F#4', -1), (12, 4, 'A4')), ((0, 12, 'E4', 2),),
            ((0, 10, 'A4', -2), (10, 5, 'C#5')), ((0, 12, 'D5'),),
            ((0, 5, 'F#5'), (7, 3, 'E5'), (11, 4, 'D5')),
            ((0, 5, 'C#5'), (6, 4, 'B4'), (11, 4, 'G#4')),
        )[i], voice=p.voice, level=-1)
        if i >= 4:
            for step in (0, 6, 10):
                s.drum(t+step*6, 'soft' if step else 'kick')
            s.drum(t+48, 'rim')
            s.drum(t+84, 'ghost')
    wash(s, 87*96+48, 43, 74, 115, 3, 33)
    for i, h in enumerate((Fsm, G, Bm, D, Fsm, G, D)):
        shaker(s, 80+i, '..x...x.' if i < 4 else '.xX..xX.', 8)
        twinkle(s, 80+i, h, ('...5..4.', '..4..3..')[i % 2])


def current(s):
    """88..95, the pitch spiral accelerates as the kit closes to a roll."""
    s.spiral(88*96, 7*96+67)
    for i, h in enumerate((Fsm, Fsm, D, D, E, E, Cs, Cs)):
        b, t = i+88, (i+88)*96
        end = 96 if i < 7 else 66
        spacing = (24, 24, 24, 24, 12, 12, 6, 3)[i]
        for k in range(0, end, spacing):
            if k % 24 == 0 and i < 6:
                s.drum(t+k, 'kick' if i < 4 else 'soft')
            if i >= 4 or k % 48 == 24:
                roll = ('snare', 'tick', 'clap', 'ghost', 'clap', 'tick', 'rim', 'ghost')
                s.drum(t+k, roll[(k//3) % 8] if i >= 6 else 'snare' if k % 24 == 0 else 'ghost')
            s.hiss(t+k, 6, max(4, 10-i), 7)
        for k in range(0, end, 12):
            s.note(0, t+k, 10, h[0]+(12 if k%24 else 0), p.squelch,
                   2+max(0, i-3), color=15-i*2, duck=.6)
        for k in range(0, end, 12 if i < 4 else 6):
            j = k // (12 if i < 4 else 6)
            n = h[1+(j%5)] + (12 if j%8 >= 5 else 0)
            s.note(1 if j%2 else 3, t+k, 9, n, p.pick, 3, L if j%2 else R,
                   color=11-i*2, duck=.4)
        s.note(4, t, end-6, ('C#4', 'E4', 'F#4', 'A4', 'B4', 'E5', 'F5', 'G#5')[i],
               p.strings, 5-i//3, bend=-2, slide=10, vib=.13, duck=.55)
        if i in (1, 3, 5, 7):
            wash(s, t+12, end-12, 69, 117, 3, end-23)
    # A hard rest lets the downbeat at 96 speak. The ping hangs in the gap.
    s.drum(95*96+66, 'mute1')
    s.drum(95*96+66, 'mute2')
    s.note(3, 95*96+72, 15, 'C#6', p.ping, 8, C, bend=-4, slide=4, breath=17)
    s.accent(95*96+72, 15, 23)


def reactor(s):
    """96..103, impact. The lead changes register and timbre every two bars."""
    strikes = (
        ((0, 3, 'F#4', -5), (3, 2, 'F#5'), (6, 3, 'E5'), (10, 2, 'C#5'), (13, 3, 'A4')),
        ((0, 4, 'C#5'), (6, 3, 'D5', -2), (9, 2, 'E5'), (12, 4, 'F#5')),
        ((0, 3, 'A5', -2), (3, 2, 'E5'), (6, 3, 'C#5'), (10, 2, 'B4'), (13, 3, 'A4')),
        ((0, 6, 'G#4', -2), (6, 3, 'B4'), (10, 2, 'E5'), (12, 3, 'G#5', -2)),
    )
    for i, h in enumerate(HOME):
        b, t = i+96, (i+96)*96
        beat(s, b, 'peak', crash=i in (0, 4), end={3: 12, 7: 8}.get(i, 16),
             fill={3: 3, 7: 4}.get(i, 0))
        for j in range(4 if i < 7 else 3):
            s.impact(t+j*24, h)
            s.hiss(t+j*24+12, 9, 2, 9)
        riff(s, b, h, ('R--oR-r.R--oR-rf', 'R-r.R-o.R-rfR-r.', 'R--oR-f.R-orR-r.',
                       'R--oR-rfR-.oRf-r')[i%4], voice=p.foundry,
             spring=2, duck=1.5, shade=-1, tight=True)
        for k, j in enumerate((0, 3, 6, 8, 11, 14)):
            length = 8 if j in (0, 8) else 12
            pan = R if (i+k)%2 else L
            n = h[1+(k%2)]
            s.note(1, t+j*6, length, n-.07, p.grind, -1, pan, color=5, duck=.4)
            n = h[2+j%3]+.07 + (12 if j in (6, 14) else 0)
            s.note(3, t+j*6+5, length, n, p.crystal, -2, C^pan, color=-5, duck=.35)
        voice = (p.forge, p.lime, p.grind, p.shiver)[i//2]
        low = i in (0, 1, 4, 5)
        for step, beats, name, *ornament in strikes[i] if i < 4 else CREST[i]:
            n = midi(name) - (12 if low else 0)
            start = t+step*6
            length = beats*6-1
            s.note(4, start, length, n, voice, -2 if low else -1,
                   bend=ornament[0] if ornament else -.35, slide=4, vib=.16, duck=.25,
                   motion=lambda k: 4*(1-math.exp(-k*.25)))
            s.tone(0, start, min(11, length), name, 10 if low else 13, 5)
            s.tone(1, start+18, min(13, length), name, 13, 3)
            s.accent(start, 10, 9)
    wash(s, 103*96+48, 47, 76, 116, 2, 39)


def ascent(s):
    """104..111, a whole-tone lift of the title hook. The last bar turns to E."""
    for i, harmony in enumerate(HOME):
        b, t = i+104, (i+104)*96
        h = up(harmony, 2) if i < 7 else E
        beat(s, b, 'peak', crash=i in (0, 4), end=12 if i in (3, 7) else 16,
             fill={3: 1, 7: 2}.get(i, 0))
        riff(s, b, h, ('R-r.o-r.R-rof-r.', 'R-r.o-r.R-r.o-f.',
                       'R-r.o-f.R-r.o-r.', 'R-f.o-r.R-.f.o.r')[i%4],
             voice=p.foundry, level=-1, duck=1.15, shade=2)
        s.split(t, 93, h[1:5], levels=(21, 21, 23, 24), attack=20, decay=4, duck=.8,
                glide=(.08, -.08, .11, -.11), slide=14)
        run(s, b, h, '1.2.3.4B5..4.2..', voice=p.anvil, level=-2, ch=1, length=8)
        run(s, b, h, '.4.B.4.5.C.3..4.', voice=p.crystal, level=-2, ch=3, length=8)
        if i < 7:
            phrase(s, b, CREST[i], voice=p.organ if i < 4 else p.arc, level=-1, shift=2, double=True)
        else:
            phrase(s, b, ((0, 2, 'G#4'), (3, 2, 'B4'), (6, 3, 'E5'),
                          (9, 2, 'F#5'), (12, 3, 'G#5', -2)), voice=p.arc, double=True)
        for j in (2, 6, 10, 14):
            s.tone(1, t+j*6, 7, h[2]+12, 12, 4)
            s.hiss(t+j*6, 9, 3, 8)
    wash(s, 111*96+42, 52, 74, 117, 3, 45)


def daybreak(s):
    """112..119, out of the water. A major, with room between the hits."""
    songline = (
        ((0, 8, 'A5', -2), (9, 3, 'G#5'), (12, 4, 'E5')),
        ((0, 6, 'B4', -1), (6, 4, 'E5'), (11, 5, 'G#5', -2)),
        ((0, 6, 'F#5'), (6, 3, 'E5'), (10, 5, 'C#5')),
        ((0, 7, 'A4', -2), (8, 3, 'B4'), (12, 3, 'C#5')),
        ((0, 6, 'D5'), (6, 3, 'C#5'), (9, 3, 'B4'), (12, 4, 'A4')),
        ((0, 5, 'G#4'), (6, 3, 'B4'), (9, 3, 'E5'), (12, 4, 'G#5', -2)),
        ((0, 11, 'A5', -2), (12, 4, 'E5')),
        ((0, 12, 'C#5', -1),),
    )
    for i, h in enumerate((A, E, Fsm, D, Bm, E, A, Ac)):
        b, t = i+112, (i+112)*96
        if i < 7:
            beat(s, b, 'ghost', crash=i in (0, 4, 6))
        else:
            s.drum(t, 'kick')
            s.hiss(t, 74, 4, 10, 0xe4)
        s.note(0, t, 89, h[0], p.drive, -1, color=5, duck=.8)
        pads(s, b, (h[1], h[2]), p.strings, -3, duck=.6)
        run(s, b, h, '1.2.3.4.5..B..4.', voice=p.keys if i >= 6 else p.prism,
            level=0, length=11, echo=True)
        phrase(s, b, songline[i], voice=p.arc if i < 6 else p.crest, level=-1,
               double=i < 6, vibrato=.15)
        s.tone(1, t, 57, h[4], 13, 2, vibrato=.055)
        if not s.airy:
            twinkle(s, b, h, ('..5...4.', '...3..5.')[i % 2])


def coda(s):
    """120..127, the opening call in a calmer register. A Picardy third."""
    for i, h in enumerate((D, E, Fsm, Ac, D, Cs, Fs, Fs)):
        b, t = i+120, (i+120)*96
        if i < 7:
            s.note(0, t, 89 if i < 6 else 165, h[0], p.sub, 2, breath=3 if i < 6 else 19)
            s.accent(t, 10, 40, True)
            s.split(t, 93 if i < 6 else 171, h[1:5], delays=(0, 3, 7, 12),
                    levels=(22, 23, 24, 25), attack=18, release=8, breath=4 if i < 6 else 15)
        if i < 6:
            run(s, b, h, '1.2.3.45', voice=p.keys, level=2, step=12, length=17,
                ch=1, width=True)
            run(s, b, h, '.4.5.B.3', voice=p.glass, level=6, step=12, length=15,
                ch=3, width=True)
        else:
            for j, n in enumerate(('F#4', 'A#4', 'C#5', 'G#5') if i == 6 else ('F#5',)):
                s.note(1 if j % 2 else 3, t+j*18, 30, n, p.ping, 4+j, L if j % 2 else R)
                s.accent(t+j*18, 9, 18)
        if i < 4:
            s.drum(t, 'soft')
            s.drum(t+11, 'soft')
    phrase(s, 120, CREST[0], voice=p.reed, speed=12, level=2)
    phrase(s, 122, CREST[1], voice=p.ping, speed=12, level=1)
    phrase(s, 124, ((0, 6, 'B4'), (6, 4, 'A4'), (11, 5, 'F#4')), voice=p.ping)
    phrase(s, 125, ((0, 5, 'G#4'), (6, 4, 'B4'), (11, 4, 'C#5')), voice=p.ping)
    s.note(4, 126*96, 142, 'F#5', p.voice, 1, bend=-1, slide=7, vib=.11, breath=19)
    wash(s, 126*96, 158, 109, 60, 6, 45)
    surf(s, 120, 126, 7)
    for i, h in enumerate((D, E, Fsm, Ac, D, Cs, Fs)):
        twinkle(s, 120+i, h, ('..4...5.', '.3...4..')[i % 2], 13)
    for t in range(127*96, END):
        s.trim[t] = round(85*((t-127*96)/96)**2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--mix', choices=('original', 'A', 'B', 'air', 'sparkle', 'blend'), default='blend')
    parser.add_argument('--verify-z80', action='store_true', help='reassemble and compare the Z80 kernel')
    parser.add_argument('--solo', help='FM 12345, PSG abcn, drums d. Example: --solo d1n')
    args = parser.parse_args()
    s = Song(args.mix)
    horizon(s)
    flight(s)
    wings(s)
    vortex(s)
    medusa(s)
    bloom(s)
    mirrors(s)
    fracture(s)
    siren(s)
    trench(s)
    temple(s)
    current(s)
    reactor(s)
    ascent(s)
    daybreak(s)
    coda(s)
    s.compile(args.out, args.verify_z80, args.solo)


if __name__ == '__main__':
    main()
