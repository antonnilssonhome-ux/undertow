# Pelagic flight

The ray flies through the submerged city at bars 16 to 27 and returns for the
ascent at bars 104 to 111. Both sequences use one 38-vertex, 49-triangle mesh.
On an NTSC Mega Drive the hull is redrawn at 20 Hz and glides towards its next
pose on the two fields in between. The tail, particles, refraction, lights and
scrolling also update on all 60 fields. The two parts together occupy about
291 KiB of cartridge space when sharing the sky and sea with Daybreak.

The [last gate of Flight](INLET.md) looks into this city before the ray
appears. Both sides of the metal ring keep moving through the crossing.

## Play the ray

Hold **B** to play along. The hull turns gold and the ray starts to
bank. Keep B held and press **Up** to climb into a turquoise turn or
**Down** to dive into a pink one. The metal changes colour on each
refresh. Each new polygon pose incorporates the change in yaw, pitch,
roll and camera position. Release B to settle back onto the original
flight path. The score continues throughout.

The camera pulls back as the turn steepens to keep the near wing in
view. In the lift it opens a little wider so the tail clears the edge
of the picture on time. Roll and vertical travel ease off as the
surface approaches. This leaves room for the ray and its reflection
above and below the waterline. Steering eases out before each scene
change.

## What the 68000 draws

* The camera follows cubic arcs through position and orientation marks two
  beats apart. A travelling wave bends four joints in each wing. Ten further
  points drive the flexible tail. The camera, joint displacements, perspective
  projection and light phases are evaluated on each redraw.
* The mesh compiler in [generate.py](generate.py) emits a rest-pose transform
  in 68000 instructions. The current matrix selects three rows of signed
  products for each axis. A left and right vertex share two terms of their
  dot products. They then take opposite X terms and independent wing offsets.
* [span.S](span.S) gathers the triangles in model order and finds the covered
  horizontal interval for each eight-line strip. It packs those strips into a
  budget of 304 patterns in the city and 224 during the ascent. Each
  line pointer already includes the translation
  from screen position to the current tile bank.
* Two fixed-point accumulators walk the edges. Combining their integer bytes
  gives a direct index into a table of short drawing routines. The two edge
  orders share one routine. Partial bytes preserve the neighbouring pixel,
  and aligned interiors fall through a ladder of longword stores 32 bytes
  apart. The effective polygon grid is 320 by 224. A different sample of
  the virtual environment supplies the colour on each scanline of a face.
* The first edge uses an 8.8 fixed-point word. The second keeps its
  fraction in the high byte of a longword and its integer in the low
  byte. ADD.L advances both parts of this edge. ADDX.B brings the carry
  from the fraction into the integer. The two middle bytes absorb
  overflow for the entire height of the triangle.
* The renderer uses a fixed painter's order tailored to this thin shell.
  It has no general-purpose depth buffer. The guard limits are 71 pixels
  from the first covered tile on X and 63 lines on Y for any one triangle.
  [check.py](check.py) exercises every possible music tick, including the
  poses between successive redraws, when editing the model or camera.
* The 68000 fills one RAM page while the VDP receives the preceding page in
  three transfers. Each page has an independent set of VRAM patterns and
  a map at A000 or C000. Only rows occupied now or on the previous use of
  that page need uploading. The 68000 clears just the old rows of the
  map and the new pattern area, eight tiles per pass. The last transfer
  swaps the map and light rig.
* Two poses are known before a new picture appears. [glide.S](glide.S)
  sorts the movement of all 38 vertices into fourteen bands of sixteen
  lines and twenty columns of sixteen pixels. Line scroll and column
  scroll then carry the finished picture one third and two thirds of the
  way. On average this removes close to half of the error of a hull that
  holds still. The wing lights ride along and the tail links, which are
  sprites, move to their exact places. The columns rest while the camera
  breaks the surface, and only the lines move above the water.
* One face behind each shoulder is nearly always covered by its two
  neighbours. Four small cross products find those poses and leave it out.
* When a pose runs late, up to sixteen of its last faces wait until the
  first update of the next one is on its way. Every hull is still
  complete before its first pattern leaves for the VDP.
* Two highlights trace the leading edges of the wings at 60 Hz. Each
  follows five projected joints saved with the visible page. The two
  sides move in opposite directions during the doubled theme and slow
  down together when the backbeat switches to half time.

## The waterline

[environment.py](environment.py) draws the city, textures, lamps and
particles. [ascent.py](ascent.py) makes the lift, sky and sea. The converter
keeps repeated cells, merges near matches in colour space and uses both VDP
flip bits. During the ascent, 127 lift tiles, 680 dawn tiles and 167
water tiles fit alongside both banks for the glider.
Two-cell vertical scrolling gives the shaft eight speeds. At the breach, the
map wraps, the sky and sea replace the walls one row at a time, and a short
moving line-scroll table bends both planes through the crest.

Above the sea, the lower portion of plane A reuses the actual hull patterns
in reverse row order with vertical flip and another palette. A second sprite
chain mirrors the tail. The sun's reflection, the hull's reflection and the
sky use separate scroll trajectories. The reflected wing lights read their
current scanline offsets from the same table as the water. There are no
stored frames of the ray or of the camera's flight.

