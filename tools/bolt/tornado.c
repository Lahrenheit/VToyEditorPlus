/* The tornado (part of bolt.c): now and then one is born, goes about the map for a while and goes away.  The server says only where it
   is born, with the bolts' message and its last bit set; which strength, where it goes and how follow from that place, the same on
   every PC.  Each PC moves its own player, as the game does: off the floor he is falling for the game (+0x604, his speed at +0x5f8,
   where the fall began at +0x798), which walls stop and which takes off his life by the height; here his speed is set, every frame.
   The others are told as the game tells them of a fall. */
#define FALLING(o) (o)[0x604]
#define SPEED(o) ((float*)((o) + 0x5f8))
#define FROM(o) (*(float*)((o) + 0x798))                  /* (his feet + 180) */
#define GRAVITY K(2500)

static void track(P* p, const Twister* s, float t, float* x, float* z) {      /* where it is t seconds after it was born */
    const Level* l = &p->lv[s->path]; u32 h = s->seed; float r = l->roam * (K(0.55) + K(0.45) * part(h >> 3)), w = l->speed / r, q = r * K(0.3);
    float a = part(h >> 13) * K(6.2832), e = part(mix(h) >> 5) * K(6.2832), s0, c0, s1, c1;
    if (h & 1) w = -w;
    turn(a, &s0, &c0); turn(a + w * t, &s1, &c1);
    *x = s->a[0] + r * (c1 - c0); *z = s->a[2] + r * (s1 - s0);
    turn(e, &s0, &c0); turn(e + w * t * K(1.7), &s1, &c1); *x += q * (s1 - s0);
    e = part(h >> 7) * K(6.2832); turn(e, &s0, &c0); turn(e + w * t * K(2.3), &s1, &c1); *z += q * (s1 - s0);
}

static void born(P* p, Twister* s, float x, float z, u32 seed, u32 now) {
    int k, n = 0;
    s->a[0] = s->p[0] = x; s->a[2] = s->p[2] = z; s->seed = seed; s->t0 = s->at = now; s->v[0] = s->v[1] = 0; s->grew = s->gone = s->into = 0; s->path = s->lv;
    for (k = 0; k < 5; k++) n += p->tw_on >> k & 1;
    if (!n) return;
    n = (seed >> 21) % n;
    for (k = 0; k < 5; k++) if ((p->tw_on >> k & 1) && !n--) s->lv = k;
    if ((mix(seed ^ 0x5bd1) >> 9) % 100 < p->tw_giant) s->lv = LEVELS - 1;
    s->path = s->lv;
    for (k = 0, n = 0; k < LOOKS; k++) n += p->tw_looks >> k & 1;
    s->look = 0;
    if (!n) return;
    n = (seed >> 11 & 1023) % n;
    for (k = 0; k < LOOKS; k++) if ((p->tw_looks >> k & 1) && !n--) s->look = k;
}

static void whirl(u8* b, P* p, float x, float z, u32 seed, u32 now) {      /* one is born, on this PC */
    Twister* s = p->tw; float y; int k, i = 0, *h;
    if (!p->tw_on) return;
    for (k = 0; k < MANY; k++) if (p->tw[k].on && p->tw[k].seed == seed && now - p->tw[k].t0 < p->tw_last) return;      /* (told twice) */
    if (!height(b, p, x, z, &y)) return;
    for (k = 1; k < most_of(p) && p->tw[i].on; k++) if (!p->tw[k].on || (int)(p->tw[k].t0 - p->tw[i].t0) < 0) i = k;      /* a free place, or the oldest one's */
    s = &p->tw[i]; h = &p->tw_sound[i][s->lv];
    if (s->on && *h > 0) ((void CD (*)(int)) F(I_STOP))(*h);
    if (p->held == 1 && p->by == i) p->held = 0;
    p->tw_heard[i] = 0;
    born(p, s, x, z, seed, now);
    s->a[1] = s->p[1] = s->y = y; s->on = 1; p->told_at[i] = 0; p->nw[i] = p->lv[s->lv];
    note(b, p, 8, (int)x, (int)y, (int)z, s->lv + 1);
}

/* Two of them meet and become a stronger one (tw_merge).  The server sees to it that their ways cross, and when they are near says so to all with
   the same message, from a place no map has: x 0, and five bits of the number of each.  The stronger one stays and grows for GROW ms to the
   strength after its own; the other one goes round it, nearer and nearer, and fades. */
#define GROW 3000
static int five(u32 seed) { return mix(seed ^ 0x2f6b) >> 9 & 31; }
static int left(P* p, const Twister* s, u32 now) {        /* ms until it is over */
    int k = p->tw_last - (now - s->t0), g = GROW - (int)(now - s->gone);
    return s->into && g < k ? g : k;
}
static void over_to(const Twister* s, const Twister* o, float* ux, float* uz, float* rad) {      /* who went round o goes round s */
    float x = o->p[0] + *ux * *rad - s->p[0], z = o->p[2] + *uz * *rad - s->p[2], d = rt(x * x + z * z);
    *rad = d;
    if (d < 1) { *ux = 1; *uz = 0; } else { *ux = x / d; *uz = z / d; }
}
static void merge(u8* b, P* p, int one, int other, u32 now) {      /* on this PC */
    int i = -1, j = -1, k, *h; Twister *s, *o;
    if (!p->tw_on) return;
    for (k = 0; k < MANY; k++) {
        if (!p->tw[k].on || p->tw[k].into || p->tw[k].grew) continue;
        if (five(p->tw[k].seed) == one) i = k; else if (five(p->tw[k].seed) == other) j = k;
    }
    if (i < 0 || j < 0) return;
    s = &p->tw[i]; o = &p->tw[j]; h = &p->tw_sound[i][s->lv];
    if (*h > 0) ((void CD (*)(int)) F(I_STOP))(*h);
    p->tw_heard[i] = 0;
    k = (o->lv > s->lv ? o->lv : s->lv) + 1; s->lv = k < LEVELS ? k : LEVELS - 1;
    s->grew = now | 1; o->gone = now; o->into = i + 1;
    if (p->held == 1 && p->by == j) { over_to(s, o, &p->ux, &p->uz, &p->rad); p->by = i; }
    for (k = 0; k < 32; k++) {
        Fly* f = (Fly*)(b + BOTS) + k;
        if (f->st == 1 && f->by == j) { over_to(s, o, &f->ux, &f->uz, &f->rad); f->by = i; }
    }
    o->a[0] = o->p[0] - s->p[0]; o->a[2] = o->p[2] - s->p[2];      /* (its own way ends here) */
    note(b, p, 14, (int)s->p[0], (int)s->p[2], s->lv + 1, o->lv + 1);
}

