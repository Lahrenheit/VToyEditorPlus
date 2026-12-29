/* The snow's flakes: made, moved and drawn here, before each frame of vtShower::Render (vtKernel), which has no drops
   left of its own (it only keeps the wind's volume).
   The game's shower makes its drops 7 m above the camera and takes each back for a new one 37 frames later (3000 drops,
   80 a frame): rain is on the floor by then, a snowflake had come down 2 m - they were only seen high up in the sky.  Here
   the flakes fill a box round the camera and never end: each has its place by the clock, and what leaves the box by one
   side comes in by the other.  And the game draws a drop stretched along its fall, only in the middle of a wide screen,
   with the picture its material was registered with (changing the shower's picture later did nothing: rain drops).  Here
   the material is registered again with the flakes' picture (four crystals), and each flake faces the camera, turns
   slowly and has its own size and crystal; none under a roof or the floor (the shower's own map of heights).
   Rain and sand go the same way (their picture, their speed): a drop, a grain (K_LEN > 0) is not turned but laid along its
   way as it is seen, 1 + K_LEN times as long as wide, the top of its picture ahead; and K_BIGN of each 64 are big (the
   sandstorm's clouds of dust: K_BIGS times the size, K_BIGA of the strength, turning slowly; the upper two pictures,
   the grains the lower two).
   No constants in memory (they come in S.k, written by vtoy/dllpatch.py), no globals: tools/snow/build.sh. */
typedef unsigned int u32; typedef unsigned char u8;
#define CD __attribute__((cdecl))
#define STD __attribute__((stdcall))
#define THIS __attribute__((thiscall))
#define W_PACK 0xebc
#define W_TICK 0xec4
#define W_ON 0xec8
#define W_OFF 0xecc
#define STATE 0x2f00
#define MOST 1300                                          /* quads a frame: the engine copies them in one go into a buffer of
                                                              0x40000 bytes (1820 quads of 144) and 0x2000 indices (1365
                                                              quads) - more closed the game */
enum { K_W, K_IW, K_H, K_IH, K_UP, K_MUL, K_HALF, K_MS, K_U10, K_SWAY, K_SMOOTH, K_EDGE, K_NEAR, K_VAR, K_SIZE, K_SMIN, K_SVAR,
       K_SLOPEX, K_SLOPEY, K_GRID, K_SPIN, K_ALPHA, K_U0, K_U1, K_FAR,
       K_LEN, K_BIGN, K_BIGS, K_BIGA, K_N };
typedef struct { u32 sh; int n; u32 t0, last; double t; float dt; int more, div, cells; float k[K_N]; } S;
typedef struct { float p[3], n[3]; u32 c; float u, v; } V;
typedef void* CD Get(u32); typedef void CD Rel(void*); typedef u32 STD Tick(void); typedef int THIS Reg(void*, void*);
typedef void THIS Unreg(void*, int);
typedef void THIS Draw(void*, int, int, V*, unsigned short*, int, int, int, int, int, int, int, int, int, int);
#define I(o) (*(int*)(sh + (o)))
#define FL(o) (*(float*)(sh + (o)))

static u32 mix(u32 h) { h = (h + 1) * 0x9E3779B1u; h ^= h >> 15; h *= 0x85EBCA77u; return h ^ (h >> 13); }
static double ab(double v) { double r; __asm__("fabs" : "=t"(r) : "0"(v)); return r; }
static double rt(double v) { double r; __asm__("fsqrt" : "=t"(r) : "0"(v)); return r; }
static double sn(double v) { double r; __asm__("fsin" : "=t"(r) : "0"(v)); return r; }
static double cs(double v) { double r; __asm__("fcos" : "=t"(r) : "0"(v)); return r; }
static double into(double d, float w, float iw) {          /* d brought into 0 .. w */
    double q = d * iw; int n = (int)q;
    if (q < n) n--;
    return d - (double)n * w;
}

static void begin(S* s, u8* sh, u8* kernel) {              /* a new shower: its drops off, the flakes' picture registered */
    void* r = *(void**)(kernel + 0xbee20); int m;
    s->n = I(0x98) * s->more / s->div;
    I(0x98) = I(0x9c) = 0;                                 /* (its room - 3000 quads and their triangles - is used here) */
    m = (*(Reg*)(kernel + 0x31d40))(r, sh + 0x14);
    s->cells = m != I(0x3d18c);                            /* (the same: the picture was not there, the drop stays) */
    (*(Unreg*)(kernel + 0x32060))(r, I(0x3d18c));
    I(0x3d18c) = m;
}

