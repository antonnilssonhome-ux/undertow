"""The three live parts share an eighth-note grid with the FM score.

The order in a voicing is Down, B alone, Up. The four columns are inversions
for one harmony. Each digit picks a column. A dot holds the previous note
for another eighth. The pad can attack between grid points.
"""
import math

from synth import END, PSG_CLOCK, c_data, freq, midi


VOICES = {
    'f': ('E4 F#4 A4 C#5', 'A4 C#5 E5 F#5', 'C#5 F#5 A5 C#6'),
    'D': ('F#4 A4 C#5 D5', 'A4 D5 E5 F#5', 'D5 F#5 A5 D6'),
    'A': ('E4 A4 B4 C#5', 'A4 C#5 E5 A5', 'C#5 E5 A5 C#6'),
    'E': ('G#4 B4 E5 B4', 'B4 E5 F#5 G#5', 'E5 G#5 B5 E6'),
    'b': ('F#4 A4 B4 D5', 'A4 B4 D5 F#5', 'D5 F#5 A5 B5'),
    'C': ('F4 G#4 B4 C#5', 'G#4 C#5 F5 G#5', 'C#5 F5 G#5 C#6'),
    'c': ('E4 G#4 B4 C#5', 'G#4 C#5 E5 G#5', 'C#5 E5 G#5 C#6'),
    'G': ('G4 A4 B4 D5', 'B4 D5 F#5 G5', 'D5 G5 A5 B5'),
    'F': ('F#4 A#4 C#5 A#4', 'A#4 C#5 F5 F#5', 'C#5 F#5 A#5 C#6'),
}

# Each row is four bars. The first number sets attenuation in 2 dB steps.
# The surface figure (a rising third and a long answer) returns as a clipped
# ostinato under the drums, then inverts as the sea comes back into view.
PHRASES = (
    (3, 'ffDD', '0...1... 2.....1. 0...3... 2....10.'),
    (2, 'AAEC', '0..1..2. 1...0..1 3...1..0 1..2..3.'),
    (0, 'fDAE', '0..12.10 3.2..01. 2..10.12 3.1..0.1'),
    (0, 'fDbC', '0..12.13 2.0..12. 3..21.02 1.0.1.23'),
    (1, 'fDAE', '0...2.10 3..2..0. 1...2.10 1..3..0.'),
    (1, 'fDbC', '0.1..2.1 0..2..3. 2.0..1.2 1..2..31'),
    (1, 'DEcf', '0...2.3. 1.0...1. 3...2.1. 0..12.3.'),
    (1, 'fEDC', '3..21..0 3..21.01 321.0.12 32101231'),
    (3, 'fDAc', '0.....1. 2....... 1....0.. 2....10.'),
    (3, 'bfGC', '1...2..3 2...0..1 2...1..0 1..2..3.'),
    (2, 'fEbD', '0..1..2. 1..0..3. 2..1..0. 3..2..1.'),
    (1, 'fAEC', '0.1..2.3 2..1.0.1 3.1..2.0 1..2.3.1'),
    (1, 'fDbC', '3..2.1.0 0..1.2.3 2..3.2.1 1..0.1.2'),
    (1, 'fDbC', '0.1.2..3 3.2.1..0 1.2.3..2 2.1.0..1'),
    (0, 'fDbC', '0..13231 3..20102 1..23210 1.0.1.23'),
    (1, 'ffDC', '0.1.2.3. 32101230 03120312 12103...'),
    (2, 'fDAE', '0...1... 2.....0. 1...0... 1.....3.'),
    (2, 'bAGC', '1..2..3. 2...1..0 1..3..1. 0...1..2'),
    (1, 'fGfE', '0..13.21 3..10.12 3..21.02 1..03.10'),
    (1, 'bDGC', '0.1.2..3 2..10.12 3.2.1..0 1..23.21'),
    (2, 'fGbD', '3...2..1 0.....1. 2...3..1 0.....3.'),
    (2, 'fGDC', '2...1.0. 1..2..3. 0...2.3. 1..2..30'),
    (1, 'ffDD', '0...1... 2...3... 0..1.2.. 3.0..12.'),
    (0, 'EECC', '0.1.2.30 1.2.3.01 01230123 32103...'),
    (0, 'fDAE', '0..12.31 0.3..210 1..20.12 3.1..0.1'),
    (0, 'fDbC', '0..13.21 3.2..010 2..31.20 1.0..123'),
    (0, 'fDAE', '0.1..2.3 2..10.12 1.0..2.1 3..10.12'),
    (0, 'fDbE', '0..12.31 0.2..3.2 1..23.21 0.1.2.3.'),
    (1, 'AEfD', '2...1..0 3..1..0. 3...1..0 2..1..3.'),
    (1, 'bEAA', '3..21..0 1..03..1 2...1.0. 2.....1.'),
    (2, 'DEfA', '0...3... 1.....0. 2...1... 0.....1.'),
    (3, 'DCFF', '3...2.0. 1...2.3. 1.....0. 3.......'),
)


