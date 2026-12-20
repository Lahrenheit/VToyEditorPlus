/* Runs the weapon respawn code (respawn.s) natively as a 32-bit Linux program, with the game faked: weapons, their
   original Run / InitBonus / CheckGet / destructor, GetTime, ActorSetVisible.  Built by tests/test_batch27.py
   (gcc -m32 -nostdlib), skipped without it. */
#include "wrcode.h"
typedef unsigned int u32;
static unsigned char sec[0x3000] __attribute__((aligned(4096)));
static int fails;
static void sys_write(const char*s,int n){ int r; __asm__ volatile("int $0x80":"=a"(r):"a"(4),"b"(1),"c"(s),"d"(n):"memory"); }
static int slen(const char*s){int n=0;while(s[n])n++;return n;}
static void puts_(const char*s){sys_write(s,slen(s));sys_write("\n",1);}
#define CHECK(c,msg) do{ if(!(c)){ puts_(msg); fails++; } }while(0)
/* the game, faked */
static float now; static int vis[16]; static int asv_calls;
float __attribute__((cdecl)) f_gt(void){ return now; }
void __attribute__((cdecl)) f_asv(int actor,int v){ asv_calls++; if(actor>=100&&actor<116) vis[actor-100]=v&0xff; }
static u32 slot_gt=(u32)f_gt, slot_asv=(u32)f_asv;
static unsigned char w[16][0x270];                       /* weapons: actor at +0xa0 = 100 + k */
static int runs[16], inits[16], checks[16], dtors[16], gets[16]; static void* got_by[16];
static int idx(void*o){ return (int)(((unsigned char*)o-(unsigned char*)w)/0x270); }
void __attribute__((thiscall)) o_run(void*t){ runs[idx(t)]++; }
void __attribute__((thiscall)) o_init(void*t,float*pos){ inits[idx(t)]++; }
void __attribute__((thiscall)) o_check(void*t){ checks[idx(t)]++; }
void* __attribute__((thiscall)) o_dtor(void*t,int flags){ dtors[idx(t)]++; return t; }
void __attribute__((thiscall)) o_get(void*t,void*who){ gets[idx(t)]++; got_by[idx(t)]=who; }
/* players (CTorrente): health +0x1b4, weapon in hands +0x1e0, {has, weapon} x19 at +0x560; their own weapons */
static unsigned char pl[2][0x900]; static unsigned char own[19][0x270]; static u32 main_char; static u32 slot_mc=(u32)&main_char;
typedef void (__attribute__((thiscall)) *FG)(void*,void*);
static FG H_GET;
static void give(int p,int type,int group,int ammo){ unsigned char*o=own[type]; *(u32*)(o+0x180)=type; *(u32*)(o+0x1b8)=group;
  *(u32*)(o+0x1d0)=ammo; pl[p][0x560+type*8]=1; *(u32*)(pl[p]+0x564+type*8)=(u32)o; }
