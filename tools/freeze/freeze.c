/* The rules of Congelados (Freeze Tag), every 0.1 s on every PC (and the server).  No constants in memory, no globals: the code runs
   wherever Windows puts the DLL (its section's start comes in ``b``). */
#include "freeze.h"
#define F(k) (*(void**)(b + p->imp[k]))
#define VAR(k) (*(u8**)F(k))
#define THIS __attribute__((thiscall))
#define CD __attribute__((cdecl))
#define STD __attribute__((stdcall))
typedef struct { const char* s; u32 n; } CStr;
#define ONE 0x3f800000                                    /* 1.0f: the life of who is held in the ice */
#define TWO 0x40000000                                    /* (sent as a whole number: under 2 is 1 on the other PCs) */
#define TEN 0x41200000
#define FULL 0x42c80000                                   /* 100.0f: what a respawn gives */
#define LIFE(o) (*(int*)((o) + 0x1b4))
#define ACT(o) (*(int*)((o) + 0xa0))
#define TEAM(o) (*(int*)((o) + 0x608))

static u32 len1(const char* s) { u32 n = 0; while (s[n]) n++; return n + 1; }

static u8* player(u8* b, P* p, int i) {                 /* the player object of a slot */
    char t[4]; CStr c; int k = 0;
    if (i == 32) return VAR(I_MAINCH);
    if (i >= 10) t[k++] = '0' + i / 10;
    t[k++] = '0' + i % 10; t[k] = 0;
    c.s = t; c.n = k + 1;
    return ((u8 * CD (*)(CStr*)) F(I_OBJ))(&c);
}

static int in_pack(u8* b, P* p, const char* name) {     /* is the file in demo.vpk? (the game ends without it;
                                                           the pack's names are in capitals) */
    char t[96]; int k = 0; u8 *pack, *f;
    if (!p->imp[I_PACK]) return 0;
    pack = ((u8 * CD (*)(void)) F(I_PACK))();
    if (!pack) return 0;
    for (; name[k] && k < 95; k++) { char c = name[k]; t[k] = c == '/' ? '\\' : c >= 'a' && c <= 'z' ? c - 32 : c; }
    t[k] = 0;
    f = (u8*)F(I_PACK) - 0x73e0;                          /* CPacker's name search */
    if (*(u32*)f != 0x5308ec83) return 0;
    return ((int THIS (*)(void*, const char*))f)(*(void**)(pack + 0x44), t) != -1;
}

static void show(u8* b, P* p, u8* cl, u32 now) {
    CStr c; c.s = (const char*)(b + p->say); c.n = len1(c.s);
    p->loud = now; p->fresh = 0;
    ((void THIS (*)(void*, CStr*, int, int)) F(I_BIGMSG))(cl, &c, p->size, 0);
}

/* The words on the screen: from ``wait`` on for ``dur`` ms.  The game's own "you killed ..." takes ours off (it comes
   right after): then they are shown again. */
static void say(P* p, int txt, u32 now, u32 wait, u32 dur) {
    if (!txt) return;                                     /* (an empty one: not said) */
    p->say = txt; p->say_at = now + wait; p->say_till = p->say_at + dur; p->fresh = 1;
}

static void speak(u8* b, P* p, u32 now) {
    u8* cl = VAR(I_CLIENT);
    if (!p->say || !cl || (int)(now - p->say_at) < 0) return;
    if (p->fresh || (!cl[0x8fa0] && now - p->loud >= 300 && (int)(now - p->say_till) < 0)) {
        if (p->fresh && p->winsnd) { ((void CD (*)(int, int)) F(I_PLAY))(p->win_snd_id, 0); p->winsnd = 0; }
        show(b, p, cl, now);
    } else if ((int)(now - p->say_till) >= 0) p->say = 0;
}

static void num(char* q, int v) { if (v > 9) *q++ = '0' + v / 10 % 10; *q++ = '0' + v % 10; *q = 0; }

static int words(u8* b, P* p, int txt, const char** a) {     /* a text with its blanks (0x11 ..) filled in -> what to say */
    const char *s = (const char*)(b + txt), *t; char *q = p->line, *e = p->line + sizeof p->line - 1;
    if (!txt) return 0;
    for (; *s && q < e; s++)
        if (*s >= 0x11 && *s <= 0x14) { for (t = a[*s - 0x11]; *t && q < e; ) *q++ = *t++; }
        else *q++ = *s;
    *q = 0;
    return (int)((u8*)p->line - b);
}

static int counts(u8* b, P* p, int txt, int c0, int c1, int c2, int c3) {        /* the same with numbers */
    char n[4][4]; const char* a[4]; int k;
    num(n[0], c0); num(n[1], c1); num(n[2], c2); num(n[3], c3);
    for (k = 0; k < 4; k++) a[k] = n[k];
    return words(b, p, txt, a);
}

/* Does it fit across the screen?  (the bytes of the colours take no room) */
static int fits(P* p, const u8* s) {
    int n = 0;
    for (; *s; s++) n += *s >= 0x20;
    return n * (int)p->size <= 1024;
}

static const char* nick(u8* o) {                          /* a player's name, as the table of points shows it */
    return o && *(char**)(o + 0x1e4) && *(int*)(o + 0x1e8) > 1 ? *(char**)(o + 0x1e4) : 0;
}

static u32 name_of(u8* o) {
    const char* s = nick(o); u32 h = 5381;
    if (!s) return 0;
    while (*s) h = h * 33 + (u8)*s++;
    return h ? h : 1;
}

static void sounds(u8* b, P* p) {                       /* freezing and breaking the ice: loaded once, if the files are there */
    int k;
    if (p->sndtry) return;
    p->sndtry = 1;
    for (k = 0; k < 3; k++)
        if (p->imp[I_PLAY3D] && in_pack(b, p, (const char*)(b + p->snd_file[2 * k])) && in_pack(b, p, (const char*)(b + p->snd_file[2 * k + 1]))) {
            CStr c; c.s = (const char*)(b + p->snd_name[k]); c.n = len1(c.s);
            p->snd[k] = ((int CD (*)(CStr*, int, int, int)) F(I_LOADSND))(&c, 1, 0x447a0000, 0x459c4000);     /* (1000 .. 5000: as the hits) */
        }
}

static void sound(u8* b, P* p, int k, int* at) {
    if (p->snd[k] > 0) ((void CD (*)(int, int*, int)) F(I_PLAY3D))(p->snd[k], at, 0);
}

static int over(int v, int w) { union { int i; float f; } x, y; x.i = v; y.i = w; return (int)(x.f - y.f); }
static int apart(int v, int w) { int d = over(v, w); return d < 0 ? -d : d; }

static void hull(u8* b, P* p, Slot* s, int k, int on) {  /* what a block stops: 1 the players, 2 the shots */
    ((void CD (*)(int, int)) F(I_SETHULL))(s->ice[k], on & 1);
    ((void CD (*)(int, int)) F(I_SETCOL))(s->ice[k], on >> 1);
}

/* Two who came to life on the same spot (the game gives the start points in turns, whoever stands there) stop each other for ever:
   until they are apart neither is solid for the players (shots are something else).  Nobody gets that near by walking. */