/* Who comes into the match with one about did not hear that it was born.  So the server says it again (who has it does not mind) and right after how far
   it is: at each 32nd part of its life, which one (its five bits), that part, and its strength now. */
static void send(u8* b, P* p, u8* sv, int xi, int zi) {
    ((void THIS (*)(void*, int, int)) F(I_SENDBALL))(sv, (signed char)(0x80 | xi >> 4), (xi & 15) << 12 | zi << 1 | 1);
}
static void again(u8* b, P* p, u8* sv, u32 now) {
    int k, n;
    for (k = 0; k < MANY; k++) {
        const Twister* s = &p->tw[k];
        if (!s->on || s->into) continue;
        n = (now - s->t0) * 32 / p->tw_last;
        if (n <= p->told_at[k] || n > 28) continue;
        p->told_at[k] = n;
        send(b, p, sv, step(s->a[0]), step(s->a[2]));
        send(b, p, sv, 2 + s->lv, five(s->seed) << 5 | n);
    }
}
static void late(u8* b, P* p, int lv, int one, int n, u32 now) {
    int k; u32 e = n * p->tw_last / 32;
    for (k = 0; k < MANY; k++) {
        Twister* s = &p->tw[k];
        if (!s->on || s->into || five(s->seed) != one || (int)(now - s->t0 - e) > -700) continue;
        if (s->lv != lv && !s->grew) {
            if (p->tw_sound[k][s->lv] > 0) ((void CD (*)(int)) F(I_STOP))(p->tw_sound[k][s->lv]);
            p->tw_heard[k] = 0; s->lv = lv; s->grew = (now - GROW) | 1;
        }
        s->t0 = now - e; s->at = now;
        track(p, s, (float)(int)e * K(0.001), &s->p[0], &s->p[2]);
    }
}
static void other(u8* b, P* p, int kind, int w, u32 now) {      /* what else the server says */
    if (!p->tw_on) return;
    if (!kind && w & 1024) merge(b, p, w >> 5 & 31, w & 31, now);
    if (kind >= 2 && kind < 2 + LEVELS) late(b, p, kind - 2, w >> 5 & 31, w & 31, now);
    if (kind == 9) p->sr_at = now | 1;                     /* the siren */
}
static void siren(u8* b, P* p, u8* me, u32 now) {         /* it is heard everywhere: it goes with the player */
    const float* g;
    if (!p->sr_at || p->sr_snd <= 0 || !me) return;
    if ((int)(now - p->sr_at) > 15000) { p->sr_at = 0; return; }
    g = ((float* CD (*)(int)) F(I_GETPOS))(ACT(me));
    if (p->sr_at & 1) { p->sr_at &= ~1u; if (!p->sr_at) p->sr_at = 2; ((void CD (*)(int, const float*, int)) F(I_PLAY3D))(p->sr_snd, g, 0); }
    else ((void CD (*)(int, const float*)) F(I_SNDPOS))(p->sr_snd, g);
}

static float to_start(u8* b, P* p, float x, float z) {    /* how far the nearest start point is */
    u8* m = VAR(I_MAIN); float best = K(1e12); int i;
    for (i = 0; m && i < *(int*)(m + 0x1a70); i++) {
        const float* q = (const float*)((*(u8***)(m + 0x1a68))[i] + 0x2c); float dx = q[0] - x, dz = q[2] - z;
        if (dx * dx + dz * dz < best) best = dx * dx + dz * dz;
    }
    return rt(best);
}

static int near_by(P* p, const Twister* s, float ts, const Twister* o, float to, float more) {
    float x, z, ox, oz, far_ = p->lv[s->path].core + p->lv[o->path].core + more;
    track(p, s, ts, &x, &z); track(p, o, to, &ox, &oz); x -= ox; z -= oz;
    return x * x + z * z < far_ * far_;
}
static int meets(P* p, const Twister* s, const Twister* o, u32 now) {      /* do their ways cross while both are whole, and with time left? */
    int t, was = now - o->t0, rest = p->tw_last > 40000 ? 10000 : p->tw_last / 4;
    if (near_by(p, s, K(2), o, was * K(0.001) + K(2), K(1500))) return 0;      /* (not born side by side) */
    for (t = 5000; t + was + rest < (int)p->tw_last; t += 500) if (near_by(p, s, t * K(0.001), o, (t + was) * K(0.001), K(600))) return 1;
    return 0;
}
static int open_way(u8* b, P* p, const Twister* s, float r, float y0) {      /* all of its way is over the part of the map that is played */
    int k, n; float x, z, y;
    for (k = 0; k * 2000 <= (int)p->tw_last; k++) {
        track(p, s, (float)(k * 2), &x, &z);
        if (!height(b, p, x, z, &y) || y - y0 > K(1500) || y0 - y > K(1500) || to_start(b, p, x, z) > K(3500)) return 0;
        for (n = 0; n < 4; n++) if (!height(b, p, x + (n & 1 ? r : -r), z + (n & 2 ? r : -r), &y)) return 0;
    }
    return 1;
}
static void crash(u8* b, P* p, u8* sv, u32 now) {         /* the server: the two that are to meet are near */
    Twister *s = 0, *o = 0; int k;
    if (!p->pair[0]) return;
    for (k = 0; k < MANY; k++) if (p->tw[k].on) { if (p->tw[k].seed == p->pair[0]) s = &p->tw[k]; if (p->tw[k].seed == p->pair[1]) o = &p->tw[k]; }
    if (!s || !o) { p->pair[0] = p->pair[1] = 0; return; }
    if (now - s->t0 < 4000 || now - o->t0 < 4000 || !near_by(p, s, (now - s->t0) * K(0.001), o, (now - o->t0) * K(0.001), K(800))) return;
    k = 1024 | five(s->seed) << 5 | five(o->seed);
    p->pair[0] = p->pair[1] = 0;
    send(b, p, sv, 0, k);
    other(b, p, 0, k, now);
}

