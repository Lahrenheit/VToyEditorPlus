/* Lightning that falls on the map: a copy of a mode DLL with a storm (section ".vtoyl", vtoy/lightning.py).  Offsets are of the
   game's own classes, read from its DLLs. */
typedef unsigned int u32; typedef unsigned short u16; typedef unsigned char u8;
enum { I_SERVER, I_CLIENT, I_MAINCH, I_MAIN,              /* Script.dll: addresses of CGame's variables */
       I_OBJ, I_GETPOS, I_HEIGHT, I_REMOVE, I_PACK, I_SPRITE, I_LOADSND, I_FREESND, I_PLAY3D,       /* vtKernel */
       I_NEW, I_DELETE,                                    /* MSVCRT */
       I_TICK, I_ENTER, I_LEAVE,                           /* kernel32 */
       I_SENDBALL,                                         /* mp_Servidor.dll */
       I_FOPEN, I_FPRINTF, I_FCLOSE,                       /* MSVCRT: the notes (only a copy made to look for a fault writes them) */
       I_SETPOS, I_HMHIT, I_BUMP, I_FPS, I_SNDPOS, I_SNDVOL, I_STOP, I_PLAYING,      /* vtKernel: the tornado's */
       I_SENDFALL, I_ADDSEND, I_FALLMSG,                   /* mp_Cliente.dll, mp_Servidor.dll, mp_Oponente.dll */
       I_N };
#define BOLTS 8                                            /* the ones seen at the same time (their marks) */
#define WAITING 4
#define GRID 5                                             /* the mark: GRID x GRID points on the floor */
#define VT 23                                              /* a sprite's functions */
typedef struct { u32 t0, seed; float p[3], h[GRID * GRID]; u8 on, said[2], told; } Bolt;
/* a tornado's strength (cm, cm/s, ms; vtoy/lightning.py, LEVELS) */
typedef struct {
    float core, reach;     /* he is lifted, he is drawn to it */
    float ring, turn, rise, lift;              /* the circle he goes round in, how fast, how fast he goes up, how high */
    float out, up, soft;   /* thrown: outwards, upwards; of the height of his fall, what does not hurt (over the game's own 3.7 m) */
    float pull, wide, tall, speed, roam;       /* towards it on the floor; the funnel; how fast it goes, how far round */
    float dark, near_, far_;                   /* how much of the picture's colour; its sound: whole up to, heard up to */
    u32 hold;
} Level;
#define LOOKS 5
#define LEVELS 6                                           /* F1 .. F5, and the giant one */
#define MANY 3                                             /* tornados at the same time */
typedef struct { u32 on, t0, seed; int lv, look; float a[3], p[3], v[2], y; u32 at; int path; u32 grew, gone, into; } Twister;      /* a: where it was born, p: now, v: it goes;
                    path: the strength it was born with (its way is that one's); grew: when it took another one in (0: no); gone: when it was taken in, into: by which one + 1 */
typedef struct { u32 st, since, alive, rest, told, by, sent; float p[3], v[3], ux, uz, rad, high, low, top; } Fly;      /* a bot in a tornado (the server's).  st: 1 he goes round, 2 thrown, 3 on the floor */
typedef struct {
    int imp[I_N];          /* IAT slots - section (0: none) */
    int run, dtor;         /* the scene's own Run and end - section */
    u32 every0, every1, warn, mark, near;      /* ms between bolts (from, to), of warning, that the mark stays; how many of 100 fall near somebody */
    float kill, hurt, most; u32 harm;          /* cm: he dies, he is hurt (``most`` of life next to him, less farther); 0: it hurts nobody */
    u32 first;             /* ms to the first one */
    float starts;          /* cm: none falls nearer than this to where players come back (0: anywhere) */
    u32 quiet;             /* 1: no sparks on the spot, only the sound says that it comes */
    int tex, snd_name[2], snd_file[4], spr_name, what, fallen,     /* texts - section */
        spare_name, log, log_how, log_line;    /* a picture of the game, for a demo.vpk without ours; the notes' file (0: none), "a", its line */
    u32 tw_on, tw_every0, tw_every1, tw_first, tw_last, tw_fall, tw_more[2], tw_giant, tw_merge, tw_siren;       /* the tornado: which strengths (bits; 0: none), ms between two, to the first, that it lasts; the fall hurts; of 100 times, how many two are born together, and three; and how many one is a giant, and two that are together meet and become a stronger one; ms of siren before (0: none) */
    u32 tw_looks, tint[LOOKS];                 /* which pictures (bits), their colours */
    int tw_tex[LOOKS], tw_snd[LEVELS], tw_file[LEVELS][2], sr_name, sr_file[2];           /* texts - section (0: that one is not used) */
    Level lv[LEVELS];
    /* from here on, what it keeps while it is played */
    u32 rnd, next, tries; u8 begun, looked, pad2[2];
    struct { u32 at; float p[3]; } wait[WAITING];
    Bolt s[BOLTS];
    int spr, snd[2];
    u32 svt[VT];           /* the sprite's table of functions, with our drawing */
    u32 *cold, cvt[8]; u8* cl; u32 crun;       /* the client's, with our reading of the server's message */
    void* verts; u16* idx; int nv;             /* what is drawn (its own memory) */
    u32 drawn, looks, beat; u8 plain, tw_plain[LOOKS], pad3[2];  /* plain: drawn with the game's picture */
    Twister tw[MANY], sent[MANY]; u32 tw_next, tw_tries, tw_left, tw_born, tw_heard[MANY]; int tw_sprite[LOOKS], tw_sound[MANY][LEVELS]; int tw_want; u32 pair[2], tw_meet; u8 told_at[MANY], warned; int sr_snd; u32 sr_at; Level nw[MANY]; u32 flew; u32 tvt[VT];
    u8 held, by, pad4[2]; u32 since, told, alive, rest; float ux, uz, rad, high, low, top;      /* this PC's player in it: 0 no, 1 going round, 2 thrown; by: which one */
} P;
#define PARAMS 0x9000
#define BOTS 0xB000                                        /* Fly[32], one for each number of player */
