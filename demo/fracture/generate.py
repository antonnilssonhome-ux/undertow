"""Build the moving aperture, face tile atlas and hardware palettes."""

import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import aperture
import retina


OLD = 1152
LENS = OLD - 150
SLOTS = list(range(1, LENS)) + list(range(1664, 1792)) + list(range(1984, 2048))


def save(path, data):
    if isinstance(data, str):
        data = data.encode("ascii")
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)


def words(data):
    return np.asarray(data, dtype=">u2").tobytes()


class Table:
    def __init__(self):
        self.payload = bytearray()
        self.header = []
        self.asm = ['    .section .rodata', '    .align 2', 'fr_assets:',
                    '    .incbin "fracture.bin"']

    def define(self, value, data):
        self.header.append(f"#define {value} {data}")

    def emit(self, label, data):
        assert not len(data) % 2
        self.asm.extend([f"    .globl {label}",
                         f"    .set {label},fr_assets+{len(self.payload)}"])
        self.header.append(f"extern const u16 {label}[{len(data)//2}];")
        self.payload.extend(data)

    def write(self, out, program):
        save(out / "fracture.bin", self.payload)
        save(out / "fracture.inc", "\n".join(self.asm) + "\n" + program)
        save(out / "fracture_data.h", "\n".join(self.header) + "\n")