static void unstick(u8* b, P* p, u8** o) {
    int i, j; u8 in[SLOTS];
    #define UP(i) (o[i] && o[i][0x544] && p->s[i].seen && !p->s[i].frozen)
    for (i = 0; i < SLOTS; i++) in[i] = 0;
    for (i = 0; i < SLOTS; i++) for (j = 0; j < i; j++) {
        Slot *s = &p->s[i], *r = &p->s[j]; int dx, dz, w, h;
        if (!UP(i) || !UP(j) || apart(s->pos[1], r->pos[1]) > 150) continue;
        dx = apart(s->pos[0], r->pos[0]); dz = apart(s->pos[2], r->pos[2]);
        if (dx > 200 || dz > 200) continue;
        w = apart(*(int*)(o[i] + 0x9c), 0); h = apart(*(int*)(ACT(o[j]) + 0x294), 0);      /* as the engine: his width + the other's */
        if (w < 10 || w > 90) w = 40;
        if (h < 10 || h > 90) h = 40;
        w += h; w = s->ghost && r->ghost ? w + 4 : w * 6 / 10;
        if (dx * dx + dz * dz < w * w) in[i] = in[j] = 1;
    }
    for (i = 0; i < SLOTS; i++) {
        Slot* s = &p->s[i];
        if (UP(i) && (in[i] || s->ghost)) ((void CD (*)(int, int)) F(I_SETHULL))(ACT(o[i]), !in[i]);
        s->ghost = in[i];
    }
}

static float K(u32 bits) { volatile union { u32 i; float f; } u; u.i = bits; return u.f; }      /* (a number that is not kept in memory) */
static void turn(float a, float* s, float* c) { __asm__("fsincos" : "=t"(*c), "=u"(*s) : "0"(a)); }
static int off_map(u8* b, Slot* s);
/* The place of who is in the ice: it follows him while he comes to rest (what was on its way in the net, a fall); then it stays, and
   so does he: a solid block that moves by a hair gets into who stands next to it, and he cannot walk.  -> 1: it may have moved. */
static int rest(u8* b, P* p, Slot* s, int a, u32 now) {
    int *at, dy, t = now - s->t0, j, old[3];
    if (s->fixed) return 0;
    at = ((int* CD (*)(int)) F(I_GETPOS))(a); dy = apart(at[1], s->at[1]);
    s->calm = apart(at[0], s->at[0]) > 1 || apart(at[2], s->at[2]) > 1 || dy > 1 ? 0 : s->calm + 1;
    for (j = 0; j < 3; j++) s->at[j] = at[j];
    s->fixed = s->calm >= 3 || (t >= 1500 && dy <= 5) || t >= 5000;
    if (!s->fixed) return 1;
    for (j = 0; j < SLOTS; j++) {                         /* on somebody's head: down to where that one stands */
        Slot* r = &p->s[j]; int up = over(s->at[1], r->pos[1]);
        if (r == s || !r->seen || r->frozen || up < 100 || up > 230 || apart(s->at[0], r->pos[0]) > 80 || apart(s->at[2], r->pos[2]) > 80) continue;
        s->at[1] = r->pos[1];
        ((void CD (*)(int, void*)) F(I_SETPOS))(a, s->at);
        break;
    }
    for (j = 0; j < 3; j++) { old[j] = s->pos[j]; s->pos[j] = s->at[j]; }      /* his mates go there, not to where he was last alive (in the air: shot, or
                                                                              killed by the fall itself, which goes at 2 m every 0.1 s) */
    if (off_map(b, s)) for (j = 0; j < 3; j++) s->pos[j] = old[j];
    return 1;
}

static void ice(u8* b, P* p, Slot* s, u8* o, u8* me, u32 now, int moved) {          /* the block of ice over a frozen player (this PC's picture) */
    int j, a = ACT(o), k = (TEAM(o) == 1) * 2 + (s->thaw * 2 >= p->thaw_ms);   /* its team's; half thawed: cracked */
    if (s->ice[k] == 0) {
        CStr c; c.s = (const char*)(b + p->ice_name[k]); c.n = len1(c.s);
        s->ice[k] = -1;
        if (in_pack(b, p, c.s) && in_pack(b, p, (const char*)(b + p->ice_tex[k]))) {      /* an object, as the players load */
            int m[16], h; for (h = 0; h < 16; h++) m[h] = h % 5 ? 0 : 0x3f800000;         /* their weapons: AddActor (LoadNFO */
            h = ((int CD (*)(void*, CStr*, int*)) F(I_ADDACTOR))(0, &c, m);               /* loads a whole map); nobody's: a shot stops there as on a wall */
            if (h) {
                ((void CD (*)(int, int)) F(I_SETHULL))(h, 0);
                ((void CD (*)(int, int)) F(I_SETCOL))(h, 0);
                ((void CD (*)(int, int)) F(I_SETSHADOW))(h, 0);
                *(int*)(h + 0x294) = 0x42480000;          /* its box, for who walks into it: 50 cm to each side */
                s->ice[k] = h;
            }
        }
    }
    if (!moved && o != me && !o[0x544]) ((void CD (*)(int, void*)) F(I_SETPOS))(a, s->at);
    if (s->shown && s->shown != k + 1) {
        ((void CD (*)(int, int)) F(I_SETVIS))(s->ice[s->shown - 1], 0); hull(b, p, s, s->shown - 1, 0);
        s->shown = 0;
    }
    if (s->ice[k] != -1) {
        if (moved || !s->shown) ((void CD (*)(int, void*)) F(I_SETPOS))(s->ice[k], s->at);
        if (!s->shown) { ((void CD (*)(int, int)) F(I_SETVIS))(s->ice[k], 1); if (s->solid) hull(b, p, s, k, s->solid); }
        s->shown = k + 1;
        if (o != me) {                                     /* solid once it is still, for the players here (the bots of this PC too) - */
            int was = s->solid, lim = was & 1 ? 78 : 98, in = 0;      /* not while one is in it: he would be shut in; if he gets in, out */
            for (j = 0; j < SLOTS; j++) {
                Slot* r = &p->s[j];
                if (r != s && r->seen && !r->frozen && apart(r->pos[1], s->at[1]) <= 200 && apart(r->pos[0], s->at[0]) <= lim
                    && apart(r->pos[2], s->at[2]) <= lim) in = 1;
            }
            s->solid = in ? 0 : 2 + s->fixed;
            if (s->solid != was) hull(b, p, s, k, s->solid);
        }
    }
    if (s->soft && o[0x258]) ((void CD (*)(int, int)) F(I_SETVIS))(a, 1);      /* an explosion hid him (the game blew him up before asking): whole again */
    if (s->posed <= 20 || s->posed == 30)                  /* standing, not lying: its waiting animation, again and again */
        ((void THIS (*)(void*, int, int, u32)) F(I_STARTANIM))(o + 0x180, a, *(int*)(o + 0x2e8), 0);
    if (++s->posed > 30) s->posed = 21;
}

/* The ice closed with this PC's player less than a metre from it: it pushes him out (every frame, 4 m/s), where there is floor and
   nothing in the way - away from it, or the nearest way there is. */
static void push(u8* b, P* p, Slot* s, u8* me) {
    float *g = ((float* CD (*)(int)) F(I_GETPOS))(ACT(me)), T[3], O[3], x = g[0] - K(s->at[0]), z = g[2] - K(s->at[2]), d = x * x + z * z, sn, cs;
    float D[3]; int k; void* who;
    if (d >= K(0x461c4000) || g[1] - K(s->at[1]) > K(0x43480000) || K(s->at[1]) - g[1] > K(0x43480000)) return;
    if (d < 1) { x = 1; z = 0; d = 1; }
    __asm__("fsqrt" : "+t"(d));
    d = K(0x41000000) / d;
    for (k = 0; k < 8; k++) {
        turn((k & 1 ? -(k + 1) / 2 : k / 2) * K(0x3f490fdb), &sn, &cs);
        T[0] = g[0] + (x * cs - z * sn) * d; T[1] = g[1] + K(0x42480000); T[2] = g[2] + (x * sn + z * cs) * d;
        O[0] = T[0]; O[1] = T[1] - K(0x43160000); O[2] = T[2];
        if (!((u8 CD (*)(float*, float*, float*)) F(I_HMHIT))(O, T, D)) continue;      /* (as the game's own fall; a map without its height map: never) */
        O[0] = g[0]; O[1] = T[1]; O[2] = g[2];
        if (((u8 CD (*)(int, int, float*, float*, u32, void**)) F(I_BUMP))(ACT(me), *(int*)(p->scene + 0xa4), T, O, *(u32*)(me + 0x9c), &who)) continue;
        T[1] = g[1];
        ((void CD (*)(int, void*)) F(I_SETPOS))(ACT(me), T);
        return;
    }
}

