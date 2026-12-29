/* Runs the lightning's code (the section vtoy/lightning.py writes, SEC) natively in a pretended game: a server's PC and another
   player's, three players.  Built by tests/test_lightning.py; with an argument it writes what a frame draws to its output. */
#include "bolt.h"
#include "code.h"
#define QUADROOM 600000
#define TH __attribute__((thiscall))
#define SD __attribute__((stdcall))
typedef struct { const char* s; u32 n; } CStr;
typedef struct { float p[3], n[3]; u32 c; float u, v; } V;
static void sys_write(const void* s, int n) { int r; __asm__ volatile("int $0x80" : "=a"(r) : "a"(4), "b"(1), "c"(s), "d"(n) : "memory"); }
static void puts_(const char* s) { int n = 0; while (s[n]) n++; sys_write(s, n); sys_write("\n", 1); }
static void quit(int v) { __asm__ volatile("int $0x80" : : "a"(1), "b"(v)); }
void* memcpy(void* d, const void* s, u32 n) { for (u32 i = 0; i < n; i++) ((u8*)d)[i] = ((u8*)s)[i]; return d; }
void* memset(void* d, int c, u32 n) { for (u32 i = 0; i < n; i++) ((u8*)d)[i] = c; return d; }
static int fails, dump;
#define CHECK(c, m) do { if (!(c)) { if (!dump) puts_(m); fails++; } } while (0)
static int same(const char* a, const char* b) { while (*a && *a == *b) a++, b++; return *a == *b; }
/* two PCs: 0 the server's (its own player, 2 more), 1 another player's; each with its section and its game */
static u8 B[2][0xC000] __attribute__((aligned(4096))), kern[0xc0000] __attribute__((aligned(4096)));
static u8 obj[2][3][0x800], srv[0xd00], mainc[0x2000], cli[2][0x9000], eng[0x400], world[64], cam[0x200], pack[0x100], sprite[2][0x120], sprite2[2][5][0x120], scene[0x600], sp[2][0x50];
static u8 *spa[2] = { sp[0], sp[1] }, *v_srv, *v_cli, *v_me, *v_main = mainc;
static u32 now = 5000, spvt[23], clvt[5], ovt[8]; static int pc, nrun, ndtor, nclrun, crit, nspr, removed, nfree, nmem, nhit, ndead, nsnd, k3d, nload, nreg, nunreg, nodraw, absent, waspts;
static float where[3][3], snd_at[3], hits[64], mat[16], axesm[16]; static int hitwho[64], msgs, lastkill;
static float *V3(float* d, float x, float y, float z) { d[0] = x; d[1] = y; d[2] = z; return d; }
static u8* byname(CStr* c) { int k = c->s[0] - '0'; if (c->n != 2 || k < 0 || k > 2) return 0; return obj[pc][k]; }
static float* getpos(int a) { return where[a]; }
static u8 getheight(float* a, float* o) { if (a[1] < 20000) fails++; o[0] = a[0]; o[2] = a[2]; o[1] = 0;
    if (a[0] > 1000 && a[0] < 2000 && a[2] > -500 && a[2] < 500) o[1] = 400;
    return a[0] > -6000 && a[0] < 6000 && a[2] > -6000 && a[2] < 6000; }
static void removeobj(int h) { if (h != (int)sprite[pc] && (h < (int)sprite2[pc] || h >= (int)sprite2[pc + 1])) fails++; removed++; }
static void* getpack(void) { return pack; }
static int SD findfile(const char* n) { for (const char* q = n; *q; q++) if ((*q >= 97 && *q <= 122) || *q == '/') fails++; return absent && n[0] == 'T' ? -1 : 5; }
static void draw_none(void) { fails++; }
static int ntex[2]; static u32 len_(const char* s) { u32 n = 0; while (s[n]) n++; return n; }
static int addsprite(CStr* c, float* at, float w, float h) {
    { const char *a = c->s, *q = "vtoy_tornado"; while (*q && *a == *q) a++, q++;
      if (!*q) { u8* o = sprite2[pc][ntex[pc]++ % 5]; nspr++; *(u32**)o = spvt; *(int*)(o + 0x8c) = 3; if (len_(c->s) + 1 != c->n) fails++; return (int)o; } } if (!same(c->s, absent ? "HUMO-03.tex" : "vtoy_rayo.tex") || c->n != (absent ? 12 : 14)) fails++; nspr++; *(u32**)sprite[pc] = spvt; *(int*)(sprite[pc] + 0x8c) = 3; return (int)sprite[pc]; }