typedef void (__attribute__((thiscall)) *F0)(void*);
typedef void (__attribute__((thiscall)) *F1)(void*,float*);
typedef void* (__attribute__((thiscall)) *FD)(void*,int);
static F0 H_RUN, H_CHECK; static F1 H_INIT; static FD H_DTOR;
#define AMMO(t) (*(u32*)(own[t]+0x1d0))
static void P(u32 off,u32 v){*(u32*)(sec+0x800+off)=v;}
static u32 PG(u32 off){return *(u32*)(sec+0x800+off);}
static void Pf(u32 off,float v){*(float*)(sec+0x800+off)=v;}
static u32 E(int e,u32 off){ return *(u32*)(sec+0x2000+32*e+off); }
static float pos[16][3];
static void init(int k,float x,float y,float z){ pos[k][0]=x;pos[k][1]=y;pos[k][2]=z; *(u32*)(w[k]+0xa0)=100+k; H_INIT(w[k],pos[k]); }
static void run(int k){ H_RUN(w[k]); }
void _start(void){
  __asm__ volatile("int $0x80"::"a"(125),"b"((u32)sec),"c"(0x3000),"d"(7));   /* mprotect RWX */
  for(u32 i=0;i<sizeof(CODE);i++) sec[i]=CODE[i];
  H_GET=(FG)(sec+OFF_GET);
  H_RUN=(F0)(sec+OFF_RUN); H_CHECK=(F0)(sec+OFF_CHECK); H_INIT=(F1)(sec+OFF_INIT); H_DTOR=(FD)(sec+OFF_DTOR);
  P(0x00,(u32)o_run-(u32)sec); P(0x04,(u32)o_init-(u32)sec); P(0x08,(u32)o_check-(u32)sec); P(0x0c,(u32)o_dtor-(u32)sec);
  P(0x10,(u32)&slot_gt-(u32)sec); P(0x14,(u32)&slot_asv-(u32)sec);
  Pf(0x18,30.0f); P(0x1c,8); Pf(0x20,1.0f); P(0x24,0); Pf(0x28,-1.0f);
  P(0x2c,(u32)o_get-(u32)sec); P(0x30,(u32)&slot_mc-(u32)sec);
  for(int k=0;k<16;k++) vis[k]=1;
  /* three copies at one place (A=0, B=1, C=2), one elsewhere (D=3) */
  init(0,100,50,200); init(1,100,50,200); init(2,100.3f,50,200); init(3,900,50,200);
  CHECK(inits[0]==1&&inits[1]==1&&inits[2]==1&&inits[3]==1,"InitBonus: the originals run");
  CHECK(PG(0x24)==4,"4 entries");
  CHECK(E(0,0x14)==1&&E(1,0x14)==0&&E(2,0x14)==0&&E(3,0x14)==1,"A and D active, B and C wait");
  CHECK(E(1,0x10)==1&&E(2,0x10)==2&&E(0,0x1c)==1&&E(1,0x1c)==1&&E(2,0x1c)==0,"B waits for A, C for B");
  /* nobody can take a waiting copy */
  H_CHECK(w[1]); H_CHECK(w[2]); H_CHECK(w[0]); H_CHECK(w[3]);
  CHECK(checks[1]==0&&checks[2]==0&&checks[0]==1&&checks[3]==1,"CheckGet: only the active ones");
  /* a frame: waiting copies hidden, the originals run */
  now=5; for(int k=0;k<4;k++) run(k);
  CHECK(runs[0]==1&&runs[1]==1&&runs[2]==1&&runs[3]==1,"Run: the originals run");
  CHECK(vis[0]==1&&vis[1]==0&&vis[2]==0&&vis[3]==1,"waiting copies hidden");
  /* A is taken (Get marks it); B starts counting when it sees it */
  w[0][0x1b4]=1; now=10; run(0); CHECK(E(0,0x14)==2,"A taken");
  run(1); CHECK(*(float*)(sec+0x2000+32*1+0x18)==10.0f,"B saw A taken at 10");
  now=39.9f; run(1); CHECK(E(1,0x14)==0&&vis[1]==0,"B still waits at 29.9 s");
  H_CHECK(w[1]); CHECK(checks[1]==0,"B cannot be taken yet");
  now=40.0f; run(1); CHECK(E(1,0x14)==1&&vis[1]==1,"B shows after 30 s");
  H_CHECK(w[1]); CHECK(checks[1]==1,"B can be taken now");
  run(2); CHECK(E(2,0x14)==0&&vis[2]==0,"C still waits (B not taken)");
  /* B is taken into someone's hands (parent) */
  *(u32*)(w[1]+0x190)=0x1234; now=41; run(1); CHECK(E(1,0x14)==2,"B taken (hands)");
  /* the object of B is destroyed later (dropped, timed out): C must not read it */
  H_DTOR(w[1],1); CHECK(dtors[1]==1&&E(1,0x00)==0&&E(1,0x14)==2,"B destroyed: gone");
  now=50; run(2); now=79; run(2); CHECK(E(2,0x14)==0,"C waits 29 s");
  now=80.5f; run(2); CHECK(E(2,0x14)==1&&vis[2]==1,"C shows");
  /* the active one taken by being destroyed at once */
  H_DTOR(w[2],1); CHECK(E(2,0x14)==2,"C destroyed = taken");
  /* a new round sets the objects up again: a waiting copy waits again */
  w[0][0x1b4]=0; init(0,100,50,200); CHECK(PG(0x24)==4&&E(0,0x14)==1,"A set up again: active, no new entry");
  /* a new map: everything destroyed, the table starts again */
  H_DTOR(w[0],1); H_DTOR(w[3],1);
  init(5,1,2,3); CHECK(PG(0x24)==1&&E(0,0x00)==(u32)w[5]&&E(0,0x14)==1,"new map: table started again");
  /* full table: the extra copies are plain weapons */
  for(int k=6;k<14;k++) init(k,1,2,3);
  CHECK(PG(0x24)==8,"table full at 8");
  H_CHECK(w[13]); CHECK(checks[13]==1,"a copy not in the table can be taken");
  run(13); CHECK(vis[13]==1,"and is not hidden");
  /* ---- Get: the swap leaves nothing at the feet.  Player 0 is this machine's; pistol 5 (g1), uzi 6 (g2) in hands,
     bazooka 9 (g3); the weapon on the floor w[14] */
  main_char=(u32)pl[0]; *(float*)(pl[0]+0x1b4)=100.0f; *(float*)(pl[1]+0x1b4)=100.0f;
  give(0,5,1,30); give(0,6,2,90); give(0,9,3,4); *(u32*)(pl[0]+0x1e0)=(u32)own[6];
  give(1,6,2,90);                      *(u32*)(pl[1]+0x1e0)=(u32)own[6];
  unsigned char*f=w[14]; *(u32*)(f+0x180)=16; *(u32*)(f+0x1b8)=2;      /* a Cetme on the floor */
  H_GET(f,pl[0]); CHECK(gets[14]==1&&got_by[14]==pl[0],"Get: the original runs with the taker");
  CHECK(AMMO(6)==0&&AMMO(5)==30&&AMMO(9)==4,"Cetme over uzi: the uzi (same group) left with 0 ammo, nothing else");
  AMMO(6)=90; H_GET(f,pl[1]); CHECK(gets[14]==2&&AMMO(6)==90,"another machine's player: untouched");
  main_char=0; H_GET(f,pl[0]); CHECK(gets[14]==3&&AMMO(6)==90,"no player on this machine (server): untouched");
  main_char=(u32)pl[0];
  f[0x1b4]=1; H_GET(f,pl[0]); CHECK(gets[14]==4&&AMMO(6)==90,"already taken: untouched"); f[0x1b4]=0;
  *(u32*)(f+0x190)=0x99; H_GET(f,pl[0]); CHECK(AMMO(6)==90,"in someone's hands: untouched"); *(u32*)(f+0x190)=0;
  *(float*)(pl[0]+0x1b4)=0.0f; H_GET(f,pl[0]); CHECK(AMMO(6)==90,"dead: untouched"); *(float*)(pl[0]+0x1b4)=100.0f;
  *(u32*)(f+0x180)=6; H_GET(f,pl[0]); CHECK(AMMO(6)==90,"the same weapon he has: only ammo, untouched");
  *(u32*)(f+0x180)=11; *(u32*)(f+0x1b8)=3; H_GET(f,pl[0]); CHECK(AMMO(9)==0&&AMMO(6)==90,"machine gun over bazooka: the bazooka cleared");
  AMMO(9)=4; *(u32*)(f+0x180)=14; *(u32*)(f+0x1b8)=4; H_GET(f,pl[0]); CHECK(AMMO(9)==4&&AMMO(6)==90&&AMMO(5)==30,"mines: no group he has, untouched");
  CHECK(gets[14]==9,"Get always goes on to the original");
  /* DELAY 0: copies at one place do not wait for each other */
  Pf(0x18,0.0f); for(int k=0;k<16;k++){ if(k!=14) H_DTOR(w[k],1); }
  init(0,5,5,5); init(1,5,5,5); CHECK(E(1,0x14)==1&&E(1,0x10)==0,"delay 0: both shown, no stacking");
  if(fails){ puts_("FAILED"); __asm__ volatile("int $0x80"::"a"(1),"b"(1)); }
  puts_("ok");
  __asm__ volatile("int $0x80"::"a"(1),"b"(0));
}