static void brew(u8* b, P* p, u8* sv, u8* me, u8* cl, u32 now) {      /* the server's part: when, where and how many */
    Twister *s = &p->sent[p->tw_born], *mate; int xi, zi, k, n; float at[3], x, z, r;
    if (p->tw_on) { crash(b, p, sv, now); again(b, p, sv, now); }
    if (p->tw_on && p->tw_siren && !p->warned && !p->tw_left && (int)(now + p->tw_siren - p->tw_next) >= 0 && !sv[0x90c]) {
        p->warned = 1;
        if ((int)(p->tw_next - now - p->tw_siren) < 0) p->tw_next = now + p->tw_siren;
        send(b, p, sv, 9, 0); other(b, p, 9, 0, now);
    }
    if (!p->tw_on || (int)(now - p->tw_next) < 0 || sv[0x90c]) return;
    if (!p->tw_left) { n = (rnd(p) >> 8) % 100; p->tw_left = n < (int)p->tw_more[1] ? 3 : n < (int)(p->tw_more[0] + p->tw_more[1]) ? 2 : 1; }
    p->tw_next = now + (++p->tw_tries % 40 || p->tw_born ? 50 : 2000);
    if (p->tw_born && p->tw_tries > 160) goto all;         /* (no room for another one) */
    if (p->tw_tries % 200 == 1) {                          /* which strength it is going to be (the big ones find a place less often: they are not left out for that) */
        born(p, s, 0, 0, rnd(p), now); p->tw_want = s->lv;
    }
    if (p->tw_tries == 1) p->tw_meet = p->tw_born && !p->pair[0] && (rnd(p) >> 8) % 100 < p->tw_merge;
    if (p->tw_tries > 110) p->tw_meet = 0;                 /* (it does not work out here) */
    mate = 0;
    for (n = 0; ; n++) {                                   /* a place whose number says so */
        if (n >= 16) return;
        if (!choose(b, p, me, at, &xi, &zi)) continue;
        born(p, s, at[0], at[2], mix(xi << 11 | zi), now);
        for (k = 0; k < (int)p->tw_born && five(p->sent[k].seed) != five(s->seed); k++) ;
        if (k < (int)p->tw_born || s->lv != p->tw_want || xi < KINDS) continue;
        if (!p->tw_meet) break;
        for (k = 0; k < (int)p->tw_born && !mate; k++) if (meets(p, s, &p->sent[k], now)) mate = &p->sent[k];
        if (mate) break;
    }
    r = p->lv[s->lv].ring * K(1.2);
    if (mate) {
        k = (mate->lv > s->lv ? mate->lv : s->lv) + 1; r = p->lv[k < LEVELS ? k : LEVELS - 1].ring * K(1.2);
        if (mate->lv >= s->lv && !open_way(b, p, mate, r, at[1])) return;      /* (it is the one that grows) */
        if (mate->lv >= s->lv) r = p->lv[s->lv].ring * K(1.2);
    }
    if (!open_way(b, p, s, r, at[1])) return;
    for (k = 0; k * 1000 <= (int)p->tw_last; k++)          /* and never over another one */
        for (n = 0; n < (int)p->tw_born; n++) {
            const Twister* o = &p->sent[n]; float ox, oz, far_;
            if (o == mate) continue;
            far_ = p->lv[s->lv + (mate && s->lv < LEVELS - 1)].core + p->lv[o->lv + ((o->seed == p->pair[0] || o->seed == p->pair[1]) && o->lv < LEVELS - 1)].core + K(500);
            track(p, s, (float)k, &x, &z); track(p, o, k + (int)(now - o->t0) * K(0.001), &ox, &oz);
            ox -= x; oz -= z;
            if (ox * ox + oz * oz < far_ * far_) return;
        }
    if (mate) { n = mate->lv >= s->lv; p->pair[!n] = mate->seed; p->pair[n] = s->seed; }      /* [0]: the one that stays */
    xi = 0x80 | xi >> 4 | (xi & 15) << 20; k = (xi >> 20) << 12 | zi << 1 | 1; xi &= 255;
    ((void THIS (*)(void*, int, int)) F(I_SENDBALL))(sv, (signed char)xi, k);
    strike(b, p, xi, k, now);                              /* (a server without a player too: its bots) */
    p->tw_tries = 0;
    p->tw_next = now + 300 + (rnd(p) >> 4) % 2500;
    if (++p->tw_born < p->tw_left) return;
all:
    p->tw_tries = p->tw_left = p->tw_born = p->warned = 0;
    p->tw_next = now + p->tw_last + p->tw_every0 + (p->tw_every1 > p->tw_every0 ? (rnd(p) >> 4) % (p->tw_every1 - p->tw_every0) : 0);
}

/* ---- this PC's player */
static void pass(u8* b, P* p, u8* sv, int from, const float* at, const float* v, float yaw, u32* m) {      /* the server says that ``from`` is falling, to who is not a bot */
    int i;
    m[0] = from | 0x2100; m[7] = (u32)(int)(yaw * K(10000)) & 0xffff;
    for (i = 0; i < 3; i++) { ((float*)m)[1 + i] = at[i]; ((float*)m)[4 + i] = v[i]; }
    for (i = 0; i < 32; i++) {                             /* (as it passes on a fall) */
        const u8* o = *(u8**)(sv + 0x30) + i * 0x1028;
        if (!o[0x11] && !o[0x10] && (*(u32*)o & 0xffffff00u) != 0xb0700000u) ((void THIS (*)(void*, int, void*, int, int)) F(I_ADDSEND))(sv, i, m, 0x20, 1);
    }
}

static void tell(u8* b, P* p, u8* me, u8* sv, u8* cl, const float* g, u32 now) {      /* the others: where he is in the air, and his speed */
    u32 m[8]; int i, n = 0; const char* c = *(const char**)(me + 0x18); float y;
    if (now - p->told < 100) return;
    if (height(b, p, g[0], g[2], &y) && g[1] - y < K(150)) return;      /* (so near the floor they would wait for a fall that does not come) */
    p->told = now;
    if (cl) {
        m[0] = 0; m[7] = (u32)(int)(*(float*)(me + 0x8c4) * K(10000)) & 0xffff;
        for (i = 0; i < 3; i++) { ((float*)m)[1 + i] = g[i]; ((float*)m)[4 + i] = SPEED(me)[i]; }
        ((u8 THIS (*)(void*, void*)) F(I_SENDFALL))(cl, m);
        return;
    }
    if (!sv || !c) return;
    for (; *c >= '0' && *c <= '9'; c++) n = n * 10 + *c - '0';
    pass(b, p, sv, n, g, SPEED(me), *(float*)(me + 0x8c4), m);
}

