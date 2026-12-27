"""Original four-operator instruments for UNDERTOW.

The order here is musical operators 1..4. Each op starts with its ratio and
attenuation, then attack, first decay, sustain level, second decay and release.
"""
from synth import op, patch

# Air and water. The second stack of ping makes a short superoctave that
# falls away before the clearer fundamental. Thin attacks travel in stereo.
ping = patch(4, 1,
    op(5, 37, 31, 15, 5, 7, 8), op(1, 8, 29, 9, 3, 7, 6),
    op(3, 41, 31, 16, 5, 5, 9), op(2, 20, 30, 12, 4, 8, 7, 1))
glass = patch(4, 2,
    op(7, 35, 29, 14, 3, 8, 8), op(1, 9, 30, 10, 4, 7, 7),
    op(5, 41, 30, 15, 5, 8, 7, 2), op(3, 21, 28, 12, 4, 7, 7, -1))
copper = patch(4, 3,
    op(3, 31, 31, 16, 4, 8, 6, 2), op(1, 9, 28, 7, 2, 6, 6),
    op(7, 31, 30, 11, 3, 8, 6, -2), op(2, 15, 28, 8, 3, 8, 6, 2))
reed = patch(4, 2,
    op(2, 36, 16, 5, 1, 2, 8), op(1, 9, 20, 5, 1, 2, 8),
    op(3, 48, 16, 4, 1, 3, 8), op(1, 18, 19, 5, 2, 3, 8, -2))
voice = patch(5, 1,
    op(1, 43, 13, 3, 1, 1, 7), op(1, 12, 15, 4, 1, 1, 7),
    op(2, 20, 15, 3, 1, 1, 7, 1), op(4, 21, 11, 4, 1, 2, 8, -1))
air = patch(5, 2,
    op(1, 41, 12, 2, 1, 0, 7), op(1, 17, 14, 4, 1, 1, 7, -2),
    op(1, 17, 13, 4, 1, 1, 7, 2), op(2, 28, 12, 4, 1, 1, 7))
strings = patch(5, 4,
    op(1, 33, 17, 5, 1, 0, 8), op(1, 18, 17, 5, 1, 0, 8, 3),
    op(1, 18, 18, 6, 1, 0, 8, -3), op(2, 22, 16, 5, 1, 0, 8, 1))
keys = patch(4, 1,
    op(1, 39, 29, 13, 3, 5, 7), op(1, 11, 27, 8, 2, 5, 7),
    op(5, 43, 31, 16, 4, 7, 7), op(2, 22, 29, 10, 4, 6, 7, 1))

# Low register. Hotter modulators bring the edge forward without raising the
# clean fundamental, so the low end can duck without losing articulation.
sub = patch(4, 2,
    op(1, 43, 20, 10, 3, 3, 10), op(1, 7, 19, 4, 1, 1, 10),
    op(2, 46, 22, 10, 3, 3, 10), op(2, 21, 20, 4, 1, 1, 10))
drive = patch(4, 5,
    op(1, 29, 31, 11, 2, 4, 12), op(1, 8, 30, 6, 1, 0, 12),
    op(2, 32, 31, 17, 4, 6, 12), op(2, 14, 30, 9, 2, 0, 12))
wire = patch(6, 5,
    op(1, 25, 31, 10, 2, 4, 12), op(2, 13, 31, 6, 1, 0, 12),
    op(1, 9, 29, 5, 1, 0, 12), op(3, 24, 31, 12, 3, 3, 12))
squelch = patch(4, 6,
    op(1, 23, 31, 12, 3, 4, 12), op(1, 11, 31, 5, 1, 1, 12),
    op(2, 26, 31, 14, 3, 5, 12), op(2, 13, 31, 9, 2, 2, 12))
growl = patch(4, 5,
    op(2, 20, 30, 8, 2, 1, 11), op(1, 13, 31, 6, 1, 1, 11),
    op(1, 34, 30, 9, 2, 1, 11), op(1, 12, 30, 6, 1, 1, 11, -1))
foundry = patch(6, 5,
    op(1, 24, 31, 11, 2, 2, 11), op(1, 10, 31, 5, 1, 0, 12),
    op(1, 6, 31, 0, 0, 0, 11), op(2, 15, 31, 5, 1, 0, 12, 1))

# Plucked, gated and brass-like layers.
prism = patch(4, 3,
    op(1, 29, 31, 16, 5, 8, 10), op(1, 10, 31, 13, 3, 9, 10),
    op(3, 38, 31, 15, 3, 9, 10), op(2, 20, 31, 12, 4, 8, 10, 2))
