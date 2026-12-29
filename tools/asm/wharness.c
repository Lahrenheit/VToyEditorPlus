/* Runs weather.s (the ".vtoyw" stub put in place of a mode DLL's "call [AddShower]") natively as a 32-bit Linux
   program: AddShower, LoadSound and ReleaseSound faked.  Built by tests/test_batch14.py (gcc -m32 -nostdlib). */
#include "wcode.h"
typedef unsigned int u32;
unsigned char sec[0x3000] __attribute__((aligned(4096)));
static int fails;
static void sys_write(const char*s,int n){ int r; __asm__ volatile("int $0x80":"=a"(r):"a"(4),"b"(1),"c"(s),"d"(n):"memory"); }
static int slen(const char*s){int n=0;while(s[n])n++;return n;}
static void puts_(const char*s){sys_write(s,slen(s));sys_write("\n",1);}
static void putn(u32 v){char b[12];int i=11;b[i]=0;do{b[--i]='0'+v%10;v/=10;}while(v);sys_write(b+i,11-i);}
static int seq(const char*a,const char*b){while(*a&&*a==*b){a++;b++;}return *a==*b;}
#define CHECK(c,msg) do{ if(!(c)){ puts_(msg); fails++; } }while(0)
static unsigned char shw[0x100]; static int showers, bad, nrel, nload; static char lastname[64];
static u32 vt_on; static int hidden, nplay; static u32 played, playloop;
static int area; static float asked_w, asked_d, asked_at[3];
static u32 ret_shower=1; static u32 texslot; static int ngt; static char gtname[64];
u32 __attribute__((cdecl)) f_show(u32 obj,float*pos,float w,float d,float*sp){ showers++;
  asked_w=w; asked_d=d; for(int i=0;i<3;i++) asked_at[i]=pos[i];
  if(area) { if(obj!=0x1234||sp[1]!=-1500.0f) bad++; } else
  if(obj!=0x1234||pos[1]!=5000.0f||w!=30000.0f||d!=30000.0f||sp[1]!=-1500.0f) bad++;
  for(int i=0;i<0x100;i++) shw[i]=0x5a;
  *(u32*)(shw+0x98)=3000; texslot=0x5a5a5a5a; *(u32*)(shw+0x1c)=(u32)&texslot;     /* vtShower: 3000 drops, its picture */
  if(hidden) shw[0x6c]=0; if(vt_on) *(u32*)shw=vt_on;
  return ret_shower?(u32)shw:0; }
u32 __attribute__((cdecl)) f_gettex(const char*n,int b1,int b2){ int i=0; ngt++; while(n[i]&&i<63){gtname[i]=n[i];i++;} gtname[i]=0;
  if((b1&0xff)!=1||(b2&0xff)!=1) bad++; return 0x9999; }
void __attribute__((cdecl)) f_rel(int h){ nrel++; }
int __attribute__((cdecl)) f_load(u32*cs,int b,float f,float g){ const char*n=(const char*)cs[0]; int i=0; while(n[i]&&i<63){lastname[i]=n[i];i++;} lastname[i]=0;
  if((u32)(i+1)!=cs[1]||(b&0xff)!=0||f!=0.0f||g!=1000000.0f) bad++; return 0x7000+nload++; }
static char logbuf[64]; static int nlog, nopen, nclose; static char logname[64];
u32 __attribute__((stdcall)) k_create(const char*n,u32 acc,u32 sh,u32 sa,u32 disp,u32 fl,u32 tpl){ int i=0; nopen++;
  while(n[i]&&i<63){logname[i]=n[i];i++;} logname[i]=0; if(acc!=0x40000000u||disp!=4) bad++; return 77; }