static int loadsnd(CStr* c, int b3, float lo, float hi) { if (!b3 || lo >= hi || c->s[0] != 'w') fails++; return 70 + (nload++ & 1); }
static void freesnd(int k) { nfree++; }
static int loops_; static void play3d(int k, float* at, int loop) { if (loop) { loops_++; return; } nsnd++; k3d = k; if (loop) fails++; memcpy(snd_at, at, 12); }
static u8 heap[2][QUADROOM]; static void* new_(u32 n) { if (n > sizeof heap[0]) fails++; nmem++; return heap[pc]; } static void delete_(void* q) { if (q != heap[pc]) fails++; nmem--; }
static u32 SD tick(void) { return now; }
static void SD enter(void* c) { if (c != v_cli + 0x618) fails++; crit++; } static void SD leave(void* c) { crit--; }
static u8 net[16][4];
static void TH sendball(void* s, int a, int w) { u8 m[4]; if (s != srv) fails++; m[0] = a; m[1] = 0xd3; *(short*)(m + 2) = w; memcpy(net[msgs++ & 15], m, 4); }
/* a bot (BOTS.DLL): number 2 of the server's.  It has its own idea of where he is and says it all the time */
static int bot_on, bhurt, bdead, blife, bborn, bfall, blost, btold; static float bot[3];
static void TH hit(u8* o, float* from, float* to, float harm, CStr* what, CStr* who) {
    int k = (o - obj[0][0]) / 0x800; if (pc || k < 0 || k > 2) fails++;
    if (what->n != 4 || !same(what->s, k == 2 && bot_on ? "X-4" : "X-3") || !same(who->s, *(char**)(o + 0x18)) || *(int*)(o + 0xb4) || *(int*)(srv + 0xb50)) fails++;
    if (bot_on && k == 2) { *(float*)(o + 0x1b4) -= harm; bhurt++; if (*(float*)(o + 0x1b4) < 1) { o[0x544] = 0; bdead++; } else blife = (int)*(float*)(o + 0x1b4); return; }
    hits[nhit & 63] = harm; hitwho[nhit++ & 63] = k; *(float*)(o + 0x1b4) -= harm; if (*(float*)(o + 0x1b4) >= 1) *(float*)(o + 0x1b4) -= 3 * harm /* (the flames) */; if (*(float*)(o + 0x1b4) < 1 && harm < 60) fails++; if (*(float*)(o + 0x1b4) < 1) { o[0x544] = 0; ndead++; } }
static void TH srun(void* t) { nrun++; if (t != scene) fails++; } static void TH sdtor(void* t, int f) { ndtor++; if (t != scene || f != 1) fails++; }
static void TH clrun(u8* c) { nclrun++; if (c != v_cli) fails++; *(int*)(c + 0xc80) = 0; }
static float* TH axes(void* c) { if (c != cam) fails++; return axesm; }
static int TH reg(void* r, void* d) { nreg++; if (r != (void*)0x7777 || (d != sprite[pc] + 0x14 && ((u8*)d < sprite2[pc][0] || (u8*)d >= sprite2[pc + 1][0])) || !((u8*)d)[0xc]) fails++; return d == sprite[pc] + 0x14 ? 9 : 8; } static void TH unreg(void* r, int m) { nunreg++; if (m != 3) fails++; }
static int nd, quads, layers[64], flags[64], from[64], count[64]; static V* first;
static void TH draw(void* r, int l, int m, V* v, u16* t, int z, int ni, int nv, int a, int b, int c, int e, int f, int g, int h) {
    if (r != (void*)0x7777 || (m != 9 && m != 8) || z || a || b || c || e || f || g || ni != nv / 4 * 6 || nv % 4 || l < 11 || l > 255 || ni > 0x2000 || nv * 36 > 0x40000) fails++;
    if (t[0] != 0 || t[1] != 1 || t[2] != 2 || t[3] != 2 || t[4] != 1 || t[5] != 3 || t[6] != 4) fails++;
    if (nd < 64) { layers[nd] = l; flags[nd] = h; from[nd] = v - first; count[nd] = nv; } nd++; quads += nv / 4; }
static void at(u32 o, void* f) { u8* p = kern + o; p[0] = 0xb8; *(u32*)(p + 1) = (u32)f; p[5] = 0xff; p[6] = 0xe0; }
static void* fn[I_N];
/* the tornado: what the game does with a player of this PC (mp_player.dll, CTorrente::Run), walls and floors */
#define loops loops_
static int fps = 60, nlift, nstop, nfall, nrelay, landed; static float vol, harm_, sndat[3];
static float under(float x, float z) { return x > 1000 && x < 2000 && z > -500 && z < 500 ? 400 : 0; }
static void setpos(int a, float* q) { memcpy(where[a], q, 12); }
static u8 hmhit(float* f, float* t, float* o) { float y = under(t[0], t[2]); int in = t[0] > -6000 && t[0] < 6000 && t[2] > -6000 && t[2] < 6000; if (!in || !((f[1] >= y && t[1] <= y) || (f[1] <= y && t[1] >= y))) { if (!in || f[1] < 0 || t[1] > 0) return 0; y = 0; } o[0] = t[0]; o[1] = y; o[2] = t[2]; return 1; }
static u8 bump(int a, int m, float* t, float* f, u32 r, void** w) { return under(t[0], t[2]) > t[1] && under(f[0], f[2]) <= f[1]; }
static int getfps(void) { return fps; }
static void sndpos(int k, float* q) { memcpy(sndat, q, 12); } static void sndvol(int k, float v) { vol = v; if (v < 0 || v > 1) fails++; } static void stopsnd(int k) { nstop++; } static u8 playing(int k) { return loops > nstop; }
static u8 TH sendfall(void* c, u8* m) { if (c != v_cli) fails++; nfall++; return 1; }
static int o_life(void) { return (int)*(float*)(obj[0][2] + 0x1b4); }
static float len2_(float a, float b) { return a * a + b * b; }
static int fps;
static u8 table[32 * 0x1028]; static void TH addsend(void* s, int i, u8* m, int n, int b) {
    if (s != srv) fails++;
    if (m[1] == 0x0e) { if (!bot_on || i != 2 || n != 0x18 || b || m[0] != 2 || m[0x14] != 1) fails++; memcpy(bot, m + 4, 12); blife = 100; bborn++; return; }
    if (m[1] == 0xfc) { if (!bot_on || i != 2 || n != 9 || b || m[0] != 2 || m[5] != 2 || m[6] < 1 || m[6] > 100 || o_life() != m[6]) fails++; blife = m[6]; return; }
    if (i != 1 || n != 32 || b != 1 || m[1] != 0x21 || (m[0] != 0 && (m[0] != 2 || !bot_on))) fails++; if (m[0]) btold++; else nrelay++; }