static void drag(u8* b, P* p, u8* scene, u8* me, const float* g, float vx, float vz) {      /* on the floor: where nothing is in the way */
    float T[3], O[3], h[3]; void* who;
    T[0] = g[0] + vx; T[1] = g[1] + K(50); T[2] = g[2] + vz;
    O[0] = T[0]; O[1] = T[1] - K(150); O[2] = T[2];
    if (!((u8 CD (*)(float*, float*, float*)) F(I_HMHIT))(O, T, h)) return;
    O[0] = g[0]; O[1] = T[1]; O[2] = g[2];
    if (((u8 CD (*)(int, int, float*, float*, u32, void**)) F(I_BUMP))(ACT(me), *(int*)(scene + 0xa4), T, O, *(u32*)(me + 0x9c), &who)) return;
    T[1] = g[1];
    ((void CD (*)(int, void*)) F(I_SETPOS))(ACT(me), T);
}

static int lands(u8* b, P* p, const Level* l, const Twister* s, const float* g, float y, float low, float ux, float uz, float out) {      /* thrown from g: is it a good place? */
    float a = (l->up + rt(l->up * l->up + K(2) * GRAVITY * (g[1] - y + K(100)))) / GRAVITY, x, z, h;      /* a: how long he will be in the air */
    x = (-uz * out + s->v[0]) * a; z = (ux * out + s->v[1]) * a;
    if (!height(b, p, g[0] + x * K(1.3), g[2] + z * K(1.3), &h)) return 0;      /* (not next to the edge) */
    x += g[0]; z += g[2];
    return height(b, p, x, z, &h) && h - low < K(1500) && low - h < K(1500) && to_start(b, p, x, z) < K(3000);
}

static float most(float v, float top) { return v > top ? top : v < -top ? -top : v; }

static void ride(u8* b, P* p, u8* scene, u8* me, u8* sv, u8* cl, u32 now) {
    Twister* s = &p->tw[p->by]; const Level* l; int t, fps = ((int CD (*)(void)) F(I_FPS))(), grown, k;
    float *G = ((float* CD (*)(int)) F(I_GETPOS))(ACT(me)), g[3], dt, dx, dz, d, y, *v = SPEED(me), T[3], v3[3]; void* who;
    if (!me[0x544] || LIFE(me) < 1 || *(int*)(me + 0x8d4)) { p->held = 0; p->alive = now; return; }
    if (fps < 1) return;                                   /* (the game's own step takes a whole second then) */
    dt = 1 / (float)fps;
    for (k = 0; k < 3; k++) g[k] = G[k];
    if (!p->held) {                                        /* the one he is deepest in */
        float best = K(1e12);
        for (k = 0; k < MANY; k++) {
            Twister* o = &p->tw[k];
            if (!o->on) continue;
            dx = g[0] - o->p[0]; dz = g[2] - o->p[2]; d = rt(dx * dx + dz * dz) / p->nw[k].reach;
            if (d < best) { best = d; p->by = k; }
        }
        s = &p->tw[p->by];
    }
    l = &p->nw[p->by]; t = now - s->t0;
    grown = s->on && t > 3000 && left(p, s, now) > 1500;
    dx = g[0] - s->p[0]; dz = g[2] - s->p[2]; d = rt(dx * dx + dz * dz);
    if (p->held == 2) {                                    /* thrown: the game does the rest */
        if (!FALLING(me) || now - p->since > 8000) { p->held = 0; p->rest = now; note(b, p, 11, (int)g[0], (int)g[1], (int)g[2], (int)LIFE(me)); return; }
        if (g[1] > p->top) p->top = g[1];
        FROM(me) = p->tw_fall ? p->top + K(180) - l->soft : g[1];
        tell(b, p, me, sv, cl, g, now);
        return;
    }
    if (!p->held) {
        if (!grown || d > l->reach || now - p->alive < 4000 || now - p->rest < 3000) return;
        if (g[1] - s->p[1] > K(1200) || s->p[1] - g[1] > K(900) || FALLING(me)) return;
        if (!height(b, p, g[0], g[2], &y) || y - g[1] > K(120)) return;      /* under a roof */
        T[0] = g[0]; T[1] = g[1] + K(1000); T[2] = g[2]; v3[0] = g[0]; v3[1] = g[1] + K(60); v3[2] = g[2];      /* (the floor's map does not know of every house) */
        if (((u8 CD (*)(int, int, float*, float*, u32, void**)) F(I_BUMP))(ACT(me), *(int*)(scene + 0xa4), T, v3, *(u32*)(me + 0x9c), &who)) return;
        if (d > l->core) {                                 /* towards it, and round it */
            y = l->pull * (K(0.35) + K(0.65) * (l->reach - d) / (l->reach - l->core)) * dt / d;
            drag(b, p, scene, me, g, (-dx - dz * K(0.6)) * y, (-dz + dx * K(0.6)) * y);
            return;
        }
        p->held = 1; p->since = now; p->rad = d; p->low = y; p->high = y + K(160); p->top = g[1];
        if (d < 1) { p->ux = 1; p->uz = 0; } else { p->ux = dx / d; p->uz = dz / d; }
        note(b, p, 9, (int)g[0], (int)g[1], (int)g[2], (int)LIFE(me));
    }
    k = now - p->since;
    if (!height(b, p, g[0], g[2], &y)) y = p->low;
    if (!FALLING(me)) {                                    /* off the floor: from there on the game itself has him falling */
        if (y - g[1] > K(300) || k > 12000) { p->held = 0; p->rest = now; return; }      /* (something is over him now) */
        T[0] = g[0]; T[1] = (y > g[1] ? y : g[1]) + K(160); T[2] = g[2];
        ((void CD (*)(int, void*)) F(I_SETPOS))(ACT(me), T);
        return;
    }
    {   /* round it, up */
        float sn, cs, x; const float w = l->turn / (p->rad + K(60)) * dt, up = l->rise * dt;
        turn(w, &sn, &cs); x = p->ux * cs - p->uz * sn; p->uz = p->ux * sn + p->uz * cs; p->ux = x;
        x = rt(p->ux * p->ux + p->uz * p->uz); p->ux /= x; p->uz /= x;
        x = K(3) * dt; p->rad += (l->ring - p->rad) * (x > 1 ? 1 : x);
        if (p->high < p->low + l->lift) p->high += up;
    }
    FROM(me) = g[1];                                       /* (no harm from what stops him before he is thrown) */
    if (k > (int)l->hold || !grown) {
        float out = l->out; int well;
        if (k > (int)l->hold + 2000) out *= K(0.5);        /* (not so far, then) */
        well = lands(b, p, l, s, g, y, p->low, p->ux, p->uz, out);
        if (well || !grown || k > (int)l->hold + 4000) {
            v[0] = well ? -p->uz * out + s->v[0] : 0; v[1] = l->up; v[2] = well ? p->ux * out + s->v[1] : 0;      /* (nowhere good to throw him: he drops there) */
            p->held = 2; p->since = now; p->top = g[1]; p->told = now - 1000;
            note(b, p, 10, (int)g[0], (int)g[1], (int)g[2], well);
            tell(b, p, me, sv, cl, g, now);
            return;
        }
    }
    T[1] = p->high > y + K(200) ? p->high : y + K(200);
    T[0] = s->p[0] + p->ux * p->rad; T[2] = s->p[2] + p->uz * p->rad;
    if (!height(b, p, T[0], T[2], &d)) { T[0] = s->p[0]; T[2] = s->p[2]; }      /* (never over the edge of the map) */
    v[0] = most((T[0] - g[0]) / dt, K(4000)); v[2] = most((T[2] - g[2]) / dt, K(4000));
    v[1] = most((T[1] - g[1]) / dt, K(1400)) + GRAVITY * dt;       /* (the game takes that off first) */
    tell(b, p, me, sv, cl, g, now);
}