u32 __attribute__((stdcall)) k_seek(u32 h,u32 lo,u32 hi,u32 how){ if(h!=77||how!=2) bad++; return 0; }
u32 __attribute__((stdcall)) k_write(u32 h,const char*b,u32 n,u32*w,u32 ov){ if(h!=77||n!=1) bad++; if(nlog<63) logbuf[nlog++]=b[0]; *w=1; return 1; }
u32 __attribute__((stdcall)) k_close(u32 h){ if(h!=77) bad++; nclose++; return 1; }
void __attribute__((cdecl)) f_play(u32 h,int loop){ nplay++; played=h; playloop=loop&0xff; }
static u32 slot_play=(u32)f_play;
static int fa_missing; static char fa_hist[4][64]; static char faname[64]; static int nfa;
u32 __attribute__((stdcall)) k_fattr(const char*n){ int i=0; nfa++; while(n[i]&&i<63){faname[i]=n[i];i++;} faname[i]=0; for(int k=0;k<=i;k++) fa_hist[nfa&3][k]=faname[k];
  return fa_missing ? 0xffffffffu : 0x20; }
static unsigned char K[0xa0000] __attribute__((aligned(4096)));                     /* a vtKernel: its table's search, GetWorkPack */
static u32 packobj[32]; static char pkname[64]; static int npk, pk_missing; static u32 slot_pack=(u32)K+0x1000+0x73e0;
int __attribute__((stdcall)) pk_find(const char*n){ int i=0; npk++; while(n[i]&&i<63){pkname[i]=n[i];i++;} pkname[i]=0; return pk_missing?-1:5; }
static void mk_kernel(void){ unsigned char*f=K+0x1000,*g=f+0x73e0; static const unsigned char pr[]={0x83,0xec,8,0x53,0x5b,0x83,0xc4,8,0xb8};
  for(int i=0;i<9;i++) f[i]=pr[i]; *(u32*)(f+9)=(u32)pk_find; f[13]=0xff; f[14]=0xe0; g[0]=0xb8; *(u32*)(g+1)=(u32)packobj; g[5]=0xc3;
  packobj[17]=0x4321; __asm__ volatile("int $0x80"::"a"(125),"b"((u32)K),"c"(0xa0000),"d"(7)); }
static u32 now_ms; static int nrend; static u32 rend_this, rend_arg;
u32 __attribute__((stdcall)) k_tick(void){ return now_ms; }
static u32 slot_tick=(u32)k_tick;
void __attribute__((thiscall)) f_render(void*t,u32 a,u32 b){ nrend++; rend_this=(u32)t; rend_arg=a*10+b; }
static u32 fl_args[3]; static int nfl;
void __attribute__((cdecl)) f_flakes(u32 b,u32 s,u32 e){ nfl++; fl_args[0]=b; fl_args[1]=s; fl_args[2]=e; }
static void rend(void){ void __attribute__((thiscall)) (*r)(void*,u32,u32)=(void*)(*(u32**)shw)[9]; r(shw,4,2); }
static u32 slot_fa=(u32)k_fattr;
static u32 slot_k1=(u32)k_create, slot_k2=(u32)k_seek, slot_k3=(u32)k_write, slot_k4=(u32)k_close;
static u32 slot_show=(u32)f_show, slot_rel=(u32)f_rel, slot_load=(u32)f_load, slot_gt=(u32)f_gettex;
float pos[3]={0,5000.0f,0}, spd[3]={0,-1500.0f,0};
u32 got_eax, esp_before, esp_after, regs_ok;
void caller(void);
/* as the mode DLL calls it: 5 arguments, call, the caller takes them off; ebx, esi, edi, ebp must come back */
__asm__(".globl caller\ncaller: pusha\n movl $0x1111,%ebx\n movl $0x2222,%esi\n movl $0x3333,%edi\n movl $0x4444,%ebp\n"
        " movl %esp,esp_before\n pushl $spd\n pushl $0x46ea6000\n pushl $0x46ea6000\n pushl $pos\n pushl $0x1234\n"
        " movl $sec,%eax\n call *%eax\n addl $20,%esp\n movl %esp,esp_after\n movl %eax,got_eax\n"
        " xorl %eax,%eax\n cmpl $0x1111,%ebx\n jne 1f\n cmpl $0x2222,%esi\n jne 1f\n cmpl $0x3333,%edi\n jne 1f\n cmpl $0x4444,%ebp\n jne 1f\n"
        " movl $1,%eax\n1: movl %eax,regs_ok\n popa\n ret\n");
