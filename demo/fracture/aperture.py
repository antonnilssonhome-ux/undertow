"""A chiral shutter on a cylinder. The 68000 chooses the radius and angle
of each ring. The texture has four-pixel footprints for horizontal fetches.
"""

import math
import numpy as np


RADIUS = 74
REPEATS = 12
PITCH = 40
HEIGHT = 80
GRADIENTS = ((-1, 0), (-.88, .53), (-.55, .94), (0, 1),
             (.55, .94), (.88, .53), (1, 0), (0, 1.94))
METAL = ("000", "001", "012", "024", "146", "367", "046", "076",
         "477", "777", "667", "724", "721", "764", "326", "547")


def enamel(u, r):
    """Return one colour index of the unwrapped shutter."""
    # Each blade covers 1/12 turn. Narrow the tip near the aperture stop.
    x = (u + .27*r + .009*r*r) % 32
    tip = 1.4 + (x / 10) ** 1.9
    if r < tip or r >= 74:
        return 0
    if r < 52:
        d = r - tip
        if d < 1.5:
            return 9
        if d < 2:
            return 8
        if d < 3.5:
            return 7
        if d < 5:
            return 6
        if x < 1.25:
            return 1
        if x < 3:
            return 10 if r < 33 else 5
        if x < 4.5:
            return 5
        if x > 30:
            return 1
        if x > 28:
            return 2
        # A thin hot strip sits recessed inside each blade.
        if 18 < d < 39 and 5 < x < 11:
            if 21 < d < 35 and 6 < x < 10:
                return 13 if x < 7.5 or d > 32 else 12
            return 1
        if d > 31 and 16 < x < 25:
            if d < 32 or x < 17:
                return 1
            if 34 < d < 39 and 18 < x < 23:
                return 8 if d < 36 else 6
            return 3
        panel = .65*x + .85*d
        if 23 < panel < 26:
            return 4
        if 15 < panel < 23:
            return 5 if panel < 19 else 4
        if x < 6 and d < 18:
            return 4
        if 17 < x < 22 and 6 < d < 14:
            return 6
        if d > 41:
            return 1 if x < 15 else 2
        return 3 if x < 19 else 2

    # The outer bearing, encoder marks, ceramic lugs and two broken rings.
    if r < 54:
        return 1
    if r < 56:
        return 7 if r < 55 else 8
    if r < 57.5:
        return 2
    if r < 61:
        return 5 if u % 4 < 1.4 or r < 59 else 2
    x = (u + .63*(r-62)) % 32
    if r < 69:
        if x < 2 or x >= 31:
            return 1
        if x < 13:
            if 4 < x < 11 and 63 <= r < 67:
                return 12 if x < 9 else 13
            return 3 if r < 68 else 4
        if x < 15:
            return 1
        if x < 17:
            return 9 if r < 65 else 5
        if 19 <= x < 27 and 63 <= r < 65:
            return 2
        if r < 63:
            return 10
        return 4 if x >= 26 else 5
    if r < 70.5:
        return 1
    if r < 71.5:
        return 7
    return 8 if u < 18 and r < 73.2 else 0


def make_texture():
    words = np.empty((len(GRADIENTS), HEIGHT, PITCH), dtype=np.uint16)
    for k, (dr, du) in enumerate(GRADIENTS):
        for r in range(HEIGHT):
            for u in range(PITCH):
                texel = 0
                for d in (-1.5, -.5, .5, 1.5):
                    texel = texel * 16 + enamel((u + .5 + d * du) % 32, r + .5 + d * dr)
                words[k, r, u] = texel
    return words


def build():
    """Group all 4-pixel strips by radius. Opposite points are reflected
    through the origin by the tilemap. This retains a common handedness.
    """
    groups = [[] for _ in range(RADIUS)]
    tiles = []
    clear = []
    for ty in range(-10, 0):
        for tx in range(-10, 10):
            nearest = math.hypot((tx if tx >= 0 else -tx-1)*8 + .5, (-1-ty)*8 + .5)
            if nearest >= RADIUS:
                continue
            tile = len(tiles)
            tiles.append((tx, ty))
            for q in range(16):
                x = tx*8 + (q & 1)*4 + 2
                y = ty*8 + (q >> 1) + .5
                radius = math.hypot(x, y)
                dst = tile*32 + q*2
                if radius >= RADIUS:
                    clear.append(dst)
                    continue
                scale = REPEATS*32 / math.tau
                theta = math.floor(math.atan2(y, x)*scale) & 31
                du = -y*scale/(radius*radius)
                dr = x/radius
                def cost(i):
                    a, b = GRADIENTS[i]
                    return (a-dr)**2 + (b-du)**2
                g = min(range(len(GRADIENTS)), key=cost)
                groups[int(radius)].append((dst, theta, g))
    return tiles, groups, clear


def kernel(groups):
    # Angular coordinates are split into four groups of eight. Each radius
    # loads four wrapped read pointers. Only eight extra columns of texture
    # are needed to allow every four-pixel gather to be branch-free.
    asm = [
        "    .text",
        "    .align 2",
        "    .globl fr_turn",
        "fr_turn:",
        "    movem.l a2-a6,-(sp)",
        "    movea.l 24(sp),a4",
        "    movea.l 28(sp),a5",
        "    movea.l 32(sp),a6",
    ]
    for radius, group in enumerate(groups):
        asm.append(f"    move.w (a5)+,d0 /* r = {radius} */")
        asm.append("    movem.l 0(a6,d0.w),a0-a3")
        for dst, theta, g in group:
            src = ((g-4)*PITCH*HEIGHT + (theta & 7))*2
            assert -32768 <= src < 32768
            asm.append(f"    move.w {src}(a{theta >> 3}),{dst}(a4)")
    asm += ["    movem.l (sp)+,a2-a6", "    rts"]
    return "\n".join(asm) + "\n"
