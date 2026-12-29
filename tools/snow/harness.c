/* Runs flakes.bin natively (32-bit Linux) in a fake vtKernel: what it draws, frame after frame.  Built by
   tests/test_snowflakes.py; with an argument it writes the quads of a frame to its output. */
#include "code.h"
typedef unsigned int u32; typedef unsigned char u8;
static u8 sec[0x3000] __attribute__((aligned(4096))), sh[0x3d200], eng[0x400], world[64], cam[0x200], kern[0xc0000] __attribute__((aligned(4096)));
#ifndef SPEED
#define SPEED 36, -150, 27
#endif
static const float speed[3] = { SPEED };
static int fails, ndraw, nreg, nunreg, same, late; static u32 now_ms;
static void sys_write(const void* s, int n) { int r; __asm__ volatile("int $0x80" : "=a"(r) : "a"(4), "b"(1), "c"(s), "d"(n) : "memory"); }
static void puts_(const char* s) { int n = 0; while (s[n]) n++; sys_write(s, n); sys_write("\n", 1); }
static void putn(int v) { char t[12]; int i = 11; t[i] = '\n'; do { t[--i] = '0' + v % 10; v /= 10; } while (v); sys_write(t + i, 12 - i); }
#define CHECK(c, m) do { if (!(c)) { puts_(m); fails++; } } while (0)
static u32 __attribute__((stdcall)) tick(void) { return now_ms; }
static u32 s_tick = (u32)tick, s_pack = (u32)kern + 0x8a80;
#define I(o) (*(int*)(sh + (o)))
#define F(o) (*(float*)(sh + (o)))
typedef struct { float p[3], n[3]; u32 c; float u, v; } V;
static V verts[12000]; static unsigned short tri[18000]; static float mat[16];
static V* got; static int N, nidx, depth, material;
#define THIS __attribute__((thiscall))
static int THIS reg(void* r, void* desc) { nreg++; late += r != (void*)0x7777 || desc != sh + 0x14; return same ? 3 : 9; }
static void THIS unreg(void* r, int m) { nunreg++; late += m != 3; }
static float* THIS axes(void* c) { late += c != cam; return mat; }
static void THIS draw(void* r, int d, int m, V* v, unsigned short* t, int z, int ni, int nv, int a, int b, int c, int e, int f, int g, int h) {
    ndraw++; got = v; N = nv / 4; nidx = ni; depth = d; material = m; late += t != tri || v != verts || z || a || b || c || e || f || g || h; }
static void at(u32 o, void* f) { u8* p = kern + o; p[0] = 0xb8; *(u32*)(p + 1) = (u32)f; p[5] = 0xff; p[6] = 0xe0; }
static float Q[12000][3], X[3000][3]; static int nx;
static void frame(void) { int i, j; N = 0;
    ((void __attribute__((cdecl)) (*)(void*, void*, void*))(sec + 0x2000))(sec, sh, eng);
    for (i = 0; i < N; i++) for (j = 0; j < 3; j++) X[i][j] = (got[4 * i].p[j] + got[4 * i + 1].p[j] + got[4 * i + 2].p[j] + got[4 * i + 3].p[j]) / 4; }
static void keep(void) { int i, j; nx = N; for (i = 0; i < N; i++) for (j = 0; j < 3; j++) Q[i][j] = X[i][j]; }
static int near_(float a, float b, float t) { float d = a - b; return d < t && d > -t; }
/* how many of the flakes kept are still there, moved (dx, dy, dz) at the most within t */
static int still(float dy, float t, float ty) { int i, j, n = 0; for (i = 0; i < nx; i++) for (j = 0; j < N; j++)
    if (near_(X[j][0], Q[i][0], t) && near_(X[j][1], Q[i][1] + dy, ty) && near_(X[j][2], Q[i][2], t)) { n++; break; } return n; }
