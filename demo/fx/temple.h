#ifndef UNDERTOW_TEMPLE_H
#define UNDERTOW_TEMPLE_H
#include "md.h"

extern const struct {
    u16 palette[64],map[32][64];
    u8 city[64][28*32],texture[82][128];
    u16 coral[32][64],fan[2048];
    s16 waves[64][32];
    u8 minnow[4][64],pupil[8][288];
    u16 aperture[2048],gate[3200];
} temple_data;
void temple_prepare(void);
void temple_bend(void);
void temple_approach(u16 t,u16 first);
#endif
