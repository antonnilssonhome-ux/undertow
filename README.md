# Undertow

A playable music demo for the Sega Mega Drive / Genesis. Sixteen scenes share one 4 MiB cartridge. A 128-bar score takes the camera from the ocean surface to the seabed and back into orbit.

**OpenAI Codex, primarily running Astra 6.3, created the original code, effects and score. Claude Opus 5.6 later improved the graphics, motion and sound.** [Credits and source material](CREDITS.md)

![Sixteen native Mega Drive frames, from Horizon to Coda](demo/review/Undertow.png)

**[Download the ROM, the video and the soundtrack](https://github.com/antonnilssonhome-ux/undertow/releases/latest)**

## Follow a frame through the machine

Start with [Inside Undertow](demo/TECHNIQUE.md) for the rendering techniques, memory map and measured transfer costs. To follow the implementation in execution order, open these files together.

1. [build.py](demo/build.py) converts the chapter list into a table of start times, durations and function pointers. The score divides each bar into 96 ticks.
2. [engine.c](demo/engine.c) runs the scene loop in `run_show`. Each effect draws into a private queue. At vertical blank, `tick_irq` submits the completed transfers, reads the pad and advances the music.
3. [music.c](demo/music/music.c) sends changes to the sound chip registers in alternating packets. The [Z80 mixer](demo/music/tide.s80) plays two drum voices from local RAM while the video hardware reads the cartridge.
4. [keys.s](demo/keys.s) records two bars of fingering. The [lead player](demo/music/lead.s) fits the notes to the current chord. The same input steers the picture.

## Pick an effect

| How does it work? | Implementation |
|---|---|
| How does the last gate become a window into the next scene? | [Sunset and waterline](demo/fx/LAUNCH.md) · [Flight into the city](demo/geometry/INLET.md) |
| How does the 68000 draw an articulated manta? | [Projection, shading and span filling](demo/geometry/README.md) |
| How does underwater film fit in about 1 MiB? | [Tile encoder](demo/tools/film.py) · [Playback loop](demo/fx/film.s) |
| How can a reflection contain another reflection? | [Ray intersections](demo/optics/README.md) · [Breaking the glass](demo/fracture/README.md) |
| How do two scrolling planes draw a rotating height field? | [Trench](demo/trench/README.md) |
| How does one frame show 1,407 RGB values with 64 palette entries? | [Glass and scanline colors](demo/TECHNIQUE.md#glass-in-1407-colors) · [Raster code](demo/fx/spectrum.s) |
| How do 56 sparks turn into a rotating knot? | [Reactor](demo/reactor/README.md) |
| How does the camera leave the ocean and enter orbit? | [Daybreak and Coda](demo/daybreak/README.md) |
| What drives the sound and the visual cues? | [Score, synthesis and playback timing](demo/music/README.md) |

## Build and play

The tested environment uses Windows x64, Python 3.12.10 and the 68000 GCC 13.2.0 toolchain from [SGDK](https://github.com/Stephane-D/SGDK). Put SGDK in `toolchain/SGDK` or set `GDK` to its root directory. Run from the repository root in PowerShell.

```powershell
python -m pip install numpy==2.4.6 Pillow==12.3.0
python -B demo/build.py
Get-FileHash out/undertow/Undertow.md
```

Open **`out/undertow/Undertow.md`** as a Mega Drive ROM in an emulator. The file is a flat cartridge image. The 1C0A build has SHA-256 `50a6777d4f553b00da32872dc9dbfa75e5cb3339f1e7a61811889065aa9bbed7`.

The show loops after 3 minutes 25 seconds on NTSC. PAL advances six score ticks every five refreshes. The demo contains bright flashes and fast rotation.

Press **B** to play. Hold **Up** or **Down** with B to change pitch. Hold **Up** and tap **Start** to repeat the last two bars, or use **Down + Start** to clear them. **Left** and **Right** change chapters. **Start** restarts the current chapter.

### Try one transition

Build just Optics and Fracture. Play a note as the mirrors separate and watch where the reflected image goes when the glass breaks.

```powershell
python -B demo/build.py --pair optics --sound --out out/glass
```

### Check the build

Set `UNDERTOW_CORES` to the directory containing the 64-bit Windows libretro core `genesis_plus_gx_libretro.dll`. The quick test checks the memory budget, score and one complete NTSC loop. The second command checks PAL.

```powershell
python -B demo/verify.py
python -B demo/check_show.py out/undertow --core genesis_plus_gx --passes 1 --pal
```

The [prepared assets](demo/assets/) are enough for a full build. The [offline tools](demo/tools/) document the earlier conversion steps. Some take source illustrations, film clips, SciPy, OpenCV or PyTorch as additional inputs. The repository excludes the original media, compilers, emulator binaries and recordings.

## Use anything you like

Undertow is free for any use under [CC0 1.0](LICENSE). That covers the code, the art and the music. Copy one routine or take the whole thing, change it, sell it, put it in your own project. You don't have to ask, share your changes or mention where it came from. A link back is always appreciated.

The three jellyfish clips in Medusa were filmed by NOAA and were already in the public domain. NOAA asks for a credit when you use them, and the [credits](CREDITS.md#underwater-film) list the names to use.
