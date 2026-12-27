# Fracture

The last reflections from [Optics](../optics/) fly across the cut. A mechanical shutter splits in two, locks onto a bright point and closes around it. The point turns out to be the eye of the android in the next shot.

## Following the score

The scene starts at song tick 5,760. Local tick numbers in this table run at the score's nominal 60 Hz. Glints follow the stereo laser notes until the shutter contracts. Each retrigger steps the horizontal and vertical glass displacement. The kick envelope changes the light on the metal.

| Bar | Local ticks | Retrigger interval | Picture |
|---|---|---|---|
| 60 | 0 to 95 | 12 | The reflections disperse. A blue metal iris opens in their place. |
| 61 | 96 to 191 | 6 | The two magenta shutters separate diagonally, crossing at every quarter note. |
| 62 | 192 to 287 | 4 | A radial ripple bends the bearing. The picture behind the blades comes into focus. |
| 63 | 288 to 363 | 3 | The blades snap shut and contract into the pupil as sixteen pieces of the eye reassemble. |
| 63 | 364 to 369 | Silence | The glass disappears on the drum cut. A catchlight travels along the iris. |
| 63 | 370 to 383 | Silence | The lid closes around the same glint. It leads into the wide shot. |

## Across the bar line

The [bridge](bridge.c) starts in the last half bar of [Optics](../optics/).
The central mirror and its two satellites break into 24 pieces on the drum fill.
The six that will remain visible on the downbeat move to two unused stretches
of VRAM at tile numbers 1488 and 1984. Each keeps its actual ray samples.

While the pieces fly, the hidden pattern bank fills with the next shot.
The shutter engraving appears over the moving sea. It temporarily occupies
the unused window area so it can share the screen with the sky. Each retiring
group of eight shards releases another 128 tiles. On the final snare, column
scroll raises the middle of the horizon and the cyan bleeds into the eye.
The 68000 builds the sampling bank eight rows per field throughout this move.
The shutter can now turn on the downbeat without a display clear.

## Drawing the shutter

The cart stores a design on an unwrapped cylinder. [aperture.py](aperture.py) describes the enamel, slots, engraved lines and rim as functions of radius and angle. Twelve blades share a 32-step angular period. For each point on the cylinder, the generator packs four adjacent pixels into a word at eight different local slopes. This approximates the curved path that a horizontal span takes over the surface. The texture and its wrap columns occupy 51,200 bytes.

The sampling bank has four read pointers per radius and phase. Each pointer starts eight angular steps after the previous one, wrapping at 32. That keeps the texture's extra columns down to eight. All four addresses fit in a single `MOVEM.L` load.

Every frame, [render.s](render.s) walks the 74 radii in 7.9 fixed point. The aperture opening, zoom, rotation and radial ripple decide which row and phase to sample. The blades, bearing and rim have separate angular speeds. A generated sequence of 2,142 word moves gathers four-pixel spans straight into the tile buffer. The name table rotates each upper tile by 180 degrees for its opposite partner. This preserves the handedness of the rotating blades.

Bar 61 gets two moving shutters from the same buffer. On plane A the horizontal offset changes sign at line 112, and the vertical offset changes sign at the tenth 16-pixel column. The upper right and lower left quadrants then read overlapping areas of the same plane. Reversing the offset sends the copies across the other diagonal. The rear plane has independent affine ramps in eight-line strips. No horizontal interrupts are needed.

## Playing the shutter

Hold **B** to heat the blades to gold and rock the whole dial. **Up** raises it, opens the iris and turns the metal jade. **Down** lowers it and turns it coral. The two-bar loop can repeat those movements. The dial settles on the pupil over the last 32 active ticks.

Each 32-bit horizontal scroll entry normally holds two independent 16-bit words. The VDP reads only the bottom ten bits of each. [render.s](render.s) uses the spare six bits in the lower word as the fractional horizontal position of the upper plane. The rear picture stays between 278 and 746 scroll units, including all its distortion, so it never carries into those six bits. One long addition per scanline advances both the fractional shear of the foreground and the independent slope of the background.

The vertical scroll table applies the opposite shear at the centre of each 16-pixel column. Together they turn and slightly shrink the dial, with a maximum slope of half a pixel per line. The foreground sampling, palette and existing scroll buffers carry the entire effect. It costs no extra video transfers.

