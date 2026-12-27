# Undertow score

The default mix is called blend. It keeps the arrangement of Mix B and adds treble. Hi-hats and cymbals take their noise clock from the muted third PSG tone, which runs up to four times faster than the fixed rate. The bell, pad and lead patches have brighter overtones, at half strength in the busiest scenes. Quiet scenes gain a few high square-wave notes. Hats fall back to the fixed noise rate wherever the third tone is already playing.

In Mix B the FM melody uses gentler modulation, a quieter PSG echo and selective octave doubling. Maelstrom pairs a descending keyboard figure with an octave sweep in a lower register. The score events still drive the visual accents. Use `--mix original`, `--mix A` or `--mix B` when building to audition the earlier arrangements. `--mix air` has only the bright hats, and `--mix sparkle` only the bright bells.

The opening call rises from C sharp to F sharp and falls back through E. It first appears at half speed, returns over the manta flight and climbs a whole tone on the way out. After the A major daylight section the final F sharp chord has a major third. The loop answers it in the minor.

The score spans 128 bars of 4/4. One sixteenth is six ticks, one beat is 24, and one bar is 96. At 60 Hz that gives 150 BPM. At the measured NTSC rate of 59.922743 Hz the full 12,288 ticks take about 205.06 seconds. Every fifth PAL display frame advances by two ticks. The driver sends both packets in order.

## Cue sheet

Bar and tick counts start at zero. The first three numeric columns are absolute. Offsets in the last column are local ticks counted from the scene's entrance. Times are approximate seconds from the first note on NTSC.

| Scene | Bar | Tick | Seconds | Musical cues |
|---|---:|---:|---:|---|
| Horizon | 0 | 0 | 0.00 | First strike at 0. Echo after 18. Bass swells at 0 and 192. The foot comes in at 384. Fill from 672. |
| Flight | 8 | 768 | 12.82 | Splash at 0. Broken kick, backbeat on 24 and 72 of most bars. The second call enters at 384. Fill at 732. |
| Geometry | 16 | 1536 | 25.63 | Full theme at 0. Doubling at 384. At 768 the rhythm goes half-time and the backbeat moves to 48 of each bar. |
| Maelstrom | 28 | 2688 | 44.86 | Four falling spirals at 0, 96, 192 and 288. Drum spacing shrinks from 24 to 16, 8 and 4 ticks. Last kick at 344. |
| Medusa | 32 | 3072 | 51.27 | A moving chord opens one harmonic at a time. Echoes trail the melody by 18 ticks. A two-hit heartbeat comes in at 384. |
| Bloom | 40 | 3840 | 64.08 | Eight-tick triplets with a slow answer. At 384 the inner pulse tightens to six ticks. Final roll from 732. |
| Optics | 48 | 4608 | 76.90 | Right answers left at an 18-tick offset. At 384 the parts swap sides and the offset halves. Interleaved sixteenths at 768. Six percussion hits start at 1104. |
| Fracture | 60 | 5760 | 96.12 | Live retriggers every 12, 6, 4 and 3 ticks in successive bars. Both drum lanes cut at 364. |
| Siren | 64 | 6144 | 102.53 | Four moving partials over a quiet stereo chord. Percussion returns at 384 with a double heartbeat and a soft backbeat. |
| Trench | 72 | 6912 | 115.35 | Stabs on 0, 18, 36, 48, 66 and 84 of each bar. Strong landings at 0 and 384. Falling noise sweep at 732. |
| Temple | 80 | 7680 | 128.17 | Inharmonic gong every 192 ticks. A second bell every 36 ticks moves across the bar lines. Drums arrive at 384. |
| Current | 88 | 8448 | 140.98 | A four-octave Shepard glissando rises faster and faster. The roll moves from 24 to 12, 6 and 3 ticks between hits. Cut at 738. One isolated ping at 744. |
| Reactor | 96 | 9216 | 153.80 | Impact at 0. Two chord notes, a pitched drum transient and a sub share one FM channel. The solo changes register and instrument every 192 ticks. |
| Ascent | 104 | 9984 | 166.61 | The theme jumps up a whole tone. The upper octave comes forward at 384. Sweep into daylight at 714. |
| Daybreak | 112 | 10752 | 179.43 | Resolution to A major. Splashes at 0, 384 and 576. Last kick at 672, then open space. |
| Coda | 120 | 11520 | 192.25 | The slow opening motif returns. The major chord at 576 rings under the last high note at 672. Fade into the first bar. |