static void melt(u8* b, P* p, Slot* s) {
    if (s->shown) { ((void CD (*)(int, int)) F(I_SETVIS))(s->ice[s->shown - 1], 0); hull(b, p, s, s->shown - 1, 0); }
    s->shown = s->posed = s->frozen = s->soft = s->solid = 0; s->thaw = 0; s->by = 0; s->mate = s->secs = s->again = s->saver = s->ours = s->calm = s->fixed = 0;
}

static void respawn(u8* b, P* p, u8* sv, int i, Slot* s, u32 now) {   /* the server brings a player back where he fell */
    u8 *m = VAR(I_MAIN), *sp; int k, old[3]; u8 type = sv[0xa76];
    void THIS (*go)(void*, int) = (void THIS (*)(void*, int)) F(I_RESPAWN);
    s->born = now;
    k = *(int*)(sv + 0x8e4);
    if (s->falls || !m || k < 0 || k >= *(int*)(m + 0x1a70)) { s->falls = 0; go(sv, i); return; }   /* at a start point */
    sp = (*(u8***)(m + 0x1a68))[k];                       /* SendRestartMsg takes the place from a start point: this one is */
    for (type = sv[0xa76], k = 0; k < 3; k++) { old[k] = ((int*)(sp + 0x2c))[k]; ((int*)(sp + 0x2c))[k] = s->pos[k]; }
    sv[0xa76] = 4;                                        /* his place for a moment (type 4: it does not choose another) */
    go(sv, i);
    sv[0xa76] = type;
    for (k = 0; k < 3; k++) ((int*)(sp + 0x2c))[k] = old[k];
}

static void third(u8* b, u8* o, u8* cam) {               /* he sees himself from outside (a respawn puts back the first person); */
    P* p = (P*)(b + PARAMS);                               /* with the options' menu open, when it closes: it has its own camera */
    if (cam[0x154]) { o[0x8f0] = cam[0xf9]; ((void THIS (*)(void*)) F(I_THIRD))(cam); }
}

static void freeze(u8* b, P* p, Slot* s, int i, u8* o, u8* me, u32 now) {
    s->frozen = 1; s->t0 = s->creak = now; s->thaw = 0; s->posed = s->mate = s->secs = s->calm = s->fixed = 0;
    s->soft = o[0x544] != 0;
    s->falls = !s->soft && s->born && now - s->born < 3000;    /* dead again at once (he fell off the map): at a start point */
    if (!me) return;
    sound(b, p, 0, s->pos);
    if (i != 32) return;
    if (p->over != 1) say(p, p->msg[M_FROZEN], now, 1200, 8000);
    if (s->soft) {                                        /* he sees himself in the ice, as the game does with the dead */
        u8* cam = VAR(I_CAMERA); int k;
        o[0x62a] = 0;
        if (cam) for (k = 0; k < 3; k++) ((int*)(cam + 0x158))[k] = s->pos[k];      /* what the game looks at round the dead (its Die says so) */
        if (cam) third(b, o, cam);
        if (*(int*)(o + 0x7fc)) ((void CD (*)(int, int)) F(I_SETVIS))(*(int*)(o + 0x7fc), 0);
    }
}

static Slot* slot_of(u8* b, P* p, u8* sv, int v, int* i) {      /* a player by his number on the server */
    if (v < 0 || v > 31) return 0;
    *i = (*(u8**)(sv + 0x30) + v * 0x1028)[0x10] ? 32 : v;
    return &p->s[*i];
}

/* Servidor::SendHit(victim, who, from[3], to[3], life left, bone, ...), called by the player's own code on the server with
   the life the shot leaves him: under 1 he would die.  He stays at 1 instead, and every PC gets that 1 with the hit.
   -> 1: this hit is not sent (he is in the ice already). */
int CD freeze_hit(u8* b, int* a) {
    P* p = (P*)(b + PARAMS); u8 *sv = VAR(I_SERVER), *o; Slot* s; int i;
    if (!sv || !(s = slot_of(b, p, sv, a[0], &i))) return 0;
    o = player(b, p, i);
    if (!o || !o[0x544] || !s->seen || (s->frozen && !s->soft)) {
        if (o && s->frozen && s->soft) { LIFE(o) = ONE; return 1; }
        return 0;
    }
    if (s->frozen || s->by) { LIFE(o) = ONE; return 1; }
    if (p->over == 1) { if (a[8] < TEN) a[8] = LIFE(o) = TEN; return 0; }      /* the round is won: nobody else falls */
    if (a[8] >= TWO) return 0;
    if (!p->no_death) return 0;
    a[8] = LIFE(o) = ONE;
    s->by = a[1] + 1; s->bone = (u8)a[9];
    return 0;
}

/* Servidor::SendDead(victim, who (a name), bone): its words, but nobody's points (nobody dies here; the map's own, if it gives
   them: a mate's are taken off), nor the team's score nor the match's limit - in Congelados those are rounds (type 1: neither). */
#define WORTH(sv, k) (*(int*)((sv) + 0xb4c + 4 * (k) + ((k) > 2 ? 0x14 : 0)))   /* what a kill gives: an enemy, oneself, a mate ... */
void CD freeze_dead(u8* b, u8* sv, int* a) {
    P* p = (P*)(b + PARAMS); u8 type = sv[0xa76]; int was[6], k;
    for (k = 0; k < 6; k++) { was[k] = WORTH(sv, k); WORTH(sv, k) = k == 0 ? p->pts : k == 2 ? -p->pts : 0; }
    sv[0xa76] = 1;
    ((void THIS (*)(void*, int, int, int)) (p->dead ? (void*)p->dead : F(I_SENDDEAD)))(sv, a[0], a[1], a[2]);
    sv[0xa76] = type;
    for (k = 0; k < 6; k++) WORTH(sv, k) = was[k];
}

/* Servidor::CheckDistance(a health pack, a weapon ...): who is next to it takes it - with any life above 0, so also who is in the ice
   (100 again: out of it by himself) or about to be (healed right after the shot: he never froze).  For it they have none. */
void CD freeze_pack(u8* b, u8* sv, int item) {
    P* p = (P*)(b + PARAMS); int life[SLOTS], i; u8* o[SLOTS];
    for (i = 0; i < SLOTS; i++) {
        Slot* s = &p->s[i];
        o[i] = (s->frozen && s->soft) || s->by > 0 ? player(b, p, i) : 0;
        if (o[i]) { life[i] = LIFE(o[i]); LIFE(o[i]) = 0; }
    }
    if (p->pack) ((void THIS (*)(void*, int)) p->pack)(sv, item);
    for (i = 0; i < SLOTS; i++) if (o[i]) LIFE(o[i]) = life[i];
}

