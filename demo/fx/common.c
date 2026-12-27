#include "fx.h"

void tint(u16 *out, const u16 *in, u16 count, s16 level)
{
    if (level > 16) {
        level -= 16;
        while (count--) *out++ = wash(*in++,level);
    } else {
        while (count--) *out++ = dim(*in++,level);
    }
}

/* Dark motes through luminous star points. The last three patterns are
   bubble lenses. Palette 3 indices E and F are light operators in S/H. */
const u32 lights[10][8] = {
    {0,0,0,0x00030000,0,0,0,0},
    {0,0,0,0x00060000,0,0,0,0},
    {0,0,0,0x000b0000,0,0,0,0},
    {0,0,0x00030000,0x003e3000,0x00030000,0,0,0},
    {0,0x00030000,0x000a0000,0x03afa300,0x000a0000,0x00030000,0,0},
    {0x00040000,0x00080000,0x006e6000,0x48efe840,0x006e6000,0x00080000,0x00040000,0},
    {0,0,0x00096000,0x00b00700,0x00600900,0x00066000,0,0},
    {0,0x00086000,0x00c90060,0x0b000060,0x06000090,0x00600900,0x00078000,0},
    {0x00067000,0x00da0060,0x0ea00006,0x06000006,0x06000007,0x0600000a,0x00600a00,0x00067000},
    {0x000ee000,0x0ee00ef0,0xee0000f,0x0e00000e,0x0f00000e,0x0f0000e0,0x00feee00,0}
};
void lights_load(u16 base) { vram(base<<5,lights,sizeof lights); }

void paint(const Plate *p, u16 plane)
{
    vram(p->base<<5,p->tiles,p->bytes);
    vram(plane,p->map,sizeof p->map);
}