### Keeping the edges together

When a scanline moves by a fraction of a column, up to 15 pixels on its left need a vertical offset for a column just outside the picture. [Measurements on a Model 2](https://gendev.spritesmind.net/forum/viewtopic.php?p=11754) showed that in 40-cell mode the VDP can take the bitwise AND of the final two entries in vertical scroll RAM. [The partial column behaves differently on some later revisions.](https://rasterscroll.com/mdgraphics/vdp-inner-workings/)

The first revision test found 364 differing NTSC pictures between the Model 1 and Model 3 profiles, all during this effect and the last moments of Optics. [The rim calculation](rim.h) now bends the outer columns as one piece of glass. It averages the two ends of the moving rear plane, then gives that same displacement to both planes at both edges. The first pair, the last pair and the AND of the last pair now agree. The inner 18 columns keep their independent motion. This uses all 320 pixels and leaves the sprite and transfer budgets unchanged.

## Glass and face

* [Optics](../optics/shards.h) hands over the last sprite positions in the shared arena. The handoff has an age check and a one-use marker. A cold-cut build also passes the full reflection texture through RAM. Jumping straight to this chapter uses the eye fragments instead.
* [retina.py](retina.py) draws the close-up at 320 by 224. The central 128-pixel square is arranged in sixteen sprite-sized blocks. The lids follow the two palette boundaries, so every sprite uses the actual background tiles and can return to its exact position and colour.
* Transparent high-priority cells keep the base picture at normal brightness. Moving sprite pixels in colours 62 and 63 raise or lower the light on both planes. The same operators draw the diagonal reflections on the lens.

Fracture occupies 123,204 bytes in the complete cartridge. The camera uses 47,462 bytes of the shared arena, including 40,960 for the address bank. During the handoff the outgoing sprite and scroll tables sit above it. The shutter itself updates 150 patterns, or 4,800 bytes, per frame.

## Verification

Run these commands from the repository root.

```powershell
python demo/build.py --pair optics --sound --out out/undertow-fracture
python demo/fracture/check.py out/undertow-fracture
python demo/fracture/check.py out/undertow-fracture --pal
python demo/fracture/check.py out/undertow-fracture --core picodrive
python demo/fracture/check.py out/undertow-fracture --core picodrive --pal
python demo/fracture/check.py out/undertow-fracture --core blastem
python demo/fracture/check.py out/undertow-fracture --core blastem --pal
python demo/fracture/check.py out/undertow-fracture --play sweep
python demo/fracture/check.py out/undertow-fracture --core picodrive --pal --play up
```

[check.py](check.py) projects the cylinder directly and compares each available live pattern buffer. It reads presented VRAM on PicoDrive and completed work RAM on Genesis Plus GX and BlastEm. It checks all 224 horizontal offsets on both planes, including the fractional field. On the cores that present a completed work buffer, it also compares every vertical column. The test checks the hardware sprite links, widths per line and every colour boundary of the final eye. Use `--play hold`, `--play up`, `--play down` or `--play sweep` to exercise the controller.

On PicoDrive, [relay_check.py](relay_check.py) also compares each visible shard with its actual tile data before relocation. It validates both complete name tables and their pattern contents throughout the handoff. The paired test checked 819 visible shard instances over 48 NTSC fields and 671 over 39 PAL fields. Six carried over in each case.

The [edge test](check_rim.py) uses the **complete** show and the same boot firmware as [the model tests](../check_models.py). It jumps to Optics with the controller and plays through the transition and shutter six times. The runs cover an untouched pad, high, low and middle notes, pitch sweeps and the looper. A three-button pad on a Model 1 VA3 profile and a six-button pad on a Model 3 VA2 profile must produce identical pixel sequences for the same performance. The six performances must also produce six different shutters.

```powershell
python -B demo/fracture/check_rim.py out/undertow
python -B demo/fracture/check_rim.py out/undertow --pal
```

The aperture tests also work with `--only fracture` and with `--cold` on the pair. Under live control the continuous pair submitted the shutter by line 212 on NTSC and 161 on PAL. Its peak transfer was 6,048 bytes. The busiest lines used at most six sprites and 184 sprite pixels. A Genesis Plus GX capture counted 93 native colours in motion and 24 in the final eye. These measurements come from emulators. Hardware verification remains open.