/* The team's score is the rounds it won, and the limit of the match is of rounds.  -> 1: the match is over. */
static int score(u8* b, P* p, u8* sv) {
    int *red = (int*)(sv + 0x8fc), *yellow = (int*)(sv + 0x900), k;
    if (sv[0x90c]) {                                       /* (over: the next one has its own time) */
        if (p->time_was) { sv[0xb01] = p->time_was - 1; p->time_was = 0; }
        return 1;
    }
    /* A dedicated server: the map's.  Made from the menu: the number chosen there (unless the map's own is for ``always``) - but not the 99 it puts by itself for a
       team deathmatch, for a list of maps that still has this one as such. */
    if (p->rounds && !p->limit_was && (sv[0xb03] || p->always || (sv[0xa76] == 3 && sv[0xaff] == 99))) {
        p->limit_was = sv[0xaff] + 1; sv[0xaff] = p->rounds;
    }
    if ((p->won[0] || p->won[1]) && !*red && !*yellow) {   /* a new match on the same map: from nothing */
        p->won[0] = p->won[1] = 0; p->over = 2; p->say = 0;
        for (k = 0; k < SLOTS; k++) p->s[k].falls = 0;
        ((void THIS (*)(void*)) F(I_RESTARTALL))(sv);
        return 1;
    }
    *red = p->won[0]; *yellow = p->won[1];
    return 0;
}

static void hook(P* p, u8* b, u8* sv) {                  /* our SendHit and SendDead in this server's table (a copy of it) */
    u32* v = *(u32**)sv; int k;
    if (v != &p->vt[1]) {
        p->dead = 0;
        if (v[2] != (u32)F(I_SENDHIT)) return;            /* (another server: they die as always, frozen just the same) */
        for (k = 0; k <= VT; k++) p->vt[k] = v[k - 1];
        p->vt_old = v;
        *(u32**)sv = &p->vt[1];
    }
    /* What others put in the game's table goes on working under ours, whenever they do it: BOTS.DLL has its Run and its SendDead
       there.  (Until 3.1 its SendDead made this one leave the server alone: they died, and each death was a point of the match.) */
    v = p->vt_old; p->hit = v[2]; p->dead = v[5]; p->pack = v[3];
    for (k = 0; k < VT; k++) if (k != 2 && k != 3 && k != 5) p->vt[k + 1] = v[k];
    p->vt[3] = (u32)(b + 16); p->vt[4] = (u32)(b + 48); p->vt[6] = (u32)(b + 24);
}

/* The table of points: the name of who is in the ice in dark red, as Destroy the Target paints the dead, and white again
   when he is out.  Its rows are the ones the scene makes: of what the server last sent, the red team's and the yellow's. */
static void names(u8* b, P* p, u8* scene, u8* me) {
    u8* m = VAR(I_CLIENT); int i, id, row[2], t;
    if (!m) return;
    m += 0xd30; row[0] = row[1] = 0;
    for (i = 0; i < 32; i++, m += 12) {
        t = m[10];
        if (*(short*)(m + 12) <= 0 || t > 1 || row[t] >= 16) continue;
        id = (signed char)m[2];
        if (id >= 0 && id < 32) {
            int h = *(int*)(scene + (t ? 0x3f4 : 0x2f0) + 4 * row[t]);
            if (h) ((void CD (*)(int, int)) F(I_LABELCOL))(h, p->s[id == *(int*)(me + 0x60c) ? 32 : id].frozen ? p->name_col : 0xffffffff);
        }
        row[t]++;
    }
}

/* The table's own words: written again when the game puts its own (a title or a heading stays in the middle of its place). */
static void board(u8* b, P* p, u8* scene) {
    int k, j;
    for (k = 0; k < B_N; k++) for (j = 0; j < (k < B_POINTS ? 1 : 2); j++) {
        const char* s = (const char*)(b + p->board[k]); u8* h; const char* t; CStr c; int n;
        if (!p->board[k]) continue;
        h = *(u8**)(scene + (k == B_TITLE ? 0x2bc : k == B_RED ? 0x2c0 : k == B_YELLOW ? 0x2c4 : (k == B_POINTS ? 0x2d4 : 0x2d8) + 0x10 * j));
        if (!h) continue;
        t = (const char*)(h + 0xa4);
        for (n = 0; s[n] && s[n] == t[n]; n++) ;
        if (s[n] == t[n]) continue;
        c.s = s; c.n = len1(s);
        if (k != B_RED && k != B_YELLOW) *(int*)(h + 0x78) += ((int)len1(t) - (int)c.n) * *(int*)(h + 0x88) / 2;
        ((void CD (*)(void*, CStr*)) F(I_LABELTEXT))(h, &c);
    }
}

/* ---- the round's clock: the game's own (mp_ContadorTiempo.dll, as in Destroy the Target): the server's sends its time to
   the others every few seconds by itself.  At 0:00 it would tell the scene, and the team deathmatch one does not know that
   word (the game would close): just before that it is stopped here, at 00:00. */
#define C_MIN(c) (*(int*)((c) + 0x2c))
#define C_SEC(c) (*(float*)((c) + 0x30))
#define C_STOP(c) ((c)[0x34])
#define C_LAST(c) (*(float*)((c) + 0x38))
#define GETTIME ((float CD (*)(void)) F(I_TIME))()

static void clock_text(u8* b, P* p, u8* c, int m, int s) {
    char t[8]; CStr w;
    t[0] = '0' + m / 10 % 10; t[1] = '0' + m % 10; t[2] = ':'; t[3] = '0' + s / 10 % 10; t[4] = '0' + s % 10; t[5] = 0;
    w.s = t; w.n = 6;
    ((void CD (*)(int, CStr*)) F(I_LABELTEXT))(*(int*)(c + 0x44), &w);
}

static void clock_set(u8* b, P* p, u8* c, u32 ms, int run) {
    volatile int s = ms / 1000 % 60;
    C_MIN(c) = ms / 60000; C_SEC(c) = s; C_LAST(c) = GETTIME; C_STOP(c) = !run;
    ((void CD (*)(int, u32)) F(I_LABELCOL))(*(int*)(c + 0x44), 0xffffffff);
    clock_text(b, p, c, C_MIN(c), s);
}

static int clock_left(u8* c) { volatile int k = 1000; return C_MIN(c) * 60000 + (int)(C_SEC(c) * k); }

void CD freeze_clock(u8* b, u8* c) {                      /* before its own Run, every frame */
    P* p = (P*)(b + PARAMS);
    if (C_STOP(c) || clock_left(c) - (int)(GETTIME - C_LAST(c)) > 20) return;
    C_MIN(c) = 0; C_SEC(c) = 0; C_STOP(c) = 1; p->czero = 1;
    clock_text(b, p, c, 0, 0);
}

static u8* clock_find(u8* b, P* p, CStr* n) {
    n->s = (const char*)(b + p->clock_name[0]); n->n = len1(n->s);
    return ((u8 * CD (*)(CStr*)) F(I_OBJ))(n);
}

static u8* clock(u8* b, P* p) {                           /* it is made once (and is on the screen) */
    CStr n, d; u8* c = clock_find(b, p, &n);
    if (!c) {
        d.s = (const char*)(b + p->clock_name[1]); d.n = len1(d.s);
        c = ((u8 * CD (*)(CStr*, CStr*, int)) F(I_NEWOBJ))(&n, &d, 1);
        p->clk = 0;
    }
    if (c && c != p->clk) {
        u32* v = *(u32**)c;
        p->clk = c; p->cvt[0] = v[0]; p->crun = v[1]; p->cvt[1] = (u32)(b + 32);
        *(u32**)c = p->cvt;
        *(int*)(c + 0x3c) = 1;
        ((void CD (*)(int, int)) F(I_LABELVIS))(*(int*)(c + 0x44), 1);
        ((void CD (*)(int, int)) F(I_SPRITEVIS))(*(int*)(c + 0x48), 1);
        clock_set(b, p, c, p->clock_ms, 0);
    }
    return c;
}

