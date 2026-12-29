/* Congelados (Freeze Tag): a copy of mp_deathMatchTeam.dll (section ".vtoyf", vtoy/freezetag.py).  Offsets are of the
   game's own classes (Servidor, COnLinePlayer, Main, Cliente), read from its DLLs.  Team 0 is the RED one, 1 the yellow. */
typedef unsigned int u32; typedef unsigned char u8;
enum { I_SERVER, I_CLIENT, I_MAINCH, I_MAIN, I_CAMERA,            /* Script.dll: addresses of CGame's variables */
       I_STARTANIM,                                              /* Script.dll: CAnimation::StartAnimation(actor, anim, 0) */
       I_MOUSE, I_RLEFT, I_RRIGHT, I_RUP, I_RDOWN,               /* Script.dll: CMouse::mouse, CInputDevice's turns */
       I_THIRD,                                                  /* Camera::SetThirdPerson */
       I_OBJ, I_GETPOS, I_SETPOS, I_SETVIS, I_SETCOL, I_SETHULL, I_SETSHADOW, I_ADDACTOR, I_REMOVE, I_PACK,     /* vtKernel */
       I_SETTIME, I_LOADSND, I_FREESND, I_PLAY, I_PLAY3D, I_LABELCOL, I_LABELTEXT, I_LABELVIS, I_SPRITEVIS, I_NEWOBJ, I_DELOBJ, I_TIME,
       I_CAMPOS, I_LOOKAT, I_ROLL, I_FOV, I_LISTENER, I_WORLDHIT, I_HMHIT, I_PAUSED, I_BUMP,
       I_NEW, I_DELETE,                                          /* MSVCRT */
       I_TICK, I_ENTER, I_LEAVE, I_FILENAME, I_LOADDLL, I_FREEDLL,                                 /* kernel32 */
       I_RESPAWN, I_RESTARTALL, I_UPDPLAYERS, I_SENDHIT, I_SENDDEAD, I_MATCHINFO,      /* mp_Servidor.dll */
       I_BIGMSG, I_N };                                          /* mp_Cliente.dll */
/* the words (empty: not said).  In them 1 .. 5 are the game's own colours; 0x11 .. 0x14, what goes there:
   M_THAWING: the seconds left; M_COUNT: red ones in the ice, of, yellow ones, of; M_ROUNDS: red's, yellow's; M_RESCUE: who, whom; M_RESCUE2: who, who else, whom */
enum { M_FROZEN, M_THAWED, M_THAWING, M_RED, M_YELLOW, M_DRAW, M_COUNT, M_ROUNDS, M_RESCUE, M_LAST, M_LASTRED, M_LASTYELLOW,
       M_TIMERED, M_TIMEYELLOW, M_TIMEDRAW, M_SUDDEN, M_RESCUE2, M_N };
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
    u8 saver, ours, calm, fixed; int at[3]; u32 help; u8 helped, host, second, ghost;                    /* the server's: who freed him + 1 (until he stands); a mate froze him: no points for it.
                                                              at: where his ice is; calm: for how long he has not moved; fixed: it stays there;
                                                              help, host, helped: who was next to him when the ice broke (a bit each; host: 32), how many;
                                                              second: who is freeing him with his ``mate`` + 1; ghost: he stands inside somebody, and is not solid */
} Slot;
typedef struct {
    int imp[I_N];          /* IAT slots - section (0: none) */
    int run;               /* the scene's own Run - section */
    int dtor;              /* the scene's own end (deleting destructor) - section */
    int hit;               /* Servidor::SendHit, the server's own (an address, while ours is in its table) */
    u32 thaw_ms, auto_ms, radius, height, win_ms, always, rva, no_death, rounds;      /* rva: of this section (0: not told) */
    u32 clock_ms, together, creak_ms, name_col, size;    /* a round's time (0: none); two mates: half the time; ...; the letters' size */
    u32 orbit; int pts, round_pts, save_pts;             /* the camera of who is frozen; points for the player who freezes, for each one of the team that wins; for who frees a mate */
    u32 hold_ms, sudden_ms, shielded; int both_pts;      /* nobody next to him: how long a whole thaw takes to be lost (0: at once); the end of a round with nobody freed;
                                                            shielded: 1, who has just come back frees others while nobody can hurt him;
                                                            both_pts: when two or more free him, for each one of them (save_pts 0: none) */
    int msg[M_N];          /* texts - section */
    int board[B_N];
    int clock_name[2];     /* ContadorTiempo, mp_ContadorTiempo.dll */
    int ice_tex[4];        /* TEXS\...tex of each - section */
    int ice_name[4];       /* nfos\...\hielo_rojo.NFO, _rojo_roto, _amarillo, _amarillo_roto - section */
    int snd_name[3];       /* wavs/x.wav of freezing, of breaking the ice, of the ice that creaks */
    int snd_file[6];       /* the files they are: hqwavs, lqwavs of each */
    u32 last, over, tover;                /* over: 0 playing, 1 a team is frozen, 2 restarted */
    int say; u32 say_at, say_till, loud; u8 fresh, sndtry, told, winsnd, sudden, pad4[3];      /* the words on the screen (say: a text - section) */
    int snd[3], win_snd_id, cnt[2];
    int crun; u32 cvt[2]; u8* clk; u8 ticking, czero; u32 zero_at; int known[2]; u32 left[8]; int nleft;   /* the round's clock; who left frozen */
    int won[2], limit_was, time_was;      /* rounds won by each team; the match's own limits, while ours are there */
    int camrun; u32 mvt[2]; u32* cam_old; u8 *cam, *scene; float yaw, tilt; int turning;      /* the camera, with our end of its Run */
    u32* vt_old; u32 dead;  /* its SendDead: the game's, or of who took its place in the table before (BOTS.DLL), who calls the game's */
    u32 pack;              /* its CheckDistance (who takes a health pack, a weapon, ammunition), the same */
    u32 vt[VT + 1];        /* the server's table of functions, with our SendHit, SendDead and CheckDistance */
    char line[192];
    u8 *std, *stdll; u8 stdtry;                            /* mp_FreezeTag.dll and its window, for a map with its own copy */
    Slot s[SLOTS];
} P;
#define PARAMS 0x7000
/* What the bots (BOTS.DLL of TOL Revival) read, in the copy loaded as mp_FreezeTag.dll: the numbers of version 7 of this mode where
   they were in it, kept apart from ours so that ours can change.  +0x17c last, +0x180 over, +0x370 the slots, of 64 bytes. */
#define VIEW 0x4000
#define BOTS_AT 0x12000                                   /* where the section of mp_FreezeTag.dll is: BOTS.DLL has it written in */
#define VIEW_SLOT 64
_Static_assert(__builtin_offsetof(Slot,saver)==VIEW_SLOT,"the first 64 bytes of a slot are the bots'");