static void goes(u8* b, P* p, int one, u32 now) {         /* one of them, every frame: its place, its sound */
    Twister* s = &p->tw[one]; int t = now - s->t0, k, snd = p->tw_sound[one][s->lv]; u32* heard = &p->tw_heard[one]; float x, z, y, low, dt = (int)(now - s->at) * K(0.001);
    if (s->on && left(p, s, now) <= 0) { s->on = 0; if (snd > 0) ((void CD (*)(int)) F(I_STOP))(snd); *heard = 0; }
    if (s->on) {
        if (s->into) {                                     /* round the one that takes it in */
            const Twister* o = &p->tw[s->into - 1]; float f = clip((int)(now - s->gone) * K(1.0 / GROW)), sn, cs;
            turn(f * f * K(7), &sn, &cs); f = 1 - f * f * (K(3) - 2 * f);
            x = o->p[0] + (s->a[0] * cs - s->a[2] * sn) * f; z = o->p[2] + (s->a[0] * sn + s->a[2] * cs) * f;
        } else track(p, s, t * K(0.001), &x, &z);
        if (s->grew) {                                     /* and this one grows */
            const float *u = (const float*)&p->lv[s->path], *w = (const float*)&p->lv[s->lv]; float f = clip((int)(now - s->grew) * K(1.0 / GROW)), *q = (float*)&p->nw[one];
            f = f * f * (K(3) - 2 * f);
            for (k = 0; k < 17; k++) q[k] = u[k] + (w[k] - u[k]) * f;
            p->nw[one].hold = p->lv[s->lv].hold;
        }
        if (dt > 0) { s->v[0] = (x - s->p[0]) / dt; s->v[1] = (z - s->p[2]) / dt; s->at = now; }
        s->p[0] = x; s->p[2] = z;
        if (height(b, p, x, z, &y)) {                      /* its foot: on the street, not up on each roof it goes over */
            low = y;
            for (k = 0; k < 4; k++) {
                float r = p->nw[one].reach * K(0.6), h; if (r > K(1200)) r = K(1200);
               
                if (height(b, p, x + (k < 2 ? (k ? r : -r) : 0), z + (k > 1 ? (k & 1 ? r : -r) : 0), &h) && h < low && y - h < K(900)) low = h;
            }
            s->y = low;
        }
        x = K(2) * dt; s->p[1] += (s->y - s->p[1]) * (x > 1 ? 1 : x);
        if (snd > 0) {
            float at[3], v = clip(t * K(1 / 3000.0)) * clip(left(p, s, now) * K(1 / 3000.0));
            at[0] = s->p[0]; at[1] = s->p[1] + K(300); at[2] = s->p[2];
            if (!*heard || (now - *heard > 1000 && !((u8 CD (*)(int)) F(I_PLAYING))(snd))) ((void CD (*)(int, float*, int)) F(I_PLAY3D))(snd, at, 1);
            if (!*heard || now - *heard > 1000) *heard = now | 1;
            ((void CD (*)(int, float*)) F(I_SNDPOS))(snd, at);
            ((void CD (*)(int, float)) F(I_SNDVOL))(snd, v);
        }
    }
}

static void blow(u8* b, P* p, u8* scene, u8* me, u8* sv, u8* cl, u32 now) {      /* a player's PC, every frame */
    int k;
    if (!p->tw_on) return;
    for (k = 0; k < MANY; k++) goes(b, p, k, now);
    siren(b, p, me, now);
    if (me) ride(b, p, scene, me, sv, cl, now);
}

/* ---- the bots.  BOTS.DLL (TOL Revival) makes them play as clients of their own inside the server: their number at the network is 0xb07000xx.  It moves
   them in its own memory and says where they are, as a client does.  Nothing of it is changed: the server says that they are falling, again and
   again (while a player falls the game does not look at where he says he is, on any PC), and at the end sends the bot, only to him, the game's
   message of where one is born: from there he goes on. */
static int bumps(u8* b, P* p, u8* scene, u8* o, const float* from, const float* to, float up) {
    float T[3], O[3]; void* who; int k;
    if (!p->imp[I_BUMP]) return 0;                         /* (a server without a window) */
    for (k = 0; k < 3; k++) { T[k] = to[k]; O[k] = from[k]; }
    T[1] += up; O[1] += K(60);
    return ((u8 CD (*)(int, int, float*, float*, u32, void**)) F(I_BUMP))(ACT(o), *(int*)(scene + 0xa4), T, O, *(u32*)(o + 0x9c), &who);
}