static int off_map(u8* b, Slot* s) {                     /* he fell where no mate can get: 6 m under every start point */
    P* p = (P*)(b + PARAMS); u8* m = VAR(I_MAIN); int k, n;
    if (!m || (n = *(int*)(m + 0x1a70)) <= 0) return 0;
    for (k = 0; k < n; k++) {
        union { int i; float f; } y, v; y.i = ((int*)((*(u8***)(m + 0x1a68))[k] + 0x2c))[1]; v.i = s->pos[1];
        if ((int)y.f - (int)v.f < 600) return 0;
    }
    return 1;
}


/* Vertigo: this scene kills by itself who leaves the roofs (its +0x510: the map is mp_dm_vertigo.opt; the corners are the ones it
   has inside).  In the ice he would hang there, where no mate can get. */
static int off_roof(u8* scene, Slot* s) {
    float x = K(s->pos[0]), z = K(s->pos[2]);
    return *(int*)(scene + 0x510) == 1 && (x < K(0xc5ead000) || x > K(0x4645d600) || z < K(0xc5f0f8f6) || z > K(0x4613c07b));
}

static int sift(u8* b, P* p, u8* sv) {                   /* who asked to come back: the frozen are not heard; -> how many others */
    u8* q; int k, j, c, m = 0;
    ((void STD (*)(void*)) F(I_ENTER))(sv + 0x360);
    q = *(u8**)(sv + 0x700); c = *(int*)(sv + 0x708);
    for (k = 0; k < c; k++) {
        int id = (signed char)q[k * 0x18]; Slot* s;
        if (id < 0 || id > 31) continue;
        s = &p->s[(*(u8**)(sv + 0x30) + id * 0x1028)[0x10] ? 32 : id];
        if (s->frozen || p->over == 1) continue;
        if (m != k) for (j = 0; j < 6; j++) ((int*)(q + m * 0x18))[j] = ((int*)(q + k * 0x18))[j];
        m++;
    }
    *(int*)(sv + 0x708) = m;
    ((void STD (*)(void*)) F(I_LEAVE))(sv + 0x360);
    return m;
}

/* ---- the camera of who is in the ice.  The game turns by itself round its dead, tilted and near; this one looks at the ice
   from behind and turns with the mouse.  It runs after the camera's own Run and only says again where the camera is: its
   DLL is not touched. */

static void cam_hook(u8* b, P* p) {
    u8* c = VAR(I_CAMERA); u32* v;
    if (!c || !p->orbit || (v = *(u32**)c) == p->mvt) return;
    p->cam = c; p->cam_old = v; p->mvt[0] = v[0]; p->camrun = v[1]; p->mvt[1] = (u32)(b + 40);
    *(u32**)c = p->mvt;
}

void CD freeze_cam(u8* b, u8* c) {
    P* p = (P*)(b + PARAMS); u8* me = VAR(I_MAINCH); Slot* s = &p->s[32]; int k, h = *(int*)(c + 0x38), *m = (int*)F(I_MOUSE);
    float T[3], C[3], D[3], O[3], U[3], V[3], sa, ca, se, ce, far, mv;
    struct { float* at; int n, room, grow; } pts;
    if (!me || !s->frozen) { p->turning = 0; return; }
    if (me[0x544] || *(u8**)(c + 0xb4) != me || !c[0x154]) return;      /* (+0x154, off: the options' menu has its own camera, for the figure and
                                                                              the weapons it shows - and to set ours makes it the one on) */
    if (!p->turning) { p->turning = 1; p->yaw = *(float*)(c + 0x8c); p->tilt = K(0x3e860a92); }      /* as he was looking, from 15 degrees up */
    if (!((u8 CD (*)(void)) F(I_PAUSED))()) {
        mv = K(0x3b83126f);                                /* 0.004 for each step of the mouse, as the game's */
        if (*(u8*)F(I_RLEFT) || *(u8*)F(I_RRIGHT)) p->yaw += m[0] * mv;
        k = m[1] < 0 ? -m[1] : m[1];
        if (*(u8*)F(I_RUP)) p->tilt -= k * mv; else if (*(u8*)F(I_RDOWN)) p->tilt += k * mv;
    }
    if (p->tilt < K(0xbe32b8c2)) p->tilt = K(0xbe32b8c2);  /* -10 .. 75 degrees */
    if (p->tilt > K(0x3fa78d36)) p->tilt = K(0x3fa78d36);
    turn(p->yaw, &sa, &ca); turn(p->tilt, &se, &ce);
    D[0] = -sa * ce; D[1] = se; D[2] = -ca * ce;           /* from the ice to the camera */
    U[0] = sa * se; U[1] = ce; U[2] = ca * se;
    for (k = 0; k < 3; k++) T[k] = ((float*)s->pos)[k];
    T[1] += K(0x42f00000);                                 /* 120: his chest */
    far = K(0x44160000);                                   /* 6 m; nearer if a wall is in between (as the game's own does) */
    for (k = 0; k < 3; k++) { C[k] = T[k] + far * D[k]; V[k] = K(0x41200000); }
    pts.at = ((float* CD (*)(u32)) F(I_NEW))(0x60); pts.n = pts.room = 8; pts.grow = 10;
    if (((u8 CD (*)(int, float*, float*, float*, void*, u32, float*)) F(I_WORLDHIT))(*(int*)(p->scene + 0xa4), T, C, O, &pts, 0x42480000, V))
        for (k = 0; k < 3; k++) C[k] = O[k];
    if (pts.at) ((void CD (*)(void*)) F(I_DELETE))(pts.at);
    if (c[0x118] && ((u8 CD (*)(float*, float*, float*)) F(I_HMHIT))(T, C, O))
        for (k = 0; k < 3; k++) C[k] = O[k] - K(0x41c80000) * D[k];
    for (k = 0; k < 3; k++) { ((float*)(c + 0x2c))[k] = C[k]; D[k] = -D[k]; }
    ((void CD (*)(int, u32)) F(I_ROLL))(h, 0);
    ((void CD (*)(int, float*)) F(I_CAMPOS))(h, C);
    ((void CD (*)(int, float*)) F(I_LOOKAT))(h, T);
    ((void CD (*)(int, u32)) F(I_FOV))(h, 0x3f666666);     /* 0.9 */
    ((void CD (*)(void*, float*, float*)) F(I_LISTENER))(me + 0x2c, U, D);      /* (what is heard, from that side) */
}

void CD freeze_bye(u8* b) {                               /* the scene ends: the server revives as always again */
    P* p = (P*)(b + PARAMS); u8* sv = VAR(I_SERVER);
    int i, k;
    if (sv) {
        sv[0x91c] = 0;
        if (*(u32**)sv == &p->vt[1]) *(u32**)sv = p->vt_old;
        if (p->limit_was) sv[0xaff] = p->limit_was - 1;
        if (p->time_was) sv[0xb01] = p->time_was - 1;
    }
    if (p->cam && VAR(I_CAMERA) == p->cam && *(u32**)p->cam == p->mvt) *(u32**)p->cam = p->cam_old;      /* (gone: the game says 0) */
    p->cam = 0; p->turning = 0;
    if (p->clk) {                                          /* the clock goes (if the game has not taken it away already) */
        CStr n;
        if (clock_find(b, p, &n) == p->clk) ((void CD (*)(u8*)) F(I_DELOBJ))(p->clk);
        p->clk = 0;
    }
    p->ticking = p->czero = 0; p->zero_at = 0; p->nleft = 0;
    for (k = 0; k < 3; k++) { if (p->snd[k] > 0) ((void CD (*)(int)) F(I_FREESND))(p->snd[k]); p->snd[k] = 0; }
    for (i = 0; i < SLOTS; i++)                            /* and its ice goes */
        for (k = 0; k < 4; k++) {
            int h = p->s[i].ice[k]; p->s[i].ice[k] = 0;
            if (h && h != -1) ((void CD (*)(int)) F(I_REMOVE))(h);
        }
    for (i = 0; i < SLOTS; i++) { Slot* s = &p->s[i]; s->seen = s->frozen = s->soft = s->shown = s->posed = s->solid = s->falls = 0; s->by = 0; s->born = 0; s->mate = s->secs = s->again = 0; s->who = 0; s->calm = s->fixed = 0; }
    p->limit_was = p->time_was = p->won[0] = p->won[1] = p->over = p->say = p->last = p->cnt[0] = p->cnt[1] = 0; p->sndtry = 0;
    *(u32*)(b + VIEW + 0x17c) = 0;                         /* (the bots: not playing it) */
    if (p->std) { *(u32*)(p->std + 0x17c) = 0; ((int STD (*)(void*)) F(I_FREEDLL))(p->stdll); p->std = p->stdll = 0; }
    p->stdtry = 0;
}