static void TH fallmsg(u8* o, u8* m) { if (o != obj[0][2] || m[0] != 2 || m[1] != 0x21) fails++; o[0x6b8] = o[0x604] = 1; memcpy(where[2], m + 4, 12); memcpy(o + 0x5f8, m + 16, 12); bfall++; }
static void botstep(void) { u8* o = obj[0][2]; float *g = where[2], *v = (float*)(o + 0x5f8), dt = 1.0f / fps, y;
    if (!o[0x544]) return;
    if (o[0x604]) { v[1] -= 2500 * dt; for (int k = 0; k < 3; k++) g[k] += v[k] * dt; y = g[0] > 1000 && g[0] < 2000 && g[2] > -500 && g[2] < 500 ? 400 : 0; if (g[1] <= y) { g[1] = y; o[0x604] = o[0x6b8] = 0; } }
    else { if (len2_(g[0] - bot[0], g[2] - bot[2]) > 400 * 400.f) blost++; memcpy(g, bot, 12); y = g[0] > 1000 && g[0] < 2000 && g[2] > -500 && g[2] < 500 ? 400 : 0; g[1] = y; } }
static void step(int i, u8* o) { float *g = where[i], *v = (float*)(o + 0x5f8), y, dt = 1.0f / fps, t[3], h[3]; static float last[2][3]; float* L = last[i];      /* the falling step */
    if (L[0] != g[0] || L[2] != g[2]) if (bump(i, 0, g, L, 0, 0)) { if (o[0x604]) v[0] = v[2] = 0; g[0] = L[0]; g[2] = L[2]; }
    y = under(g[0], g[2]); if (y > g[1] + 180) y = 0;
    if (g[1] + 180 - y > 300) { if (!o[0x604]) { nlift++; o[0x604] = 1; *(float*)(o + 0x798) = g[1] + 180; v[0] = v[2] = 0; v[1] = 100; } } else { g[1] = y; }
    if (o[0x604]) { v[1] += -2500 * dt; for (int k = 0; k < 3; k++) t[k] = g[k] + v[k] * dt;
        if (hmhit(g, t, h)) { float d = *(float*)(o + 0x798) - h[1]; g[0] = h[0]; g[1] = h[1]; g[2] = h[2]; o[0x604] = 0; landed++; harm_ = d > 550 ? (d - 550) * .2f : 0; *(float*)(o + 0x1b4) -= (int)harm_; if (*(float*)(o + 0x1b4) < 1) { ndead++; o[0x544] = 0; } }
        else memcpy(g, t, 12); }
    memcpy(L, g, 12); }
static void tornado(void);
#define PP(k) ((P*)(B[k] + PARAMS))
static u32 regs_ok; extern void* scenep; void* scenep = scene; extern u8* bp; u8* bp; void call0(void); void call8(void);
__asm__(".text\n.globl call0\ncall0: pusha\n movl $0x1111,%ebx\n movl $0x2222,%esi\n movl $0x3333,%edi\n movl scenep,%ecx\n movl bp,%eax\n movl %esp,sesp\n call *%eax\n"
        " cmpl %esp,sesp\n jne 1f\n cmpl $0x1111,%ebx\n jne 1f\n cmpl $0x2222,%esi\n jne 1f\n cmpl $0x3333,%edi\n jne 1f\n popa\n ret\n1: ud2\n .comm sesp,4\n");
static int alone; static void on(int k) { pc = k; v_srv = k ? 0 : srv; v_me = obj[k][k]; v_cli = alone && !k ? 0 : cli[k]; bp = B[k]; }
static void frame(int k) { int i;
    on(k); call0(); if (crit) fails++;
    if (k == 1) { static int got; for (; got < msgs; got++) { int n = (*(int*)(v_cli + 0xc80))++; memcpy(*(u8**)(v_cli + 0xc7c) + 4 * n, net[got & 15], 4); } }
    if (v_cli) ((void TH (*)(void*))(*(u32**)v_cli)[1])(v_cli); }