static void crash_down(u8* b, P* p, u8* sv, u8* o, float harm) {      /* the fall's harm, where he is */
    const float* g = ((float* CD (*)(int)) F(I_GETPOS))(ACT(o)); float dir[3], n[3];
    dir[0] = 1; dir[1] = dir[2] = 0; n[0] = g[0]; n[1] = g[1] + K(100); n[2] = g[2];
    harmed(b, p, sv, o, dir, n, harm, p->fallen);
}

static void settle(u8* b, P* p, u8* sv, u8* o, int i, Fly* f, const float* at) {      /* the bot goes on from here */
    u32 m[6];
    f->sent = 1;
    m[0] = i | 0x0e00; ((float*)m)[1] = at[0]; ((float*)m)[2] = at[1] + K(10); ((float*)m)[3] = at[2];
    ((float*)m)[4] = part(rnd(p) >> 4) * K(6.2832) - K(3.1416); m[5] = (u8)*(int*)(o + 0x608);
    ((void THIS (*)(void*, int, void*, int, int)) F(I_ADDSEND))(sv, i, m, 0x18, 0);
}

static void flock(u8* b, P* p, u8* scene, u8* me, u8* sv, u32 now) {
    int i, k, ms = now - p->flew; float dt; u32 m[8];
    if (!p->tw_on || !sv || !ms || !*(u8**)(sv + 0x30)) return;
    p->flew = now;
    if (!me) for (k = 0; k < MANY; k++) goes(b, p, k, now);       /* (nobody plays on this PC: blow has not done it) */
    if (ms > 100) ms = 100;
    __asm__("" : "+r"(ms));                               /* (or the compiler keeps the 100 as a number in memory) */
    dt = ms * K(0.001);
    for (i = 0; i < 32; i++) {
        const u8* q = *(u8**)(sv + 0x30) + i * 0x1028; Fly* f = (Fly*)(b + BOTS) + i; u8* o; Twister* s; const Level* l; float n[3], x, z, y; int t, grown, el;
        if (q[0x11] || q[0x10] || (*(u32*)q & 0xffffff00u) != 0xb0700000u) continue;
        o = player(b, p, i);
        if (!o || o == me || !o[0x544] || !*(char**)(o + 0x18) || LIFE(o) < 1) { f->st = 0; f->alive = now; continue; }
        if (f->st == 3) {                                  /* (his life is full again for him when he is told his place: the harm goes after it, with the life he has) */
            if (now - f->since < 400) continue;
            f->st = 0; f->rest = now;
            if (f->v[0] < 1) {                             /* unharmed: only his life as it was, to him alone (the game's message of a hit) */
                m[0] = i | 0xfc00; m[1] = i << 8 | (u32)(int)LIFE(o) << 16; m[2] = 0;
                ((void THIS (*)(void*, int, void*, int, int)) F(I_ADDSEND))(sv, i, m, 9, 0);
                continue;
            }
            if (sv[0x90c]) continue;
            crash_down(b, p, sv, o, f->v[0]);
            continue;
        }
        if (!f->st) {
            const float* g = ((float* CD (*)(int)) F(I_GETPOS))(ACT(o));
            if (now - f->alive < 4000 || now - f->rest < 3000 || sv[0x90c]) continue;
            for (k = 0; k < MANY; k++) {
                s = &p->tw[k]; l = &p->nw[k]; t = now - s->t0;
                if (!s->on || t < 3000 || left(p, s, now) < 1500) continue;
                x = g[0] - s->p[0]; z = g[2] - s->p[2]; y = rt(x * x + z * z);
                if (y > (l->core + l->reach) * K(0.5) || g[1] - s->p[1] > K(1200) || s->p[1] - g[1] > K(900)) continue;      /* (they are not drawn to it: it takes them from farther) */
                f->rad = y; f->ux = y < 1 ? 1 : x / y; f->uz = y < 1 ? 0 : z / y;
                break;
            }
            if (k == MANY || !height(b, p, g[0], g[2], &y) || y - g[1] > K(120) || bumps(b, p, scene, o, g, g, K(1000))) continue;      /* (nor under a roof) */
            for (t = 0; t < 3; t++) f->p[t] = g[t];
            f->p[1] = y + K(160); f->low = y; f->high = y + K(160); f->st = 1; f->since = now; f->by = k; f->told = now - 1000; f->sent = 0;
            f->v[0] = f->v[2] = 0; f->v[1] = K(300);
            note(b, p, 12, i, (int)g[0], (int)g[2], (int)LIFE(o));
        }
        s = &p->tw[f->by]; l = &p->nw[f->by]; el = now - f->since;
        if (!height(b, p, f->p[0], f->p[2], &y)) y = f->low;
        if (f->st == 1) {
            float sn, cs;
            grown = s->on && left(p, s, now) > 1500;
            turn(l->turn / (f->rad + K(60)) * dt, &sn, &cs); x = f->ux * cs - f->uz * sn; f->uz = f->ux * sn + f->uz * cs; f->ux = x;
            x = rt(f->ux * f->ux + f->uz * f->uz); f->ux /= x; f->uz /= x;
            x = K(3) * dt; f->rad += (l->ring - f->rad) * (x > 1 ? 1 : x);
            if (f->high < f->low + l->lift) f->high += l->rise * dt;
            n[0] = s->p[0] + f->ux * f->rad; n[2] = s->p[2] + f->uz * f->rad;
            if (!height(b, p, n[0], n[2], &x)) { n[0] = s->p[0]; n[2] = s->p[2]; }
            n[1] = f->high > y + K(200) ? f->high : y + K(200);
            for (k = 0; k < 3; k++) f->v[k] = most((n[k] - f->p[k]) / dt, k == 1 ? K(1400) : K(4000));
            if (el > (int)l->hold || !grown) {
                float out = l->out; int well;
                if (el > (int)l->hold + 2000) out *= K(0.5);
                well = lands(b, p, l, s, f->p, y, f->low, f->ux, f->uz, out);
                if (well || !grown || el > (int)l->hold + 4000) {
                    f->v[0] = well ? -f->uz * out + s->v[0] : 0; f->v[1] = l->up; f->v[2] = well ? f->ux * out + s->v[1] : 0;
                    f->st = 2; f->since = now; f->top = f->p[1]; f->told = now - 1000; el = 0;
                }
            }
        } else f->v[1] -= GRAVITY * dt;
        for (k = 0; k < 3; k++) n[k] = f->p[k] + f->v[k] * dt;
        if (!height(b, p, n[0], n[2], &x) || bumps(b, p, scene, o, f->p, n, K(60))) { n[0] = f->p[0]; n[2] = f->p[2]; f->v[0] = f->v[2] = 0; } else y = x;
        for (k = 0; k < 3; k++) f->p[k] = n[k];
        if (f->st == 1 && f->p[1] < y + K(80)) f->p[1] = y + K(80);      /* (over the edge of a roof) */
        if (f->st == 2) {
            float harm;
            if (f->p[1] > f->top) f->top = f->p[1];
            harm = p->tw_fall ? (f->top - l->soft - y - K(370)) * K(0.2) : 0;
            if (!f->sent && f->v[1] < 0 && f->p[1] - y < K(300) && harm < LIFE(o) - 1) {      /* about to land, alive: the bot is told where, so that he does not go back */
                x = f->p[1] > y ? (f->v[1] + rt(f->v[1] * f->v[1] + K(2) * GRAVITY * (f->p[1] - y))) / GRAVITY : 0;      /* (how long until then) */
                n[0] = f->p[0] + f->v[0] * x; n[2] = f->p[2] + f->v[2] * x;
                if (!height(b, p, n[0], n[2], &z) || z - y > K(150) || bumps(b, p, scene, o, f->p, n, K(60))) { n[0] = f->p[0]; n[2] = f->p[2]; z = y; }
                if (y - z < K(100)) { n[1] = z; settle(b, p, sv, o, i, f, n); }      /* (else he goes over the edge of a roof: later) */
            }
            if (f->p[1] <= y || (!o[0x604] && f->v[1] < 0 && f->p[1] - y < K(150)) || el > 8000) {      /* he lands (the game may see it a moment before) */
                note(b, p, 13, i, (int)f->p[0], (int)f->p[2], (int)harm);
                f->since = f->rest = now; f->p[1] = y; f->v[0] = harm;
                if (!f->sent && harm < LIFE(o) - 1) settle(b, p, sv, o, i, f, f->p);
                f->st = f->sent ? 3 : 0;
                if (!f->sent && !sv[0x90c]) crash_down(b, p, sv, o, harm);      /* he does not survive it */
                continue;
            }
        }
        if ((now - f->told >= (now - f->since < 1000 ? 50 : 100) || !o[0x604]) && f->p[1] - y > (f->st == 1 ? K(40) : K(150))) {
            f->told = now;
            pass(b, p, sv, i, f->p, f->v, 0, m);
            ((void THIS (*)(void*, void*)) F(I_FALLMSG))(o, m);      /* and this PC's own picture of him */
        }
    }
}