## Dive into the vortex

The glider banks into the throat of the whirlpool on the last two beats.
As it recedes, both drawing banks fit in 220 patterns. The 68000 groups
each occupied row into consecutive hardware sprites of up to four tiles.
It inserts these rows between the glints and the tail. The hull keeps its
actual projected shape, shading and wing wave. Both scrolling planes
are now available for the city and the emerging spiral.

City patterns live in the final four rows of each incoming name table, so
the spiral uses a seven-row vertical offset. The ring opens two rows at
a time. An interrupt every second line doubles the height of the vortex
while leaving the buildings full resolution. A shared rolling wave pulls
the two surfaces sideways together. The final pose frees enough patterns
for the first streaks before the cut and leaves the downbeat clear for
the texture upload.

## From Reactor to Daybreak

The last six ticks of [Reactor](../reactor/README.md) already show the
lift. The 68000 uses four refreshes to clear the drawing pages, transform
the glider, gather the triangles and shade the first hull. The closer
camera here makes the span work expensive enough to split across two
refreshes. Vertical scroll brings the hull up from below while the light
rig follows in sprites. The new scene starts on the same musical tick as
a direct seek. It has another four bars before the surface appears, so
the sky and sea arrive in small transfers as the lift gathers speed.

The ray's last bank starts at F800. Once the glider fits in 64 patterns
at local tick 696, one blank is enough to replace the entire hull. The
two ordinary pattern banks are then free for Daybreak's wings and water
strips. Sprite and line tables move to B800 and BC00 together, with the
same sprite data sent to the old and new addresses on the changeover.
This keeps the VDP's internal sprite links valid. The final camera marks,
palette, cloud drift and ripple phase meet the incoming composition.

The [surface banks](surface.h) stay resident during the change to
[Daybreak](../daybreak/README.md). Both scenes use the same sky pattern
numbers. A direct seek or restart takes the ordinary setup path and
restores all the same visible patterns from the cartridge.

## Known variance on a Model 3

The hull glides with line scroll and column scroll at the same time. When a
line moves by a fraction of a column, the VDP has to fill a narrow strip at
the left edge, and hardware revisions choose its vertical offset in
different ways. In BlastEm the Model 3 VA1 and VA2 profiles differ from
Model 1 and Model 2 on two frames of the show. Both frames are in Geometry.

| Region | Frame | Pixels that differ |
|---|---:|---:|
| NTSC | 2,336 | 3 |
| NTSC | 2,597 | 336 |
| PAL | 1,948 | 3 |
| PAL | 1,951 | 4 |

Frames count from zero at the first picture. The worst one is the last frame
of the scene on NTSC, where part of the background in the leftmost 15 pixels
sits one line higher for a sixtieth of a second. Timing, sound and controls
are not affected. This is an accepted variance between hardware revisions,
and the cartridge has no workaround for it. The figures come from an
emulator. The show has run on a real Japanese Model 1, but this variance
has not been checked on a real Model 3.

## Checks

Run these commands from the repository root. Replace `geometry` after
`--only` with `ascent` and use 768 frames for the second sequence.

```powershell
python demo/build.py --only geometry --out out/undertow-geometry --sound
python demo/geometry/check.py out/undertow-geometry
python demo/geometry/check.py out/undertow-geometry --solo
python demo/capture.py out/undertow-geometry --frames 1152 --every 48
python demo/capture.py out/undertow-geometry --frames 1152 --pad '0-140=B,141-255=B+Down,256-500=B+Up'
python demo/build.py --pair reactor --sound --out out/lift-check
python demo/capture.py out/lift-check --frames 1531 --shots 761,762,763,764,765,766,767,768
python demo/build.py --pair ascent --sound --out out/dawn-check
python demo/capture.py out/dawn-check --frames 1532 --shots 763,764,765,766,767,768,776,784,800
```

Isolated checks with the score reported zero missed draws on Genesis Plus
GX and PicoDrive in NTSC and PAL, and on BlastEm in NTSC. The largest
transfer batches were 5,154 bytes in flight and 5,604 bytes during ascent.
The host check found peak allocations of 254 and 214 tiles respectively
on the original course. With `--solo` it tries every steering angle at
every song tick. Across 34,016 city poses and 21,728 ascent poses the
peaks rose to 262 tiles in the city and held at 214 in the ascent.
The check compares the tip of the tail with the original framing and
allows four lines for the wing lights above the mirror. It tests up to
eight nearby particle timings for each pose, counting the entire width
of each sprite. The busiest lines reached 19 sprites and
264 sprite pixels, including the late transfer to sprites. These are
emulator and software checks. The show has also run on a real Japanese
Model 1.

The same five emulator and region combinations also passed both joins.
Compared with a separate build using `--cold -D CHECK_RESIDUE`, only
the formerly blank fields changed before the two-scene loop restarts.
The continuous version enters Ascent on tick 9,984 and Daybreak on
10,752. Both scenes also matched their direct entries after controller
seeks and restarts.
