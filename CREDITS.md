# Undertow credits

OpenAI **Codex**, primarily running **Astra 6.3**, created the original engine, graphics effects, music, sound driver, build tools and tests.

Anthropic's **Claude Opus 5.6** made later improvements. It reworked Trench, Current and the Medusa close-up, made the manta move more smoothly, repaired details in Reactor and Coda, and made the brighter default mix.

OpenAI image generation supplied the illustrations for Horizon, Flight, Siren and Temple, including the koi. The [tile converter](demo/tools/art.py) fits the artwork to the Mega Drive palette and reuses mirrored patterns. The [fish renderer](demo/fx/swim.s) bends the converted sprite over 20 joints.

## Underwater film

Medusa uses three excerpts from NOAA expeditions. The cartridge plays its own score over the footage. The [encoder](demo/tools/film.py) lists the input file digests, start times and frame counts.

1. NOAA Ocean Exploration, *2019 Southeastern U.S. Deep-sea Exploration*. [Dive 7 jellyfish](https://oceanexplorer.noaa.gov/multimedia/okeanos-explorations-ex1907-dailyupdates-nov7-media-dive07-jellyfish/)
2. NOAA Office of Ocean Exploration and Research, *Exploring Deep-sea Habitats off Puerto Rico and the U.S. Virgin Islands* (2018). [Dive 8, Psychedelic Medusa](https://commons.wikimedia.org/wiki/File:Okeanos_Explorer_PR_and_USVI_Dive_8-_Psychedelic_Medusa-NOAA-1280x720.webm)
3. NOAA Office of Ocean Exploration and Research, *2016 Deepwater Exploration of the Marianas*. [Jellyfish](https://commons.wikimedia.org/wiki/File:Jellyfish-_2016_Deepwater_Exploration_of_the_Marianas.webm)

## Tools and technical references

- SGDK supplied the 68000 GCC toolchain. Python, NumPy and Pillow generate the cartridge tables and graphics. Some offline converters also use SciPy and OpenCV.
- Genesis Plus GX, PicoDrive and BlastEm provided emulated hardware for testing through libretro. The chapter index and glass example use Genesis Plus GX captures.
- [Sebastian Macke’s Voxel Space](https://github.com/s-macke/VoxelSpace) and [Sik’s Voxelscape](https://www.arkagis.com/voxel/) informed the terrain renderer. [Inside Undertow](demo/TECHNIQUE.md) links the timing and display references alongside the techniques that use them.
