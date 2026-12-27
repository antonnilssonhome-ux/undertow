"""Verify the live aperture and sprite line limits in a built cartridge.

Run on a single-chapter cartridge or a capture starting at Optics.
No instrumentation or modified executable is required.
"""

import argparse
import ctypes
import math
from pathlib import Path
import sys

import numpy as np

import aperture
import retina
from relay_check import Shatter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from capture import open_core, pad_button


def sine(a):
    return round(math.sin(a*math.tau/256)*256)


def position(t, pulse, level=0, bend=0):
    """Direct projection, independent of the assembly's distance accumulator."""
    bar, k = divmod(t, 96)
    rate = (12, 6, 4, 3)[bar]
    step, delay = divmod(k, rate)
    jerk = 16 - delay*16//rate
    kick = pulse >> 4
    warp = False

    s = sine
    if bar == 0:
        angle = k*2 + step*2
        opening = 8 + (s(k*3)>>5) + kick//2
        scale = max(437-k*7, 269) + (s(k*3)>>4) + kick
    elif bar == 1:
        angle = -k*3 - step*2
        opening = 5 + ((s(k*5)+256)>>5) + kick//2
        split = s(k*16//3)*(47 if k<48 else 63)//256
        scale = 267 + abs(split)*2
        warp = 66 <= k < 84
    elif bar == 2:
        angle = k + (k*k>>6) + step
        opening = 24 + (s(4*k)>>4) - jerk//2 if k < 52 else k-43
        scale = 261 + (s(k*3)>>3) + (pulse&15)
        warp = k < 36
    else:
        angle = -3*k - step
        opening = 21-k//4 if k < 48 else 6
        scale = 256 + ((s(5*k)>>3) if k < 48 else 2*(k-48)**2)
        warp = 24 <= k < 54
    angle += (level+bend)//2
    opening = min(52, opening + (level+bend)//4)
    scale += (level+bend)//2
    i = np.arange(aperture.RADIUS)
    d = i*scale*2
    if warp:
        d += np.rint(np.sin((k*7 + i*11)*math.tau/256)*2048).astype(int)
    r = d//512
    off = (r < opening) | (r >= 75)
    phase = np.where(r < 52, angle, np.where(r < 61, angle//2, -angle))
    radius = np.where(r < 52, r-opening, r)
    return np.where(off, 79, radius), np.where(off, 0, phase) & 31


def scrolls(t, level, bend):
    """Project both scrolling planes independently of the packed accumulator."""
    bar, k = divmod(t, 96)
    rate = (12, 6, 4, 3)[bar]
    step, delay = divmod(k, rate)
    jerk = 16 - delay*16//rate
    if bar == 3 and step%8 >= 6:
        jerk //= 2
    stop = max(0, jerk-10)
    side = (-1)**step
    split = 0
    if bar == 0:
        x, y = sine(k*3)//16+side*(stop//2), sine(k*4)//32
        drift, tear = 95-k//2, 2*stop
    elif bar == 1:
        x, y = side*(jerk//4), 0
        drift, tear = 41+(sine(k*3)+256)//16, stop
        split = sine(k*16//3)*(47 if k<48 else 63)//256
    elif bar == 2:
        x = sine(k*4)*(96-k)//512 + side*(jerk//4)
        y = sine(k*3+11)*(96-k)//1024
        drift, tear = (39-k//4 if k < 48 else (96-k)//2), stop
    else:
        x = side*(jerk//4) if k < 60 else 0
        y = sine(k*6)//32 if k < 60 else 0
        drift, tear = 12+sine(k*5)//32, stop//2
    tilt = side*(jerk//2 if bar>1 else jerk)
    if bar == 2 and k >= 64:
        tilt //= 2
    lean = sine(t*3)*level//512 + bend//2
    rows = np.arange(224)
    strip = rows//8
    turn = (rows-112)*lean + 32
    a = x + turn//64 + np.where(rows < 112, split, -split)
    a += np.where(strip%4 == step%4, side*tear, 0)
    delta = 0 if drift < 7 else 1 if drift < 40 else 4
    b = 512 + sine(t*3)*drift//256 + np.where(strip%4 < 2, -tilt, tilt)
    b += np.rint(256*np.sin((5*t+11*strip)*math.tau/256)).astype(int)*drift//256
    b += np.rint(delta*np.sin((7*t+11*step+17*strip)*math.tau/256)).astype(int)*(rows%8)
    assert 278 <= b.min() and b.max() <= 746
    h = np.column_stack((a,b + (turn%64)*1024))
    col = np.arange(20)
    q = np.rint(256*np.sin((9*col+3*t)*math.tau/256)).astype(int)
    a = -y + bend//2 + ((col*16-152)*lean+32)//64
    a += np.where(col < 10, -split, split) + np.where(col%4 == step%4, q*tear//512, 0)
    b = (q+sine(2*t+37)//2)*drift//512
    # One shared height for both planes at the two ends of the glass.
    a[[0,-1]] = b[[0,-1]] = (b[0]+b[-1])//2
    return h.astype(np.uint16), np.column_stack((a,b)).astype(np.uint16)


def hand(e):
    bend = e.get('solo_bend')
    return e.get('solo_level'), bend if bend < 32768 else bend-65536


def sprite_max(raw):
    table = raw[:48*4].reshape(48, 4)
    last = np.nonzero((table[:, 1] & 127) == 0)[0][0]
    table = table[:last+1].astype(int)
    assert np.array_equal(table[:, 1] & 127, np.arange(1, last+2) % (last+1))
    top = (table[:, 0] & 511) - 128
    width = (((table[:, 1]>>10) & 3)+1)*8
    height = (((table[:, 1]>>8) & 3)+1)*8
    y = np.arange(224)[:, None] - top
    live = (y >= 0) & (y < height)
    return int(live.sum(axis=1).max()), int((live*width).sum(axis=1).max())


def final_image(core):
    """Compare every native colour boundary without assuming emulator gamma."""
    mapped, group, rgb = retina.fit()
    indices = (mapped + 16*group[:, :, None, None]).transpose(0, 2, 1, 3)
    expected = (rgb @ np.array([1, 8, 64]))[indices.reshape(224, 320)]
    data, w, h, stride = core.pic
    width = 4 if core.fmt == 1 else 2
    actual = np.frombuffer(data, "<u%d" % width).reshape(h, stride//width)[:224, :320]
    actual = actual.astype(np.int64)
    if width == 4:
        actual &= 0xffffff
    mapping = np.unique((actual << 9) | expected)
    assert len(mapping) == len(np.unique(expected)) == len(np.unique(actual)), mapping
    return len(mapping)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--core", default="genesis_plus_gx")
    parser.add_argument("--pal", action="store_true")
    parser.add_argument("--play", choices=("sweep","hold","up","down"))
    args = parser.parse_args()
    folder = args.folder.resolve()
    rom = (folder/"Undertow.md").read_bytes()
    symbols = {row[2]: int(row[0], 16) for line in (folder/"symbol.txt").read_text().splitlines()
               if len(row := line.split()) == 3}
    start = symbols["music_pulse"] + 60*96
    pulse = rom[start:start+384]
    steel = aperture.make_texture()
    tiles, groups, _ = aperture.build()
    strips = np.array([(r, addr//2, u, g) for r, group in enumerate(groups)
                       for addr, u, g in group]).T
    r, dst, u, gradient = strips
    expected = np.zeros(len(tiles)*16, dtype=np.uint16)
    emu = open_core(folder, args.core, args.pal)
    samples, peak, late, colors = 0, (0, 0), [], None
    try:
        work = emu._words[emu.syms["work"]//2:]
        lens = work[:len(expected)]
        ring = work[len(expected):len(expected)+aperture.RADIUS].view(np.int16)
        scroll = work[len(expected)+aperture.RADIUS:][:448].reshape(224, 2)
        vertical = work[len(expected)+aperture.RADIUS+448:][:40].reshape(20, 2)
        sat = work[len(expected) + aperture.RADIUS + 224*2 + 40:]
        # PicoDrive yields partway into a new draw on PAL. It also exposes
        # completed VRAM, so compare the pattern and SAT actually presented.
        use_vram = args.core == "picodrive"
        shatter = None
        if use_vram:
            assert emu.core.retro_get_memory_size(3) == 65536
            start = emu.core.retro_get_memory_data(3)
            vram = np.ctypeslib.as_array((ctypes.c_uint16*32768).from_address(start))
            base = (1152-len(tiles))*16
            lens = vram[base:base+len(expected)]
            scroll = vram[0xf400//2:][:448].reshape(224, 2)
            sat = vram[0xf000//2:]
            if "fracture_join" in symbols:
                shatter = Shatter(rom, symbols, vram)
        for field in range(1650):
            mode = args.play if emu.get("on_screen") else None
            if mode == "sweep":
                mode = ("up", "down", "hold", None, None, "down", "up", None)[field//14%8]
            keys = {None:(), "hold":("B",), "up":("B","Up"), "down":("B","Down")}[mode]
            emu.hold([pad_button(args.core, name) for name in keys])
            previous = hand(emu)
            emu.step()
            if emu.get("fault") or emu.get("errors") or emu.get("missed"):
                raise RuntimeError("Cartridge fault or missed frame")
            if shatter and shatter.inspect(emu, work):
                shatter = None
            if emu.get("scene_start") != 60*96 or not emu.get("on_screen"):
                if samples:
                    break
                continue
            # A continuous cut starts drawing while the last Optics field
            # is still on the display. Its local time can exceed 1,100.
            if 0 < emu.get("shown") < 364 and emu.get("last_bytes") > 4800:
                late.append((emu.get("submit_line"), emu.get("last_bytes")))
            if 369 <= emu.get("shown") < 384:
                colors = final_image(emu)
                break
            # GX and BlastEm stop after the next draw has finished.
            t = emu.get("shown") if use_vram else emu.get("song") - 60*96
            if not 0 <= t < 364:
                continue
            level, bend = previous if use_vram else hand(emu)
            level = min(level, 364-t)
            bend = min(level, max(-level, bend))
            v, phase = position(t, pulse[t], level, bend)
            rows = (v-40)*512 + phase*16
            h, vs = scrolls(t, level, bend)
            assert np.array_equal(scroll, h), (t, "horizontal", np.count_nonzero(scroll != h))
            if not use_vram:
                assert np.array_equal(vertical, vs), (t, "vertical", np.count_nonzero(vertical != vs))
                assert np.array_equal(ring, rows), (t, np.count_nonzero(ring != rows))
            expected[dst] = steel[gradient, v[r], (u+phase[r]) & 31]
            assert np.array_equal(lens, expected), (t, np.count_nonzero(lens != expected))
            peak = tuple(max(a,b) for a,b in zip(peak, sprite_max(sat)))
            samples += 1
    finally:
        emu.quit()
        emu.session.cleanup()
    assert not shatter or not shatter.frames
    assert samples >= (300 if args.pal else 360) and colors
    assert peak[0] <= 20 and peak[1] <= 320, peak
    print(args.core, "PAL" if args.pal else "NTSC", samples, "live buffers,",
          peak[0], "sprites and", peak[1], "pixels on busiest lines,",
          max(x[0] for x in late), "latest submit line,",
          max(x[1] for x in late), "peak DMA bytes,", colors, "colours in final eye")


if __name__ == "__main__":
    main()
