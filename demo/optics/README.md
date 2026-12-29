# Optics

The glass orrery plays during bars 48 through 59, counting from zero. The
lead and its stereo answers light opposite lenses. At bar 52 the satellites
counter-rotate. The whole system swings to either side as their images
cross, then slows as the two spread apart. The orbit doubles in speed on
bar 56. At local tick 1104 the drum fill breaks the surfaces into 24
free pieces. Each piece carries the last texture sampled before the break.

The [continuous handoff](../fracture/bridge.c) switches from triples to
single fields after the first three falling poses. The six pieces that
will survive the cut move to high VRAM. As the other pieces fly offscreen,
each freed bank receives a section of the next scene. The shutter appears
over the sea at tick 1122. Its rim closes around the eye as the horizon
curves up and fades. The six pieces keep their final positions and
textures through the bar line.

In a cold-cut build the next scene can instead recover the full texture,
palette and sprite list from shared RAM via `optics_take_shards()`.
That one-use marker expires after 32 video ticks.

## Play the mirrors

Hold **C** to pull the two satellites around the moon in opposing
directions. **Up** bends the note higher and sweeps the lights toward
gold. **Down** turns the orbit back through its original angle and
brings out the green of the water. Release C to settle into the score.
The response builds over four refreshes and decays over sixteen. A
recorded phrase drives the same controls when it repeats.

The controller changes the bearings and elevation of the targets used
in the intersection tests. The new angles also steer the light rig and
the camera during the three eclipses. Each cast takes three refreshes.
Between casts the 68000 interpolates the steering angle twice and
projects the spheres again on each refresh. At the top edge it moves
the whole group together, preserving their relative positions and
reflections. The controls ease away before the final shatter.

Three levels of pressure select rows of three, five and seven colour
choices. At full pressure the three underlying colour schemes converge,
so those palette slots can carry three stages of bass lighting. The
glints and scroll table for the next field share the spare time after
the third upload.

## From Bloom to glass

The last seven lights of [Bloom](../fx/bloom.c) form a rotating crown
and two satellites. The crown cools from warm gold to cyan. Three
circular openings reveal the first live ray samples while the potential
field and its grid are still moving. At the downbeat the same three
mirrors hang over the city.

The build tries every angle of the crown to find the subset of bilinear
tiles it can still reach. Reordering the existing dictionary keeps
these within slots 385 through 704. Tiles 1 through 384 can now hold
the new reflections. Parts of the grid occupy the unused margins of
the name, scroll and sprite tables. A similar permutation leaves the
last 32 skyline tiles out of view for the first two fields.

Starting on Bloom tick 600, the 68000 spreads the first four casts
and their gathers over 112 small jobs, one per refresh. The same
functions used during the flight can stop after five rings or a
single 32-pixel block. The cartridge stores no extra ray images.
The reveal peaks at 34 sprites overall, 12 sprites and 256 fetched
dots on a line. Against the cold-cut pair, the sound-enabled test
cartridge grew by 7,088 bytes. The entire Bloom and Optics sequence
ran continuously in pair tests on both regions of Genesis Plus GX
and PicoDrive and on NTSC BlastEm.

## What the 68000 traces

An orthographic camera looks down the negative Z axis. For a sphere of
radius R, a primary sample at radius rho hits its surface at
`z = sqrt(R*R - rho*rho)`. The reflected direction has polar angle
`theta = 2*acos(z/R)`. These local directions stay fixed as a sphere
translates. The build turns them into displacement operands for straight
line 68000 gathers, one lookup for each horizontal pair of pixels.

For each new optical picture the processor places two satellites and tests
four sets of reflected rays. Each satellite sees the principal sphere and
the principal sphere sees both satellites. Each hit can reflect back to
the original sphere, giving up to three surface intersections. A miss
shows the material's environment map, which includes the grid and lights.
The water below reuses the current sprite patterns in a dim palette
behind a high-priority plane.

The target centre lies at distance L and polar angle alpha. Its projected
distance is D. Rotating the azimuth origin to that target gives the two
coordinates of the miss vector perpendicular to the reflected ray.

    p = D * sin(phi)
    q = rho + L*sin(alpha-theta) - cos(theta)*D*(1-cos(phi))
    h^2 = T^2 - p^2 - q^2

The 68000 evaluates the last two expressions within the target's forward
cone. T is the target radius. A positive remainder gives the squared
half-chord. Opposite azimuths have equal depths, so a single test can
light two samples. One pointer increment lets the mirror axis pass
through a column or between two columns.

