# The solar gate

The sun on [Horizon's](horizon.c) skyline is the size of the first gate's
opening. A metal hoop rises through the sea and encloses it. The two
charges climb the rim on the kick at song tick 672. They meet at the crown
on the snare at 696. The next kick at 714 sends one wave into the sky
and another through the water. As the highway emerges between them, the
last point of sunlight becomes the vanishing point of [Flight](flight.c).

## Making room for a second sky

While the title is up, the 68000 translates six map cells per refresh.
Three tables turn two packed 4-bit pixels into a pair of indices in
Flight's palette. The same translation supplies the last colours of the
sunset fade. On tick 696 both the map and its palette can therefore
switch at once without a jump in colour. There is one sunset picture
in the cartridge. The console makes the twilight version in RAM.

The 753 translated patterns go into VRAM in reverse order. At the point
of maximum overlap, their three banks sit alongside the original sky,
the metal rim and the spark patterns.

| Tile range | At sunset | As the road appears |
|---|---|---|
| 1 to 753 | Original sky | Night sky, highway, water |
| 754 to 869 | Twilight shoreline | Remaining water patterns |
| 870 to 1012 | Rim cross sections | Same moving rim |
| 1013 to 1522 | Twilight middle distance | Distant hoops and running lights |
| 1523 to 1535 | Sparkles on sky and water | Travelling glints |
| 1664 to 1790 | Top of the twilight sky | Released at the crest |

The first two rows of the temporary map wrap to the bottom of plane B.
That gives the two horizons enough clearance to share a map while the
night sky comes in one strip at a time. The waves receive a short
[refraction pass](water.s). Each borrows a thread of colour from the
other side. The travelling stars and their wakes use twelve tiles between the
sprite table and the horizontal scroll table.

## The reflection

The lower part of the hoop is the upper projection sampled backwards
through two moving waves. The metal uses the same refracted source row as
the sky behind it. Once the hoop has risen, the 68000 computes the half
chord once per distance from the centreline. The scanlines at that
distance above and below the centre share the result.
The [line interrupt](stream.s) reads the current V counter and sends a
pair of vertical offsets. The lower edge of the road also controls the
transition from normal DAC levels into the shadow range of the water.

[waterline.inc](waterline.inc) targets the horizontal blank at that edge.
The first wait has a fixed limit. A second counter sample then controls a
variable-length shift, spending two CPU clocks per count still to go.
That lets the shadow switch follow the last visible pixel even when the
interrupt starts a few clocks later on one refresh than another.

At song tick 768 the flight starts with its normal perspective settings
and all its patterns in place. The final gate leads straight into the
[submerged city](../geometry/INLET.md).

## Steering the road

The 68000 adds the road's slope to its horizontal position, then adds a
small bend to the slope for the next scanline. At a distance of 120 lines
below the horizon that bend contributes 7,140 times. Rounding the bend
to a step of 1/128 pixel could therefore shift the lane by 56 pixels in
one refresh.

[Flight](flight.c) now eases the first bend in over one beat. The camera
keeps the fraction of a scanline above the first road row. On PAL it
samples the path at intervals of 6/5 score ticks. Rapid note changes turn
the camera by at most two extra angular steps per refresh. The sound
still follows the controller directly.

[The inner loop](stream.s) keeps 16 fractional bits in each of the three
quantities. A single SWAP extracts the integer word for the VDP. This
needs the same scroll table and transfer size as the straight road.

## Checks

```powershell
python demo/build.py --pair horizon --sound --out out/solar
python demo/fx/check_launch.py out/solar
python demo/fx/check_road.py out/solar
python demo/fx/check_waterline.py out/solar
python demo/fx/check_waterline.py out/solar --pal
python demo/check_sat.py out/solar
python demo/check_sat.py out/solar --pal
```

[check_launch.py](check_launch.py) samples PicoDrive VRAM and work RAM in
both regions. It evaluates the projected arc, wave displacements, map
cells and referenced patterns over 108 NTSC or 90 PAL refreshes. It also
compares the incoming maps and pattern banks with their ROM sources.

[check_road.py](check_road.py) compares the scroll positions with a
floating-point projection and measures movement between visible road
rows in consecutive frames. It also exercises quick changes of pitch.
In automatic playback the largest horizontal step is five pixels on
NTSC and six on PAL.

[check_waterline.py](check_waterline.py) uses two temporary copies of
the built cartridge. One holds normal levels and the other holds shadow
mode. It compares eight rows around the moving edge with the corresponding
pixels from each reference. The default core is Genesis Plus GX. If the
optional BlastEm core is installed for [capture.py](../capture.py), use
`--core blastem` for NTSC or `--core blastem --pal` for PAL. These tests
run emulated hardware.