/* ---- the drawing.  vtoy_tornado*.tex, 512 x 512: the funnel's skin, once round it (0 .. 512, 0 .. 256; it also goes on from its foot to its
   top), a puff of dust (0 .. 256, 256 .. 512), what flies in it (256 .. 512, 256 .. 512: 4 x 4 pictures of 64) */
#define RINGS 15
#define SIDES 20

static float wide_at(const Level* l, float h) { return l->wide * (K(0.42) + K(0.9) * h + K(2.4) * h * h * h); }
static void bent(const Level* l, float t, float h, float* x, float* z) {      /* how far its middle is from upright, at that height (0 .. 1) */
    float s, c, a = h * l->wide * K(1.6);
    turn(t * K(0.8) - h * K(3.2), &s, &c); *x = s * a; *z = c * a * K(0.8);
    turn(t * K(1.9) + h * K(7), &s, &c); *x += s * l->wide * K(0.16); *z += c * l->wide * K(0.16);
}
static u32 shade(u32 rgb, float f, float a) {
    int r = (int)((int)(rgb >> 16 & 255) * f), g = (int)((int)(rgb >> 8 & 255) * f), e = (int)((int)(rgb & 255) * f);
    return tint((r > 255 ? 255 : r) << 16 | (g > 255 ? 255 : g) << 8 | (e > 255 ? 255 : e), a);
}

static float seen(const D* d, float x, float y, float z) {     /* nothing is cut off where the game stops drawing */
    x -= d->c[0]; y -= d->c[1]; z -= d->c[2];
    return clip((d->far - rt(x * x + y * y + z * z)) / (d->far * K(0.15)));
}