void start(int argc) {
    float* c = (float*)(cam + 0xc4); int i, j, k, ok, low, high, left, right, n1;
    { unsigned short cw = 0x007f; __asm__("fldcw %0" : : "m"(cw)); }        /* Direct3D leaves the FPU at 24 bits */
    for (i = 0; i < (int)sizeof CODE; i++) sec[0x2000 + i] = CODE[i];
    { int r; __asm__ volatile("int $0x80" : "=a"(r) : "a"(125), "b"((u32)sec), "c"(0x3000), "d"(7)); }
    { int r; __asm__ volatile("int $0x80" : "=a"(r) : "a"(125), "b"((u32)kern & ~4095u), "c"(0xc0000), "d"(7)); }
    for (i = 0; i < (int)sizeof ST; i++) sec[0x2f00 + i] = ST[i];
    *(u32*)(sec + 0xec4) = (u32)&s_tick - (u32)sec; *(u32*)(sec + 0xebc) = (u32)&s_pack - (u32)sec;
    at(0x31d40, reg); at(0x32060, unreg); at(0x324d0, draw); at(0x20fe0, axes);
    *(u32*)(kern + 0xbee20) = 0x7777;
    *(void**)(eng + 0x33c) = world; *(void**)(world + 0xc) = cam; *(float*)(cam + 0xe8) = 20000;
    mat[0] = mat[5] = mat[10] = mat[15] = 1;                                   /* looking along +z */
    c[0] = 5000; c[1] = 300; c[2] = -7000;
    F(0xa8) = F(0xac) = 30000; sh[0x6c] = 1; I(0x3d18c) = 3;
    *(void**)(sh + 0x3d184) = verts; *(void**)(sh + 0x3d188) = tri;
    I(0x98) = 3000; I(0x9c) = 77; F(0x80) = speed[0]; F(0x84) = speed[1]; F(0x88) = speed[2]; now_ms = 123456;
    frame();
    CHECK(I(0x98) == 0 && I(0x9c) == 0 && F(0xcc) == 1, "none of the game's own drops, the wind at its volume");
    CHECK(nreg == 1 && nunreg == 1 && I(0x3d18c) == 9 && material == 9, "the flakes' picture registered, the drop's given back");
    CHECK(ndraw == 1 && N > 700 && N < 1300 && nidx == 6 * N && depth == 36, "drawn once, many");
    for (ok = 1, low = high = left = right = i = 0; i < N; i++) {
        float x = X[i][0] - c[0], y = X[i][1] - c[1], z = X[i][2] - c[2]; V* v = got + 4 * i; float w = 0, h = 0;
        for (j = 0; j < 3; j++) { w += (v[0].p[j] - v[2].p[j]) * (v[0].p[j] - v[2].p[j]); h += (v[0].p[j] - v[1].p[j]) * (v[0].p[j] - v[1].p[j]); }
        ok &= z > 0 && z < 1001 && x > -1001 && x < 1001 && y > -300 && y < 651 && near_(w, h, 1) && w > 22 && w < 127;
        ok &= near_(v[0].p[2], X[i][2], 0.1f) && v[0].n[2] == -1 && (v[0].c & 0xffffff) == 0xffffff && (v[0].c >> 24) >= 4;
        ok &= v[0].v > v[1].v && v[2].u > v[0].u && near_(v[2].u - v[0].u, 0.49f, 0.01f) && v[2].u <= 1 && v[1].v >= 0;
        k = (v[0].u > 0.4f) + 2 * (v[1].v > 0.4f); ok &= k < 4;
        { float ax = v[2].p[0] - v[0].p[0], ay = v[2].p[1] - v[0].p[1], bx = v[1].p[0] - v[0].p[0], by = v[1].p[1] - v[0].p[1]; ok &= ax * by - ay * bx > 0; }
        low += X[i][1] < 100; high += y > 100; left += x < -0.6f * z; right += x > 0.6f * z;
    }
    CHECK(ok, "squares that face the camera, wound as the game's, their crystal, in the box");
    CHECK(low > 60 && high > 200 && left > 60 && right > 60, "down to the floor, up in the sky, at both sides of a wide screen");
    keep(); now_ms += 16; frame(); n1 = still(-3.5f, 1.2f, 3.6f); CHECK(n1 > nx * 95 / 100, "a frame later: a little lower");
    for (j = 0; j < 60; j++) { now_ms += j & 1 ? 16 : 17; frame(); }
    keep(); for (j = 0; j < 30; j++) { now_ms += j & 1 ? 16 : 17; frame(); }
    CHECK(still(-150, 50, 45) > nx / 2, "half a second: 1 - 2 m lower");
    keep(); mat[0] = 0.8f; mat[2] = 0.6f; mat[8] = -0.6f; mat[10] = 0.8f; now_ms += 1; frame();
    CHECK(still(-4, 2, 6) > nx * 40 / 100, "the camera turns: the flakes stay where they are, more at the side");
    CHECK(N > 700, "the camera turns: as many"); mat[0] = mat[10] = 1; mat[2] = mat[8] = 0; now_ms++; frame();
    keep(); c[0] += 200; now_ms += 1; frame(); CHECK(still(-4, 2, 6) > nx * 60 / 100, "the camera moves: the flakes stay"); c[0] -= 200;
    { float h, v; int most = 0, least = 9999; c[1] += 600;                        /* every way one can look, high over the floor */
      for (h = -3; h <= 3; h += 0.5f) for (v = -1.5f; v <= 1.5f; v += 0.25f) {
        float ch, shh, cv, sv; __asm__("fsincos" : "=t"(ch), "=u"(shh) : "0"(h)); __asm__("fsincos" : "=t"(cv), "=u"(sv) : "0"(v));
        mat[0] = ch; mat[4] = 0; mat[8] = -shh; mat[1] = -shh * sv; mat[5] = cv; mat[9] = -ch * sv; mat[2] = shh * cv; mat[6] = sv; mat[10] = ch * cv;
        frame(); if (N > most) most = N; if (N < least) least = N; }
      if (argc > 3) { putn(least); putn(most); }
      CHECK(least > 60 && most < 1300 && nidx <= 0x2000, "never more than the engine's buffers take"); c[1] -= 600;
      for (j = 0; j < 16; j++) mat[j] = j % 5 == 0; frame(); }
    for (ok = 1, j = 0; j < 12; j++) { keep(); now_ms += j % 3 ? 0 : 15; frame(); ok &= still(-2, 2, 2.4f) > nx * 85 / 100; }
    CHECK(ok, "no jumps between frames (a clock of 15 ms steps)");
    if (argc > 1) { sys_write(&N, 4); sys_write(got, 144 * N); goto out; }
    { float* g = (float*)(sh + 0xec); n1 = N; for (i = 0; i < 62500; i++) g[i] = 5000; frame(); CHECK(N == 0, "a roof over it all: none");
      for (i = 0; i < 250; i++) for (j = 0; j < 250; j++) g[i * 250 + j] = i * 120 - 15000 < 4900 ? 600 : 0;
      frame(); for (ok = 1, i = 0; i < N; i++) ok &= X[i][0] > 4900 || X[i][1] > 600; CHECK(ok && N > n1 / 2 && N < n1, "none under a roof");
      for (i = 0; i < 62500; i++) g[i] = 0; }
    now_ms += 7200000; frame(); for (j = 0; j < 30; j++) { now_ms += 16; frame(); } keep(); now_ms += 16; frame();
    CHECK(still(-3.5f, 1.5f, 3.8f) > nx * 85 / 100, "two hours later: as smooth");
    { u32 t0 = now_ms;                                                             /* 60 s of snow, 30 s without */
      I(0x98) = 1500; I(0x3d18c) = 3; same = 1; *(u32*)(sec + 0xec8) = 60000; *(u32*)(sec + 0xecc) = 30000; frame(); n1 = N;
      CHECK(N > 300 && N < 650 && F(0xcc) == 1, "a new shower, half the flakes, snowing");
      CHECK(got[2].u == 1 && got[0].u == 0 && got[0].v == 1, "its picture not there: the whole drop"); same = 0;
      now_ms = t0 + 54000; frame(); CHECK(F(0xcc) == 0.5f && N > n1 / 3 && N < n1 * 2 / 3, "going: half of them");
      ndraw = 0; now_ms = t0 + 70000; frame(); CHECK(F(0xcc) == 0 && ndraw == 0, "stopped: none");
      now_ms = t0 + 95000; frame(); CHECK(F(0xcc) == 1 && ndraw == 1, "snowing again"); }
    ndraw = 0; sh[0x6c] = 0; frame(); sh[0x6c] = 1; *(void**)(world + 0xc) = 0; frame(); *(void**)(eng + 0x33c) = 0; frame();
    CHECK(ndraw == 0 && late == 0, "hidden, or no camera: nothing; the arguments");
    puts_(fails ? "FAILED" : "all ok");
out:
    __asm__ volatile("int $0x80" : : "a"(1), "b"(fails));
}
__asm__(".globl _start\n_start: pushl %esp\n movl %esp,%ebp\n movl 4(%ebp),%eax\n pushl %eax\n call start\n");