/* The points of who freed ``s``: one alone, or each one of those who did it together, in the server's table; the table to every PC. */
static void reward(P* p, u8* b, u8* sv, Slot* s) {
    int j, n = s->helped > 1 ? p->both_pts : p->save_pts, any = 0;
    if (!p->save_pts || !n) return;
    for (j = 0; j < 32; j++) {                             /* his number on the server (32: this PC's own player, the host) */
        u8 *q = *(u8**)(sv + 0x30) + j * 0x1028, *m = sv + 0x75c + 12 * j;
        if (q[0x11] || (signed char)m[0] < 0 || !(q[0x10] ? s->host : s->help >> j & 1)) continue;
        *(short*)(m + 2) += n; any = 1;
    }
    if (any) ((void THIS (*)(void*, int)) F(I_MATCHINFO))(sv, -1);
}

/* He has just come back: for 4 s nobody can hurt him (the game's, COnLinePlayer: the forbidden gun over him). */
static int shield(P* p, int j, u8* o, u32 now) {
    return !p->shielded && (o[0x51e] || (p->s[j].born && now - p->s[j].born < 4000));
}

/* The round is over: ``all`` is the team that lost it (2: nobody won); ``time``: because it is up. */
static void ends(u8* b, P* p, u8* scene, u8* sv, u8* me, int all, int time, u32 now) {
    int k;
    p->over = 1; p->tover = now; p->told = 0;
    if (me) {                                              /* who wins, over the game's own words, and its voice */
        p->winsnd = 0;
        if (all < 2) { int v = *(int*)(scene + (all ? 0x504 : 0x508)); if (v) { p->win_snd_id = v; p->winsnd = 1; } }
        say(p, p->msg[(time ? M_TIMERED : M_RED) + (all == 2 ? 2 : !all)], now, time ? 100 : 900, 2000);
    }
    if (sv && all < 2) {                                   /* the rounds, to every PC (the table of points they keep) */
        p->won[1 - all]++;
        for (k = 0; k < 32 && p->round_pts; k++) {         /* and their points, to each one of the team (the server's table) */
            u8* m = sv + 0x75c + 12 * k;
            if ((signed char)m[0] >= 0 && m[8] == 1 - all) *(short*)(m + 2) += p->round_pts;
        }
        *(int*)(sv + 0x8fc) = p->won[0]; *(int*)(sv + 0x900) = p->won[1];
        ((void THIS (*)(void*, int)) F(I_MATCHINFO))(sv, -1);
    }
    if (sv) ((void THIS (*)(void*)) F(I_UPDPLAYERS))(sv);
}

/* The clock, every 0.1 s: it runs while both teams play a round.  At 0:00 the team with more players out of the ice wins it;
   as many: nobody.  The server says so with the teams' score; a PC that gets no score within 1.5 s: nobody won. */
static void timing(u8* b, P* p, u8* scene, u8* sv, u8* me, int lone, int* up, u32 now) {
    u8* c = clock(b, p); u8* cl = VAR(I_CLIENT); short* w = cl ? (short*)(cl + 0xeb2) : 0; int t = -1;
    if (!c) return;
    if (p->over || lone) {
        if (p->over != 1 && (p->ticking || !C_STOP(c))) clock_set(b, p, c, p->clock_ms, 0);
        if (p->over != 1) p->ticking = 0;
    } else if (!p->ticking) {
        clock_set(b, p, c, p->clock_ms, 1);
        p->ticking = 1; p->czero = 0; p->zero_at = 0;
    } else if (sv) {
        if (p->czero) ends(b, p, scene, sv, me, up[0] == up[1] ? 2 : up[0] < up[1] ? 0 : 1, 1, now);
    } else if (w) {
        if (!C_STOP(c)) { p->czero = 0; p->zero_at = 0; }       /* (the server's has some seconds yet) */
        if (clock_left(c) <= 3000) t = w[0] > p->known[0] ? 1 : w[1] > p->known[1] ? 0 : -1;
        if (p->czero && !p->zero_at) p->zero_at = now | 1;
        if (t < 0 && p->zero_at && now - p->zero_at >= 1500) t = 2;
        if (t >= 0) ends(b, p, scene, sv, me, t, 1, now);
    }
    if (p->over == 1) { C_STOP(c) = 1; p->czero = 0; p->zero_at = 0; }
    if (w) { p->known[0] = w[0]; p->known[1] = w[1]; }
}

/* Who left while he was in the ice and comes back in the same round goes on in it (the server; ``i``: his slot). */
static void back(u8* b, P* p, u8* sv, int i, Slot* s, u8* o) {
    int k;
    if (s->again) {                                        /* a hit that leaves him 1 of life, to all - twice, 0.5 s apart */
        if (s->again == 6 || s->again == 1) {
            LIFE(o) = ONE;
            ((void THIS (*)(void*, int, int, int, int, int, int, int, int, int, int, int, void*, void*)) F(I_SENDHIT))
                (sv, i, i, 0, 0, 0, 0, 0, 0, ONE, -1, 0, 0, 0);
        }
        s->again--;
    }
    if (s->seen || !o[0x544] || !s->who || p->over == 1) return;
    for (k = 0; k < p->nleft; k++)
        if (p->left[k] == s->who) { p->left[k] = p->left[--p->nleft]; s->again = 6; return; }
}

/* The window of the bots: they look for mp_FreezeTag.dll by its name.  A map with its own copy (mp_FreezeTag_<map>.dll) loads that
   one too, only to write there. */
static void window(P* p, u8* w) {
    int i, k;
    *(u32*)(w + 0x17c) = p->last; *(u32*)(w + 0x180) = p->over;
    for (i = 0; i < SLOTS; i++) for (k = 0; k < VIEW_SLOT / 4; k++) ((u32*)(w + 0x370 + VIEW_SLOT * i))[k] = ((u32*)&p->s[i])[k];
}

