# Daybreak

The mechanical ray breaks into daylight at bar 112. The first sky comes
from Ascent. Below the glider a brass solar dial turns under a sea of
clouds. The moon covers the sun on the minor turn at local tick 384.
The bright A at 576 brings back the gold. On the held note at 672 the
camera pitches up into the stars.

## Steer over the clouds

Hold **B** to draw the camera forward and lift the ray. While playing,
press **Up** to climb and bank or **Down** to turn the other way and
skim the dial. The height and lateral offset of the camera change the
projection of the clouds. The horizon, the eclipse and the reflected
light stay aligned while the sun and moon move across the sky.
Release B to rejoin the flight path.

Six stars leave the sky to trace the wingtips. A flare rides each tip.
Two smaller lights follow its position from three and six refreshes
ago, drifting down by one tile per sample. Turning quickly draws two
little arcs. The six sprite entries keep their original places in the
chain. The flare and the two afterimages
fit in six spare tiles already covered by the same transfer schedule.
Steering fades out before the climb to orbit.

## The first ripple

The sky above the water is the same 680-pattern set used on the way
out of the lift. The final distant glider frees its large polygon banks
for the incoming wing, reflection and strip patterns. During the
changeover plane B receives a copy of the outgoing ocean's twelve rows
at F800, with the same offsets as the last ripples in Ascent.

On the opening note the new camera is already projecting this sea.
Plane A reveals a row every two ticks. Plane B follows four rows later,
letting the stippled edges of the new texture cross the old reflection.
By tick 32 both planes are entirely in perspective. Higher clouds, stars
and the moon load in the background from tick 36. A seek or restart
sets up the same first image from the cartridge.

## Perspective at video rate

The 68000 projects the sea into up to 25 strips of 80 texels on every
refresh. Each strip spans 320 pixels. The camera moves around the dial
and varies its height, yaw, lateral offset and pitch. Seventeen control
points set the flight path. The build stores one seamless 256 by 256
texture twice, once in each nibble of a byte, so adjacent samples can
form a tile number without a shift in the hot loop.

For strip k and column i, the projection uses the camera position U,V,
height H and the sine and cosine of the current yaw. The camera stores
height as a row index into the perspective table.

    H = 8 + height_index/2
    scale = 4*H / (40 + 4*k)
    du = scale*cos(yaw)
    dv = scale*sin(yaw)
    u = U + (i-40)*du - 40*dv
    v = V + (i-40)*dv + 40*du

The assembly loop keeps the U fraction in the top byte of a register
and all of V in its bottom word. The spare byte between them absorbs
carries from V for the whole width of the strip. A long add therefore
steps both parts at once. ADDX steps the integer byte of U. The two
integer bytes give a wrapping texture address.

Each pair of samples selects one of 256 tiles. Its pixels interpolate
across the pair and its transparent areas expose the adjacent strip.
The two planes use the same tile set with a four-pixel vertical offset.
Every tile's lower half has the exact opposite coverage of its upper
half. This distributes the transition over four lines even when
neighbouring strips contain completely different colours.

## Light and shadow

The high-priority sky has a circular opening over a white backing.
Four mirrored low-priority sprites cross behind it. The VDP clips the
moon against the actual solar disc. High-priority sprites around the
sun, on the water and in the glider's reflection use the VDP shadow
and highlight operators to change the light on the pixels beneath.

A single 96-byte transfer reaches one four-pixel word in each of 48
reflection tiles, stepping 32 bytes between writes. Sixteen transfers
distributed over the approach to totality replace the sunlight with a
broken dark reflection. The sequence reverses as the moon passes.

## From the sun to the rings

The sun slips below the frame on the last climb. At tick 704
[launch.c](launch.c) starts finding the cloud patterns still in view.
It fits the last 154 patterns and the stars into the space that will
eventually hold the title. The VDP now has two copies of that sky.
Shifting both planes by 256 pixels exposes the copy, leaving the
other half of each map free for the planet and its rings. One upward
camera move can now cross the full 512 pixels of sky.

The same nine wing poses seen above the water become a source texture.
On the opening beat of Coda the 68000 starts shrinking the glider.
[The sampler](../fx/orbit.s) follows a column of tiles down one wing.
The VDP mirrors that wing and the two tips leave a trail of sparks.
A glint changes sides every twelve ticks, answering the keys. The ray
recedes into a single point of light and joins a flare above the rings.

The largest wing samples use the time before the planet enters view.
Once the disc reaches the top of the picture, the globe rotates at its
normal speed under the original lighting sprites. At the second bar
the camera reaches its old orbit and the title can take the glider's
place in video memory. Seeking straight to Coda sets up both halves
of the sky before the first visible frame.

## Checks

Daybreak uses about 235 KiB, including the sky and sea shared with
Ascent. The move into orbit adds about 8.3 KiB across both scenes and
reuses the existing art. The incoming handoff peaks at 4,836 DMA bytes.
The outgoing climb reaches 4,972 bytes and Coda's first bar reaches
5,872. The paired test checks the glider, the globe and the title
patterns in video memory. From tick 576 it also checks the position,
letter shapes and timing of the five sprites that spell **UndaC**.
With music enabled, Genesis Plus GX, PicoDrive and BlastEm all rendered
every NTSC refresh without late draws. The first two also passed on PAL.
These are emulator measurements.

The diagnostic build retains the last presented pair of maps. The
checker calculates each texture coordinate directly from the camera,
independently of the assembly carry chain. All 1,358,720 sampled texels
across 764 NTSC views matched, as did 1,133,120 across 637 PAL views.
With the controller at rest, coordinate error against a continuous
projection was 0.078 texel RMS and 0.204 texel at worst. The solar
opening matched the ideal disc at every pixel. Sprite load peaked at
eight sprites and 216 fetched dots on one line. The same projection and
sprite checks passed with the pilot alternating between high and low
notes. The checker traced each spark back to its wing frame in 639
NTSC and 532 PAL views. In continuous playback with repeated bends,
the trails raised the peaks to 14 sprites and 280 dots.

Run from the repository root.

```powershell
python demo/build.py --only daybreak --sound -D DAYBREAK_CHECK --out out/daybreak-check
python demo/daybreak/check.py out/daybreak-check
python demo/daybreak/check.py out/daybreak-check --core picodrive --pal
python demo/daybreak/check.py out/daybreak-check --pad '0-140=B,141-255=B+Down,256-500=B+Up,515-589=B+Down,600-680=B'
python demo/build.py --pair daybreak --sound --out out/check-orbit
python demo/daybreak/check_orbit.py out/check-orbit
python demo/daybreak/check_orbit.py out/check-orbit --pal
python demo/capture.py out/check-orbit --frames 1532 --shots 744,768,792,816,828,840,852,864
python demo/check_sat.py out/check-orbit
python demo/check_sat.py out/check-orbit --pal
```