static void look(int k) { nd = quads = 0; on(k); first = (V*)heap[k]; if (*(u32**)sprite[k] != spvt) ((void TH (*)(void*, void*, void*))(*(u32**)sprite[k])[9])(sprite[k], eng, world); }
static void stand(int i) { int k; for (k = 0; k < 2; k++) { obj[k][i][0x544] = 1; *(float*)(obj[k][i] + 0x1b4) = 100; } }
static float len2(float a, float b) { return a * a + b * b; }
static int seen(int k) { int i, n = 0; for (i = 0; i < BOLTS; i++) n += PP(k)->s[i].on; return n; }
static Bolt* last(int k) { int i; Bolt* s = 0; for (i = 0; i < BOLTS; i++) if (PP(k)->s[i].on && (!s || (int)(PP(k)->s[i].t0 - s->t0) > 0)) s = &PP(k)->s[i]; return s; }
extern int nargs; int nargs; void start(void);
__asm__(".text\n.globl begin\nbegin: movl (%esp),%eax\n movl %eax,nargs\n jmp start\n");
void start(void) {
    static const char* names[3] = { "0", "1", "2" }; static u8 queue[2][64]; int i, j, k; u8* f = kern + 0x8a80 - 0x73e0; P* p; Bolt *a, *b;
    { unsigned short cw = 0x007f; __asm__("fldcw %0" : : "m"(cw)); }        /* Direct3D leaves the FPU at 24 bits */
    dump = nargs > 1;
    { int r; __asm__ volatile("int $0x80" : "=a"(r) : "a"(125), "b"((u32)B), "c"(sizeof B), "d"(7)); }
    { int r; __asm__ volatile("int $0x80" : "=a"(r) : "a"(125), "b"((u32)kern), "c"(sizeof kern), "d"(7)); }
    at(0x31d40, reg); at(0x32060, unreg); at(0x324d0, draw); at(0x20fe0, axes); *(u32*)(kern + 0xbee20) = 0x7777;
    { u8* q = kern + 0x8a80; q[0] = 0xb8; *(u32*)(q + 1) = (u32)pack; q[5] = 0xc3; }
    { static const u8 s[] = { 0x83, 0xec, 0x08, 0x53, 0x5b, 0x83, 0xc4, 0x08 }; memcpy(f, s, 8); f[8] = 0xb8; *(u32*)(f + 9) = (u32)findfile; f[13] = 0xff; f[14] = 0xe0; }      /* CPacker's search begins with these */
    fn[I_SERVER] = &v_srv; fn[I_CLIENT] = &v_cli; fn[I_MAINCH] = &v_me; fn[I_MAIN] = &v_main; fn[I_OBJ] = byname; fn[I_GETPOS] = getpos; fn[I_HEIGHT] = getheight; fn[I_REMOVE] = removeobj;
    fn[I_PACK] = kern + 0x8a80; fn[I_SPRITE] = addsprite; fn[I_LOADSND] = loadsnd; fn[I_FREESND] = freesnd; fn[I_PLAY3D] = play3d; fn[I_NEW] = new_; fn[I_DELETE] = delete_;
    fn[I_TICK] = tick; fn[I_ENTER] = enter; fn[I_LEAVE] = leave; fn[I_SENDBALL] = sendball;
    fn[I_SETPOS] = setpos; fn[I_HMHIT] = hmhit; fn[I_BUMP] = bump; fn[I_FPS] = getfps; fn[I_SNDPOS] = sndpos; fn[I_SNDVOL] = sndvol; fn[I_STOP] = stopsnd; fn[I_PLAYING] = playing; fn[I_SENDFALL] = sendfall; fn[I_FALLMSG] = fallmsg; fn[I_ADDSEND] = addsend;
    *(u8**)(srv + 0x30) = table; for (i = 0; i < 32; i++) table[i * 0x1028 + 0x11] = i > 1; table[0x10] = 1;
    for (i = 0; i < 23; i++) spvt[i] = (u32)draw_none;
    clvt[1] = (u32)sdtor; clvt[2] = (u32)clrun; ovt[4] = (u32)hit;
    for (k = 0; k < 2; k++) {
        memcpy(B[k], SEC, sizeof SEC); p = PP(k);
        for (i = 0; i < I_N; i++) p->imp[i] = (u8*)&fn[i] - B[k];
        p->run = (u8*)srun - B[k]; p->dtor = (u8*)sdtor - B[k];
        *(u32**)cli[k] = &clvt[1]; *(u8**)(cli[k] + 0xc7c) = queue[k];
        for (i = 0; i < 3; i++) { *(u32**)obj[k][i] = ovt; *(const char**)(obj[k][i] + 0x18) = names[i]; *(int*)(obj[k][i] + 0x1c) = 2; *(int*)(obj[k][i] + 0xa0) = i; }
    }
    for (i = 0; i < 3; i++) stand(i);
    *(u8***)(mainc + 0x1a68) = spa; *(int*)(mainc + 0x1a70) = 2; V3((float*)(sp[0] + 0x2c), -2500, 0, 0); V3((float*)(sp[1] + 0x2c), 2500, 0, 800);
    V3(where[0], -1500, 0, 300); V3(where[1], 0, 0, 0); V3(where[2], 1500, 0, 0);      /* (2 is under the roof) */
    *(int*)(srv + 0xb50) = -1; srv[0xa76] = 3;
    *(void**)(eng + 0x33c) = world; *(void**)(world + 0xc) = cam; *(float*)(cam + 0xe8) = 17000; *(float*)(cam + 0xe4) = 10;
    axesm[0] = axesm[5] = axesm[10] = axesm[15] = 1; V3((float*)(cam + 0xc4), 0, 170, -1500);
    if (PP(0)->tw_on) tornado();
    /* ---- a while of it: every bolt is the same on both PCs */
    { int strikes = 0, near_ = 0, killed = 0, hurt = 0, most = 0; float mind = 1e9f;
      p = PP(0); p->every0 = 2500; p->every1 = 4000; p->near = 60; for (k = 0; k < 2; k++) PP(k)->mark = 9000;
      for (i = 0; i < 30000 && !dump; i++) {
          int was = msgs, h0 = nhit, d0 = ndead;
          now += 20; frame(0); frame(1); frame(1);
          if (msgs != was) {
              strikes++; a = last(0); b = last(1);
              CHECK(a && b && a->p[0] == b->p[0] && a->p[1] == b->p[1] && a->p[2] == b->p[2] && a->seed == b->seed, "the same bolt on the two PCs");
              for (j = 0, k = 0; j < 2; j++) if (len2(a->p[0] - where[j][0], a->p[2] - where[j][2]) < 746 * 746.f) k = 1;
              for (j = 0; j < 2; j++) CHECK(len2(a->p[0] - *(float*)(sp[j] + 0x2c), a->p[2] - *(float*)(sp[j] + 0x34)) >= 600 * 600.f, "none next to a start point");
              near_ += k; CHECK(net[was & 15][0] & 0x80, "a message no PC of the game answers");
          }
          for (; h0 < nhit; h0++) { float d; a = last(0); d = len2(a->p[0] - where[hitwho[h0 & 63]][0], a->p[2] - where[hitwho[h0 & 63]][2]);
              CHECK(hitwho[h0 & 63] != 2, "nobody is burnt under a roof"); CHECK(now - a->t0 >= p->warn && now - a->t0 <= p->warn + 40, "after the warning, not before");
              if (d <= 250 * 250.f) { killed++; CHECK(hits[h0 & 63] > 60, "next to it: dead at once"); } else { hurt++; CHECK(d <= 501 * 501.f && hits[h0 & 63] <= 15.3f, "farther: some life, in four times"); } }
          if (ndead > d0) for (j = 0; j < 3; j++) stand(j);
          if (i % 7 == 0) for (k = 0; k < 2; k++) { look(k); if (quads > most) most = quads; }
          if (seen(0) > 5) fails++;
      }
      if (!dump) {
          CHECK(strikes > 150 && strikes < 260, "one every 2.5 to 4 s"); CHECK(near_ > strikes * 4 / 10 && near_ < strikes * 9 / 10, "many near somebody, not all");
          CHECK(killed > 3 && hurt > 5, "some are burnt"); CHECK(*(int*)(srv + 0xb50) == -1, "the match's own points stay"); CHECK(most > 100 && most < 900, "what is drawn fits");
          CHECK(nsnd > 4 * strikes - 16 && nspr == 2 && nreg == 2 && nunreg == 2 && nmem == 2, "its sounds, one sprite on each PC");
          { u8 m[4]; int x = 65536 / 64, z = (600 + 65536) / 64, w, r; for (w = 0; w < 6000; w++) { now += 20; frame(1); if (!seen(1)) break; }
            CHECK(!seen(1), "they go by themselves"); m[0] = 0x80 | x >> 4; *(u16*)(m + 2) = (x & 15) << 12 | z << 1;
            for (r = 0; r < 2; r++) { PP(1)->quiet = r; memcpy(queue[1], m, 4); *(int*)(cli[1] + 0xc80) = 1; on(1); ((void TH (*)(void*))(*(u32**)cli[1])[1])(cli[1]); w = nsnd; now += 500; frame(1);
                CHECK(nsnd == w + 1 && k3d >= 70, "its sound says that it comes"); look(1); CHECK(r ? quads == 0 : quads > 0, "sparks before it, or nothing"); now += 520; look(1); CHECK(quads > 100, "and the bolt"); now += 9000; frame(1); }
            PP(1)->quiet = 0; }
          p->harm = 0; k = nhit; for (i = 0; i < 6000; i++) { now += 20; frame(0); } CHECK(nhit == k && msgs > strikes + 20, "only to be seen: nobody is hurt"); p->harm = 1;
          srv[0x90c] = 1; k = msgs; for (i = 0; i < 1000; i++) { now += 20; frame(0); } CHECK(msgs == k, "none with the match over"); srv[0x90c] = 0;
          for (k = 0; k < 2; k++) { on(k); ((void TH (*)(void*, int))(B[k] + 8))(scene, 1); CHECK(*(u32**)cli[k] == &clvt[1] && !PP(k)->spr && !seen(k), "the end: the client as it was"); }
          CHECK(ndtor == 2 && removed == 2 && nfree == 4 && nmem == 0, "nothing of it stays");
          absent = 1; on(1); k = nspr; call0(); CHECK(nspr == k + 1 && *(u32**)cli[1] == &PP(1)->cvt[1] && PP(1)->plain, "without its picture in demo.vpk: with one of the game");
          { u8 m[4]; int x = 65536 / 64, z = (600 + 65536) / 64, w; V* v; m[0] = 0x80 | x >> 4; *(u16*)(m + 2) = (x & 15) << 12 | z << 1; memcpy(queue[1], m, 4); memcpy(queue[1] + 4, m, 4); *(int*)(cli[1] + 0xc80) = 2;
            on(1); ((void TH (*)(void*))(*(u32**)cli[1])[1])(cli[1]); CHECK(seen(1) == 1, "told twice, it is one bolt");
            for (w = 300; w < 9000; w += 350) { now += 350; look(1); CHECK(quads > 0, "it is drawn"); for (v = first, i = 0; i < quads * 4; i++, v++) CHECK(v->u >= 0 && v->u <= 1 && v->v >= 0 && v->v <= 1, "with the whole of that picture"); } }
          on(1); ((void TH (*)(void*, int))(B[1] + 8))(scene, 1); on(0); v_me = 0; v_cli = 0; k = msgs; j = nspr;       /* a dedicated server: no window, no player of its own */
          for (i = 0; i < I_N; i++) if (i == I_PACK || i == I_SPRITE || i == I_LOADSND || i == I_FREESND || i == I_PLAY3D) PP(0)->imp[i] = 0;
          for (i = 0; i < 2000; i++) { now += 20; call0(); } CHECK(msgs > k + 5 && nspr == j, "a dedicated server sends them");
          ((void TH (*)(void*, int))(B[0] + 8))(scene, 1);
          puts_(fails ? "failed" : "all ok"); quit(fails != 0);
      }
    }
    /* ---- frames to be looked at: seven moments of one bolt at (0, 0, 600) */
    { static const int when[7] = { 300, 950, 1030, 1300, 1700, 4000, 12000 }; int x = (0 + 65536) / 64, z = (600 + 65536) / 64; u8 m[4];
      m[0] = 0x80 | x >> 4; *(u16*)(m + 2) = (x & 15) << 12 | z << 1; frame(1); p = PP(1);
      memcpy(queue[1], m, 4); *(int*)(cli[1] + 0xc80) = 1; ((void TH (*)(void*))(*(u32**)cli[1])[1])(cli[1]); k = now;
      for (i = 0; i < 7; i++) { now = k + when[i]; look(1); sys_write(&nd, 4); for (j = 0; j < nd; j++) { sys_write(&layers[j], 4); sys_write(&flags[j], 4); sys_write(&count[j], 4); sys_write(first + from[j], count[j] * 36); } }
    }
    quit(fails != 0);
}

