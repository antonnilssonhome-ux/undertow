# Inside Undertow

[Playing and building the demo](../README.md) · [Score](music/README.md) · [Art and film](../CREDITS.md)

Undertow targets the 68000, Z80, VDP, YM2612 and PSG in a standard Mega Drive. The ROM has a flat 4 MiB address space. It uses no mapper, extra RAM, coprocessor, disc or external audio. The timing and test results below come from emulator runs of the full show and individual diagnostic builds. Some measurements cover earlier revisions. The show has also run on a real Japanese Model 1 console. That run is not part of these figures.

## Glass in 1,407 colors

![Native NTSC frame 8976, Genesis Plus GX](review/Current.png)

The moving glass between the two rails occupies columns 32 to 287. Take just that rectangle from the PNG. The following counts the actual output triples in it.

```python
from PIL import Image
with Image.open("demo/review/Current.png") as picture:
    glass = picture.convert("RGB").crop((32, 0, 288, 224))
    print(len(glass.getcolors(256 * 224)))
```

The result is **1,407**. [The display test](check_show.py) checks more than the count. It orders the 15 measured levels of each channel, then tests every triple against the three permitted sets. It repeats that test for every frame from 8,509 through 9,066 on Genesis Plus GX and the BlastEm core. That is 558 consecutive frames, about 9.31 seconds. Both cores also hold the full set for 465 consecutive PAL frames, from 7,091 through 7,555. These are digital pixel values in each individual frame. PicoDrive returned 1,408 distinct output values at its peak with a different channel mapping. It is excluded from the 15-level test. A screen, analog cable and console revision will affect how many differences someone sees.