The mutable atlas is helical. A full turn advances one polar row, so a
span crossing the meridian writes straight into the next row. This avoids
a split in the hot loop at the cost of a small angular quantization error.
The cone tracks this shift with fractional polar angles. Only the cones
touched by a cast are restored after sampling.

## A second reflection

Take the centre of the original sphere as the origin and use the first
reflected ray as the new longitudinal axis. The near hit on the target
has longitudinal coordinate z and transverse distance rho. The next
reflected ray points towards the origin by a signed projection d.

    z = sqrt(L^2 - T^2 - rho^2 + 2*q*rho + h^2) - h
    d = (2*h^2/T^2 - 1)*z - 2*h*q*rho/T^2
    return_hit = d > 0 and z^2 + rho^2 - d^2 < R^2

At fixed rho and q, z decreases as h grows. Rearranging gives
`d = h*(L^2 - T^2 - rho^2 - z^2)/T^2 - z`. Once positive, d grows
with h. Each ring and signed q therefore needs just one threshold on
the squared half-chord. The build calculates those thresholds at the
fixed centre separation of 108 pixels.

The low seven bits of the 68000's chord subtraction carry q as one of
64 even offsets. They select a threshold immediately before the current
ring's table. Subtracting the live chord value from it gives a borrow
on a return hit. That negative result addresses the inner reflection
in the bytes before the ordinary material. Both paths use the same
indexed byte fetch. The small bright disc inside each reflected sphere
is the result of this test.

## Timing and checks

The 128-pixel sphere and two 56-pixel satellites occupy 12 KiB of sprite
patterns per bank. Three successive vertical blanks send 4096, 3584 and
4608 pattern bytes to the hidden bank. Each also sends 1560 bytes for
scroll, sprite positions and palette. Positions, flares, water and
lighting advance on each refresh. Ray results change every third refresh,
about 20 times a second on NTSC and 16.6 on PAL.

The focused sound-enabled build measured 225,544 bytes across both optics
object files. It changed every one of the 1,146 visible NTSC fields.
Nine pad runs included hands off, held notes, alternating bends and
the two-bar loop. The latest NTSC submission came at line 207. Genesis
Plus GX and PicoDrive reported zero late draws in both regions. BlastEm
also passed on NTSC. The linked run changed all 1,152 NTSC fields and
960 PAL fields. Its latest NTSC submission came at line 208. These
are emulator observations.

`check.py` compares the actual sprite bytes in a diagnostic build with
independent double-precision Cartesian ray intersections. It ignores
horizontal pairs where only one pixel is inside the silhouette. Across 369
NTSC optical updates there were 182,281 second hits and 25,780 returns.
Overlap divided by union ranged from 94.46 to 94.78 percent for the
second surface and 82.86 to 88.98 percent for the smaller third surface
across the four directed pairs. The helical grid, fixed-point distances
and paired samples account for the differences at edges. The sprite
lists peaked at 11 sprites and 288 fetched dots per line.

The `--solo` check also derives both bearings and the light angle from
the sampled controller input. The NTSC run exercised 46 combinations
of pressure and pitch. The second hits overlapped the Cartesian solution
by 94.40 to 95.13 percent and the third hits by 83.51 to 88.64 percent.
At most 296 dots can be fetched on a line during an orbit. Each sphere
and its reflection occupy disjoint rows. That leaves space for three
glints and a single mote on the busiest row.

Run from the repository root.

```powershell
python demo/build.py --only optics --sound -D OPT_CHECK_RAYS --out out/optics-check
python demo/optics/check.py out/optics-check
python demo/optics/check.py out/optics-check --solo
python demo/optics/check.py out/optics-check --core picodrive --pal
```

`check_arrival.py` reads VRAM on every refresh of Bloom. It reconstructs
the potential field with the original tile dictionary, checks the
scrolling grid and glints, then tests the shape and source address
of every revealed mirror tile. That covers 3,600 tile placements
on NTSC and 2,844 on PAL. It presses Start to run the cold entrance and
compares seven refreshes of mirror patterns, visible tiles, sprites and
scroll values against the continuous run. This test uses PicoDrive and
the normal cartridge.

```powershell
python demo/build.py --pair bloom --sound --out out/arrival-test
python demo/optics/check_arrival.py out/arrival-test
python demo/optics/check_arrival.py out/arrival-test --pal
```