/* the tornado alone (its strength in the section): PC 0 is the server's with its own player, 1 another one */
static void num(int v) { char t[16]; int c = 15; u32 u = v < 0 ? -v : v; t[15] = 0; do t[--c] = '0' + u % 10; while (u /= 10); if (v < 0) t[--c] = '-'; puts_(t + c); }
static void both(int ms) { int k; now += ms; for (k = 0; k < 2; k++) { frame(k); if (obj[k][k][0x544]) step(k, obj[k][k]); } if (bot_on) botstep(); }
static int most_of_(P* p) { return p->tw_more[1] ? 3 : p->tw_more[0] ? 2 : 1; }
static void tornado(void) {
    P *p = PP(0), *q = PP(1); int i, k, seen_ = 0, caught = 0, thrown = 0, inair = 0, dead = 0; int together = 0, was_ = 0, rolled = 0, times[3] = { 0, 0, 0 }; u32 lvs = 0, lks = 0; float far_ = 0, high = 0, off[2] = { 0, 0 }, turns = 0; const Level* l;
    int merged = 0, wails = 0, m0 = 0, lates = 0; u32 wailed = 0, gone_at = 0; int bin = 0, bout = 0, bst = 0, bh = 0; float bfrom[3] = { 0, 0, 0 }, bhigh = 0;
    alone = 1; p->rnd = 0; V3(where[0], -1500, 0, 300); V3(where[1], 400, 0, 0);
    if (!dump) {
        bot_on = 1; *(u32*)(table + 2 * 0x1028) = 0xb0700002; table[2 * 0x1028 + 0x11] = 0; *(int*)(obj[0][2] + 0x608) = 1; V3(bot, -4000, 0, 3000); V3(where[2], -4000, 0, 3000); blife = 100;
        for (i = 0; i < 60000; i++) {
            float *g = where[0], x = g[0], z = g[2]; int h = p->held, m = msgs;
            both(16); if (msgs > m) CHECK(net[m & 15][0] & 0x80 && net[m & 15][2] & 1, "told apart from a bolt");
            for (; m0 < msgs; m0++) { u8* w = net[m0 & 15]; int xi = (w[0] & 127) << 4 | w[3] >> 4; if ((w[2] & 1) && xi == 9) { wails++; wailed = now; } }
            if (!p->tw_siren && i % 4000 == 3000) { for (k = 0; k < MANY; k++) { q->tw[k].on = 0; q->tw_heard[k] = 0; } gone_at = now; lates++; }      /* PC 1 comes in just now: it has heard nothing */
            { int c = 0, e, m1 = most_of_(p); for (k = 0; k < MANY; k++) if (p->tw[k].on) c++;
              if (c > together) together = c; CHECK(c <= m1, "not more than asked for");
              if (c && i % 5 == 0) for (k = 0; k < 2; k++) { V3((float*)(cam + 0xc4), where[k][0], where[k][1] + 170, where[k][2] - 300); look(k); CHECK(quads < 3200 && (quads > 300 * c || (k && gone_at)), "they are drawn"); }
              for (k = 0; k < MANY; k++) if (p->tw[k].on) { Twister *s = &p->tw[k], *o = 0; seen_++;
                for (e = 0; e < MANY; e++) if (q->tw[e].on && q->tw[e].seed == s->seed) o = &q->tw[e];
                l = &p->lv[s->lv]; lvs |= 1 << s->lv; lks |= 1 << s->look;
                if (now - s->t0 < 16 && p->tw_siren && k == 0) CHECK(wailed && now - wailed >= p->tw_siren - 20 && now - wailed < p->tw_siren + 30000, "after its siren");
                if (gone_at && now - gone_at < p->tw_last / 32 * 2 + 60) continue;
                if (gone_at && !o && (s->into || (int)(p->tw_last - (now - s->t0)) < (int)p->tw_last / 8 + 100)) continue;
                CHECK(o && o->lv == s->lv && o->look == s->look && len2(s->p[0] - o->p[0], s->p[2] - o->p[2]) < 40 * 40.f, "the same ones on the two PCs");
                CHECK(p->tw_sprite[s->look] && p->tw_sound[k][s->lv], "each with its picture and its sound");
                CHECK(s->p[0] > -6000 && s->p[0] < 6000 && s->p[2] > -6000 && s->p[2] < 6000, "over the map");
                CHECK(len2(s->v[0], s->v[1]) < 4 * l->speed * l->speed || s->into, "not faster than that");
                if (p->tw_merge) { CHECK(!s->grew || s->lv > s->path || s->lv == 5, "stronger"); if (s->grew && (int)(now - s->grew) < 15) merged++; if (s->grew && (int)(now - s->grew) > 3000) CHECK(p->nw[k].core > l->core - 1 && p->nw[k].core < l->core + 1, "and as wide"); }
                else for (e = k + 1; e < MANY; e++) if (p->tw[e].on) CHECK(len2(s->p[0] - p->tw[e].p[0], s->p[2] - p->tw[e].p[2]) > (l->core + p->lv[p->tw[e].lv].core) * (l->core + p->lv[p->tw[e].lv].core), "never one over another"); } 
              if (p->tw_left && !p->tw_born && !rolled) rolled = 1; if (!c && was_) times[was_ - 1]++; was_ = c > was_ ? c : c ? was_ : 0; }
            if (!h && p->held == 1) { caught++; off[0] = g[0]; off[1] = g[2]; high = 0; turns = 0; }
            if (p->held && g[1] > high) high = g[1];
            if (p->held) { inair++; turns += 1.0f; CHECK(len2(g[0] - x, g[2] - z) < 95 * 95.f, "he goes, he does not jump"); }
            if (h == 1 && p->held == 2) { thrown++; }
            if (h == 2 && !p->held) { float d = len2(g[0] - off[0], g[2] - off[1]); if (d > far_) far_ = d; if (dump == 0 && thrown < 9) { char t[64]; int v[4], n = 0, w, c, f; v[0] = high; v[1] = (int)harm_; v[2] = (int)(turns * 16); __asm__("fsqrt" : "+t"(d)); v[3] = d;
                    for (w = 0; w < 4; w++) { char r[8]; c = 0; f = v[w] < 0 ? 0 : v[w]; do r[c++] = '0' + f % 10; while (f /= 10); while (c) t[n++] = r[--c]; t[n++] = ' '; } t[n] = 0; puts_(t); } }
            if (!(g[0] > -6000 && g[0] < 6000 && g[2] > -6000 && g[2] < 6000 && g[1] > -1) && !fails) { num(i); num(g[0]); num(g[1]); num(g[2]); num(p->held); num(obj[0][0][0x604]); num(p->tw[0].p[0]); num(p->tw[0].p[2]); }
            CHECK(g[0] > -6000 && g[0] < 6000 && g[2] > -6000 && g[2] < 6000 && g[1] > -1, "never out of the map");
            for (k = 0; k < 2; k++) if (!obj[k][k][0x544]) { dead++; for (int j = 0; j < 60; j++) both(16); stand(k); V3(where[k], k ? 400 : -1500, 0, k ? 0 : 300); obj[k][k][0x604] = 0; }
            { Fly* f = (Fly*)(B[0] + BOTS) + 2; float* w = where[2]; static float lw[3]; static int still; static u32 seen_at;
              if (!bst && f->st == 1) { bin++; memcpy(bfrom, w, 12); bhigh = 0; bh = bborn; still = 0; }
              if (f->st) { if (w[1] > bhigh) bhigh = w[1]; if (still++ && now - seen_at < 20) CHECK(len2(w[0] - lw[0], w[2] - lw[2]) < 600 * 600.f, "the bot goes, he does not jump"); }
              CHECK(w[0] > -6000 && w[0] < 6000 && w[2] > -6000 && w[2] < 6000 && w[1] > -200, "nor the bot out of the map");
              if (bst && !f->st) { bout++; if (obj[0][2][0x544]) { CHECK(bborn == bh + 1, "told once where he is"); CHECK(len2(w[0] - bot[0], w[2] - bot[2]) < 100 * 100.f, "and he goes on from there"); CHECK((int)*(float*)(obj[0][2] + 0x1b4) == blife, "with the life he has"); } else CHECK(bborn == bh, "a dead one is born by the game"); CHECK(bhigh > 200, "he was high"); }
              memcpy(lw, w, 12); seen_at = now; bst = f->st;
              if (!obj[0][2][0x544] && i % 200 == 0) { obj[0][2][0x544] = 1; *(float*)(obj[0][2] + 0x1b4) = 100; blife = 100; obj[0][2][0x604] = obj[0][2][0x6b8] = 0; V3(bot, -4000, 0, 3000); V3(where[2], -4000, 0, 3000); }
              if (p->tw[0].on && !f->st && obj[0][2][0x544] && !obj[0][2][0x604] && i % 500 == 0) { float a = p->tw[0].p[0] + (p->tw[0].p[0] > 0 ? -60 : 60); *(float*)(obj[0][2] + 0x1b4) = 100; blife = 100; V3(bot, a, under(a, p->tw[0].p[2]), p->tw[0].p[2]); memcpy(w, bot, 12); }
            }
            if (p->tw[0].on && !p->held && i % 40 == 0 && now - p->rest > 4000) { float r = (p->tw[0].lv == 5 ? 2600 : p->lv[p->tw[0].lv].reach * .7f) * (p->tw[0].p[0] > 0 ? -1 : 1); *(float*)(obj[0][0] + 0x1b4) = 100; V3(where[0], p->tw[0].p[0] + r, under(p->tw[0].p[0] + r, p->tw[0].p[2]), p->tw[0].p[2]); obj[0][0][0x604] = 0; }      /* he walks to it */
        }
        num(lates); num(wails); CHECK(!p->tw_siren || wails > 5, "the siren");
        if (p->tw_merge) { puts_("merged"); num(merged); CHECK(merged > 0, "two meet, some time"); }
        num(bin); num(bout); num(bdead); num(bhurt); num(blost); CHECK(bin > 5 && bout >= bin - 1 && btold > 5 * bin && bfall == btold, "the bots too, and the others are told"); CHECK(blost <= 1 /* (the edge of a roof) */, "the bot is not brought back to where he was");
        CHECK(seen_ > 6000, "it comes, now and then"); CHECK(caught > 3 && thrown > 3 && landed > 3, "it lifts him and throws him"); CHECK(nrelay > 20 && nfall > 0, "the others are told");
        CHECK((p->tw_merge ? (lvs & ~(p->tw_on | p->tw_on << 1 | 32)) == 0 : lvs == ((p->tw_giant < 100 ? p->tw_on : 0) | (p->tw_giant ? 32 : 0))) && lks == p->tw_looks, "each of its strengths and pictures comes some time");
        CHECK(together == most_of_(p), "as many together as asked for, some time"); num(times[0]); num(times[1]); num(times[2]);
        CHECK(loops_ > 3 && nstop > 3, "its sound"); CHECK(nhit == 0 && !seen(0), "no bolts with it, when they are off");
        for (k = 0; k < 2; k++) { on(k); ((void TH (*)(void*, int))(B[k] + 8))(scene, 1); CHECK(*(u32**)cli[k] == &clvt[1], "the client as it was"); } CHECK(nmem == 0 && removed == nspr, "nothing of it stays");
        /* a dedicated server: no window, no player of its own; the bots fly all the same */
        { static const int none[] = { I_PACK, I_SPRITE, I_LOADSND, I_FREESND, I_PLAY3D, I_SETPOS, I_HMHIT, I_BUMP, I_FPS, I_SNDPOS, I_SNDVOL, I_STOP, I_PLAYING };
          int f0 = bfall, b0 = bborn + bdead, n0 = nspr; Fly* f = (Fly*)(B[0] + BOTS) + 2; on(0); v_me = 0; v_cli = 0; for (i = 0; i < sizeof none / 4; i++) p->imp[none[i]] = 0;
          for (i = 0; i < 30000; i++) { now += 16; call0(); botstep();
              if (!obj[0][2][0x544]) { obj[0][2][0x544] = 1; *(float*)(obj[0][2] + 0x1b4) = 100; obj[0][2][0x604] = 0; }
              for (k = 0; k < MANY; k++) if (p->tw[k].on && !f->st && i % 300 == 0) { *(float*)(obj[0][2] + 0x1b4) = 100; V3(bot, p->tw[k].p[0] + 60, 0, p->tw[k].p[2]); } }
          CHECK(bfall > f0 + 50 && bborn + bdead > b0 + 2, "without a player on the server too"); CHECK(nspr == n0, "and nothing drawn there"); }
        puts_(fails ? "failed" : "all ok"); quit(fails != 0);
    }
    for (i = 0; i < 90000 && !(p->tw[0].on && now - p->tw[0].t0 > 9000); i++) both(16);
    { static const float from_[6][3] = { { 0, 170, -3200 }, { 0, 170, -6500 }, { 0, 170, -11000 }, { 0, 170, -1200 }, { 60, 500, -260 }, { 0, 170, -3200 } }; float* a = p->tw[0].p; int j;
      for (i = 0; i < 6; i++) { V3((float*)(cam + 0xc4), a[0] + from_[i][0], a[1] + from_[i][1], a[2] + from_[i][2]); if (i == 5) now = p->tw[0].t0 + 2200;
        look(0); j = now - p->tw[0].t0; sys_write(cam + 0xc4, 12); sys_write(p->tw[0].a, 12); sys_write(p->tw[0].p, 12); sys_write(&j, 4); sys_write(&p->tw[0].lv, 8); sys_write(&nd, 4); for (j = 0; j < nd; j++) { sys_write(&layers[j], 4); sys_write(&flags[j], 4); sys_write(&count[j], 4); sys_write(first + from[j], count[j] * 36); } } }
    quit(fails != 0);
}
