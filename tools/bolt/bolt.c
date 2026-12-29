/* Lightning that falls: now and then a bolt strikes the floor (or the roof) under the open sky, burns whoever is there and leaves a mark.
   The server chooses where and says so to all: Servidor::SendBallMsg, a message of the game that nothing in it sends (4 bytes; a
   player's PC looks for an object by the number in it, and there is none with a negative one).  The place travels in its 22 bits,
   on a grid of 64 cm: every PC makes the same bolt from the same bits.  A second of sparks on the spot first (time to run), then the
   bolt.  Over Congelados (its section comes first) the same hit leaves him in the ice.  Who is next to it dies as by the flamethrower (the game's own burnt body, CEntity::Hit with "X-3"), by nobody: no points
   taken off.
   Drawn by a sprite of the game whose Render is ours.  No constants in memory, no globals: the code runs wherever Windows puts the
   DLL (its section's start comes in ``b``). */
#include "bolt.h"
#define F(k) (*(void**)(b + p->imp[k]))
#define VAR(k) (*(u8**)F(k))
#define THIS __attribute__((thiscall))
#define CD __attribute__((cdecl))
#define STD __attribute__((stdcall))
typedef struct { const char* s; u32 n; } CStr;
#define LIFE(o) (*(float*)((o) + 0x1b4))
#define ACT(o) (*(int*)((o) + 0xa0))
#define K(x) ({ volatile union { u32 i; float f; } u_; u_.i = ((union { float f; u32 i; }){ (float)(x) }).i; u_.f; })      /* (a number that is not kept in memory) */
#define QUADS 3300
#define PLAYERS 33                                        /* 0..31: the others by their number, 32: this PC's own */

static u32 len1(const char* s) { u32 n = 0; while (s[n]) n++; return n + 1; }
static float rt(float v) { __asm__("fsqrt" : "+t"(v)); return v; }
static void turn(float a, float* s, float* c) { __asm__("fsincos" : "=t"(*c), "=u"(*s) : "0"(a)); }
static u32 mix(u32 h) { h = (h + 1) * 0x9E3779B1u; h ^= h >> 15; h *= 0x85EBCA77u; return h ^ (h >> 13); }
static u32 rnd(P* p) { return p->rnd = mix(p->rnd); }
static float part(u32 h) { return (int)(h & 1023) * K(1 / 1024.0); }                /* 0 .. 1 */
static float side(u32 h) { return (int)(h & 1023) * K(1 / 512.0) - 1; }             /* -1 .. 1 */
static float clip(float v) { return v < 0 ? 0 : v > 1 ? 1 : v; }

static u8* player(u8* b, P* p, int i) {
    char t[4]; CStr c; int k = 0;
    if (i == 32) return VAR(I_MAINCH);
    if (i >= 10) t[k++] = '0' + i / 10;
    t[k++] = '0' + i % 10; t[k] = 0;
    c.s = t; c.n = k + 1;
    return ((u8 * CD (*)(CStr*)) F(I_OBJ))(&c);
}

