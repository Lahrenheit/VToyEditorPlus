/* Congelados (Freeze Tag): a copy of mp_deathMatchTeam.dll (section ".vtoyf", vtoy/freezetag.py).  Offsets are of the
   game's own classes (Servidor, COnLinePlayer, Main, Cliente), read from its DLLs.  Team 0 is the RED one, 1 the yellow. */
typedef unsigned int u32; typedef unsigned char u8;
enum { I_SERVER, I_CLIENT, I_MAINCH, I_MAIN, I_CAMERA,            /* Script.dll: addresses of CGame's variables */
       I_STARTANIM, I_THIRD,                                     /* Script.dll: CAnimation::StartAnimation(actor, anim, 0), Camera::SetThirdPerson */
       I_OBJ, I_GETPOS, I_SETPOS, I_SETVIS, I_SETCOL, I_SETHULL, I_SETSHADOW, I_ADDACTOR, I_REMOVE, I_PACK,     /* vtKernel */
       I_SETTIME, I_LOADSND, I_FREESND, I_PLAY, I_PLAY3D, I_LABELCOL, I_LABELTEXT, I_LABELVIS, I_SPRITEVIS, I_NEWOBJ, I_DELOBJ, I_TIME,
       I_TICK, I_ENTER, I_LEAVE,                                 /* kernel32 */
       I_RESPAWN, I_RESTARTALL, I_UPDPLAYERS, I_SENDHIT, I_SENDDEAD, I_MATCHINFO,      /* mp_Servidor.dll */
       I_BIGMSG, I_N };                                          /* mp_Cliente.dll */
/* the words (empty: not said).  In them 1 .. 5 are the game's own colours; 0x11 .. 0x14, what goes there:
   M_THAWING: the seconds left; M_COUNT: red ones in the ice, of, yellow ones, of; M_ROUNDS: red's, yellow's; M_RESCUE: who, whom */
enum { M_FROZEN, M_THAWED, M_THAWING, M_RED, M_YELLOW, M_DRAW, M_COUNT, M_ROUNDS, M_RESCUE, M_LAST, M_LASTRED, M_LASTYELLOW,
       M_TIMERED, M_TIMEYELLOW, M_TIMEDRAW, M_N };
enum { B_TITLE, B_RED, B_YELLOW, B_POINTS, B_DEATHS, B_N };       /* the table of points: its title, the teams' lines, two headings */
#define SLOTS 33                                                  /* 0..31: the other players by their number, 32: this PC's own */
#define VT 40
typedef struct {
    u8 seen, frozen, falls, soft;                                 /* soft: not dead - 1 of life, held in the ice */
    u32 t0, thaw, born; int pos[3]; int ice[4];                   /* ice: by team, whole / cracked */
    u8 shown, posed, solid, bone; int by;  /* solid: 1 players, 2 shots */
                            /* by: who froze him + 1 (the server says so to all) */
    u8 mate, secs, again, pad; u32 who, creak;             /* mate: who is freeing him + 1; secs: the seconds said; again: a hit to send
                                                              (he left frozen and is back); who: his name; creak: the ice's last sound */
} Slot;
typedef struct {
    int imp[I_N];          /* IAT slots - section (0: none) */
    int run;               /* the scene's own Run - section */
    int dtor;              /* the scene's own end (deleting destructor) - section */
    int hit;               /* Servidor::SendHit, the server's own (an address, while ours is in its table) */
    u32 thaw_ms, auto_ms, radius, height, win_ms, always, unused1, no_death, rounds;
    u32 clock_ms, together, creak_ms, name_col, size;    /* a round's time (0: none); two mates: half the time; ...; the letters' size */
    int msg[M_N];          /* texts - section */
    int board[B_N];
    int clock_name[2];     /* ContadorTiempo, mp_ContadorTiempo.dll */
    int ice_tex[4];        /* TEXS\...tex of each - section */
    int ice_name[4];       /* nfos\...\hielo_rojo.NFO, _rojo_roto, _amarillo, _amarillo_roto - section */
    int snd_name[3];       /* wavs/x.wav of freezing, of breaking the ice, of the ice that creaks */
    int snd_file[6];       /* the files they are: hqwavs, lqwavs of each */
    u32 last, over, tover;                /* over: 0 playing, 1 a team is frozen, 2 restarted */
    int say; u32 say_at, say_till, loud; u8 fresh, sndtry, told, winsnd;      /* the words on the screen (say: a text - section) */
    int snd[3], win_snd_id, cnt[2];
    int crun; u32 cvt[2]; u8* clk; u8 ticking, czero; u32 zero_at; int known[2]; u32 left[8]; int nleft;   /* the round's clock; who left frozen */
    int won[2], limit_was, time_was;      /* rounds won by each team; the match's own limits, while ours are there */
    u32* vt_old;
    u32 vt[VT + 1];        /* the server's table of functions, with our SendHit */
    char line[192];
    Slot s[SLOTS];
} P;
#define PARAMS 0x4000
