# Building the Undertow performance analyzer

The performance video shows what the emulated Mega Drive does during each refresh. A modified Genesis Plus GX core runs the release ROM. A Python script records the measurements alongside the picture and sound, then draws the panel offline. The cartridge spends no cycles on the panel.

This guide describes the hooks and capture format so you can implement them in another emulator. The example runs with a stock Genesis Plus GX core. It also reads timing counters if you implement the small interface below. The modified emulator and the video production scripts are separate from this repository.

## Start with a reference run

Keep the ROM, region, controller inputs, reset sequence, emulator revision and video and audio settings fixed. Disable frame skipping, rewind and speculative execution. Save the original picture and audio before adding probes. If your emulator can run ahead, collect only the timeline it commits.

The reference capture covers one uninterrupted NTSC loop of Undertow build 1C0A in Genesis Plus GX v1.7.4 at revision `b9c2316`, with no controller input. The [build instructions](../README.md#build) include the ROM digest. Keep the matching `symbol.txt` and ELF file. A rebuild that moves a function can invalidate the address probes even when the picture looks identical.

### Try it with the existing host

Build the demo, set `UNDERTOW_CORES` as described under [Tests](../README.md#tests), and save this example as `demo/probe.py`. From the repository root run `python -B demo/probe.py out/undertow > trace.csv`. It records the first 120 refreshes. Pass `12288` after the directory for the full loop.

```python
import csv
import ctypes as C
import sys
import zlib

import numpy as np
from host import Console

emu = Console(sys.argv[1])
try:
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 120
    read = getattr(emu.core, "retro_undertow", None)
    if read is not None:
        read.argtypes = [C.c_uint]
        read.restype = C.POINTER(C.c_uint32)
        counters = np.ctypeslib.as_array(read(0), shape=(64,))
        hits = np.ctypeslib.as_array(read(1), shape=(0x30000,))
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["frame", "crc32", "colors", "presents", "dma_bytes",
                  "wait_mclk", "dma_mclk", "z80_held_mclk"])
    i = 0
    for _ in range(count + 600):
        if read is not None:
            counters.fill(0)
            hits.fill(0)
        emu.step()
        if not emu.get("presents"):
            continue
        data, w, h, pitch = emu.pic
        assert emu.fmt == 2 and (w, h) == (320, 224)
        pixels = np.frombuffer(data, "<u2").reshape(h, pitch // 2)[:, :w].copy()
        timing = counters[[0, 1, 28]].tolist() if read is not None else [""] * 3
        out.writerow([i, f"{zlib.crc32(pixels):08x}", np.unique(pixels).size,
                      emu.get("presents"), emu.get("last_bytes"), *timing])
        i += 1
        if i == count:
            break
    if i != count:
        raise RuntimeError("Capture ended before the requested frame count")
finally:
    emu.quit()
```

[host.py](host.py) loads the core, binds its callbacks and resolves RAM addresses by symbol. The example expects little-endian RGB565. It strips row padding before calculating the CRC. On a stock core the last three columns are empty. The first picture of the reference run had CRC32 `ef32a6fc`, 42 distinct colors and 1,208 queued DMA bytes.

## Add probes to the core

Use the emulator's master clock for timestamps. A faster host PC should shorten the capture session without changing any measurements. A debugger with execution and bus callbacks can supply the same events as source edits, provided it reports emulated time and does not skip events.

The core keeps two arrays in memory for the entire session. This is the essential C interface. Compile it once into the core and export the function from the shared library. Add it to the export list if the linker restricts visible symbols.

```c
#include <stdint.h>

static uint32_t counters[64];
static uint32_t hits[0x30000];

#ifdef _WIN32
__declspec(dllexport)
#endif
uint32_t *retro_undertow(unsigned which)
{
    return which ? hits : counters;
}
```

Declare the function in a shared header and obtain the pointers once per subsystem. Use C linkage for a C++ build. The Python example assumes exactly these buffer sizes. Only bind it to a build with this interface. A native frontend can keep the arrays private and copy a snapshot into a queue instead.

Clear the per-refresh arrays immediately before running the core. After it returns, copy the counters, picture, audio and relevant RAM while emulation is paused. The next clear invalidates any view of the previous data. Keep ongoing bus ownership and other persistent state outside the arrays. With a threaded renderer, finish the relevant work before publishing the snapshot.

### Where to count

| Core location in Genesis Plus GX | Event and destination |
|---|---|
| `core/m68k/m68kcpu.c` | Before decoding an instruction, save the PC and clock. Increment `hits[pc >> 1]` for even PCs below `0x60000`. After execution and cycle accounting, add elapsed clocks to slot 0 for known wait instructions. |
| `core/vdp_ctrl.c` | When DMA takes the 68000 bus, add the stall duration to slot 1. Count CPU writes to CRAM in slot 31. |
| `core/genesis.c` | On a Z80 bus grant to the 68000, remember the time. On release accumulate the held interval in slot 28. Count starts and ends in 29 and 30. |
| `core/z80/z80.c` | Accumulate executed instruction clocks in slot 2 as a cross-check. Sample the two PCM voices before mixing. |
| `core/vdp_render.c` | Mark each fetched tile in a 2,048-entry bitmap. Increment slot 32 on first use and 33 on every access. Clear the bitmap between refreshes. |
| `core/sound/ym2612.c` and `core/sound/psg.c` | Record FM peaks during synthesis and sample the PSG volume settings at the end of the refresh. |

The PC array covers the first 384 KiB of the address space. For banked code, identify a site by bank and address. For a recompiler, instrument guest instructions or split translated blocks at probe sites. Counting host instructions or block entries alone loses events inside a block.

### Timing and the meaning of the gauges

The NTSC timebase in Genesis Plus GX has 3,420 master clocks per line and 262 lines per refresh, so `T = 896040`. Get these values and the VBlank phase from your scheduler for other video modes. Split intervals that cross a refresh boundary and carry the active state forward. Use a monotonic clock or account for counter wrap.

| Gauge | Calculation for one refresh |
|---|---|
| 68000 busy | `100 × (T - wait - dma_stall) / T` |
| Z80 running | `100 × (T - bus_held) / T` |
| VDP DMA | `100 × dma_stall / T` and the byte count from `last_bytes` |
| Until VBlank | `(next_blank_clock - submission_clock) / clocks_per_line` |
| Pose rate | `refresh_hz / refreshes_between_presentations` |

**68000 busy is an estimate.** Find the polling loops in the disassembly of [engine.c](engine.c), including inlined copies of `wait_batch`. Count only the instructions that wait for a flag or deadline. Time each instruction from before opcode fetch through the final cycle charge. In 1C0A the instructions at `0x0ed4` and `0x0eda` form one such loop. Inspect each branch target before classifying a new build. Unrecognized polling counts as busy. If a core charges DMA inside an instruction, remove overlapping stalls from the wait total before subtracting both.

**Z80 running** measures time the sound CPU has the bus available. It includes idle code. Count actual changes of ownership, since repeated requests can leave the state unchanged. A core that models reset or HALT separately can expose those as additional gauges.

**DMA** has two units because a byte count alone cannot describe the stall. In [tick_irq](engine.c) the demo records the size of the batch it sent. Without that symbol, accumulate completed transfer lengths in the VDP, converting words to bytes where appropriate. Separate internal fills and copies from transfers that stop the CPU.

**Until VBlank** uses the time the renderer hands its batch to the interrupt handler. The analyzer watches for stores to `pending` in `post`. It records the timestamp in slot 26 and counts submissions in slot 27. The capture checked for one submission per measured refresh. Align the clock to the intended deadline. Preserve a negative margin for a late submission instead of silently assigning it to the following blank.

For example, the first refresh spent 60,886 clocks waiting and 19,210 stalled on DMA. That gives 91.0611% busy. The batch was submitted at clock 799,098, leaving 28.346 lines before blanking.

## Map code to visible work

Disassemble the exact ELF with `objdump -d` from the toolchain. Look for an instruction that executes once per event. Compare the surrounding branches with the source, then check every unrolled copy. Save this mapping alongside the ROM digest. These are the hexadecimal sites used for 1C0A.

| Event | 68000 instruction addresses |
|---|---|
| Wait loops | `ed4 eda f68 f6e ff2 ff8 13fa 1400 148a 1490 150e 1514 1578 157e 15a0 15a6 1624 162a 162e 1634 1770 1776 17f4 17fa 18a6 18ac`, plus the inclusive range `1654–16a8` |
| Batch submission | `f10 fa4 14c6 15dc 17ac` |
| Line interrupt vector | `ffc800` after masking the PC to 24 bits. Count this separately in slot 25 since it lies outside the histogram. |
| Optics tests | `326c0 326e2 32738 3275a` |
| Hits and return hits | `326c4 3273c` for hits, `326d0 32748` for returns |

For example, at `326c0` the code subtracts a value, then branches at `326c2`. Only a hit reaches `326c4`. Counting the subtraction and the fall-through separately gives both totals without changing the branch. Before clearing the histogram, sum `hits[address >> 1]` for each group. The full NTSC loop recorded 215,197 tests, 190,543 hits and 29,615 return hits.

Keep a raw execution count and a separate display value. Geometry paints the hull over several refreshes and uploads it later. Showing the raw count beside the current image would describe a different pose. Group the work by destination buffer, then display it when that buffer becomes visible. Include work started in the preceding scene. If you have no symbols, begin with a known buffer swap or a write to the display base register and trace backwards.

Some labels come from the renderer design. For example, each Daybreak floor strip samples 80 texels. The panel multiplies the strip count by 80 to show the number of texels sampled. The 20 joints of the Temple koi are a model property. Keep constants and derived quantities distinct from measured events in your trace.

## Inspect the picture and memory

* **Presentation.** Record `presents`, `shown`, `scene`, `missed` and `last_bytes` from [engine.c](engine.c). Use changes in `presents` to mark a new pose. Count refreshes to the next change, allowing for counter wrap. A pose held for three refreshes gives about 19.97 poses per second. Scroll and palette updates can still change every picture. Keep image CRC changes as a separate signal.
* **Tiles.** In Genesis Plus GX the decoded tile occupies 64 bytes. The tile counter uses `(index >> 6) & 2047` to fold flipped copies onto one pattern ID. In raw Mega Drive VRAM a 4-bit tile occupies 32 bytes. Multiply unique IDs by 32 for the footprint in bytes. Hook the logical fetch before any host texture reuse, or repeat draws may disappear from the count.
* **Sprites.** The function `retro_undertow_vram()` returns the VRAM pointer and writes the active sprite table base to slot 4. Starting at entry zero, read each eight-byte entry in guest word order. Follow the low seven bits of its second word. Stop on link zero, a repeated index or an index outside the 80-entry table in this mode. Linked sprites can be off screen or obscured.
* **Colors.** Count distinct packed pixels in the final visible image before scaling, filters or the overlay. This includes palette changes during the scan. Reading the palette once per refresh misses them.
* **RAM.** The RAM gauge adds the static allocation of 53,376 bytes to the peak stack depth for each refresh. The analyzer samples the low 16 bits of the stack pointer at each instruction. For values at or above `0xd080`, it measures depth down from `0x10000`. Derive the bounds from your linker map. Check for excursions below the stack region separately.

## Capture sound before mixing

Take the maximum absolute sample for each FM channel during the refresh. Slots 8–11 hold channels 1, 2, 4 and 5. Slot 23 holds channel 3. When channel 3 uses special mode with algorithm 7, slot 24 selects the four operator peaks in slots 12–15 instead. Reset the meter history for those lanes when the mode changes.

The PSG hook `retro_undertow_psg()` copies the four volume settings into slots 16–19 at the end of the refresh. These show the programmed level and can miss a short transient. For the two PCM voices the analyzer reads Z80 registers C and A as signed bytes at PC `0x44` in Undertow's [driver](music/tide.s80), before the voices are mixed. Slots 20 and 21 hold their absolute peaks. Find the equivalent mixer inputs in your driver. A single mixed DAC sample cannot recover the two voices.

The panel divides FM, PSG and PCM values by 8,192, 2,800 and 128 respectively. For normalized magnitude `x`, the meter height is `clamp(1 + 20 × log10(max(x, 0.0001)) / 50, 0, 1)`. The bar falls by at most 0.078 per refresh and the peak marker by 0.021. These scales depend on the core's internal sample units. Keep the unscaled readings.

## Assemble and verify the video

1. Save one row per refresh with the frame number, source CRC, scene, presentation count, clock totals, event counts and voice levels. Copy audio batches in callback order with [capture.py](capture.py). Preserve the actual number of stereo samples returned each time.
2. Run again with the probes enabled. Compare each visible frame's CRC and the uncompressed audio bytes with the reference. Check for leftover audio at the end. Repeat the instrumented run and compare the raw arrays before smoothing. The picture and audio matched the reference across all 12,288 refreshes. Current reached 1,407 colors on 558 refreshes.
3. Draw a 480 × 1080 panel with Python and Pillow. The panel uses a trailing six-refresh mean for both CPU readouts and the raw 68000 values for the graph. The DMA readout uses fixed blocks of 24 refreshes, which divide all chapter boundaries in this show. For a live display use completed blocks or a trailing window and label the delay.
4. Send one RGB panel image per source frame to FFmpeg. Use the same rational rate for both streams, `3579545/59736` Hz here. Scale the 320 × 224 image to 1440 × 1080 with nearest-neighbor sampling, set square output pixels and stack the panel on the right. The video ends with a silent 480-refresh summary. At the original rate the body lasts 205.06 seconds and the complete video lasts 213.07 seconds.

If the first CRC differs, check the boot offset, pixel format and row pitch. If the traces diverge later, compare the earliest differing refresh and its preceding bus events. Reading an emulated input/output port can itself acknowledge an interrupt or advance a device. Inspect existing state through a side-effect-free debug interface. All timing figures describe the selected emulator build and settings.

[Back to Inside Undertow](TECHNIQUE.md)
