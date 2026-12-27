#ifndef UNDERTOW_FRACTURE_BRIDGE_H
#define UNDERTOW_FRACTURE_BRIDGE_H

#include "optics/shards.h"

/* The camera builds its address bank in the old ray tracer's scratch.
   A single outgoing scroll table and SAT live above both the bank and
   the last texture. Only the small descriptor must coexist with all
   three pictures on the field when the cadence changes. */
#define FR_OUTGOING 48000
#define FR_RELAY    50944
#define FR_MARK     0x4c454e53UL
typedef struct {
    u32 tick, marker;
    OpticPiece glass[6];
    const u8 *texture;
    u16 page, phase, row, etch;
    u16 sky[16];
    s16 trough[40];
} Relay;
#define RELAY (*(Relay *)(work+FR_RELAY))
_Static_assert(FR_RELAY+sizeof(Relay)<=sizeof(work), "relay exceeds scratch");

void fracture_prime(u16 row);
void fracture_fall(u16 k, u16 *scroll, OpticPiece *pieces);
#endif