`music_pulse[tick]` stores two envelopes from the score. The top four bits follow the foot, bass notes and swells. The bottom four follow the snare, cymbals and melodic accents. Both peak at 15. The values come from the time and strength of each event, so an effect can anticipate the exact frame it will present even when its own drawing takes several ticks.

## Play along

Tap **B** for a short note or hold it for a countermelody. While holding B, move **Up** or **Down** to jump to the higher or lower part. Try holding a note through the last drum roll in Fracture. It rings out alone for an instant before the choir enters.

To keep a rhythm going, play for two bars, then hold **Up** and tap **Start**. The last two bars repeat. Add notes with **B** as the phrase comes round. Hold **Down** and tap **Start** to clear it. The loop records your fingering, so the notes follow every chord change and the key change on the ascent.

* [lead.py](lead.py) scores three parts in eighth notes. The controller can attack any of them on any field. Each starts with a quick pitch scoop, settles into vibrato and answers an octave away. Above G sharp 5 the answer drops an octave. Letting go leaves a short delayed reflection.
* [lead.s](lead.s) borrows the second PSG tone from the score's echo. It writes one divider and one level at the end of each active sound interrupt. The FM parts, DAC and percussion clock keep running. With no input the original score owns all three PSG tones.
* The score only sends changed registers. Restoring a volume alone could uncover the wrong pitch on the next note. The compiler indexes the exact divider and level reached after every score tick, grouping eight ticks at a time and sharing identical groups. After the 16-field release the live part restores both, even if the original echo is midway through a note.

## Sound engine

* The five melodic YM2612 channels use original patches. Channel 3 can switch between ordinary FM and four independently pitched operators. The latter play staggered chords, a vowel-like solo, a gong with sliding overtones, an octave spiral and a live percussion layer. A four-note cartridge probe on both Genesis Plus GX and PicoDrive verified the frequency register order for key bits 4 through 7 as `A9 AA A8 A2`, writing the corresponding high registers first.
* The DAC on channel 6 mixes two signed sample streams with saturation. The kick, snare, knock and rim are synthesized by [synth.py](synth.py) and take 6,628 bytes together. Softer hits start near zero crossings on the same decays. No song audio or external recording is stored.
* [tide.s80](tide.s80) runs entirely in the Z80's local RAM. Its 264-clock paths give a nominal 13.56 kHz sample clock before brief bus holds. It services one FM register or drum trigger per sample and restores the DAC address before the next write. The Z80 never accesses the main CPU's memory, cartridge, controller ports or VDP. This keeps the sample player running through graphics transfers.
* [music.c](music.c) writes to alternating packet buffers, then publishes one byte to the Z80. It plays the three PSG tones and noise directly. Some sounds use a muted third oscillator to sweep the noise rate. Chapter jumps on the four-bar grid load a compact register snapshot and retrigger the held notes.
* [compose.py](compose.py) contains the arrangement. [patches.py](patches.py) holds the FM instruments. The compiler emits changed registers and trigger times. Most ticks need one count byte. A longer packet adds a second count byte.

## Rebuild or listen

Run these commands from the repository root. They build a music audition cartridge, audit the resulting machine code and score, capture stereo output from the emulator and check the 224-byte kernel against SGDK’s assembler at `toolchain/SGDK/bin/sjasm.exe`. Ordinary builds take the verified bytes from [tide.hex](tide.hex).