pick = patch(4, 5,
    op(1, 27, 31, 16, 3, 7, 11), op(1, 11, 30, 12, 2, 6, 11),
    op(2, 31, 31, 14, 3, 7, 11), op(1, 15, 29, 10, 3, 7, 11, 2))
stab = patch(5, 4,
    op(1, 26, 30, 14, 3, 7, 11), op(1, 17, 28, 11, 2, 7, 11, -2),
    op(1, 17, 29, 11, 2, 7, 11, 2), op(2, 22, 28, 11, 3, 7, 11))
brass = patch(5, 4,
    op(1, 29, 21, 7, 1, 2, 9), op(1, 16, 21, 6, 1, 1, 9, -2),
    op(1, 15, 22, 7, 1, 1, 9, 2), op(2, 22, 22, 8, 1, 1, 9))

# Solo voices. A mild pitch wobble is played as part of the score, with a
# separate delay and depth on each note.
# Maelstrom. Two softly detuned fundamentals with a decaying glass edge,
# or a darker, slower bloom at the octave below the arpeggio.
undertone = patch(4, 1,
    op(1, 42, 18, 8, 2, 1, 7), op(1, 11, 17, 4, 1, 1, 7),
    op(3, 43, 18, 10, 4, 2, 8), op(2, 25, 16, 8, 3, 2, 7, -1))
swell = patch(5, 1,
    op(1, 39, 13, 6, 2, 1, 7), op(1, 18, 15, 4, 1, 1, 7, -2),
    op(1, 18, 14, 4, 1, 1, 7, 2), op(2, 24, 13, 6, 2, 1, 7))
crest = patch(4, 4,
    op(1, 29, 24, 7, 1, 2, 10), op(1, 12, 26, 6, 1, 0, 10),
    op(2, 34, 25, 10, 2, 3, 10), op(1, 13, 26, 6, 1, 0, 10, 2))
laser = patch(4, 5,
    op(1, 25, 31, 11, 2, 4, 11), op(1, 12, 31, 6, 1, 0, 11),
    op(2, 32, 29, 9, 1, 3, 11), op(2, 18, 29, 8, 1, 0, 11, -2))
arc = patch(5, 4,
    op(1, 30, 28, 8, 1, 1, 10), op(1, 16, 25, 5, 1, 0, 10, 3),
    op(1, 15, 26, 5, 1, 0, 10, -3), op(2, 18, 24, 6, 1, 0, 10))

# The climb trades the sustained voices for a hard transient, a three-stage
# modulation chain, a clipped power chord and a pair of softer mallets.
anvil = patch(4, 6,
    op(1, 19, 31, 16, 5, 0, 9), op(1, 9, 30, 7, 1, 1, 10),
    op(3, 24, 31, 15, 4, 0, 10), op(2, 15, 31, 11, 2, 1, 10, -1))
forge = patch(3, 6,
    op(1, 26, 31, 14, 2, 2, 10), op(1, 27, 31, 12, 2, 2, 11, 1),
    op(2, 32, 31, 7, 1, 1, 11), op(1, 6, 31, 6, 1, 0, 11))
grind = patch(4, 6,
    op(1, 18, 31, 8, 1, 1, 11), op(1, 10, 31, 7, 1, 1, 10),
    op(1, 21, 31, 8, 1, 1, 11), op(2, 14, 31, 7, 1, 1, 10, -1))
shiver = patch(6, 5,
    op(4, 21, 31, 17, 5, 4, 9), op(1, 14, 29, 12, 2, 3, 9, 2),
    op(1, 12, 28, 8, 2, 2, 9, -2), op(2, 21, 30, 12, 3, 3, 9))
crystal = patch(4, 4,
    op(4, 38, 30, 15, 4, 8, 9), op(1, 11, 29, 10, 2, 3, 9),
    op(3, 31, 30, 15, 3, 5, 9), op(2, 16, 29, 9, 2, 2, 9, 2))
lime = patch(3, 5,
    op(1, 41, 31, 14, 4, 0, 11), op(2, 32, 31, 9, 1, 0, 11, 1),
    op(1, 38, 31, 6, 1, 0, 11), op(1, 7, 31, 6, 1, 0, 10))
organ = patch(7, 6,
    op(1, 15, 31, 10, 1, 0, 10), op(1, 15, 30, 6, 1, 0, 10, 2),
    op(2, 17, 30, 6, 1, 0, 10, -1), op(3, 22, 28, 9, 2, 0, 10))
