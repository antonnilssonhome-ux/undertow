# Reactor

The eight bars before the ascent turn the FM voices into a moving metal
sculpture. The Mega Drive redraws all 56 samples of the 3D path, the tube
surface and the light rig on every display field. The full build uses
about 281 KiB of ROM for this scene, including the code, and 6,314 bytes of
the shared work area.

| Local ticks | Shape | Movement |
| --- | --- | --- |
| 0 to 191 | Trefoil | Three lobes tilt towards the camera, then fold into a double ring. |
| 192 to 383 | Linked rings | The two turns separate and swing through opposing angles. |
| 384 to 575 | Five-point iris | A fifth harmonic opens the ring in depth. Its outline stretches into an ellipse. |
| 576 to 761 | Double helix | The halves of the ellipse twist into two rails and collapse into the central light of the lift. |
| 762 to 767 | Ascent | The electrodes slide apart. The first 3D hull rises through the shaft. |

## Play the coil

Hold **C** to strike a gold note. Add **Up** for a turquoise bend or
**Down** for a pink one. The bend rotates the trefoil and the iris
around all three axes. On the linked rings it also brings the loops
closer together. Once the iris winds into a helix, the same control
twists the rails. Release C to return to the original choreography.

The two sparks follow the new projections on every refresh. The
electrodes still track their own FM parts, so a held note can turn
the whole sculpture while the score sends charges across its surface.

## What moves with the score

[generate.py](generate.py) listens to the same note calls used to compose
the FM section. It keeps the onsets, pitches and lengths. It also calculates
three phase constants per melodic voice so the moving charges stay
aligned through each change in the geometry.

* The gated chord changes the lobe size and lights the central plasma.
  Two pressure waves leave the centre two ticks later. A pair of short
  scrolling tables carries them outwards, with a quiet trailing edge long
  enough to clean up after a two-tick PAL step.
* The bass and the solo change the radius, depth and twist of the tube.
* Lower and upper notes strike opposite electrodes. Pitch controls the
  charge velocity and the height of the meter on that side. The two
  charges travel in opposite directions around the rings, then run up the
  rails together. Each trails three smaller sparks.

## A surface built from name words

[reactor.c](reactor.c) rotates the basis of each curve and combines the
music envelopes into five coefficients for each projected axis. Orthographic
projection preserves the harmonic form. [coil.S](coil.S) adds signed
fixed-point sine products to obtain screen X, screen Y and depth. A half
turn preserves every even harmonic and reverses every odd one, so each set
of fetches gives two points. For the last shape, a linear accumulator takes
over the Y axis as the two halves open out.

The tube uses 840 reusable 8 by 8 patterns. Of those, 780 cover 20
surface directions at 39 signed distances each. The pixel shader in
[generate.py](generate.py) computes the reflected bands of colour on this
small dictionary at build time. There are no stored frames of the object.
Every field, the 68000 estimates the tangent from neighbouring samples,
chooses the extent from their projected speed and places the surface at
single-pixel resolution. The stencil set covers all 64 positions within a
cell, a rounded cap for a vanishing tangent and two curved patches for
the tight turns of the helix.

Both VDP planes read the same 64 by 28 active map at C000, with their
scroll positions 256 pixels apart. Each takes one half of the map for the
middle 256 pixels of the H40 picture. The two banks of instruments on the
sides are opaque sprites that cover the wrap. This lets one 3,584-byte DMA
update both depth planes. At the final note the coil moves to A and B
opens onto the actual filaments from [the lift](../geometry/ascent.py).

The unsigned VDP name word also acts as the depth comparison. The pattern
number ranks distance from the centre of a strip. The X flip bit gives
priority to better centred samples, with the corresponding reflection
already compensated in the pattern lookup. Palette and priority bits
separate depth bands. Thin slivers give way at crossings. This is a
cell-level approximation, so close bends can show facets and small seams.
Each stencil stores signed distances between successive cells. One
ADDA.W moves the map pointer to the next comparison, giving both the
test and the conditional write a simple indirect address.

### Closing the corners of the star

The five tips of the iris turn so sharply that the name word picked the
wrong stroke there. A brighter depth band could cover a nearer sample,
or a tip could fall into the other plane, and the corner stayed open.

The iris never crosses itself in its normal movement. It can therefore
use A alone, and in each cell the nearest of the 56 samples wins.
A second table in RAM holds the winning distance. Its high byte is
the age of the picture. Older entries always lose, so nothing has to
clear the table between pictures. One row is refreshed per field to keep
the ages within range. Mirrored strokes share their lists of distances,
which keeps them to a few kilobytes.