The VDP still has 64 palette entries. The three brightness ranges come from the normal, shadow and highlight [output levels](https://gendev.spritesmind.net/forum/viewtopic.php?t=2188). The trick is to use the same few entries many times, with new values for each line. In ranks from 0 to 14, shadow uses 0 through 7, normal uses the eight even ranks and highlight uses 7 through 14. All three channels of a pixel share the same light level. Each set has 512 triples. Shadow and normal share 64, normal and highlight share 64, and shadow and highlight meet in one gray. No color belongs to all three. That leaves `3 × 512 − 64 − 64 − 1 = 1,407` distinct triples.

### How the tower keeps its colors as it twists

1. [The material generator](tools/current.py) fits a smooth cyclic path through 512 base inks. Three offset samples from that path color the flutes in the glass. It also makes one mirrored face at different widths and a table of projected lengths for a rotating square.
2. [The 68000](fx/spectrum.s) integrates the twist along the tower. It computes the projected width of each face, puts the metal belt over the shorter face and separates the two planes for the double helix. The width selects a texture row. Horizontal scroll places the ridge. During the split the two sides exchange priority.
3. [The light solver](tools/caustics.py) traces which points of **one repeating 256 × 64 texture** can light each ink in the untouched performance. It moves 226 of the 16,384 points, preserving the last occurrence of every already covered combination. The 857,088 checks are 558 frames times 512 inks times three light levels. The only output of that adjustment is an 8 KiB sprite mask. The music supplies the radius changes. The controller can steer away from the solved path.
4. The horizontal interrupt changes three inks and the vertical scroll of both planes. The first instruction writes a pair of colors to a port selected on the previous line. A third write can show at x = 12. The left rail is designed to carry precisely that color, and the right rail supplies a check at x = 307. Neither rail contributes to the count above.

The 68000 takes interrupts between instructions. One long register save could put a color in the wrong place. The foreground code reserves A5 for the moving pointer and A6 for the VDP. [The build](build.py) splits long compiler-generated saves on the time-critical paths, then disassembles the result to check the register choices. The ten-loop BlastEm tests compared the two rail pixels on 1,653,120 NTSC and 1,377,600 PAL scanlines with zero differences. The [Siren braid](fx/prism.s) uses one changing entry per line and moving light operators over the portrait. Its peak was 675 output colors on Genesis Plus GX.

## What the machine draws

### A wave excited by a note

[Horizon](tools/horizon.py) reuses the fully opened 16 × 16 letters from [Coda](tools/coda.py) at the same spacing. A dark one-pixel edge separates the strokes from the clouds. The 48 unique tiles fit in one transfer during the eclipse.

The title reflection uses separate horizontal and vertical displacement for each plane. A brightness change at the waterline separates the sea from the sky. The elliptical wake is a small simulation. An attack in the score or a new fingering injects energy at its center. For each of 47 radii [the assembly loop](fx/water.s) adds the average of the neighboring heights to the previous velocity damped by 1/16. It converts the change to a glint. A generated sampling routine writes one quadrant in tile order, and twelve sprites reflect that quadrant across both axes. The visible ring is 192 × 48. A separate [reference solver](fx/check_wake.py) checked 8,635,392 quadrant pixels over both regions and four input sequences.

### Three different 3D renderers

* [The manta](geometry/README.md) has 38 vertices and 49 triangles. The camera, joint bending, projection, edge walking and shading run on the 68000. It packs only the eight-line strips crossed by the hull, using a fixed painter's order suited to the thin shell. The 320 × 224 polygon grid and the slower pose rate let the tips travel across most of the picture. Between two poses, line and column scroll slide the hull towards the next one on every field. The pose test includes 55,744 combinations of time and steering.
* [The trench](trench/README.md) is a 256 × 256 height and material field sampled 1,440 times per view. At 30 Hz the camera can climb, bank and turn. The logical 80 × 72 terrain fills a 320 × 144 viewport. Each sample has four ink nibbles, with the planes offset to interleave them. The sky, small rays, arches and coral can move independently. This builds on the projection in [Voxel Space](https://github.com/s-macke/VoxelSpace) and the two-plane technique in [Sik's Voxelscape](https://www.arkagis.com/voxel/).
* [Reactor](reactor/README.md) projects 56 points in three coordinates every field. The shape and rotation come from harmonic coefficients and the music. The 68000 finds the local tangent, orders the surface in depth and selects among 840 shaded patches, including 60 for the rounded ends. Those same patches make the knot, rings, five-point iris and helix.

### Reflections of reflections

[Optics](optics/README.md) uses an orthographic camera, a 128-pixel sphere and two 56-pixel satellites at fixed center separation from the large sphere. The first surface directions are constant in local coordinates and are encoded in the sampling instructions. The 68000 moves the targets and traces four directed sets of reflected rays against them. It computes the half-chord at the second hit and tests whether another reflection hits the original sphere. A miss samples the environment. The return test uses thresholds derived for that separation.

This is a specialized ray tracer. A horizontal pair shares a sample and the angular grid is quantized. The 20 Hz ray updates run alongside 60 Hz position, lighting, water and glints. In a separate diagnostic build [the reference test](optics/check.py) compared 369 updates with double-precision Cartesian intersections. The second-hit masks had 94.46 to 94.78 percent intersection over union across the four directions. The smaller return masks had 82.86 to 88.98 percent. The fully linked effect uses 228,996 bytes.

### When the film becomes geometry

[Maelstrom](fx/polar.s) uses 2,240 sampling instructions. Each instruction's displacement and choice of one of six texture bases encode the local texture coordinates and the difference to the neighboring sample. Two counter-rotating materials share the four-bit output. In the last 32 score ticks, the 68000 replaces 70 reads per tick in a RAM copy with equal-length transparent writes. The spiral dissolves in the order in which the sampler changes.

The [video encoder](tools/film.py) has a dictionary of 1,023 whole tiles and 4,096 smaller 4 × 4 patches. Four 12-bit references take six bytes and make a new 8 × 8 tile. Each picture uses 166 to 184 such detail tiles plus a run-coded 40 × 28 map. The VDP applies the palette, brightness and flips. Sorting the fixed dictionary by first use lets 379 patterns and the first camera picture fit behind the vortex. The rest arrive while the movie plays.

The encoder picks the shape, flip and palette of a tile together, by the difference in colour from the footage. The close-up has a palette of its own. [The scene](fx/medusa.c) loads those 64 entries in the same blanking interval as the cut, so the first and last shots keep theirs. The slow shading of the water in that shot becomes one flat blue, which saves its tiles for the animal. When tiles compete for extra detail, the bell counts for about twice as much as the water.

The linked stream occupies 1,012,636 bytes, 24.14 percent of the cartridge. It includes 368 picture records. NTSC uses 367 pictures, ending at index 366. PAL selects 307, ending at 367. [The independent decoder](fx/check_film.py) compares the unpermuted reel against the emulated VDP down to the palette and priority of every sample. All 48,312,320 pixels matched. It also verifies the 38 strips cut from the last picture and used as moving sprites.

In [Bloom](fx/bloom.s) seven moving lights contribute to a scalar field. The largest possible sum in a byte is 252, so a longword addition sums four samples without carrying into a neighbor. The corners select one of 1,056 reusable bilinear patches and their reflections. As the bell separates into lenses, the console starts computing the first mirror rays in spare time.

### Daylight and orbit

[The guardian](fx/swim.s) is a 160 × 80 image bent over 20 joints. The renderer samples pairs of columns at independent heights and clips the transfer to the moving outline. The temple scrolls through a 512-pixel panorama. The gong at tick 576 sends the same circular chord calculation used by Flight through the statue's eye.

[Daybreak](daybreak/README.md) projects a 256 × 256 texture into up to 25 strips of 80 texels each refresh. During the climb the small glider is resampled in both directions. [Coda](fx/orbit.s) rotates a 384 × 176 world texture over a tilted sphere with a fixed viewing axis. Two adjacent texels share latitude but retain their separate longitudes. [The offline sampler](tools/coda.py) encodes the projection, illumination and ring occlusion. The night palette repeats the day colours at about half their brightness, and a per-pixel dither carries the shadow across the edge between them. The moving surface uses 171 tiles, 5,472 bytes per redraw. The player's note changes the longitude. The final eclipse reuses the start of the show to turn the orbital rim back into the sun.

## Time belongs to the music

[The driver](music/music.c) advances a 12,288-tick score. Each 4/4 bar spans 96 ticks. At the measured 59.922743 Hz the show lasts 205.064 seconds. PAL advances six score ticks every five fields, sending both packets when a field contains two. The program spends 80 bars drawing the main effect every refresh, 16 bars at half rate and 32 at one third. The nominal NTSC rates are 60, 30 and 20 Hz. PAL gives about 49.70, 24.85 and 16.57 Hz. Some joins temporarily switch a slower effect to single-field updates.

The five melodic FM channels can open up into more independent lines by giving each operator on channel 3 a pitch. The [Z80 program](music/tide.s80) writes FM data and mixes two local drum streams into channel 6. Four synthesized percussion sounds take 6,628 bytes. Each of the 40 paths through the mixer takes 264 Z80 clocks before bus holds. It never has to reach through a bank window into cartridge ROM while the VDP is transferring graphics.

The [FM trace](music/check_fm.py) follows each message from the cartridge to the Z80 and checks the resulting YM2612 registers in BlastEm. The show and one returning bar produced 66,857 FM writes and 737 drum commands in each region. PAL combined two ticks on 2,062 refreshes. All 3,347,872 register comparisons agreed with the score.

A note in the composition can drive a shared pulse or a specific movement. In Siren, the earpiece shows four phase accumulators driven by the pitches and levels of the four FM operators, slowed to a visible rate. In Current, a climbing Shepard glissando turns the ridge faster and faster. At the break the console takes one position from every four lines of the last ridge. The 56 resulting sparks converge on the isolated ping, then travel to the projected coordinates of Reactor's opening trefoil.

[The controller routine](keys.s) uses 192 bytes for a two-bar phrase and 24 bytes for its occupancy bits. PAL uses 160 slots. The player borrows the second PSG tone from the echo part. The machine records the fingering, resolves the note against the current harmony and hands the same input to the effects. On release the instrument restores the echo's actual pitch and level. The [live test](music/check_live.py) reads all eight PSG registers even on fields where the emulator returns partway through a packet.

## How sixteen scenes share a cartridge

The [foreground](engine.c) works on a private list of transfers. Two MOVEP instructions in [boot.s](boot.s) lay the length and address of a transfer between the register numbers that a packet keeps from the start. The vertical interrupt submits only finished work, selects the raster table, reads the pad and plays the next score packet. An expensive renderer can submit a partial transfer to its hidden bank while keeping the old image moving. A normal handoff invokes the next scene's join routine directly. It never runs the cold loader or disables the picture at a chapter boundary.

* Horizon translates the old sunset into Flight's palette in small groups while the title is still up. The last gate then uses its interior to expose the next city. [Solar gate](fx/LAUNCH.md) and [City gate](geometry/INLET.md) document both crossings.
* The rays for Optics begin while the last seven Bloom lights are still moving. On the way out, six shards keep the last sampled reflection across the cut into [Fracture](fracture/README.md).
* The outer two columns of the shutter follow a common displacement. This [edge calculation](fracture/README.md#keeping-the-edges-together) bridges a difference between the partial-column scroll behaviour of two VDP layouts. The centre of the shutter keeps its full shear and no border is needed.
* During the ascent, the small glider frees up the polygon banks. Ascent and Daybreak share 680 sky patterns. The new perspective floor gradually replaces the rippling sea, with one plane following the other.

The base VRAM layout places the plane tables at `C000` and `E000`, the sprite table at `F000` and per-line horizontal scroll at `F400`. Individual effects move them to make space. The console keeps a separate copy of sprite Y and link data. When moving a sprite table, a transition can write both addresses before the register changes. [The sprite test](check_sat.py) reads both the internal fields and the actual VRAM. [Kabuto's hardware notes](https://www.plutiedev.com/mirror/kabuto-hardware-notes) describe the behavior that motivated this check.

### Accounted space

[The map audit](budget.py) follows all 325 linked ranges in address order. Executable sections, including embedded tables, occupy 396,012 bytes. The other sections occupy 3,796,620 bytes. Constants include the film, textures, palettes, patch dictionaries, musical events and geometric lookup tables.

| Group | Bytes | Group | Bytes |
|---|---:|---|---:|
| Horizon | 62,814 | Flight | 81,534 |
| Geometry and Ascent | 297,812 | Maelstrom | 154,102 |
| Medusa including its decoder | 1,024,721 | Bloom | 256,782 |
| Optics | 228,996 | Fracture | 123,204 |
| Siren | 114,704 | Trench | 407,006 |
| Temple | 107,178 | Current | 148,844 |
| Reactor | 306,608 | Daybreak | 240,888 |
| Coda | 341,926 | Eclipse | 9,252 |
| Music | 208,101 | Shared radius table | 65,536 |
| System | 12,592 | Alignment | 32 |
| **Used** | **4,192,632** | **Padding** | **1,672** |

The flat image is exactly 4,194,304 bytes. [The linker](cart.ld) places 53,376 bytes in 68000 work RAM, including a 51,200-byte scratch area that the effects share. This leaves 12,160 bytes above the static allocation for the stack. The Z80 allocation leaves 28 bytes spare.

### Timing in a normal NTSC loop

A main update counts a call that presents a new pose. An intermediate transfer can still change the picture. DMA bytes include all queued destinations. The peak active line is the latest visible line on which the foreground submitted work. The line number on its own does not indicate a missed deadline.

| Chapter | Fields | Main updates | Peak DMA bytes | Peak active line |
|---|---:|---:|---:|---:|
| Horizon | 768 | 768 | 4,960 | 195 |
| Flight | 768 | 768 | 5,408 | 204 |
| Geometry | 1,152 | 388 | 5,776 | 205 |
| Maelstrom | 384 | 384 | 5,768 | 164 |
| Medusa | 768 | 402 | 6,080 | 184 |
| Bloom | 768 | 768 | 6,194 | 203 |
| Optics | 1,152 | 414 | 6,172 | 198 |
| Fracture | 384 | 384 | 6,048 | 198 |
| Siren | 768 | 768 | 5,132 | 188 |
| Trench | 768 | 408 | 6,384 | 193 |
| Temple | 768 | 768 | 5,656 | 200 |
| Current | 768 | 768 | 5,728 | 182 |
| Reactor | 768 | 768 | 5,060 | 198 |
| Ascent | 768 | 260 | 5,892 | 207 |
| Daybreak | 768 | 768 | 4,972 | 199 |
| Coda | 768 | 768 | 5,968 | 204 |

These are Genesis Plus GX NTSC measurements. The DMA completion marker was always in vertical blank. On 26 fields the remaining interrupt work, which includes the music packet, reached line 0, 1 or 2. An earlier test in BlastEm recorded 31 such fields. Neither showed a missed presentation. PAL's eight-bit vertical counter also visits low values during blanking. The [DMA test](check_dma.py) follows every queued source, stride, destination and split at a 128 KiB boundary. A separate instrumented image checks setup transfers.
## Further reading

[Kabuto's timing observations](https://www.plutiedev.com/mirror/kabuto-hardware-notes) and [Rodrigo Copetti's architecture overview](https://www.copetti.org/writings/consoles/mega-drive-genesis/) cover the hardware behind these effects.
