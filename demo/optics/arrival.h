/* The seven lights in Bloom arrive as one silver and two coloured
   mirrors. Share work[] only until the last Bloom picture has gone. */
_Static_assert(__builtin_offsetof(Sea,orb)+sizeof(SEA.orb)<=40960,"arrival overlap");
_Static_assert(OPT_NTILES==714,"arrival skyline bank");
_Static_assert(sizeof(SEA.moon)==31*512+256 && sizeof(SEA.orb[0])==5*512+176,
               "arrival atlas schedule");
_Static_assert(sizeof(SEA.glass.texture)==24*512 && sizeof(optic_stars)==2048,
               "arrival sprite schedule");

extern void optic_piece(const u8 *source,u8 *dest,u16 index);
extern void optic_copy512(u8 *target,const u8 *source);
static u16 optic_joined;

static void starting_cast(u16 which,u16 ring,u16 restore)
{
    Pose p;
    Cast c;
    orbit(&p,0,0);
    if(which<2) {
#ifdef OPT_CHECK_RAYS
        const u8 *ink=which?check_cold+sizeof optic_nested2:check_hot+sizeof optic_nested1;
#else
        const u8 *ink=which?optic_metal2:optic_metal1;
#endif
        aim_moon(&c,p.s+which,p.roll,ink);
        if(restore) {
            optic_clear_moon(&c);
            return;
        }
        c.centre+=ring*MOON_COLS;
        c.delta+=ring*(MOON_STRIDE/2);
        c.axis-=ring*MOON_STEP;
    } else {
        aim_orb(&c,p.s+(which-2),which-2);
        if(restore) {
            optic_clear_orb(&c);
            return;
        }
        c.centre+=ring*ORB_COLS;
        c.delta+=ring*(ORB_STRIDE/2);
        c.axis-=ring*ORB_STEP;
    }
    if(ring>c.count) return;
    c.count-=ring;
    if(c.count>4) c.count=4;
    if(which<2) optic_cast_moon(&c);
    else optic_cast_orb(&c);
}

void optics_prepare(u16 step)
{
    /* One small job per hardware refresh. These are the same atlas,
       two reflection tests and sprite gathers used during the flight. */
    if(step<32) {
        u16 offset=step*512;
        if(step==31) memcpy(SEA.moon+offset,optic_sky0+offset,256);
        else optic_copy512(SEA.moon+offset,optic_sky0+offset);
    } else if(step<44) {
        u16 side=step>=38;
        u16 offset=(step-(side?38:32))*512;
        const u8 *src=(side?optic_sky2:optic_sky1)+offset;
        if(offset==2560) memcpy(SEA.orb[side]+offset,src,176);
        else optic_copy512(SEA.orb[side]+offset,src);
    } else if(step<68) {
        memset(SEA.glass.texture+(step-44)*512,0,512);
    } else if(step<84) {
        starting_cast((step-68)>>2,(step&3)*5,0);
    } else if(step<108) {
        u16 part=step-84;
        const u8 *src=part<16?SEA.moon+2*MOON_COLS:SEA.orb[part>=20]+2*ORB_COLS;
        optic_piece(src,SEA.glass.texture+part*512,part>=20?part-4:part);
    } else starting_cast(step-108,0,1);
}

void optics_stage(u16 step)
{
    if(step<12) {
        u16 offset=(step-1)*2048;
        vram(769*32+offset,optic_tiles+offset,step==11?42*32:2048);
    } else if(step<14) {
        u16 offset=(step-12)*1792;
        vram(PLANE_B+offset,optic_back+offset/2,1792);
    } else {
        u16 offset=(step-14)*2048;
        vram(32+offset,SEA.glass.texture+offset,2048);
    }
}

void optics_join(void)
{
    static const u16 flat[2]={0,0};
    optic_joined=1;
    period=3;
    SEA.glass.marker=0;
    SEA.prepared=65535;
    SEA.page=0;
    SEA.turn=0;
    vsram(0,flat,4);
    vram(PLANE_A+4*128,optic_front+4*64,24*128);
    vram(0xf800,optic_stars,1536);
    reg(16,1);
    reg(5,0x78);
    reg(13,0x3d);
    reg(12,0x81);
}

static void open_glass(void)
{
    Pose p;
    orbit(&p,0,0);
    display(SEA.picture+2,&p,0,0);
    refract(SEA.picture,1);
    SEA.prepared=1;
#ifdef OPT_CHECK_RAYS
    memset(SEA.previous,0,sizeof SEA.previous);
    for(u16 i=0;i<2;i++)
        memcpy(SEA.picture[i].sat,SEA.picture[2].sat,sizeof SEA.picture[i].sat);
    optic_check_buffer=SEA.glass.texture;
    optic_check_pose=p;
    optic_check_picture=SEA.picture;
    optic_check_time=0;
#endif
}
