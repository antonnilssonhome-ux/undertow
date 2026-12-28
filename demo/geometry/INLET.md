# Through the last gate

The last ring of [Flight](../fx/flight.c) opens onto the city in the next
scene. One scrolling plane still draws the metal. The other shows both
the harbor and the submerged city through a widening circular aperture.
The highway has already turned into a reflection, so the 68000 can
reuse its pattern memory. No extra pictures of the transition are stored.

## What happens during the approach

* From local tick 390, [inlet.c](inlet.c) builds two temporary maps in
  RAM, a few cells per field. The first reflects the harbor skyline.
  The second redirects city patterns whose normal addresses still hold
  the metal. Sixteen more go to the gaps behind the sprite and line
  tables. As the distant gates disappear, their sprite banks become
  available for the rest of the city. Both planes still fill the frame.
* At tick 741, the skyline and its reflection share one vertical offset.
  The ripples still shift the surface sideways on every line. The first
  view through the ring arrives at 744, one beat before the ray.
* [inlet_widen](../fx/stream.s) reads the half chord from the projection
  of the metal. Across the middle of the opening, the visible rim hides
  the seam between map cells. Near either pole the chord can change
  sharply over eight lines. Here the routine samples the strip at three
  points. If one pair of cell boundaries no longer fits, the interrupt
  selects a narrower second opening, or the original sky, on just those
  lines. The horizontal displacement can center that opening exactly.
  Only newly exposed cells are copied into the working map.
* At tick 760 the water fills the aperture. The next refresh retires the
  line interrupt. During the next four refreshes the 68000 prepares the
  first ray by transforming, gathering and shading the real mesh. The
  VDP restores the city's normal tile addresses in parallel. The first
  hull and its light rig arrive together on song tick 1,536.

The [Flight interrupt](../fx/stream.s) lives in RAM beside each page of
vertical offsets. The V counter supplies the row number. PC-relative
indexing supplies the table base without touching any address register
in the foreground program. VBlank changes the vector to the page whose
line scrolls it just transferred. Two pages keep drawing and display
independent. The same mechanism leaves enough time to keep the ring
projected at one update per physical refresh while the maps change.

## Checks

```powershell
python demo/build.py --pair flight --sound --out out/inlet
python demo/geometry/check_inlet.py out/inlet
python demo/check_sat.py out/inlet
python demo/check_sat.py out/inlet --pal
python demo/check_dma.py out/inlet --setup
python demo/check_dma.py out/inlet --setup --pal
```

[check_inlet.py](check_inlet.py) runs PicoDrive in both regions and
compares the planes with a reference that can access all three original
art banks at once. It checks the arc projection, the patterns, flip
bits and palette indices for every visible point, then verifies the
restored city map and pattern banks. The reference samples the submitted
scroll tables, so it checks their contents independently of horizontal
interrupt timing. Emulator captures check that timing separately, and
the show has also run on a real Japanese Model 1.
