# Trench

The flight occupies bars 72 through 79. The camera banks around a drowned
caldera, climbs on the rising phrases at local ticks 192 and 576, and
turns into the central stairway. At 384 the crash changes the lighting to
violet. The last climb brings back the green daylight of the next scene.

## Fly the camera

Hold **C** to push the camera inward and light the ruins violet. Add
**Up** to climb and bank into a warm sky. **Down** skims the green
shallows on the opposite bank. The same movement follows a recorded
phrase on repeat. Release C to ease back onto the original course.
The response builds over four refreshes and decays over sixteen.

At full pressure the radius of the flight changes by two to four
world units, depending on pitch. The 68000 recomputes both map
coordinates, the eye height, the viewing direction and the bank before
the next set of rays. All four palettes respond each refresh. The
light in the tower slits and stair rails still follows the bass. The
camera straightens up before the arch fills the screen.

The palette generator blends the scene lighting with the played note.
Where opposite colours would cancel to grey, it blends in a hue from
the arc through jade, blue, violet and amber. It preserves brightness
before rounding to the VDP's three bits per channel. This keeps the
lit and shadowed edges of each arch distinct during quick bends.

## What moves

The sea floor is a 256 by 256 height field. Each cell has a height and a
material. The 68000 computes the eye position, yaw, pitch and bank every
two video ticks. Camera control uses fixed-point arithmetic and sine
tables. No frames of the flight are stored.

A ray moves one to seven cells per step, so anything one cell deep can
appear in one picture and vanish in the next. The towers are solid
blocks five cells wide with one lit and one shaded side. Some have
lost part of their top. A raised ring road three cells wide runs just
inside the camera path, with lamp posts on its inner edge. Side roads
and an avenue tie it to the towers and the stairs. Dark sand lines the
kerbs. The dunes are limited to waves of 17 cells or more and a height
of five, with finer ripples only in their colour. The bright tones
belong to the roads and ruins. Beyond 33 world units a step can clear the outer wall of a tower
and land on the lamp inside, so the lamps fade into the haze there.