static int in_pack(u8* b, P* p, const char* name) {       /* is the file in demo.vpk? (the game ends without it) */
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

static void note(u8* b, P* p, int what, int a, int c, int d, int e) {      /* a line in the notes */
    void* f; u32 now;
    if (!p->log || !(f = ((void* CD (*)(const char*, const char*)) F(I_FOPEN))((const char*)(b + p->log), (const char*)(b + p->log_how)))) return;
    now = ((u32 STD (*)(void)) F(I_TICK))();
    ((int CD (*)(void*, const char*, u32, int, int, int, int, int)) F(I_FPRINTF))(f, (const char*)(b + p->log_line), now, what, a, c, d, e);
    ((int CD (*)(void*)) F(I_FCLOSE))(f);
}

static int height(u8* b, P* p, float x, float z, float* y) {      /* the first thing under the sky there: the floor, a roof */
    float a[3], o[3];
    a[0] = x; a[1] = K(30000); a[2] = z; o[1] = 0;
    if (!((u8 CD (*)(float*, float*)) F(I_HEIGHT))(a, o)) return 0;
    *y = o[1];
    return 1;
}

/* ---- the place in 22 bits: x and z every 64 cm, from -655 to 655 m (Chalets is 210 to 350 m away from the middle) */
static int step(float v) { int i = (int)((v + K(65536)) * K(1 / 64.0)); return i < 0 ? 0 : i > 2047 ? 2047 : i; }
static float place(int i) { return (i * 64 + 32) - K(65536); }

#define KINDS 10                                          /* no map has its places so far out: what else the server says of the tornados (tornado.c, other) */
static void whirl(u8* b, P* p, float x, float z, u32 seed, u32 now);      /* tornado.c */
static void other(u8* b, P* p, int kind, int w, u32 now);
static void brew(u8* b, P* p, u8* sv, u8* me, u8* cl, u32 now);
static void blow(u8* b, P* p, u8* scene, u8* me, u8* sv, u8* cl, u32 now);
static void flock(u8* b, P* p, u8* scene, u8* me, u8* sv, u32 now);
static void harmed(u8* b, P* p, u8* sv, u8* o, float* dir, float* to, float harm, int kind);

static void strike(u8* b, P* p, int a, int w, u32 now) {  /* a bolt to come, on this PC (or a tornado: the last bit) */
    Bolt* s = p->s; int k, i, xi = (a & 127) << 4 | (w >> 12 & 15), zi = w >> 1 & 2047; u32 seed = mix(xi << 11 | zi);
    if (w & 1) { if (xi < KINDS) other(b, p, xi, zi, now); else whirl(b, p, place(xi), place(zi), seed, now); return; }
    for (k = 0; k < BOLTS; k++) if (p->s[k].on && p->s[k].seed == seed && now - p->s[k].t0 < 1500) return;      /* (told twice) */
    for (k = 1; k < BOLTS; k++) if (!p->s[k].on || (s->on && (int)(p->s[k].t0 - s->t0) < 0)) { s = &p->s[k]; if (!s->on) break; }
    s->on = 0;
    s->p[0] = place(xi); s->p[2] = place(zi);
    if (!height(b, p, s->p[0], s->p[2], &s->p[1])) return;
    for (i = 0; i < GRID * GRID; i++) {                    /* the floor round it: a step or an edge is not followed */
        float h, d;
        if (!height(b, p, s->p[0] + (i % GRID - GRID / 2) * K(80), s->p[2] + (i / GRID - GRID / 2) * K(80), &h)) h = s->p[1];
        d = h - s->p[1];
        s->h[i] = d > K(50) || d < -K(50) ? s->p[1] : h;
    }
    s->seed = seed; s->t0 = now; s->said[0] = s->said[1] = s->told = 0; s->on = 1;
    note(b, p, 3, (int)s->p[0], (int)s->p[1], (int)s->p[2], 0);
}

void CD bolt_queue(u8* b, u8* cl) {                       /* before the client's own Run, which empties it: the server's messages */
    P* p = (P*)(b + PARAMS); u8* q; int k, n; u32 now = ((u32 STD (*)(void)) F(I_TICK))();
    ((void STD (*)(void*)) F(I_ENTER))(cl + 0x618);
    q = *(u8**)(cl + 0xc7c); n = *(int*)(cl + 0xc80);
    if (q && n > 0 && n < 256)
        for (k = 0; k < n; k++) if (q[4 * k] & 0x80) strike(b, p, q[4 * k], *(u16*)(q + 4 * k + 2), now);
    ((void STD (*)(void*)) F(I_LEAVE))(cl + 0x618);
}

/* ---- the server's part */
static void harmed(u8* b, P* p, u8* sv, u8* o, float* dir, float* to, float harm, int kind) {      /* by nobody: no points taken off */
    CStr what, who; int was = *(int*)(sv + 0xb50);
    what.s = (const char*)(b + kind); what.n = len1(what.s);
    who.s = *(char**)(o + 0x18); who.n = len1(who.s);      /* (himself, as when he falls off a roof) */
    *(int*)(o + 0xb4) = 0;                                 /* (as the game does before it) */
    *(int*)(sv + 0xb50) = 0;                               /* what a suicide takes off */
    ((void THIS (*)(void*, float*, float*, float, CStr*, CStr*)) (*(u32**)o)[4])(o, dir, to, harm, &what, &who);
    *(int*)(sv + 0xb50) = was;
}

static void burn(u8* b, P* p, u8* sv, u8* me, float* at) {        /* who is there */
    int i;
    for (i = 0; i < PLAYERS; i++) {
        u8* o = player(b, p, i); float *g, dx, dz, d, y, dir[3], to[3], harm;
        if (!o || (i != 32 && o == me) || !o[0x544] || !*(char**)(o + 0x18) || LIFE(o) < 1) continue;
        g = ((float* CD (*)(int)) F(I_GETPOS))(ACT(o));
        dx = g[0] - at[0]; dz = g[2] - at[2]; d = rt(dx * dx + dz * dz);
        if (d > p->hurt || g[1] - at[1] > K(250) || at[1] - g[1] > K(250)) continue;
        if (height(b, p, g[0], g[2], &y) && y - g[1] > K(120)) continue;      /* something over his head */
        if (d <= p->kill) harm = LIFE(o) + K(60);
        else {                                             /* the game keeps him on fire (mp_LLama): the same again after 1, 2 and 3 seconds.  Never his last
                                                              point: a death by those flames would be a suicide that takes a point off his team */
            harm = p->most * (p->hurt - d) / (p->hurt - p->kill) + 1;
            y = LIFE(o) - K(2);
            if (harm > y) harm = y;
            harm *= K(0.25);
            if (harm < K(0.25)) continue;
        }
        dir[0] = d > 1 ? dx / d : 1; dir[1] = 0; dir[2] = d > 1 ? dz / d : 0;
        to[0] = g[0]; to[1] = g[1] + K(100); to[2] = g[2];
        note(b, p, 6, i, (int)d, (int)(g[1] - at[1]), (int)harm);
        harmed(b, p, sv, o, dir, to, harm, p->what);
    }
}

static int choose(u8* b, P* p, u8* me, float* at, int* xi, int* zi) {      /* under the open sky, where there are people or they start */
    u8 *o[PLAYERS], *m = VAR(I_MAIN); int n = 0, i, k; float r, s, c, y, *g;
    if ((rnd(p) >> 8) % 100 < p->near)
        for (i = 0; i < PLAYERS; i++) {
            u8* q = player(b, p, i);
            if (!q || (i != 32 && q == me) || !q[0x544]) continue;
            g = ((float* CD (*)(int)) F(I_GETPOS))(ACT(q));
            if (height(b, p, g[0], g[2], &y) && y - g[1] < K(120)) o[n++] = q;      /* (who is under a roof is left alone) */
        }
    if (n) {
        g = ((float* CD (*)(int)) F(I_GETPOS))(ACT(o[(rnd(p) >> 8) % n]));
        r = K(700) * part(rnd(p) >> 4);                    /* up to 7 m from him */
    } else {
        k = m ? *(int*)(m + 0x1a70) : 0;
        if (k <= 0) return 0;
        g = (float*)((*(u8***)(m + 0x1a68))[(rnd(p) >> 8) % (u32)k] + 0x2c);
        r = K(3500) * rt(part(rnd(p) >> 4));
    }
    turn(part(rnd(p) >> 4) * K(6.2832), &s, &c);
    *xi = step(g[0] + r * c); *zi = step(g[2] + r * s);
    at[0] = place(*xi); at[2] = place(*zi);
    if (*xi <= 0 || *xi >= 2047 || *zi <= 0 || *zi >= 2047 || !height(b, p, at[0], at[2], &at[1])) return 0;
    y = at[1] - g[1];
    if (m && p->starts > 0)                                /* (who has just come back is left alone) */
        for (i = 0; i < *(int*)(m + 0x1a70); i++) {
            const float* q = (const float*)((*(u8***)(m + 0x1a68))[i] + 0x2c);
            s = q[0] - at[0]; c = q[2] - at[2];
            if (s * s + c * c < p->starts * p->starts) return 0;
        }
    return y < K(1500) && y > -K(1200);                    /* (not down in the void, nor on the box that closes a map) */
}

static void falls(u8* b, P* p, u8* sv, u8* me, u8* cl, u32 now) {
    int k, xi, zi; float at[3];
    for (k = 0; k < WAITING; k++)
        if (p->wait[k].at && (int)(now - p->wait[k].at) >= 0) { p->wait[k].at = 0; if (p->harm && !sv[0x90c]) burn(b, p, sv, me, p->wait[k].p); }
    if (!p->every0 || (int)(now - p->next) < 0 || sv[0x90c]) return;    /* (+0x90c: the match is over) */
    if (!choose(b, p, me, at, &xi, &zi)) { p->next = now + (++p->tries % 8 ? 50 : 1000); return; }
    p->tries = 0;
    p->next = now + p->every0 + (p->every1 > p->every0 ? (rnd(p) >> 4) % (p->every1 - p->every0) : 0);
    for (k = 0; k < WAITING - 1 && p->wait[k].at; k++) ;
    p->wait[k].at = (now + p->warn) | 1; p->wait[k].p[0] = at[0]; p->wait[k].p[1] = at[1]; p->wait[k].p[2] = at[2];
    xi = 0x80 | xi >> 4 | (xi & 15) << 20; k = (xi >> 20) << 12 | zi << 1; xi &= 255;
    ((void THIS (*)(void*, int, int)) F(I_SENDBALL))(sv, (signed char)xi, k);
    note(b, p, 5, (int)at[0], (int)at[1], (int)at[2], 0);
    if (me || cl) strike(b, p, xi, k, now);                      /* (the server's own PC is not sent it) */
}

/* ---- on a player's PC */
static int sprite(u8* b, P* p, int name, u32* vt, int render) {
    CStr c; float z[3]; u8 *o, *kernel = (u8*)F(I_PACK) - 0x8a80; void* r = *(void**)(kernel + 0xbee20); int k;
    c.s = (const char*)(b + name); c.n = len1(c.s);
    z[0] = z[1] = z[2] = 0;
    o = ((u8 * CD (*)(CStr*, float*, float, float)) F(I_SPRITE))(&c, z, 1, 1);
    if (!o) return 0;
    k = *(int*)(o + 0x8c); o[0x20] = 1;                    /* seen from both sides: its material again */
    *(int*)(o + 0x8c) = ((int THIS (*)(void*, void*))(kernel + 0x31d40))(r, o + 0x14);
    ((void THIS (*)(void*, int))(kernel + 0x32060))(r, k);
    for (k = 0; k < VT; k++) vt[k] = (*(u32**)o)[k];
    vt[9] = (u32)(b + render);
    *(u32**)o = vt;
    return (int)o;
}

static int most_of(P* p) { return p->tw_more[1] ? 3 : p->tw_more[0] ? 2 : 1; }      /* tornados there can be at the same time */

static void prepare(u8* b, P* p, u8* cl) {                /* the sprite that draws, the sounds, the messages */
    int k, i;
    if (!p->looked) {
        p->looked = 1;
        p->plain = !in_pack(b, p, (const char*)(b + p->tex));      /* (then with a smoke of the game's players, which is always there) */
        if ((p->verts = ((void* CD (*)(u32)) F(I_NEW))(QUADS * (4 * 36 + 12)))) {
            p->idx = (u16*)((u8*)p->verts + QUADS * 4 * 36);
            for (k = 0; k < QUADS; k++) for (i = 0; i < 6; i++) p->idx[6 * k + i] = 4 * k + (i < 3 ? i : i == 3 ? 2 : i == 4 ? 1 : 3);
            p->spr = sprite(b, p, p->plain ? p->spare_name : p->spr_name, p->svt, 24);
            for (k = 0; k < LOOKS; k++)
                if (p->tw_on && p->tw_tex[k]) {
                    p->tw_plain[k] = !in_pack(b, p, (const char*)(b + p->tw_tex[k]));
                    p->tw_sprite[k] = sprite(b, p, p->tw_plain[k] ? p->spare_name : p->tw_tex[k] + 5, p->tvt, 32);      /* (it lends its picture: the first one draws all) */
                }
        }
        note(b, p, 2, !p->plain, p->spr != 0, p->verts != 0, in_pack(b, p, (const char*)(b + p->snd_file[2])));
        for (k = 0; k < 2; k++)
            if (in_pack(b, p, (const char*)(b + p->snd_file[2 * k])) && in_pack(b, p, (const char*)(b + p->snd_file[2 * k + 1]))) {
                CStr c; c.s = (const char*)(b + p->snd_name[k]); c.n = len1(c.s);
                p->snd[k] = ((int CD (*)(CStr*, int, float, float)) F(I_LOADSND))(&c, 1, k ? K(4000) : K(900), k ? K(60000) : K(7000));
            }
        for (i = 0; i < most_of(p); i++)                   /* each one its own: two can be of the same strength */
            for (k = 0; k < LEVELS; k++)
                if (p->tw_on && p->tw_snd[k] && in_pack(b, p, (const char*)(b + p->tw_file[k][0])) && in_pack(b, p, (const char*)(b + p->tw_file[k][1]))) {
                    CStr c; c.s = (const char*)(b + p->tw_snd[k]); c.n = len1(c.s);
                    p->tw_sound[i][k] = ((int CD (*)(CStr*, int, float, float)) F(I_LOADSND))(&c, 1, p->lv[k].near_, p->lv[k].far_);
                }
        if (p->tw_on && p->tw_siren && in_pack(b, p, (const char*)(b + p->sr_file[0])) && in_pack(b, p, (const char*)(b + p->sr_file[1]))) {
            CStr c; c.s = (const char*)(b + p->sr_name); c.n = len1(c.s);
            p->sr_snd = ((int CD (*)(CStr*, int, float, float)) F(I_LOADSND))(&c, 1, K(4000), K(60000));
        }
    }
    if (cl && *(u32**)cl != &p->cvt[1]) {
        u32* v = *(u32**)cl;
        for (k = 0; k < 5; k++) p->cvt[k] = v[k - 1];      /* (four functions, and what is before them) */
        p->cold = v; p->crun = v[1]; p->cvt[2] = (u32)(b + 16); p->cl = cl;
        *(u32**)cl = &p->cvt[1];
    }
}

void CD bolt_tick(u8* b, u8* scene) {
    P* p = (P*)(b + PARAMS); u8 *me = VAR(I_MAINCH), *sv = VAR(I_SERVER), *cl = VAR(I_CLIENT); int k;
    u32 now = ((u32 STD (*)(void)) F(I_TICK))();
    if (!p->begun) { p->begun = 1; p->rnd = mix(now ^ (u32)scene); p->next = now + p->first; p->tw_next = now + p->tw_first; p->alive = p->beat = now; note(b, p, 1, sv != 0, cl != 0, me != 0, 0); }
    if (p->log && now - p->beat > 10000) { p->beat = now; note(b, p, 7, (sv != 0) | (cl != 0) << 1 | (me != 0) << 2, p->looks, p->drawn, p->spr != 0); }
    if (sv) { falls(b, p, sv, me, cl, now); brew(b, p, sv, me, cl, now); }
    if (!me && !cl) { flock(b, p, scene, 0, sv, now); return; }
    prepare(b, p, cl);
    blow(b, p, scene, me, sv, cl, now);
    if (sv) flock(b, p, scene, me, sv, now);
    for (k = 0; k < BOLTS; k++) {
        Bolt* s = &p->s[k]; int t = now - s->t0; float *g, dx, dz;
        if (!s->on) continue;
        if (t >= (int)(p->warn + p->mark)) { s->on = 0; continue; }
        if (!s->said[0]) { s->said[0] = 1; if (p->snd[0] > 0) ((void CD (*)(int, float*, int)) F(I_PLAY3D))(p->snd[0], s->p, 0); }
        if (!s->told && t > (int)p->warn + 100) { s->told = 1; note(b, p, 4, p->looks, p->drawn, p->spr ? *(u32**)p->spr == p->svt : -1, k); }
        if (s->said[1] || !me || t < (int)p->warn) continue;
        g = ((float* CD (*)(int)) F(I_GETPOS))(ACT(me));
        dx = g[0] - s->p[0]; dz = g[2] - s->p[2];          /* the thunder comes at 340 m a second */
        if (t - (int)p->warn < (int)(rt(dx * dx + dz * dz) * K(1 / 34.0))) continue;
        s->said[1] = 1;
        if (p->snd[1] > 0) ((void CD (*)(int, float*, int)) F(I_PLAY3D))(p->snd[1], s->p, 0);
    }
}

void CD bolt_bye(u8* b, u8* scene) {                      /* the scene ends */
    P* p = (P*)(b + PARAMS); u8* cl = VAR(I_CLIENT); int k;
    if (cl && cl == p->cl && *(u32**)cl == &p->cvt[1]) *(u32**)cl = p->cold;
    if (p->spr) ((void CD (*)(int)) F(I_REMOVE))(p->spr);
    for (k = 0; k < LOOKS; k++) { if (p->tw_sprite[k]) ((void CD (*)(int)) F(I_REMOVE))(p->tw_sprite[k]); p->tw_sprite[k] = 0; }
    for (k = 0; k < MANY * LEVELS; k++) {
        int* h = &p->tw_sound[k / LEVELS][k % LEVELS];
        if (*h > 0) { ((void CD (*)(int)) F(I_STOP))(*h); ((void CD (*)(int)) F(I_FREESND))(*h); }
        *h = 0;
    }
    for (k = 0; k < MANY; k++) p->tw[k].on = p->tw_heard[k] = 0;
    p->held = 0; p->tw_left = p->tw_born = p->warned = 0;
    if (p->sr_snd > 0) { ((void CD (*)(int)) F(I_STOP))(p->sr_snd); ((void CD (*)(int)) F(I_FREESND))(p->sr_snd); }
    p->sr_snd = p->sr_at = 0;
    for (k = 0; k < 2; k++) { if (p->snd[k] > 0) ((void CD (*)(int)) F(I_FREESND))(p->snd[k]); p->snd[k] = 0; }
    if (p->verts) ((void CD (*)(void*)) F(I_DELETE))(p->verts);
    for (k = 0; k < BOLTS; k++) p->s[k].on = 0;
    for (k = 0; k < WAITING; k++) p->wait[k].at = 0;
    p->spr = 0; p->verts = 0; p->cl = 0; p->begun = p->looked = 0;
}

/* ---- the drawing.  vtoy_rayo.tex, 512 x 512: the bolt's section (0 .. 256, 0 .. 128: along u, across v), a round glow (256 .. 512, 0 .. 256),
   the mark's embers (0 .. 128, 128 .. 256), a spark (128 .. 256, 128 .. 256), the burnt mark (0 .. 256, 256 .. 512), smoke (256 .. 512, 256 .. 512) */
typedef struct { float p[3], n[3]; u32 c; float u, v; } V;
typedef struct { P* p; const float *c, *m; V* v; int first; float far; int plain; } D;      /* c: the camera's place, m: its axes (columns side, up, ahead) */
typedef void THIS Draw(void*, int, int, V*, u16*, int, int, int, int, int, int, int, int, int, int);
#define ADD 0x53000004                                    /* texture x colour, added; no fog */
#define OVER 0x51000004                                   /* the same, laid over */

static void corner(D* d, float x, float y, float z, int u, int v, u32 c) {      /* u, v in pixels */
    V* q = d->v++;
    q->p[0] = x; q->p[1] = y; q->p[2] = z;
    q->n[0] = 0; q->n[1] = 1; q->n[2] = 0;
    if (d->plain == 2) { q->c = c; q->u = (float)(u & 255) * K(1 / 256.0); q->v = (float)(v & 255) * K(1 / 256.0); return; }      /* the tornado, without its picture */
    if (d->plain) {                                        /* the whole of the game's smoke (white) for each part of ours */
        int w = v < 128 && u < 256 ? 256 : v < 256 && u < 256 ? 128 : 256, h = v < 128 && u < 256 ? 128 : w;
        if (v >= 256 && u < 256) c &= 0xff000000;          /* the mark */
        if (h == 128 && w == 128 && u < 128) c = (c & 0xff000000) | 0xff7020;      /* what still burns in it */
        q->c = c; q->u = (float)(u & (w - 1)) / (float)w; q->v = (float)(v & (h - 1)) / (float)h;
        return;
    }
    q->c = c; q->u = u * K(1 / 512.0); q->v = v * K(1 / 512.0);
}
static int room(D* d, int quads) { return (int)(d->v - (V*)d->p->verts) + 4 * quads <= QUADS * 4; }
static u32 tint(u32 rgb, float a) { return (u32)(int)(clip(a) * K(255)) << 24 | rgb; }

static void face(D* d, const float* at, float r, float spin, int u, int v, int size, u32 c) {      /* a square that looks at the camera */
    float s, k; int i; const float* m = d->m;
    if (!room(d, 1)) return;
    turn(spin, &s, &k); s *= r; k *= r;
    for (i = 0; i < 4; i++) {
        float a = i & 1 ? 1 : -1, e = i & 2 ? 1 : -1, x = a * k - e * s, y = a * s + e * k;
        corner(d, at[0] + m[0] * x + m[1] * y, at[1] + m[4] * x + m[5] * y, at[2] + m[8] * x + m[9] * y,
               u + 2 + (i & 1 ? size - 4 : 0), v + 2 + (i & 2 ? 0 : size - 4), c);
    }
}

static void ribbon(D* d, float (*q)[3], int n, float w0, float w1, u32 c0, u32 c1) {      /* a line of light through n points, towards the camera */
    float A[3], B[3]; int i, j;
    if (!room(d, n - 1)) return;
    for (i = 0; i < n; i++) {
        const float *f = q[i ? i - 1 : 0], *t = q[i < n - 1 ? i + 1 : i], *o = q[i]; float T[3], E[3], S[3], l, w = w0 + (w1 - w0) * i / (n - 1);
        for (j = 0; j < 3; j++) { T[j] = t[j] - f[j]; E[j] = o[j] - d->c[j]; }
        S[0] = T[1] * E[2] - T[2] * E[1]; S[1] = T[2] * E[0] - T[0] * E[2]; S[2] = T[0] * E[1] - T[1] * E[0];
        l = rt(S[0] * S[0] + S[1] * S[1] + S[2] * S[2]) + K(0.001);
        for (j = 0; j < 3; j++) S[j] *= w / l;
        if (i) {
            u32 a = i * 2 > n ? c1 : c0;
            int u0 = i & 1 ? 4 : 252, u1 = 256 - u0;
            corner(d, A[0], A[1], A[2], u0, 2, c0); corner(d, B[0], B[1], B[2], u0, 126, c0);
            corner(d, o[0] + S[0], o[1] + S[1], o[2] + S[2], u1, 2, a); corner(d, o[0] - S[0], o[1] - S[1], o[2] - S[2], u1, 126, a);
            c0 = a;
        }
        for (j = 0; j < 3; j++) { A[j] = o[j] + S[j]; B[j] = o[j] - S[j]; }
    }
}

static void crooked(float (*q)[3], int n, float amp, u32 h) {     /* q[0] and q[n] are there: the points in between (n a power of 2) */
    int s, i, j; float len = 0, x;
    for (j = 0; j < 3; j++) { x = q[n][j] - q[0][j]; len += x * x; }
    len = rt(len) * amp;
    for (s = n; s > 1; s >>= 1, len *= K(0.55))
        for (i = s / 2; i < n; i += s)
            for (j = 0; j < 3; j++) { h = mix(h); q[i][j] = (q[i - s / 2][j] + q[i + s / 2][j]) * K(0.5) + side(h >> 7) * (j == 1 ? len * K(0.35) : len); }
}

static void carpet(D* d, Bolt* s, float cell, float up, int u, int v, int size, u32 c) {      /* on the floor, following it */
    int i, j; float to = cell * K(1 / 80.0);
    if (!room(d, (GRID - 1) * (GRID - 1))) return;
    for (i = 0; i < (GRID - 1) * (GRID - 1); i++)
        for (j = 0; j < 4; j++) {
            int x = i % (GRID - 1) + (j & 1), z = i / (GRID - 1) + (j >> 1);
            float y = to > 1 ? s->p[1] : s->h[z * GRID + x];
            corner(d, s->p[0] + (x - GRID / 2) * cell, y + up, s->p[2] + (z - GRID / 2) * cell,
                   u + 2 + x * (size - 4) / (GRID - 1), v + 2 + z * (size - 4) / (GRID - 1), c);
        }
}

static void with(u8* kernel, D* d, int spr, int layer, int flags) {  /* what there is since the last one */
    P* p = d->p; int n = (int)(d->v - (V*)p->verts) - d->first;
    if (n > 0)
        (*(Draw*)(kernel + 0x324d0))(*(void**)(kernel + 0xbee20), layer, *(int*)(spr + 0x8c), (V*)p->verts + d->first, p->idx, 0, n / 4 * 6, n, 0, 0, 0, 0, 0, 0, flags);
    d->first += n; p->drawn += n;
}
static void out(u8* kernel, D* d, int layer, int flags) { with(kernel, d, d->p->spr, layer, flags); }

static void bolt(D* d, Bolt* s, float light, float dist) {        /* the channel and its branches: the same on every PC */
    float q[65][3], e[17][3], wide = K(70) + dist * K(0.012); int k, j; u32 h = s->seed;
    q[0][0] = s->p[0] + side(h >> 3) * K(1300); q[0][1] = s->p[1] + K(6500); q[0][2] = s->p[2] + side(h >> 13) * K(1300);
    for (j = 0; j < 3; j++) q[64][j] = s->p[j];
    crooked(q, 64, K(0.12), h);
    ribbon(d, q, 65, wide * K(1.3), wide, tint(0xffffff, light), tint(0xffffff, light));
    for (k = 0; k < 6; k++) {
        const float* f; float down, a;
        h = mix(h); f = q[6 + 9 * k + (h & 7)];
        down = (f[1] - s->p[1]) * (K(0.25) + K(0.4) * part(h >> 4)); a = part(h >> 14) * K(6.2832);
        turn(a, &e[16][0], &e[16][2]);
        for (j = 0; j < 3; j++) e[0][j] = f[j];
        e[16][0] = f[0] + e[16][0] * down * K(0.7); e[16][2] = f[2] + e[16][2] * down * K(0.7); e[16][1] = f[1] - down;
        crooked(e, 16, K(0.16), h ^ 77);
        ribbon(d, e, 17, wide * K(0.6), wide * K(0.2), tint(0xd8e4ff, light * K(0.75)), tint(0xc0d4ff, light * K(0.35)));
    }
}

#include "tornado.c"

void CD bolt_draw(u8* b, u8* eng) {
    P* p = (P*)(b + PARAMS); u8 *kernel, *cam; D d; int k, i, j; u32 now; float flash = 0;
    p->looks++;
    if (!p->spr || !p->verts || !eng) return;
    kernel = (u8*)F(I_PACK) - 0x8a80;
    cam = *(u8**)(eng + 0x33c);
    if (cam) cam = *(u8**)(cam + 0xc);
    if (!cam) return;
    now = ((u32 STD (*)(void)) F(I_TICK))();
    d.p = p; d.v = (V*)p->verts; d.first = 0; d.plain = p->plain; d.c = (const float*)(cam + 0xc4); d.far = *(float*)(cam + 0xe8);
    d.m = (*(float* THIS (*)(void*))(kernel + 0x20fe0))(cam);
    for (k = 0; k < MANY; k++)
        if (p->tw[k].on && p->tw_sprite[p->tw[k].look]) { d.plain = p->tw_plain[p->tw[k].look] * 2; funnel(kernel, &d, &p->tw[k], now); d.plain = p->plain; }
    for (k = 0; k < BOLTS; k++) {
        Bolt* s = &p->s[k]; float x, y, z, dist, q[9][3], light, a, up; int t = now - s->t0, layer;
        if (!s->on) continue;
        x = s->p[0] - d.c[0]; y = s->p[1] - d.c[1]; z = s->p[2] - d.c[2]; dist = rt(x * x + y * y + z * z);
        layer = 11 + (int)(dist * K(256) / d.far);         /* (its turn among what is drawn, as the game's sprites) */
        if (layer > 255) layer = 255;
        up = K(3) + dist * K(0.004);
        if (t < (int)p->warn) {                            /* sparks on the spot, more and more */
            if (p->quiet) continue;
            a = (float)t / (float)(int)p->warn;
            for (i = 0; i < 3 + (int)(a * K(5)); i++) {
                u32 h = mix(s->seed ^ (u32)(t / 60 * 8 + i)); float r = K(40) + a * K(90), sn, cs;
                if ((h >> 28) < 4) continue;
                turn(part(h) * K(6.2832), &sn, &cs);
                for (j = 0; j < 3; j++) q[0][j] = s->p[j] + (j == 1 ? K(4) : 0);
                q[4][0] = q[0][0] + sn * r; q[4][2] = q[0][2] + cs * r; q[4][1] = q[0][1] + (i & 1 ? r * (K(0.4) + a) * part(h >> 10) : K(2));
                crooked(q, 4, K(0.3), h);
                ribbon(&d, q, 5, K(7), K(3), 0xffffffff, 0xa0c0d0ff);
            }
            q[0][0] = s->p[0]; q[0][1] = s->p[1] + K(12); q[0][2] = s->p[2];
            face(&d, q[0], K(50) + a * K(130), 0, 256, 0, 256, tint(0x90b0ff, (K(0.3) + K(0.6) * a) * (t / 60 & 1 ? 1 : K(0.7))));
            carpet(&d, s, K(80), up, 256, 0, 256, tint(0x80a4ff, K(0.5) * a));
            out(kernel, &d, layer, ADD);
            continue;
        }
        t -= p->warn;
        a = clip((int)(p->mark - t) * K(1 / 6000.0)) * clip((K(9000) - dist) * K(1 / 4000.0));      /* the mark: it fades, and far away */
        if (a > 0) carpet(&d, s, K(80), up, 0, 256, 256, tint(0xffffff, a));
        if (t < 10000)                                     /* its smoke */
            for (i = 0; i < 8; i++) {
                int l = t - 150 - i * 700; float f = l * K(1 / 4000.0); u32 h = mix(s->seed + i);
                if (l <= 0 || l >= 4000) continue;
                q[0][0] = s->p[0] + side(h) * K(40) + f * K(60); q[0][1] = s->p[1] + K(25) + f * K(260); q[0][2] = s->p[2] + side(h >> 10) * K(40);
                face(&d, q[0], K(35) + f * K(90), part(h >> 20) * K(6) + f, 256, 256, 256, tint(0x8c8c90, K(0.5) * clip(f * K(6)) * (1 - f)));
            }
        out(kernel, &d, layer, OVER);
        light = t < 70 ? 1 : t < 110 ? K(0.3) : t < 180 ? K(0.95) : t < 480 ? (480 - t) * K(1 / 320.0) : 0;
        if (light > 0) {
            float f = clip(K(1.1) - dist * K(1 / 20000.0));
            bolt(&d, s, light, dist);
            q[0][0] = s->p[0]; q[0][1] = s->p[1] + K(90); q[0][2] = s->p[2];
            face(&d, q[0], K(480), 0, 256, 0, 256, tint(0xc8d8ff, light));
            face(&d, q[0], K(180), 0, 256, 0, 256, tint(0xffffff, light));
            carpet(&d, s, K(320), up + K(3), 256, 0, 256, tint(0xc0d2ff, light * K(0.8)));
            if (f * light > flash) flash = f * light;
        }
        if (t < 2800) carpet(&d, s, K(80), up + 1, 0, 128, 128, tint(0xffffff, (2800 - t) * K(1 / 2200.0)));      /* what still burns in it */
        if (t < 900)                                       /* what jumps off the floor */
            for (i = 0; i < 26; i++) {
                u32 h = mix(s->seed ^ (i * 977)); float w = t * K(0.001), v = K(250) + K(550) * part(h >> 6), sn, cs;
                turn(part(h >> 16) * K(6.2832), &sn, &cs);
                q[0][0] = s->p[0] + sn * v * w; q[0][2] = s->p[2] + cs * v * w;
                q[0][1] = s->p[1] + K(5) + (K(200) + K(500) * part(h)) * w - K(490) * w * w;
                if (q[0][1] < s->p[1]) continue;
                face(&d, q[0], K(5) + K(3) * part(h >> 3), part(h) * K(6), 128, 128, 128, tint(i & 1 ? 0xffd890 : 0xd8e8ff, 1 - t * K(1 / 900.0)));
            }
        out(kernel, &d, layer, ADD);
    }
    if (flash > 0 && room(&d, 1)) {                        /* the whole view, for a moment */
        float n = *(float*)(cam + 0xe4) * K(2) + K(2), r = n * K(3);
        for (i = 0; i < 4; i++) {
            float a = i & 1 ? r : -r, e = i & 2 ? r : -r; const float *m = d.m, *c = d.c;
            corner(&d, c[0] + m[2] * n + m[0] * a + m[1] * e, c[1] + m[6] * n + m[4] * a + m[5] * e, c[2] + m[10] * n + m[8] * a + m[9] * e,
                   384, 128, tint(0xd8e4ff, flash * K(0.45)));      /* (the middle of the glow: white) */
        }
        out(kernel, &d, 11, ADD);
    }
}