static void funnel(u8* kernel, D* d, const Twister* s, u32 now) {
    P* p = d->p; const Level* l = &p->nw[s - p->tw]; int ms = now - s->t0, k, i, j, pass, coat, layer, spr = p->tw_sprite[s->look]; const u32 col = p->tint[s->look]; const float dark = l->dark;
    float t = ms * K(0.001), grow = clip(t * K(0.3)) * K(1.25), gone = clip(left(p, s, now) * K(1 / 3000.0)) * K(1.25), dist, clear, q[3];
    if (ms < 0 || left(p, s, now) <= 0) return;
    if (gone < grow) grow = gone;
    q[0] = s->p[0] - d->c[0]; q[1] = s->p[2] - d->c[2]; dist = rt(q[0] * q[0] + q[1] * q[1]);
    clear = clip((d->far * K(1.05) - dist) / (d->far * K(0.3)));
    if (clear <= 0) return;
    layer = 11 + (int)(dist * K(256) / d->far); if (layer > 254) layer = 254;
    for (i = 0; i < 12; i++) {                             /* the cloud it hangs from */
        u32 h = mix(s->seed + i * 131); float sn, cs, r = l->wide * (1 + K(3.5) * part(h >> 4)), x, z;
        bent(l, t, 1, &x, &z); turn(i * K(0.5236) + t * K(0.5), &sn, &cs);
        q[0] = s->p[0] + x + cs * r; q[1] = s->p[1] + l->tall * (K(0.93) + K(0.1) * part(h >> 14)); q[2] = s->p[2] + z + sn * r;
        face(d, q, l->wide * (K(2.2) + K(1.4) * part(h)), t * K(0.35) + i, 0, 256, 256, shade(col, dark * K(0.55), clear * seen(d, q[0], q[1], q[2]) * clip(grow * K(2)) * K(0.55)));
    }
    with(kernel, d, spr, layer + 1, OVER);
    for (coat = 0; coat < 2; coat++) {                     /* the dense one, and dust round it that goes slower */
        float cs[SIDES + 1], sn[SIDES + 1], ox[RINGS + 1], oz[RINGS + 1], r[RINGS + 1], y[RINGS + 1], a[RINGS + 1];
        if (!room(d, RINGS * SIDES)) break;
        for (i = 0; i <= SIDES; i++) turn((i % SIDES) * K(0.314159) + t * (coat ? K(2.1) : K(3.6)), &sn[i], &cs[i]);
        for (k = 0; k <= RINGS; k++) {
            float h = k * K(1.0 / RINGS), m;
            bent(l, t, h, &ox[k], &oz[k]);
            y[k] = s->p[1] - K(20) + l->tall * h * (K(0.45) + K(0.55) * h); r[k] = wide_at(l, h) * (coat ? K(1.3) : 1);
            m = h > K(0.72) ? (1 - h) * K(1 / 0.28) : 1;
            if (h < K(0.16)) m = K(0.15) + h * K(5.3);
            a[k] = clip((grow - (1 - h)) * K(4)) * m * clear * (coat ? K(0.55) : K(0.95));
            ox[k] += s->p[0]; oz[k] += s->p[2]; a[k] *= seen(d, ox[k], y[k], oz[k]);
        }
        for (pass = 0; pass < 2; pass++)                   /* its far side first */
            for (k = 0; k < RINGS; k++) {
                float ex = d->c[0] - ox[k], ez = d->c[2] - oz[k], el = rt(ex * ex + ez * ez) + 1, v0 = K(4) + (k % 5) * K(49.6);
                ex /= el; ez /= el;
                for (i = 0; i < SIDES; i++) {
                    if ((cs[i] * ex + sn[i] * ez > 0) != pass) continue;
                    for (j = 0; j < 4; j++) {
                        int n = i + (j & 1), o = k + (j >> 1); float X = ox[o] + cs[n] * r[o], Z = oz[o] + sn[n] * r[o], gx = d->c[0] - X, gz = d->c[2] - Z,
                            f = (cs[n] * gx + sn[n] * gz) / (rt(gx * gx + gz * gz) + 1), lit = K(0.86) + K(0.2) * cs[n];
                        if (f < 0) f = -f;
                        f = f * K(1.6) - K(0.06);
                        corner(d, X, y[o], Z, n * 512 / SIDES, (int)(v0 + (j >> 1 ? K(49.6) : 0)),
                               shade(col, dark * lit * (pass ? 1 : K(0.7)), a[o] * clip(f)));
                    }
                }
            }
    }
    with(kernel, d, spr, layer, OVER);
    for (i = 0; i < 64; i++) {                             /* the dust at its foot */
        u32 h = mix(s->seed ^ (i * 7919)); float sn, cs, r = l->wide * (K(0.2) + K(2.0) * part(h >> 3)), f = part(h >> 13), x, y, z, near_;
        turn(f * K(6.2832) + t * (K(3.2) - r / l->wide * K(0.8)), &sn, &cs);
        f = t * (K(0.35) + K(0.3) * f) + part(h >> 20); f -= (int)f;      /* it goes up and fades, again and again */
        q[0] = s->p[0] + cs * r; q[2] = s->p[2] + sn * r; q[1] = s->p[1] + l->wide * (K(0.15) + K(1.3) * f);
        x = q[0] - d->c[0]; y = q[1] - d->c[1]; z = q[2] - d->c[2]; near_ = clip((rt(x * x + y * y + z * z) - K(120)) * K(1 / 350.0));
        face(d, q, l->wide * (K(0.55) + K(0.75) * f), t * (h & 1 ? K(0.9) : -K(0.9)) + i, 0, 256, 256, shade(col, dark * K(0.9), clear * near_ * clip(grow * K(2) - 1) * K(0.6) * clip(f * K(5)) * (1 - f)));
    }
    for (i = 0; i < 40; i++) {                             /* and torn off its sides, all the way up */
        u32 h = mix(s->seed ^ (i * 3571)); float sn, cs, r, f = t * (K(0.05) + K(0.05) * part(h >> 3)) + part(h >> 11), x, y, z, near_;
        f -= (int)f; bent(l, t, f, &x, &z); r = wide_at(l, f) * K(1.02);
        turn(part(h) * K(6.2832) + t * (K(3.0) - f), &sn, &cs);
        q[0] = s->p[0] + x + cs * r; q[2] = s->p[2] + z + sn * r; q[1] = s->p[1] + l->tall * f * (K(0.45) + K(0.55) * f);
        x = q[0] - d->c[0]; y = q[1] - d->c[1]; z = q[2] - d->c[2]; near_ = clip((rt(x * x + y * y + z * z) - K(120)) * K(1 / 350.0));
        face(d, q, l->wide * K(0.35) + r * K(0.55), t * K(0.8) + i, 0, 256, 256, shade(col, dark * (K(0.75) + K(0.25) * cs), clear * near_ * seen(d, q[0], q[1], q[2]) * clip((grow - (1 - f)) * K(4)) * clip(f * K(8)) * clip((1 - f) * K(5)) * K(0.42)));
    }
    for (i = 0; i < 46; i++) {                             /* what it carries */
        u32 h = mix(s->seed ^ (i * 104729)); float f = t * (K(0.10) + K(0.12) * part(h >> 3)) + part(h >> 11), sn, cs, r, x, z;
        f -= (int)f;
        bent(l, t, f * K(0.7), &x, &z); r = wide_at(l, f * K(0.7)) * (K(1.0) + K(0.5) * part(h >> 17)) + K(60);
        turn(part(h) * K(6.2832) + t * (K(3.4) - f * K(1.6)), &sn, &cs);
        q[0] = s->p[0] + x + cs * r; q[2] = s->p[2] + z + sn * r; q[1] = s->p[1] + K(30) + l->tall * f * K(0.5);
        k = h >> 5 & 15;
        face(d, q, (K(16) + K(44) * part(h >> 9) * part(h >> 9)) * (K(0.6) + l->wide * K(1 / 900.0)), t * (3 + (int)(h & 3)) + i, 256 + (k & 3) * 64, 256 + (k >> 2) * 64, 64,
             shade(0xffffff, K(0.8), clear * clip(grow * K(2) - 1) * clip(f * K(8)) * clip((1 - f) * K(5))));
    }
    with(kernel, d, spr, layer > 12 ? layer - 1 : 11, OVER);
}
