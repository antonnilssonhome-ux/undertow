#ifndef UNDERTOW_SURFACE_H
#define UNDERTOW_SURFACE_H

/* The Ascent sea survives the map switch. Its six banks fit between
   the departing ray's patterns, both name tables, and the incoming
   scroll, sprites and projected strips. See ascent.surface(). */
static inline void surface_tiles(const u8 *water)
{
    vram(1192*32,water,88*32);
    vram(1392*32,water+88*32,16*32);
    vram(1456*32,water+104*32,16*32);
    vram(1488*32,water+120*32,16*32);
    vram(1648*32,water+136*32,16*32);
    vram(1777*32,water+152*32,15*32);
}

#endif