void CD flakes(u8* b, u8* sh, u8* eng) {
    S* s = (S*)(b + STATE); const float* k = s->k;
    u8* kernel = *(u8**)(b + *(int*)(b + W_PACK)) - 0x8a80;
    u32 now = (*(Tick**)(b + *(int*)(b + W_TICK)))(), on = *(u32*)(b + W_ON), off = *(u32*)(b + W_OFF);
    double t, q, e, vx, vy, vz, vl; float sway[64]; const float *c, *m; u8* cam; int i, j, lim, vis = 0; V* v;
    if (s->sh != (u32)sh || I(0x98)) {
        begin(s, sh, kernel);
        s->sh = (u32)sh; s->t0 = s->last = now; s->t = 0; s->dt = 0;
    }
    if (!eng) return;                                      /* (fix_shower, right after the shower is made) */
    /* the clock, without GetTickCount's 15 ms steps */
    s->dt += ((int)(now - s->last) - s->dt) * k[K_SMOOTH]; s->last = now;
    s->t += s->dt * k[K_MS];
    e = (int)(now - s->t0) * k[K_MS] - s->t;
    s->t += ab(e) > k[K_HALF] ? e : e * k[K_SMOOTH] * k[K_HALF];
    t = s->t;
    q = 1;
    if (off) {                                             /* it stops now and then, coming and going in 4 s */
        int x = (now - s->t0 + 4000) % (on + off), l = (int)on - x;
        if (l < 0) l = 0;
        if (l > x) l = x;
        if (l > 4000) l = 4000;
        q = (double)l * k[K_MS] * k[K_HALF] * k[K_HALF];
    }
    FL(0xcc) = q;                                          /* (the wind's volume) */
    lim = (int)(q * s->n);
    cam = *(u8**)(eng + 0x33c);
    if (cam) cam = *(u8**)(cam + 0xc);
    if (!cam || !sh[0x6c]) return;
    m = (*(float* THIS (*)(void*))(kernel + 0x20fe0))(cam);    /* its axes: columns 0 (side), 1 (up), 2 (ahead) */
    c = (const float*)(cam + 0xc4);
    for (i = 0; i < 64; i++) sway[i] = sn((i & 1 ? t : t * k[K_HALF]) + i) * k[K_SWAY];
    v = *(V**)(sh + 0x3d184);
    vx = FL(0x80); vy = FL(0x84); vz = FL(0x88); vl = rt(vx * vx + vy * vy + vz * vz);
    for (i = 0; i < lim && vis < MOST; i++) {
        u32 h = mix(i), g; double a, x, y, z, r, f, d, sx, sy, wx, wz, size, len, xa, xb, ya, yb; int gx, gz, big; float ground, u0, v0;
        g = mix(h);
        a = (1 + ((int)(g & 1023) * k[K_U10] - k[K_HALF]) * k[K_VAR]) * k[K_MUL] * t;
        x = into((int)(h & 1023) * k[K_U10] * k[K_W] + FL(0x80) * a + sway[g >> 26] - c[0], k[K_W], k[K_IW]) - k[K_W] * k[K_HALF];
        z = into((int)(h >> 10 & 1023) * k[K_U10] * k[K_W] + FL(0x88) * a + sway[g >> 20 & 63] - c[2], k[K_W], k[K_IW]) - k[K_W] * k[K_HALF];
        y = into((int)(h >> 20 & 1023) * k[K_U10] * k[K_H] + (int)(g >> 10 & 1023) * k[K_U10] + FL(0x84) * a - c[1], k[K_H], k[K_IH]) - k[K_H] * k[K_HALF] + k[K_UP];
        d = x * m[2] + y * m[6] + z * m[10];               /* seen? */
        if (d < k[K_HALF]) continue;
        sx = x * m[0] + y * m[4] + z * m[8]; sy = x * m[1] + y * m[5] + z * m[9];
        size = (k[K_SMIN] + (int)((g >> 14 & 63) << 4) * k[K_U10] * k[K_SVAR]) * k[K_SIZE];
        big = (int)(g >> 8 & 63) < (int)k[K_BIGN];
        if (big) size *= k[K_BIGS];
        len = size + size * k[K_LEN];
        if (ab(sx) > d * k[K_SLOPEX] + len || ab(sy) > d * k[K_SLOPEY] + len) continue;
        wx = c[0] + x; wz = c[2] + z;                      /* under a roof or the floor? */
        gx = (int)((wx - FL(0x74) + FL(0xa8) * k[K_HALF]) * k[K_GRID] / FL(0xa8));
        gz = (int)((wz - FL(0x7c) + FL(0xac) * k[K_HALF]) * k[K_GRID] / FL(0xac));
        ground = 0;
        if (gx >= 0 && gx < 250 && gz >= 0 && gz < 250) ground = *(float*)(sh + 0xec + 4 * (gx * 250 + gz));
        if (c[1] + y - size * k[K_HALF] * (big ? k[K_HALF] : 1) < ground) continue;
        f = ab(x) > ab(z) ? ab(x) : ab(z);                 /* fading at the sides of the box ... */
        f = (k[K_HALF] - f * k[K_IW]) * k[K_EDGE];
        if (f > 1) f = 1;
        r = (x * x + y * y + z * z) * k[K_NEAR];           /* ... and right before the eyes */
        if (big) r *= k[K_HALF] * k[K_HALF] * k[K_HALF];
        if (r < 1) f *= r;
        if (big) f *= k[K_BIGA];
        j = (int)(f * k[K_ALPHA]);
        if (j < 4) continue;
        a = t * k[K_SPIN] * ((int)(g >> 8 & 1023) * k[K_U10] - k[K_HALF]) + (int)(h >> 25);
        if (k[K_LEN] > 0 && !big) {                        /* along its way: how its place on the screen moves */
            e = (vx * m[2] + vy * m[6] + vz * m[10]) / d;
            xa = vx * m[0] + vy * m[4] + vz * m[8] - sx * e; xb = vx * m[1] + vy * m[5] + vz * m[9] - sy * e;
            f = rt(xa * xa + xb * xb) + k[K_MS];
            ya = -xa / f; yb = -xb / f; f /= vl + k[K_MS];
            if (f > 1) f = 1;
            xa = yb * size; xb = -ya * size;
            len = size + size * k[K_LEN] * f; ya *= len; yb *= len;
        } else { xa = yb = cs(a) * size; xb = sn(a) * size; ya = -xb; }
        u0 = v0 = 0;
        if (s->cells) { u0 = (int)(g >> 5 & 1) * k[K_HALF]; v0 = (int)(k[K_BIGN] > 0 ? !big : g >> 6 & 1) * k[K_HALF]; }
        for (a = 0, gx = 0; gx < 4; gx++, v++) {           /* its corners, in the order of the game's quads */
            double A = gx & 2 ? -xa : xa, B = gx & 2 ? -xb : xb;      /* (+,+) (+,-) (-,+) (-,-), turned */
            if (gx & 1) { A -= ya; B -= yb; } else { A += ya; B += yb; }
            for (gz = 0; gz < 3; gz++) {
                v->p[gz] = (gz == 0 ? wx : gz == 1 ? c[1] + y : wz) + m[4 * gz] * A + m[4 * gz + 1] * B;
                v->n[gz] = -m[4 * gz + 2];
            }
            v->c = (u32)j << 24 | 0xffffff;
            if (s->cells) { v->u = u0 + (gx & 2 ? k[K_U1] : k[K_U0]); v->v = v0 + (gx & 1 ? k[K_U0] : k[K_U1]); }
            else { v->u = gx & 2 ? 1 : 0; v->v = gx & 1 ? 0 : 1; }
        }
        vis++;
    }
    if (!vis) return;
    i = (int)(k[K_FAR] / *(float*)(cam + 0xe8)) + 11;      /* (its turn among what is drawn, as the game's rain) */
    if (i > 255) i = 255;
    (*(Draw*)(kernel + 0x324d0))(*(void**)(kernel + 0xbee20), i, I(0x3d18c), *(V**)(sh + 0x3d184), *(unsigned short**)(sh + 0x3d188),
                                 0, vis * 6, vis * 4, 0, 0, 0, 0, 0, 0, 0);
}