static void standard(u8* b, P* p) {
    char t[300]; u8 *me = b - p->rva, *h, *q; int n;
    p->stdtry = 1;
    if (!p->rva || !p->imp[I_FILENAME] || !p->imp[I_LOADDLL] || !p->imp[I_FREEDLL]) return;
    n = ((int STD (*)(void*, char*, int)) F(I_FILENAME))(me, t, 260);
    if (n <= 0 || n >= 260) return;
    while (n && t[n - 1] != '\\' && t[n - 1] != '/') n--;
    ((u32*)(t + n))[0] = 0x465f706d; ((u32*)(t + n))[1] = 0x7a656572; ((u32*)(t + n))[2] = 0x67615465; ((u32*)(t + n))[3] = 0x6c6c642e;   /* mp_FreezeTag.dll */
    t[n + 16] = 0;
    h = ((u8 * STD (*)(char*)) F(I_LOADDLL))(t);
    if (!h) return;
    q = h + BOTS_AT;                                       /* (not p->rva: with weather before it, ours is farther on) */
    if (h != me && *(u32*)(h + *(u32*)(h + 0x3c) + 0x50) >= BOTS_AT + PARAMS && *(u32*)(q + 0x6fe0) == 0x594f5456 && *(u32*)(q + 0x6fe4) == 0x4552462d
        && *(u32*)(q + 0x6fe8) == 0x34455a45 && *(u32*)(q + 0x6fec) >= 0xc07) { p->stdll = h; p->std = q + VIEW; }      /* (12 or later: the ones with a window) */
    else ((int STD (*)(void*)) F(I_FREEDLL))(h);
}