def chart():
    """Five pitch bits and three level bits per key. Opposites cancel."""
    data = []
    for row, (gain, names, notes) in enumerate(PHRASES):
        for i, (name, pattern) in enumerate(zip(names, notes.split(), strict=True)):
            bar = row*4+i
            lift = 2 if 104 <= bar < 111 else 0
            assert len(pattern) == 8 and pattern[0] != '.'
            for step in pattern:
                if step != '.':
                    down, mid, up = [midi(part.split()[int(step)]) + lift for part in VOICES[name]]
                    assert 60 < down < mid < up <= 91
                for n in (mid, up, down, mid):
                    level = gain + int(n >= 81) + int(bar == 127)
                    assert 0 <= level < 8
                    data.append((n-60) | (level << 5))
    assert len(data) == END//3
    return data


def shades():
    """Two-fingered synth gesture on one oscillator.

    Slots 0..47 contain the edge, a quiet octave response and the sustained
    vibrato. Loop slots 24..47. Slots 48..63 form the release after B lifts.
    """
    curve = [-.52, -.19, -.04, 0] + [.115*math.sin(math.tau*i/12) for i in range(60)]
    for i in (18, 19, 20, 21):
        curve[i] += 12
    curve[48:] = [0, -.05, -.13, -.3, 0, 0, 11.84, 11.99, 12.06, 12.1,
                  12.09, 12.03, 11.94, 11.82, 11.67, 11.5]
    envelope = (
        [2,0,0,0,1,1,1,2,2,2,2,3,3,3,3,4,4,5,4,4,5,6,6,5]
        + [4,4,3,3,3,3,3,4,4,4,4,4]*2
        + [4,6,9,13,15,15,5,5,6,6,7,8,9,11,13,15]
    )
    assert len(curve) == len(envelope) == 64
    # Store complete PSG byte pairs so vibrato costs two indexed reads.
    tones = []
    for n in range(60, 92):
        for offset in curve:
            if n >= 81 and offset > 10:
                offset -= 24   # At the top of the keyboard the echo answers below.
            p = round(PSG_CLOCK / (32*freq(n+offset)))
            assert 0 < p <= 1023
            tones.extend((0xa0 | (p & 15), p >> 4))
    levels = [0xb0 | min(15, att+env) for att in range(8) for env in envelope]
    return tones, levels


def intern(data):
    data = list(data)
    seen = dict.fromkeys(data)
    index = {x:i for i,x in enumerate(seen)}
    assert len(index) <= 256
    return list(seen), [index[x] for x in data]


def build(restore):
    # The oscillator has few distinct (period, volume) pairs. Deduplicating
    # eight-tick chunks of their indices permits O(1) restoration on any tick.
    pairs, order = intern(restore)
    blocks, lookup = intern(tuple(order[i:i+8]) for i in range(0, END, 8))
    pattern = chart()
    tones, levels = shades()
    arrays = [('hand_chart', pattern), ('hand_tone', tones), ('hand_gain', levels),
              ('echo_page', lookup), ('echo_index', [j for b in blocks for j in b])]
    size = 2*len(pairs) + sum(len(data) for _,data in arrays)
    text = ''.join(c_data(name, data, exported=True) for name,data in arrays)
    return text + c_data('echo_state', pairs, 'u16', exported=True), size
