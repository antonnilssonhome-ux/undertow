# Undertow

**[Download the ROM (1C0A, 4 MiB)](https://github.com/antonnilssonhome-ux/undertow/releases/download/release-1C0A/Undertow.bin)** · [ROM and test results](https://github.com/antonnilssonhome-ux/undertow/releases/download/release-1C0A/Undertow.zip) · [Watch the full demo](https://github.com/antonnilssonhome-ux/undertow/releases/download/release-1C0A/Undertow.mp4) · [FLAC](https://github.com/antonnilssonhome-ux/undertow/releases/download/release-1C0A/Undertow.flac) · [MP3](https://github.com/antonnilssonhome-ux/undertow/releases/download/release-1C0A/Undertow.mp3)

Undertow is an interactive audiovisual demo for the Sega Mega Drive / Genesis. Fly through a sunset, dive past a manta ray and a school of jellyfish, then climb back into orbit. The sixteen scenes flow into one another over a 128-bar score. Leave the pad alone to watch, or play a lead that steers the scene as you go.

**Photosensitivity warning.** The show contains rapid flashes and rotating high-contrast patterns.

![Sixteen native Mega Drive frames, from Horizon to Coda](demo/review/Undertow.png)

## Controls

Load `Undertow.bin` in a Mega Drive emulator or on a flash cartridge. The demo starts automatically and loops after 3:25 on NTSC. PAL advances the score six ticks every five fields to keep the tempo.

| Pad | Action |
|---|---|
| C | Play a note and steer the scene |
| C + Up / Down | Higher or lower part |
| Up + Start | Loop the last two bars |
| Down + Start | Clear the loop |
| Left or A | Previous chapter |
| Right or B | Next chapter |
| Start | Restart the chapter |

Try **C** at 0:26 to bank the manta in Geometry. At 1:17, play a few short notes in Optics and watch the reflections change as the small spheres move. Hold **Up**, then tap **Start** to repeat the last two bars. The loop follows the chord changes and keeps steering the picture. Play over it to replace individual notes.

Chapter jumps briefly blank the screen while the next scene loads. To see the glass from Optics fly into Fracture, let the transition play through.

## Inside the cartridge

[Build 1C0A](https://github.com/antonnilssonhome-ux/undertow/releases/tag/release-1C0A) uses 4,192,632 of 4,194,304 bytes. It runs on stock hardware without a mapper, extra RAM or a coprocessor. The 68000 draws the scenes, the Z80 drives the FM chip and mixes two drum samples at once, and the pad plays a PSG lead. The ROM and recordings use the [blend mix](demo/music/README.md).

The show has run on a Japanese Model 1 console. Emulator tests cover Genesis Plus GX, PicoDrive and BlastEm in NTSC and PAL. BlastEm's Model 3 profiles show a [small difference at the left edge of Geometry](demo/geometry/README.md#known-variance-on-a-model-3).

[Inside Undertow](demo/TECHNIQUE.md) covers the renderers, memory map and DMA budget. The [performance analyzer guide](demo/PERFORMANCE.md) explains how to measure a full loop.

## Source layout

| File | Role |
|---|---|
| [build.py](demo/build.py) | Chapter list, asset generation, compile and link |
| [boot.s](demo/boot.s), [engine.c](demo/engine.c) | Startup, transfer queues, vertical interrupt (`tick_irq`), scene loop (`run_show`) |
| [music.c](demo/music/music.c), [tide.s80](demo/music/tide.s80) | Score playback, and the Z80 FM writer with a two-voice DAC mixer that runs from its own RAM |
| [keys.s](demo/keys.s), [lead.s](demo/music/lead.s) | Pad input, the two-bar looper and the PSG lead |
| [fx](demo/fx/) and the scene folders | Effects, their generators and their reference checks |
| [tools](demo/tools/) | Offline converters for the art, the film and the light solver |

## Effects

| Scene | Notes |
|---|---|
| Horizon, Flight | [Sunset translated into the next palette, raster-split waterline](demo/fx/LAUNCH.md) · [Gate aperture into the city](demo/geometry/INLET.md) |
| Geometry, Ascent | [49-triangle manta, span filler, poses interpolated with line and column scroll](demo/geometry/README.md) |
| Maelstrom | [Counter-rotating textures](demo/fx/maelstrom.c) · [Polar sampler](demo/fx/polar.s) |
| Medusa | [Tile and 4 × 4 patch codec](demo/tools/film.py) · [Playback loop](demo/fx/film.s) |
| Bloom | [Seven moving lights](demo/fx/bloom.c) · [Field sampling](demo/fx/bloom.s) |
| Optics, Fracture | [Second and third hit reflections](demo/optics/README.md) · [Polar shutter](demo/fracture/README.md) |
| Siren | [Portrait and earpiece](demo/fx/siren.c) · [Raster braid](demo/fx/prism.s) |
| Trench | [Two-plane voxel terrain](demo/trench/README.md) |
| Temple | [Scrolling panorama](demo/fx/temple.c) · [Koi animation](demo/fx/swim.s) |
| Current | [1,407 colors in one frame](demo/TECHNIQUE.md#glass-in-1407-colors) · [Raster code](demo/fx/spectrum.s) |
| Reactor | [Shaded tube built from 840 tiles and name table writes](demo/reactor/README.md) |
| Daybreak, Coda | [Perspective floor and the climb to the rotating globe](demo/daybreak/README.md) |
| Score | [Arrangement, FM patches, driver and timing](demo/music/README.md) |

## Build

Tested on Windows x64 with Python 3.12.10 and the GCC 13.2.0 from [SGDK](https://github.com/Stephane-D/SGDK), expected in `toolchain/SGDK` or at `GDK`. Run from the repository root.

```powershell
python -m pip install numpy==2.4.6 Pillow==12.3.0
python -B demo/build.py
Get-FileHash out/undertow/Undertow.md
```

The build writes `out/undertow/Undertow.md`. It is byte-for-byte identical to the downloadable `Undertow.bin`. Both have header checksum `1C0A` and SHA-256 `50a6777d4f553b00da32872dc9dbfa75e5cb3339f1e7a61811889065aa9bbed7`.

`--only` builds a single scene and `--pair` builds a scene with its successor, including the live transition.

```powershell
python -B demo/build.py --pair optics --sound --out out/glass
```

### Tests

`UNDERTOW_CORES` points to the directory with `genesis_plus_gx_libretro.dll` (64-bit). `verify.py` covers the ROM budget, the score and one full NTSC loop. The second command runs the loop on PAL.

```powershell
python -B demo/verify.py
python -B demo/check_show.py out/undertow --core genesis_plus_gx --passes 1 --pal
```

In `--pad` scripts, `B` is the note button, which is C on the pad.

The converted [assets](demo/assets/) are included, so a build needs none of the [offline tools](demo/tools/). Some of those also take source illustrations, film clips, SciPy, OpenCV or PyTorch. The original media are not in the repository.

## Credits and license

**OpenAI Codex, primarily running Astra 6.3, created the original code, effects and score. Claude Opus 5.6 later improved the graphics, motion and sound.** [Credits and source material](CREDITS.md)

[CC0 1.0](LICENSE) for the code, the art and the music. A link back is appreciated.

The three jellyfish clips in Medusa were filmed by NOAA and were already in the public domain. NOAA asks for a credit when you use them, and the [credits](CREDITS.md#underwater-film) list the names to use.