void CD freeze_tick(u8* b, u8* scene) {
    P* p = (P*)(b + PARAMS);
    u32 now = ((u32 STD (*)(void)) F(I_TICK))(), dt = now - p->last;
    u8 *o[SLOTS], *sv, *me; int i, j, t, n[2], fz[2], all = -1, lone; u32 alone;
    me = VAR(I_MAINCH); p->scene = scene;
    if (me) cam_hook(b, p);
    for (i = 0; i < SLOTS; i++) {                          /* every frame: who is in the ice does nothing - his own PC's code */
        Slot* s = &p->s[i]; u8* q;                         /* stops where he is not alive - and is as still as a stone */
        if (!s->frozen || !(q = player(b, p, i)) || (i != 32 && q == me)) continue;
        if (me && i != 32 && me[0x544] && !p->s[32].frozen && !s->solid && now - s->t0 < 2000) push(b, p, s, me);
        if (s->soft && LIFE(q) < FULL) q[0x544] = 0;
        if (me && s->posed) ((void CD (*)(int, int)) F(I_SETTIME))(ACT(q), 0);
        if (me && s->fixed && i != 32 && !q[0x544]) ((void CD (*)(int, void*)) F(I_SETPOS))(ACT(q), s->at);
    }
    if (dt < 100) return;
    if (!p->last || dt > 1000) dt = 100;
    p->last = now;
    sv = VAR(I_SERVER);
    if (sv) hook(p, b, sv);
    if (me) { sounds(b, p); board(b, p, scene); }
    if (p->over) p->nleft = 0;
    n[0] = n[1] = fz[0] = fz[1] = 0;
    for (i = 0; i < SLOTS; i++) {
        Slot* s = &p->s[i];
        o[i] = player(b, p, i);
        if (!o[i] || (i != 32 && o[i] == me)) {
            o[i] = 0;
            if (s->seen) {
                if (sv && s->frozen && s->who && !p->over && p->nleft < 8) p->left[p->nleft++] = s->who;
                melt(b, p, s); s->seen = s->falls = 0;
            }
            s->who = 0;
            continue;
        }
        t = TEAM(o[i]);
        s->who = name_of(o[i]);
        if (sv && i != 32) back(b, p, sv, i, s, o[i]);
        if (o[i][0x544] && (s->frozen ? !s->soft || LIFE(o[i]) >= FULL : LIFE(o[i]) >= TWO)) {
            int* at = ((int* CD (*)(int)) F(I_GETPOS))(ACT(o[i]));
            if (s->frozen) {
                const char *a[3], *c[3];
                a[0] = s->mate ? nick(player(b, p, s->mate - 1)) : 0; a[1] = c[2] = nick(o[i]);
                c[0] = a[0]; c[1] = s->mate && s->second ? nick(player(b, p, s->second - 1)) : 0;
                if (sv && s->saver && !s->ours && p->over == 0) reward(p, b, sv, s);
                melt(b, p, s); s->born = now;
                if (me && p->over == 0) {
                    sound(b, p, 1, at);
                    if (a[0] && a[1] && c[1] && p->msg[M_RESCUE2] && fits(p, words(b, p, p->msg[M_RESCUE2], c) + b)) say(p, (int)((u8*)p->line - b), now, 0, 1800);      /* two of them */
                    else if (a[0] && a[1] && p->msg[M_RESCUE]) say(p, words(b, p, p->msg[M_RESCUE], a), now, 0, 1500);      /* who freed whom, to all */
                    else if (i == 32) say(p, p->msg[M_THAWED], now, 0, 600);
                }
            }
            if (o[i][0x258] && LIFE(o[i]) >= TWO) {        /* blown up with the round already won (F11 too): he goes on, so he is seen */
                o[i][0x258] = 0;
                if (me && (i != 32 || !o[i][0x62a])) ((void CD (*)(int, int)) F(I_SETVIS))(ACT(o[i]), 1);      /* (not in his own eyes) */
                ((void CD (*)(int, int)) F(I_SETHULL))(ACT(o[i]), 1);
            }
            s->by = 0;                                     /* (shot as the round began again: it does not count) */
            s->seen = 1;
            s->pos[0] = at[0]; s->pos[1] = at[1]; s->pos[2] = at[2];
        } else if ((s->seen || o[i][0x544]) && !s->frozen) {
            if (!s->seen) { int* at = ((int* CD (*)(int)) F(I_GETPOS))(ACT(o[i])); s->seen = 1; for (j = 0; j < 3; j++) s->pos[j] = at[j]; }
            freeze(b, p, s, i, o[i], me, now);
        }
        if (s->seen && (t == 0 || t == 1)) { n[t]++; fz[t] += s->frozen; }
        j = s->frozen && rest(b, p, s, ACT(o[i]), now);
        if (s->frozen && me) {
            if (s->soft) {                                 /* (shots go through the ice, not through him) */
                ((void CD (*)(int, int)) F(I_SETCOL))(ACT(o[i]), 0);
                ((void CD (*)(int, int)) F(I_SETHULL))(ACT(o[i]), 0);
                o[i][0x544] = 0;
            }
            if (i == 32 && s->soft && VAR(I_CAMERA) && VAR(I_CAMERA)[0xf9]) third(b, o[i], VAR(I_CAMERA));
            ice(b, p, s, o[i], me, now, j);
            if (p->creak_ms && now - s->creak >= p->creak_ms) {      /* the ice creaks now and then: his mates find him by it */
                s->creak = now;
                if (i != 32 && p->over == 0 && TEAM(me) == t && !p->s[32].frozen) sound(b, p, 2, s->pos);
            }
        }
    }
    unstick(b, p, o);
    if (me) names(b, p, scene, me);
    if (sv)                                                /* who froze whom, to all (what the game sends when somebody dies: */
        for (j = 0; j < 32; j++) {                         /* its words on the screen, the points, the deaths) */
            u8 *q = *(u8**)(sv + 0x30) + j * 0x1028, *k; Slot* s; CStr c; int w;
            if (q[0x11] || !(s = slot_of(b, p, sv, j, &i)) || s->by <= 0) continue;
            w = s->by - 1; s->by = -1;
            if (!slot_of(b, p, sv, w, &w) || !(k = player(b, p, w)) || !*(char**)(k + 0x18)) continue;
            c.s = *(char**)(k + 0x18); c.n = len1(c.s);
            { u8* v = player(b, p, i); s->ours = v && v != k && TEAM(v) == TEAM(k); }
            { int a[3]; a[0] = j; a[1] = (int)&c; a[2] = (signed char)s->bone; freeze_dead(b, sv, a); }
        }
    alone = p->auto_ms;                                    /* no rivals yet (or just trying it): not a minute, twice a thaw */
    if (sv && score(b, p, sv)) { if (p->clk) { C_STOP(p->clk) = 1; p->ticking = 1; } if (me) speak(b, p, now); return; }
    lone = !(n[0] && n[1]);
    if (lone && (!alone || alone > 2 * p->thaw_ms)) alone = 2 * p->thaw_ms;
    if (p->over != 1) {                                    /* a team all frozen: the round is over */
        if (n[0] && n[1] && (fz[0] == n[0] || fz[1] == n[1])) {
            all = fz[0] == n[0] && fz[1] == n[1] ? 2 : fz[0] == n[0] ? 0 : 1;
            if (p->over == 0) ends(b, p, scene, sv, me, all, 0, now);
        } else {
            p->over = 0;                                   /* (2: until somebody stands again) */
            if (me && !lone && fz[0] + fz[1] > p->cnt[0] + p->cnt[1] && !p->s[32].frozen && !p->say) {
                int x = 0; t = fz[0] > p->cnt[0] ? 0 : 1;
                if (n[t] > 1 && n[t] - fz[t] == 1) x = p->msg[t == TEAM(me) ? M_LAST : t ? M_LASTYELLOW : M_LASTRED];    /* one left */
                if (p->sudden && t == TEAM(me)) x = 0;     /* (there is nobody he could free now) */
                if (!x) x = counts(b, p, p->msg[M_COUNT], fz[0], n[0], fz[1], n[1]);      /* how it goes */
                say(p, x, now, 2200, 1200);
            }
        }
        p->cnt[0] = fz[0]; p->cnt[1] = fz[1];
    } else if (me && !p->told && now - p->tover >= 3000 && VAR(I_CLIENT)) {      /* how the match goes */
        short* w = (short*)(VAR(I_CLIENT) + 0xeb2); int red = sv ? p->won[0] : w[0], yellow = sv ? p->won[1] : w[1];
        p->told = 1;
        if (red >= 0 && red < 100 && yellow >= 0 && yellow < 100) say(p, counts(b, p, p->msg[M_ROUNDS], red, yellow, 0, 0), now, 0, 1800);
    } else if (now - p->tover >= p->win_ms) {
        p->over = 2; p->ticking = 0;
        if (sv && (signed char)sv[0xaff] > 0 && (p->won[0] >= (signed char)sv[0xaff] || p->won[1] >= (signed char)sv[0xaff])) {
            if (!p->time_was) p->time_was = sv[0xb01] + 1; /* the last round: the match ends as when its time is up (the */
            if ((signed char)sv[0xb01] <= 0) sv[0xb01] = 1;       /* winner is the team with more rounds) - it is up now */
            *(int*)(sv + 0x8f4) = 0xCE6E6B28; *(int*)(sv + 0x8f8) = 0;
            return;
        }
        if (sv) { p->over = 1; sift(b, p, sv); p->over = 2; ((void THIS (*)(void*)) F(I_RESTARTALL))(sv); }
        for (i = 0; i < SLOTS; i++) p->s[i].falls = 0;
        p->say = 0;
        return;
    }
    if (p->clock_ms) {
        int up[2]; up[0] = n[0] - fz[0]; up[1] = n[1] - fz[1];
        timing(b, p, scene, sv, me, lone, up, now);
        t = p->over == 0 && p->sudden_ms && p->clk && p->ticking && clock_left(p->clk) <= (int)p->sudden_ms;
        if (t && !p->sudden && me) say(p, p->msg[M_SUDDEN], now, 0, 2500);
        p->sudden = t;
    }
    for (i = 0; i < SLOTS && p->over == 0; i++) {          /* thawing: a team mate that stays next to him */
        Slot* s = &p->s[i]; int by = -1, m = 0, k, mine = i == 32, all_m = 0, host = 0; u32 help = 0;
        if (!o[i] || !s->frozen) continue;
        if (p->sudden) { s->thaw = 0; s->mate = s->secs = 0; continue; }     /* the last seconds: nobody comes out */
        for (j = SLOTS - 1; j >= 0; j--) {
            Slot* r = &p->s[j]; int dx, dz;
            if (j == i || !o[j] || !r->seen || r->frozen || TEAM(o[j]) != TEAM(o[i])) continue;
            dx = apart(r->pos[0], s->pos[0]); dz = apart(r->pos[2], s->pos[2]);
            k = over(s->pos[1], r->pos[1]);                /* (from under him too: he may be on something) */
            if (dx > 5000 || dz > 5000 || k < -(int)p->height || k > (int)p->height + 110) continue;
            if ((u32)(dx * dx + dz * dz) > p->radius * p->radius) continue;
            if (shield(p, j, o[j], now)) continue;      /* not while nothing can happen to him */
            m++; if (by < 0 || j == s->mate - 1) by = j;   /* (who came first is the one who frees him) */
            if (j == 32) mine = host = 1; else help |= 1u << j;
        }
        all_m = m;
        if (by < 0) {                                      /* his mate went away: what was thawed freezes again bit by bit */
            u32 less = p->hold_ms ? dt * p->thaw_ms / p->hold_ms + 1 : s->thaw;
            s->thaw = less < s->thaw ? s->thaw - less : 0; s->mate = s->secs = 0;
        }
        else {
            m = m > 1 && p->together ? 2 : 1;              /* two mates: half the time */
            k = s->thaw < p->thaw_ms ? (p->thaw_ms - s->thaw + 1000 * m - 1) / (1000 * m) : 0;
            if (mine && k && k < 100 && k != s->secs)      /* the seconds left, on both screens */
                say(p, counts(b, p, p->msg[M_THAWING], k, 0, 0, 0), now, 0, 1000);
            s->secs = k; s->mate = by + 1; s->second = 0;
            if (host && by != 32) s->second = 33;          /* (two names are enough, however many they are) */
            else for (k = 0; k < 32; k++) if (k != by && help >> k & 1) { s->second = k + 1; break; }
            s->thaw += dt * m;
        }
        if (sv && !s->falls && (off_roof(scene, s) || (!s->soft && !s->thaw && off_map(b, s)))) { s->falls = 1; s->t0 = now; }
        if (sv && (s->thaw >= p->thaw_ms || (alone && now - s->t0 >= alone) || (s->falls && now - s->t0 >= 10000))) {
            int id = i;
            for (j = 0; j < 32; j++) {                     /* his number on the server (this PC's own player: the host) */
                u8* q = *(u8**)(sv + 0x30) + j * 0x1028;
                if (q[0x11]) continue;
                if (q[0x10] && i == 32) id = j;
            }
            s->saver = s->thaw >= p->thaw_ms ? s->mate : 0; s->help = help; s->host = host; s->helped = all_m;
            s->thaw = 0; s->t0 = now;                      /* (asked once; again only if nothing comes of it) */
            if (id < 32) respawn(b, p, sv, id, s, now);
        }
    }
    if (!p->stdtry) standard(b, p);
    window(p, b + VIEW);
    if (p->std) window(p, p->std);
    if (me) speak(b, p, now);
    if (sv) {                                              /* the server's own reviving (its wave; with one player, at once) */
        u32 wait = alone ? alone : 60000; int m = sift(b, p, sv);             /* is off - what the bomb mode does between */
        for (i = 0; i < SLOTS && alone; i++)               /* rounds - but for who joins: he comes in at once */
            if (o[i] && p->s[i].frozen && alone - (now - p->s[i].t0) < wait) wait = alone - (now - p->s[i].t0);
        if (wait < 2000) wait = 2000;
        sv[0x91c] = !m;
        { union { float f; int i; } w; w.f = m ? 0 : (float)(int)wait; *(int*)(sv + 0xb28) = w.i; }      /* (its clock on the screen) */
    }
}