class Tiles:
    def __init__(self):
        self.data = bytearray()
        self.lookup = {bytes(64): 0}

    def __len__(self):
        return len(self.data) // 32

    def tile(self, v, force=False):
        px = np.asarray(v, dtype=np.uint8)
        if not force and px.tobytes() in self.lookup:
            return self.lookup[px.tobytes()]
        i = SLOTS[len(self)]
        for flag, block in ((0, px), (0x0800, px[:, ::-1]),
                            (0x1000, px[::-1]), (0x1800, px[::-1, ::-1])):
            self.lookup.setdefault(block.tobytes(), i | flag)
        self.data += (px[:, 0::2] * 16 + px[:, 1::2]).tobytes()
        return i

    def sprite(self, matrix):
        height, width = matrix.shape
        assert width % 8 == 0 and height % 8 == 0
        base = SLOTS[len(self)]
        for x in range(0, width, 8):
            for y in range(0, height, 8):
                self.tile(matrix[y:y+8, x:x+8], True)
        assert SLOTS[len(self)-1] == base + (width*height//64) - 1
        return base


def crystal(size, shape):
    img = Image.new("L", (size, size))
    draw = ImageDraw.Draw(img)
    if not shape:
        # A long sliver, a darker back, and a clipped bright cutting edge.
        draw.polygon([(0, size-1), (int(.34*size), int(.23*size)), (size-1, 0)], 2)
        draw.polygon([(0, size-1), (int(.35*size), int(.22*size)), (int(.56*size), int(.43*size))], 4)
        draw.polygon([(int(.34*size), int(.23*size)), (int(.58*size), int(.41*size)), (size-1, 0)], 5)
        draw.line([(0, size-1), (int(.34*size), int(.23*size)), (size-1, 0)], 8)
        draw.line([(int(.34*size), int(.23*size)), (int(.58*size), int(.41*size))], 9)
    elif shape == 1:
        a = size//2
        draw.line((0, a, size-1, a), 8)
        draw.line((a, 0, a, size-1), 8)
        draw.polygon([(a-2, a), (a, a-4), (a+2, a), (a, a+4)], 9)
        draw.line((a-4, a, a+4, a), 9)
    elif shape == 2:
        # Palette 3 indices 14 and 15 raise and lower the light on the planes.
        draw.polygon([(0, size-1), (int(.30*size), int(.14*size)), (size-1, 0)], 15)
        draw.polygon([(0, size-1), (int(.30*size), int(.14*size)),
                      (int(.49*size), int(.38*size))], 14)
        draw.line([(0, size-1), (int(.30*size), int(.14*size)), (size-1, 0)], 5)
        draw.line([(int(.30*size), int(.14*size)), (int(.49*size), int(.38*size))], 14)
    return np.asarray(img)


def flare():
    img = Image.new("L", (32, 16))
    draw = ImageDraw.Draw(img)
    draw.line((0, 8, 31, 8), 7)
    draw.line((4, 8, 27, 8), 8)
    draw.line((16, 0, 16, 15), 8)
    draw.polygon([(10, 8), (14, 6), (16, 1), (18, 6), (22, 8),
                  (18, 10), (16, 15), (14, 10)], 8)
    draw.polygon([(10, 8), (14, 7), (16, 3), (18, 7), (22, 8),
                  (17, 9), (16, 13), (15, 9)], 9)
    return np.asarray(img)


def specular(cap):
    """The surface of the glass, in the VDP's two operator inks."""
    y, x = np.indices((32, 32))
    dx = x - y*.5 - 8
    step = np.array(((0, 8, 2, 10), (12, 4, 14, 6),
                     (3, 11, 1, 9), (15, 7, 13, 5)))
    taper = np.minimum(1, y/27) if cap else 1
    strength = np.maximum(0, 13-1.6*abs(dx))*taper
    ink = np.where(dx < -3, 15, 14)
    return np.where(strength > step[y%4, x%4], ink, 0)


def backplate(tiles, table):
    pat, group, rgb = retina.fit()
    board = np.zeros((32, 64), dtype=np.uint16)
    # A 4 by 4 patch of the eye is also a set of independently flying 32 by
    # 32 sprites. Reorder the tiles in this area into links down the columns.
    sat = []
    for y in range(6, 22, 4):
        for x in range(12, 28, 4):
            packed = pat[y:y+4, x:x+4].transpose(0, 2, 1, 3).reshape(32, 32)
            palette = int(group[y, x])
            assert (group[y:y+4, x:x+4] == palette).all()
            sat += [y*8 + 128, 0xf00, tiles.sprite(packed) | (palette << 13), x*8 + 128]
    table.emit("fr_chips", words(sat))
    table.define("FR_PIECES", len(sat)//4)
    for y in range(28):
        for x in range(40):
            board[y, x] = tiles.tile(pat[y, x]) | (int(group[y, x]) << 13)
    # Turn the borders back on themselves. The warped scanlines can look
    # outside the main image without exposing an empty strip.
    board[:28, 40:52] = board[:28, 28:40][:, ::-1] ^ 0x0800
    board[:28, 52:] = board[:28, :12][:, ::-1] ^ 0x0800
    board[28:30] = board[26:28][::-1] ^ 0x1000
    board[30:] = board[:2][::-1] ^ 0x1000
    table.emit("fr_face", words(board))
    return rgb


def markings(x, y):
    """Etched concentric arcs and five-phase lights surrounding the shutter."""
    r = math.hypot(x, y)
    a = math.atan2(y, x) / math.tau
    u = a * 360
    phase = 9 + int(u/3) % 5
    if r < 77:
        return 0
    if r < 81:
        return phase if r < 79 and u % 15 < 11 else 0
    if r < 83:
        return 2 if r < 82 else 0
    if r < 88:
        return 4 if u % 15 < 1.2 else 2 if u % 3 < .57 and r < 86 else 0
    if r < 99:
        if u < 11 or 31 < u < 39 or u > 78:
            return 3 if r < 89 else 0
        x1 = (u + (r-88)*.33) % 24
        if 3 < x1 < 22:
            if 89 < r < 92:
                return 2 if x1 > 7 else phase
            if 93 < r < 97 and 6 < x1 < 10:
                return 7 if x1 < 8 else 8
            return 1 if r < 98 else 3
    if r < 108:
        if r < 100 and u < 64:
            return 2
        if u % 45 < 1.3 and r < 107:
            return 5 if r < 105 else 7
        if 101 < r < 103 and 18 < u < 25:
            return 4
        return 0
    if x > 178 or y > 114:
        return 0
    # Short connectors start at regular clock positions then split.
    if abs(y - 21) < .57 and x < 166:
        return 3
    if 110 < x < 127 and 24 < y < 28 and (x + y) % 4 < 2:
        return 4
    if abs(y - (x-93)) < .71 and 121 <= x < 155:
        return 3
    if abs(y - (x-108)) < .71 and 129 <= x < 161:
        return 4
    if 4 < y < 8 and 118 < x < 160:
        return phase if (x+y) % 7 < 5 else 0
    if 44 < x < 116 and abs(y - (.42*x+52)) < .62:
        return 2
    if 116 < r < 147 and 31 < u < 38:
        if u < 32 or u > 37:
            return 4
        if 124 < r < 132:
            return 7
        return 1
    return 0


def foreground(tiles, table, lens):
    board = np.zeros((32, 64), dtype=np.uint16)
    for tx in range(24):
        for ty in range(15):
            tile = [[markings(tx*8 + i + .5, ty*8 + j + .5) for i in range(8)] for j in range(8)]
            value = tiles.tile(tile)
            if not value:
                continue
            for x, xflip in ((20+tx, 0), (19-tx, 0x0800)):
                for y, yflip in ((14+ty, 0), (13-ty, 0x1000)):
                    board[y % 32, x % 64] = 0xe000 | (value ^ xflip ^ yflip)
    for i, (x, y) in enumerate(lens):
        # Deliberately retain the chirality. Each tile reappears 180 degrees
        # opposite itself, so all twelve blades turn in the same direction.
        board[14+y, 20+x] = 0xc000 | (LENS+i)
        board[13-y, 19-x] = 0xd800 | (LENS+i)
    # High priority extends through transparent cells so that shadows
    # only come from the travelling pieces of glass.
    table.emit("fr_marks", words(board | 0x8000))


def rgb(s):
    return np.array([[int(v) for v in c] for c in s], dtype=np.float64)


def cram(data):
    v = np.clip(np.round(data), 0, 7).astype(np.uint16)
    return words((v[..., 0] << 1) + (v[..., 1] << 5) + (v[..., 2] << 9))


def palettes(table, face):
    cold = rgb(("001", "001", "001", "002", "002", "013", "013", "014",
                "013", "012", "002", "013", "024", "035", "025", "013",
                "001", "001", "002", "002", "013", "014", "025", "024",
                "035", "045", "056", "014", "114", "167", "025", "104"))
    night = rgb(("001", "001", "001", "102", "102", "103", "213", "202",
                 "202", "102", "102", "213", "314", "426", "314", "213",
                 "001", "001", "101", "102", "103", "114", "114", "215",
                 "325", "536", "547", "214", "315", "647", "326", "214"))
    liftoff = rgb(("001", "001", "102", "103", "114", "224", "325", "425",
                   "425", "324", "324", "436", "557", "677", "557", "446",
                   "001", "001", "102", "103", "114", "125", "046", "056",
                   "076", "376", "577", "325", "536", "777", "667", "446"))
    face_pal = []
    for source, target in ((cold, night), (night, liftoff), (liftoff, face)):
        for t in range(8):
            face_pal.append(source + (target - source)*t/8)
    face_pal.append(face)
    table.emit("fr_veil", cram(np.array(face_pal)))

    blue = rgb(aperture.METAL)
    red = rgb(("000", "001", "103", "315", "536", "747", "613", "724",
               "755", "777", "766", "376", "076", "477", "416", "537"))
    teal = rgb(("000", "001", "012", "023", "035", "056", "045", "076",
                "477", "777", "677", "713", "714", "747", "326", "547"))
    shell = rgb(("000", "001", "102", "213", "436", "657", "035", "076",
                 "477", "777", "766", "724", "722", "764", "326", "547"))
    # B heats the steel to gold. The two pad directions shift it through
    # coral and jade. Only palette two changes, preserving the eye beneath.
    gold = rgb(("000", "001", "202", "423", "643", "765", "631", "752",
                "775", "777", "776", "033", "066", "377", "723", "746"))
    coral = rgb(("000", "001", "102", "313", "625", "756", "501", "711",
                 "754", "777", "767", "034", "157", "377", "721", "742"))
    jade = rgb(("000", "001", "012", "034", "056", "267", "042", "074",
                "573", "777", "677", "315", "546", "746", "275", "577"))
    schemes = [blue, red, teal, shell]
    original = schemes.copy()
    for part in (1, 2):
        schemes.extend(s + (gold-s)*part/3 for s in original)
    schemes.extend(coral + (gold-coral)*i/4 for i in range(4))
    schemes.extend(gold + (jade-gold)*i/4 for i in range(5))
    iris = []
    for scheme in schemes:
        for level in (1.0, 1.15):
            iris.append(scheme * level)
    table.emit("fr_bearing", cram(np.array(iris)))
    lamps = []
    for data in [("000", "012", "024", "035", "056", "177", "467", "714", "745",
                  "377", "067", "025", "014", "013", "314", "002"),
                 ("000", "102", "213", "325", "515", "735", "547", "067", "477",
                  "766", "734", "513", "312", "212", "326", "102")]:
        for i in range(5):
            c = rgb(data)
            c[9:14] = np.roll(c[9:14], i, axis=0)
            lamps.append(c)
    table.emit("fr_lamps", cram(np.array(lamps)))


def generate(out):
    out.mkdir(exist_ok=True, parents=True)
    table = Table()
    lens, groups, _ = aperture.build()
    assert len(lens) == OLD - LENS
    table.define("FR_LENS", LENS)
    table.define("FR_OLD", OLD)
    table.define("FR_RADIUS", aperture.RADIUS)
    table.define("FR_PITCH", aperture.PITCH)
    table.define("FR_HEIGHT", aperture.HEIGHT)
    table.emit("fr_steel", words(aperture.make_texture()))
    # Contiguous sines for a radial ripple and the two scanline motions.
    def sine(step, amplitude, n):
        return words([round(math.sin(step*i*math.tau/256)*amplitude) & 65535
                      for i in range(256+n)])
    table.emit("fr_cone", sine(11, 2048, 74) + bytes(74*2))
    table.emit("fr_shift", sine(11, 256, 28))
    table.emit("fr_delta", sine(17, 4, 28) + sine(17, 1, 28) + bytes(28*2))
    tiles = Tiles()
    for side in (8, 16, 24, 32):
        table.define("FR_CHIP" + str(side), tiles.sprite(crystal(side, 0)))
        table.define("FR_GLASS" + str(side), tiles.sprite(crystal(side, 2)))
    table.define("FR_STAR", tiles.sprite(crystal(16, 1)))
    table.define("FR_FLARE", tiles.sprite(flare()))
    table.define("FR_GLARE", tiles.sprite(specular(False)))
    table.define("FR_CAP", tiles.sprite(specular(True)))
    face = backplate(tiles, table)
    n = len(tiles)
    foreground(tiles, table, lens)
    print("Fracture:", n, "tiles before markings,", len(tiles), "of", len(SLOTS), "slots")
    table.emit("fr_tiles", tiles.data)
    palettes(table, face)
    table.write(out, aperture.kernel(groups))
    print(len(table.payload), "asset bytes,", len(lens)*32, "bytes of VRAM written per shutter update")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    generate(parser.parse_args().out)