static void P(u32 off,u32 v){*(u32*)(sec+off)=v;}
void _start(void){
  __asm__ volatile("int $0x80"::"a"(125),"b"((u32)sec),"c"(0x3000),"d"(7));
  for(u32 i=0;i<sizeof(CODE);i++) sec[i]=CODE[i];
  P(0x800,(u32)&slot_show-(u32)sec); P(0x808,(u32)&slot_load-(u32)sec); P(0x80c,(u32)&slot_rel-(u32)sec);
  P(0x804,0); caller();
  CHECK(showers==1&&got_eax==(u32)shw&&esp_after==esp_before&&regs_ok,"storm: AddShower as before, its shower back, stack and registers");
  CHECK(shw[0xe8]==0x5a&&nrel==0&&nload==0,"storm: the shower untouched");
  P(0x804,1); caller();
  { int ok=shw[0xe8]==0&&shw[0xb0]==0x5a; for(int o=0xb4;o<0xcc;o++) ok&=shw[o]==0; CHECK(ok&&nrel==6,"calm: no flashes, thunders released"); }
  { const char*b="wavs/mp_x_trueno bajo_2.wav"; int lb=slen(b); *(u32*)(sec+0xc00+64*5)=lb+1; for(int j=0;j<lb;j++) sec[0xc04+64*5+j]=b[j]; }
  P(0x804,0); nrel=nload=0; caller();
  CHECK(nrel==1&&nload==1&&*(u32*)(shw+0xc4)==0x7000&&*(u32*)(shw+0xc0)==0x5a5a5a5au&&seq(lastname,"wavs/mp_x_trueno bajo_2.wav"),"sounds: the second low thunder replaced");
  for(int o=0xc00;o<0xdc0;o++) sec[o]=0;                     /* the map's own sounds off again */
  P(0x804,0); P(0xe00,1000); nrel=nload=0; caller();
  CHECK(*(u32*)(shw+0x98)==1000&&texslot==0x5a5a5a5a&&nrel==0,"drops: 1000 of the 3000, nothing else changed");
  P(0xe00,5000); caller(); CHECK(*(u32*)(shw+0x98)==3000,"drops: never more than the shower has room for");
  P(0xe00,0); P(0xe04,1); P(0xe08,(u32)&slot_gt-(u32)sec);
  { float v[3]={0,-170.0f,0}; for(int k=0;k<3;k++) *(float*)(sec+0xe10+4*k)=v[k];
    const char*nm="vtoy_copo.tex"; for(int j=0;nm[j];j++) sec[0xe20+j]=nm[j]; }
  nrel=nload=0; ngt=0; caller();
  { int ok=shw[0xe8]==0; for(int o=0xb0;o<0xcc;o++) ok&=shw[o]==0;
    CHECK(ok&&nrel==7&&nload==0,"snow: no flashes, the rain and every thunder released");
    CHECK(*(float*)(shw+0x84)==-170.0f&&*(float*)(shw+0x80)==0.0f&&*(float*)(shw+0x88)==0.0f,"snow: the flakes fall slowly");
    CHECK(ngt==1&&texslot==0x9999&&seq(gtname,"vtoy_copo.tex"),"snow: the flake's picture"); }
  { const char*b="wavs/vtoy_ventisca.wav"; int lb=slen(b); *(u32*)(sec+0xc00)=lb+1; for(int j=0;j<lb;j++) sec[0xc04+j]=b[j];
    nrel=nload=0; ngt=0; caller();
    int ok=shw[0xe8]==0; for(int o=0xb4;o<0xcc;o++) ok&=shw[o]==0;
    CHECK(ok&&nrel==7&&nload==1&&*(u32*)(shw+0xb0)==0x7000&&seq(lastname,"wavs/vtoy_ventisca.wav"),"snow with its wind: thunders gone, the rain loop is the wind");
    for(int o=0xc00;o<0xc40;o++) sec[o]=0; }
  P(0xe08,0); texslot=0; ngt=0; caller(); CHECK(ngt==0&&texslot==0x5a5a5a5a,"snow without GetTexture: the drop stays");
  P(0xe08,(u32)&slot_gt-(u32)sec);                         /* the step log: one letter a step, the file closed each time */
  P(0xe40,(u32)&slot_k1-(u32)sec); P(0xe44,(u32)&slot_k2-(u32)sec); P(0xe48,(u32)&slot_k3-(u32)sec); P(0xe4c,(u32)&slot_k4-(u32)sec);
  { const char*ln="vtoy_clima.log"; for(int j=0;ln[j];j++) sec[0xe50+j]=ln[j]; }
  nlog=nopen=nclose=0; caller(); logbuf[nlog]=0;
  CHECK(seq(logbuf,"ASTtZ")&&nopen==5&&nclose==5&&seq(logname,"vtoy_clima.log")&&esp_after==esp_before&&regs_ok,"log: the steps of the snow");
  P(0xe40,0); nlog=0; caller(); CHECK(nlog==0,"no log: nothing written");
  /* the files looked for first (GetFileAttributesA): a missing flake or wind is not asked for (the game would end) */
  { const char*tp="texs\\vtoy_copo.tex"; for(int j=0;tp[j];j++) sec[0xe80+j]=tp[j]; }
  P(0xe78,(u32)&slot_fa-(u32)sec);
  fa_missing=0; nfa=0; ngt=0; texslot=0; caller();
  CHECK(nfa==1&&ngt==1&&texslot==0x9999&&seq(faname,"texs\\vtoy_copo.tex")&&esp_after==esp_before&&regs_ok,"files: the flake's file there, asked for");
  fa_missing=1; nfa=0; ngt=0; texslot=0; caller();
  CHECK(nfa==1&&ngt==0&&texslot==0x5a5a5a5a&&esp_after==esp_before&&regs_ok,"files: the flake's file missing, the drop stays");
  { const char*b="wavs/vtoy_ventisca.wav"; int lb=slen(b); *(u32*)(sec+0xc00)=lb+1; for(int j=0;j<lb;j++) sec[0xc04+j]=b[j];
    fa_missing=1; nrel=nload=0; ngt=0; caller();
    CHECK(nload==0&&nrel==7&&*(u32*)(shw+0xb0)==0&&esp_after==esp_before&&regs_ok,"files: the wind's file missing, not loaded, the rain's loop gone too");
    fa_missing=0; nrel=nload=0; caller();
    CHECK(nload==1&&*(u32*)(shw+0xb0)==0x7000&&seq(lastname,"wavs/vtoy_ventisca.wav"),"files: the wind's file there, loaded");
    CHECK(seq(faname,"lqwavs/vtoy_ventisca.ogg")&&seq(fa_hist[(nfa-1)&3],"hqwavs/vtoy_ventisca.ogg"),"files: the names the game opens");
    mk_kernel(); P(0xebc,(u32)&slot_pack-(u32)sec); fa_missing=1; nfa=0; npk=0; ngt=0; nload=0; caller();
    CHECK(nfa==0&&npk==5&&ngt==1&&nload==1&&seq(pkname,"LQWAVS\\VTOY_VENTISCA.OGG")&&esp_after==esp_before&&regs_ok,"files: asked to demo.vpk, not to the disk");
    pk_missing=1; npk=0; ngt=0; nload=0; caller(); pk_missing=0;
    CHECK(npk==3&&ngt==0&&nload==0&&esp_after==esp_before&&regs_ok,"files: not in demo.vpk, not loaded");
    { u32*vt=(u32*)(K+0x1000+0x73e0+0x90588); for(int k=0;k<23;k++) vt[k]=0x100+k; vt[9]=(u32)f_render; vt_on=(u32)vt;
      caller(); CHECK(*(u32*)shw==(u32)vt,"snow without a clock: its own table");
      sec[0x2000]=0xb8; *(u32*)(sec+0x2001)=(u32)f_flakes; sec[0x2005]=0xff; sec[0x2006]=0xe0; P(0x2f00,7);    /* flakes.c has its own test */
      P(0xec4,(u32)&slot_tick-(u32)sec); caller();
      CHECK(*(u32*)shw!=(u32)vt&&(*(u32**)shw)[0]==0x100&&(*(u32**)shw)[22]==0x116&&vt[9]==(u32)f_render&&*(u32*)(sec+0x2f00)==0&&nfl==1&&fl_args[0]==(u32)sec&&fl_args[1]==(u32)shw&&fl_args[2]==0&&esp_after==esp_before&&regs_ok,"snow: a table of its own, a new shower");
      rend(); CHECK(nfl==2&&fl_args[0]==(u32)sec&&fl_args[1]==(u32)shw&&fl_args[2]==4&&nrend==1&&rend_this==(u32)shw&&rend_arg==42,"snow: the flakes moved, then its Render");
      *(u32*)(K+0x1000+0x73e0+1)=(u32)packobj; vt_on=(u32)vt+4; caller(); CHECK(*(u32*)shw==(u32)vt+4,"another class' table: left alone"); vt_on=0; P(0xec4,0); }
    K[0x1000]=0x90; npk=0; nload=0; caller(); CHECK(npk==0&&nload==0&&esp_after==esp_before&&regs_ok,"files: another vtKernel, not loaded");
    K[0x1000]=0x83; packobj[17]=0x4321; P(0xebc,0); fa_missing=0; ngt=0;
    P(0xeb8,(u32)&slot_play-(u32)sec); P(0xeb0,0x3dffffff); P(0xeb4,0xffffffff); *(float*)(sec+0xec0)=20.0f;
    nplay=0; nload=0; hidden=0; caller();
    CHECK(nplay==1&&played==0x7000&&playloop==1&&esp_after==esp_before&&regs_ok,"snow shown: the new wind loop started");
    CHECK(*(u32*)(shw+0x8c)==0x3dffffff&&*(u32*)(shw+0x90)==0xffffffff&&*(float*)(shw+0x94)==20.0f,"snow: white flakes, their size");
    CHECK(*(float*)(shw+0xcc)==1.0f&&*(float*)(shw+0xd0)==1e9f&&*(float*)(shw+0xd4)==0.0f,"snow: its strength steady");
    nplay=0; nload=0; hidden=1; caller(); hidden=0;
    CHECK(nplay==0&&nload==1&&esp_after==esp_before&&regs_ok,"snow not shown yet: the game starts the loop itself");
    P(0xeb8,0); nplay=0; nload=0; caller(); CHECK(nplay==0&&nload==1,"no PlaySoundA slot: not started");
    P(0xeb0,0); P(0xeb4,0); *(u32*)(sec+0xec0)=0; caller();
    CHECK(*(u32*)(shw+0x8c)==0x5a5a5a5a&&*(u32*)(shw+0x94)==0x5a5a5a5a,"no colours / size: the rain's stay");
    for(int o=0xc00;o<0xc40;o++) sec[o]=0; }
  { float a[5]={36100,28600,-23187,5200,-477}; int k; for(k=0;k<5;k++) *(float*)(sec+0xed8+4*k)=a[k]; area=1; caller();
    CHECK(asked_w==36100&&asked_d==28600&&asked_at[0]==-23187&&asked_at[1]==5200&&asked_at[2]==-477&&esp_after==esp_before&&regs_ok,"the rain over a map far from the middle");
    for(k=0;k<5;k++) *(u32*)(sec+0xed8+4*k)=0; area=0; pos[0]=0; pos[1]=5000; pos[2]=0; }
  P(0xe78,0); P(0xe04,2); P(0x804,0); P(0xec8,0);
  nrel=nload=0; ngt=0; texslot=0; caller();
  CHECK(shw[0xe8]==0x5a&&nrel==0&&*(u32*)(shw+0xb0)==0x5a5a5a5a&&*(u32*)(shw+0xb4)==0x5a5a5a5a&&ngt==1&&texslot==0x9999&&*(float*)(shw+0x84)==-170.0f
        &&*(float*)(shw+0xcc)==1.0f&&esp_after==esp_before&&regs_ok,"rain with its own picture: its flashes, thunders and sound stay");
  P(0x804,1); nrel=0; caller(); CHECK(shw[0xe8]==0&&nrel==6&&*(u32*)(shw+0xb0)==0x5a5a5a5a,"... and calm: only the rain's sound");
  P(0x804,0); P(0xe04,0);
  ret_shower=0; nrel=nload=0; caller(); CHECK(got_eax==0&&nrel==0&&nload==0&&esp_after==esp_before&&regs_ok,"no shower: nothing done");
  CHECK(bad==0,"arguments");
  puts_(fails?"FAILED":"all ok"); putn(fails); sys_write("\n",1);
  __asm__ volatile("int $0x80"::"a"(1),"b"(fails));
}