B stays unchanged behind the star, apart from the two rows with electric
arcs. Clearing one surface instead of two pays for the second table.
When the controller tilts the star far enough for it to cross itself,
the renderer goes back to two surfaces and the name word.

### Following the bends

When a part of the tube points towards the viewer its projected length
can shrink to a few pixels. A straight strip through one sample used to
extend across the next turn. Its highlight could then meet another one
at a right angle along an eight-pixel boundary.

For these slow turns the angle table also carries a choice of 16 short
arcs. The 68000 subtracts the two neighbouring positions from twice the
centre position along the dominant normal axis. A difference of one
pixel can come from rounding, so it takes two to select an arc. Its sign
decides which way to bend. Each cell of that arc samples the normal of
a circle of radius 14. Within 5.5 pixels along a stroke, neighbouring samples can both
claim the X flip preference. The distance ranking then keeps more of
the highlight continuous across tile boundaries. This only changes
the existing stencil words. Tile count and DMA size stay the same.

When the projected tangent almost disappears, 60 extra tiles shade the
round end directly. Their centres are spaced two pixels apart. They
share the distance ordering and X flip convention with the straight
strips, so the existing comparison loop handles both. The brightest
part of the reflection stays closer to the tube axis as the normal
turns. Violet carries the reflection between the warm and cool depth
bands of the iris.

The tile bank now uses slots 1 through 1,534. The extra 1,920 bytes
arrive during Current. The two planes still take 3,584 bytes per refresh.

The VDP's shadow and highlight inks light the moving charges over the
result. [chamber.py](chamber.py) builds the chamber, mirrored windings,
lamps, arcs and colour ramps.

## Opening the shaft

From tick 736 the 68000 places the upper lift patterns at F800 and
most of the lift map at E280. These addresses stay clear of the active
flare sprites. Once the rails withdraw, A takes over B's picture and B
reveals the lift. A column at a time, DMA with a 128-byte step clears
the centre of the old map. The gap widens from 128 pixels to 160, 224
and finally 320 as the instruments retreat.

In parallel, [the glider renderer](../geometry/README.md) takes the
shared RAM and starts drawing the hull. The last six NTSC fields and
five PAL fields lead straight into the new picture on the downbeat.
The sequence counts physical refreshes for transfers and musical ticks
for movement so the PAL camera reaches the same mark.

## Verification

### Measuring visible steps

The comparison uses Genesis Plus GX frames 9,216 through 9,977. The
isolated test reproduced those 762 pictures exactly in both versions.
At frame 9,734 the reflection on the upper right of the five-point iris
used to stop abruptly along row 48. The new highlight follows the bend.

To measure the effect across the whole chapter, take the centre 256
columns at native resolution. At each pair of neighbouring pixels,
average the three absolute channel differences on the 0 to 255 scale,
then square that number. Compare its mean at eight-pixel tile boundaries
with its mean at the seven other offsets. Use the same number of samples
for every offset by omitting the last seven differences along each axis.
Average the horizontal and vertical results with equal weight.

The excess at tile boundaries fell from 744.34 to 580.57, a drop of
22 percent. This measures a tendency for contrast to concentrate on
the grid. It includes genuine edges in the artwork. Small seams can
still appear where two parts of the tube cross.

### Checking the renderer

Run these commands from the repository root.

```powershell
python demo/build.py --only reactor --out out/undertow-reactor --sound
python demo/reactor/check.py out/undertow-reactor
python demo/reactor/check.py out/undertow-reactor --pal
python demo/reactor/check.py out/undertow-reactor --pad '0-140=B,141-255=B+Down,256-500=B+Up,515-589=B+Down,600-680=B'
python demo/capture.py out/undertow-reactor --frames 768 --every 48 --colors
```

[check.py](check.py) reads live coefficient rows from an isolated Genesis
Plus GX run. It independently evaluates the curves, rebuilds each name
table and checks every stencil address, charge phase and sprite limit.
The checks matched 762 NTSC and 635 PAL drawings through the cut to the
next scene. The busiest lines reached 13 sprites and 272 sprite pixels
on the original course. Playing the phrase above peaked at 14 sprites
and 264 sprite pixels. Even if both charges, their trails and the
central flare line up, the sum including both meters is 17 sprites
and 304 sprite pixels.

Isolated captures with the score and scripted steering recorded zero
missed draws on Genesis Plus GX, PicoDrive and BlastEm in NTSC and PAL. The
largest isolated DMA batch was 4,296 bytes. On the continuous path it
reaches 5,060 bytes as the lift opens. The capture counter found a peak of 101
colours on one NTSC frame. These results come from emulators. The show
has also run on a real Japanese Model 1.
