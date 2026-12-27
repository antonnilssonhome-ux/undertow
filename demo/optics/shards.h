#ifndef UNDERTOW_SHARDS_H
#define UNDERTOW_SHARDS_H

#include "md.h"

typedef struct {
    u16 y, shape, pattern, x;
} OpticPiece;

/* The glass retains its last reflections across the cut. Native SAT
   coordinates include the 128-pixel bias. Retain the high byte of shape
   and provide new links. Add the pattern base to each pattern word. */
typedef struct {
    u8 texture[12288];
    u16 pal[64];
    OpticPiece sat[24];
    u32 tick, marker;
} OpticShards;

#define OPTIC_MARK 0x474c4153UL

/* For use at the start of the next chapter, before writing to work[].
   The one-use marker and age check reject chapter skips and stale data. */
static inline const OpticShards *optics_take_shards(void)
{
    OpticShards *s=(OpticShards *)work;
    if (s->marker!=OPTIC_MARK) return 0;
    s->marker=0;
    return vtimer-s->tick<32 ? s : 0;
}

#endif
