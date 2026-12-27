#ifndef UNDERTOW_FRACTURE_RIM_H
#define UNDERTOW_FRACTURE_RIM_H

/* With horizontal scroll between cells the VDP may take the partial
   left column from the last pair of offsets or from the first. Bend
   the outer two columns as a single piece of glass. Their common
   height is the midpoint of the two ends of the moving rear plane.
   The bitwise AND of the last pair also gives this same height. */
static inline void join_rim(s16 *columns)
{
    s16 edge = (columns[1] + columns[39]) >> 1;
    columns[0] = columns[1] = columns[38] = columns[39] = edge;
}

#endif