```powershell
python demo/build.py --only music --out out/undertow-music
python demo/music/check.py out/undertow-music
python demo/capture.py out/undertow-music --frames 12288 --wav
python demo/music/compose.py --out out/undertow-music --verify-z80
```

This short NTSC performance answers the opening melody, latches the first two bars, adds two accents and clears the loop at bar six. In the capture log, `buttons` shows the pad and `lead_input` shows what the instrument played.

```powershell
$phrase = '12-20=B+Down,30-40=B,48-61=B+Up,68-72=B,90-103=B+Down,114-125=B,132-141=B+Up,158-177=B,192=Up+Start,267-278=B+Up,324-335=B+Down,576=Down+Start'
python demo/capture.py out/undertow-music --frames 672 --wav --pad $phrase --watch lead_input,riff_on --dest out/undertow-music/duet
```

For isolated listening, `--solo` selects individual voices. Digits 1 through 5 choose the FM channels, `abc` the PSG tones, `n` the noise and `d` both sample lanes. Include `c` when listening to swept noise. This example keeps the bass, the split FM part, drums and noise.

```powershell
python demo/music/compose.py --out out/undertow-rhythm --solo 13dcn
python demo/build.py --only music --out out/undertow-rhythm --skip-gen
python demo/capture.py out/undertow-rhythm --skip 9216 --frames 768 --wav
```

## Playback checks

[check.py](check.py) reads the cartridge and symbol map without importing the composer. It follows both outcomes of each conditional jump in the Z80 loop. All 40 paths take 264 T-states. The DAC write ends at 123. A normal FM pair writes the register at 184 and the value at 214, then restores the DAC address at 254.

The same check walks the entire score and compares each of 32 chapter restores to the register state reached by continuous playback. Seeks start on the four-bar grid. They retrigger held notes and stop any previous drum tails.

It also checks all 12,288 echo restores and the pitch order of all 1,024 three-part voicings. [check_live.py](check_live.py) reads all eight PSG registers from PicoDrive on every field. It works with the music audition build or the full show starting at Horizon. The full test continues one bar past the loop. Where the core yields partway through a long sound interrupt, the captured registers must match an exact prefix of that field's ordered writes.

```powershell
python demo/music/check_live.py out/undertow-music --idle
python demo/music/check_live.py out/undertow-music
python demo/music/check_live.py out/undertow-music --loop
python demo/music/check_live.py out/undertow-music --loop --pal
```

### Following the FM messages through the console

The [FM test](check_fm.py) reads the complete cartridge and uses the pinned BlastEm core. It finds the running Z80 code by its first 512 bytes and the two YM2612 register banks by the notes of the opening chord. On every refresh it compares the code, mailbox, drum bank and current contents of both packet pages with the data expected from the score. It then compares each FM register used so far with the final value for that field. This checks the state that reached the chip, including mode and pitch changes. It samples the result after the packet, so it cannot resolve the timing of individual writes within a packet.

```powershell
python -B demo/music/check_fm.py out/undertow --json out/undertow/checks/fm60.json
python -B demo/music/check_fm.py out/undertow --pal --json out/undertow/checks/fm50.json
```

In the complete show plus the first returning bar, both runs sent 66,857 FM register writes and 737 drum commands. The PAL run combined two score ticks on 2,062 refreshes. There were 10,189 nonempty packets on NTSC and 8,502 on PAL. The test followed 149 distinct registers and made 3,347,872 comparisons across the two runs, all matching.

### Mixer timing

The two packet pages share a one-byte mailbox. The Z80 must consume one packet before the 68000 publishes the next. At nominal clocks, allowing two sample periods for handoff, the longest ordinary packet leaves 7.54 ms of slack on NTSC. The longest PAL pair leaves 10.82 ms. A chapter restore has 160 writes at most and leaves 4.74 ms on NTSC. These are calculated margins for bus holds and interrupt jitter. Any new owner of the Z80 bus would share that allowance. The kernel uses no stack and keeps interrupts disabled. Only 28 bytes of Z80 RAM are unallocated.
