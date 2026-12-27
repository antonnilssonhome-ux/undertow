#ifndef UNDERTOW_INLET_H
#define UNDERTOW_INLET_H

#include "md.h"

/* The ray, the two temporary name tables and the live flight line
   buffers have independent ranges during the last seven fields. */
#define INLET_BASE   34816
#define HARBOR_BASE  45056
#define INLET_LIGHTS 594

void inlet_init(void);
void inlet_build(u16 t);
void inlet_open(u16 t,s16 v[][2],s16 h[][2],s16 pan,const s16 *ripples,u16 radius);
void inlet_leave(u16 t);
void geometry_prefetch(u16 step);

#endif