The terrain uses the front-to-back projection principle described in
[Sebastian Macke's Voxel Space explanation](https://github.com/s-macke/VoxelSpace).
The view is cylindrical. Twenty-four depths per ray sample the surface
from 10 to 62.8 world units away. At the nearest twelve depths a pair
of columns shares a ray through its midpoint. The other twelve each use
two independent rays. That gives 1,440 terrain probes per picture.

Each ray step is a signed address displacement from the current map
origin. Four banks of displacements let the camera move in half-cell
steps along either axis. Each cell addresses a 96-byte strip of projected
heights and colours. The 68000 can reach all 24 depths using the signed
displacement byte of an indexed MOVE.L. This removes two additions from
each probe. The base pointer applies altitude to every sample at once.

The exposed height of each wall determines how far to jump into a
sequence of stores. Each store chooses an ink just by naming a register.
The sequence itself draws the coping, fluted faces and small blue
windows at the projected spacing for that depth. The two sides of a
nearby column can use different inks. At medium distances the courses
continue on the individual rays, then disappear in the fog beyond 32
world units. A shallow wall gets a fine vertical shadow from the height
row of the projection table.

A second computed jump copies just the visible part of a cylindrical
skyline texture. Both far rays share one banked horizon coordinate
held in a register, with a different destination register for each
ray. Two bright nibbles between stone edges set a lamp into the face
of a tower. Sprites form the finer arches, coral fans and swimming rays.

## Display

The logical 80 by 72 image fills a 320 by 144 viewport below the rippling
surface. Each sample carries four colour nibbles. As in
[Sik's Voxelscape](https://www.arkagis.com/voxel/), the two scroll planes
can share patterns shifted vertically by one pixel. Here they use the
same name table, with a one-pixel horizontal offset too. The alternating
rows turn the four nibbles into a small dither pattern. Vertically flipped
tiles and a bottom-up tile order let the 68000 write complete columns into
contiguous RAM. A stride of eight bytes on the VDP sends each column into
the proper half of its tiles.

Setup clears only the transparent halves of both banks in two strided
passes. Each vertical blank transfers 5,760 bytes into the hidden bank.
After the second transfer both plane-base registers change together.
Two banks occupy 1,440 patterns. Further artwork lives in the unused
columns and rows of the two name tables. The scroll limits protect those
pixels from becoming visible as map entries.

The terrain runs at half the video rate, about 30 pictures per second on
NTSC and 25 on PAL. Fine pan, rays, foam, glints and lighting update on
every refresh. During the second tick the CPU prepares the next camera
and intermediate pan. Setup also draws the first pair of columns for
the second picture, leaving more CPU time for the opening chord. A PAL
song-clock advance can invalidate the prediction and trigger an
immediate recalculation.

## Through the portico

The linked run enters the arch at the head of the stairs. The terrain
stops on the first VRAM bank near tick 720 and the dive through the
arch then runs at the full display rate. The camera keeps the inlaid
stones on the horizon as their surrounding rings slide out of view.
Each of the last drum knocks lights them.

The 68000 magnifies the original arch sprite. It unpacks the top
43 rows over a few fields, working right to left so that each pair of
texels `AB` has the next texel `C` in hand. Expanding it to the four
bytes `AA AB BB BC` lets the sum of two source coordinates address
either a repeated sample or a pair of neighbours. One byte load gives
two independently projected 4-bit pixels in the right order for VRAM.

For each strip of up to 32 rows, the processor writes a short 68000
program in work RAM. Four address registers give the horizontal
positions. The program itself provides the row displacements. Each
new source row takes four byte moves. For repeated rows a single long
move copies the four preceding bytes. The processor calls that same
program on every tile column, then builds a new one for the next strip.
Sprite reflection supplies the opposite side and folds the bands above
and below the eye line. A second, finer texture comes into focus as the
camera passes under the arch.

Both scroll planes still share a name table. The first step moves the
right half of the old terrain to tiles 873 through 1232. The resulting
gap fits 18 columns of Temple. An integer circle walk finds the opening
in the stonework. The VDP updates only the map columns where its outline
has moved. As the opening widens, the 68000 reuses the space behind it
to stream the rest of the city. Even the spare terrain column at the
right scroll boundary has to survive until its final pixels are inside
the opening.

In the last few fields one plane takes the complete city map. The other
brings the coral up from below the frame, while Temple's ripples and
small fish begin moving. The paired build spent 11,348 extra ROM bytes
on the passage, including 1,920 bytes of art and palettes. It stores no
frames of the zoom.

## Checks

The focused sound-enabled scene measured 394,988 bytes across its two
nonempty objects. Peak DMA was 6,384 bytes. Genesis Plus GX, PicoDrive and
BlastEm reported zero late draws on NTSC. The first two also passed on PAL.
Nine runs with different pad inputs included hands off, held notes,
alternating bends and the two-bar loop. The latest NTSC submission came
at line 209. DMA finished by line 252 on Genesis Plus GX and BlastEm.
In the continuous run it finished by line 253. All 768 NTSC fields
and 640 PAL fields changed in the linked flight.
Filling the low 48 KiB of VRAM with a sentinel before setup left all
763 visible NTSC frames unchanged on Genesis Plus GX and BlastEm.
These are emulator measurements.

The diagnostic build exposes completed buffers. The verifier computes
ray directions independently and tests all 24 depths at every output
location. It uses the ROM's materials and skyline, checks all packed
words, and validates scroll bounds and sprite load. All 2,200,320 words
across 382 NTSC pictures matched. On PAL all 1,837,440 words across 319
pictures matched. Peak line occupancy was 11 sprites and 280 fetched dots.

With `--solo` the projector also applies the pad sample used by each
predicted camera. All packed samples matched again on both systems.
The bank limits keep the horizon between rows 20 and 36, including
the outermost ray. A check over all 512 possible positions of the
distant architecture bounds its line load at 224 dots. Adding the
entire school of rays and one mote brings that to 312 dots. The coral
fans stay below those rows.

Run from the repository root.

```powershell
python demo/build.py --only trench --sound -D TRENCH_CHECK --out out/trench-check
python demo/trench/check.py out/trench-check
python demo/trench/check.py out/trench-check --solo
python demo/trench/check.py out/trench-check --core picodrive --pal
```

The second check reads VRAM and the sprite chain from PicoDrive on every
refresh of the linked flight. It tests both scroll planes against the
projector through 361 terrain pictures on NTSC and 301 on PAL. During
the dive it projects each arch texel independently, compares the old
and new tiles under the changing map, and verifies the city, coral
and fish patterns at the handoff. All 804,480 sprite samples
on NTSC and 674,048 on PAL matched, counting clipped and mirrored areas.
The busiest line fetched 13 sprites and 288 dots. The linked sound build
changed every field on the five emulator and region combinations above.
The last NTSC submission through the portico came at line 201.

```powershell
python demo/build.py --pair trench --sound --out out/temple-test
python demo/trench/check_portico.py out/temple-test
python demo/trench/check_portico.py out/temple-test --pal
```
