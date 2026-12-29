/* A match of Congelados (Freeze Tag) with the real code (vtoy/assets/freezetag.bin) and a pretended game: 4 players, 2 teams.
   gcc -m32 -nostdlib -static; tests/test_freezetag.py. */
#include "freeze.h"
#include "code.h"
static void out(const char*s,int n){ int r; __asm__ volatile("int $0x80":"=a"(r):"a"(4),"b"(1),"c"(s),"d"(n):"memory"); }
static void puts_(const char*s){ int n=0; while(s[n]) n++; out(s,n); out("\n",1); }
static int fails; 
#define CHECK(c,m) do{ if(!(c)){ puts_(m); fails++; } }while(0)
void* memcpy(void*d,const void*s,u32 n){ for(u32 i=0;i<n;i++) ((u8*)d)[i]=((u8*)s)[i]; return d; }
void* memset(void*d,int c,u32 n){ for(u32 i=0;i<n;i++) ((u8*)d)[i]=c; return d; }
u8 B[0x9000] __attribute__((aligned(4096))); static u8 K[0x9000] __attribute__((aligned(4096)));
static u8 obj[5][0x800], srv[0xd00], table[0x20500], mainc[0x2000], cli[0x9000], cam[0x180], sc[0x600], sp[2][0x50], queue[8*0x18]; static u8* spa[2]={sp[0],sp[1]};
static float where[8][3]; static u8 *v_srv,*v_cli=cli,*v_me,*v_main=mainc;
static u32 now=5000; static int resp[8], nresp, nall, nupd, nmsg, lastmsg, nload, nanim, crit, icevis[64], gone; static float rpos[3]; static int nwave; static int rtype;
static u8 iobj[64][0x2a0]; static int col[64], third, nplay, played, n3d, k3d, nload3, nfree, nstill, nhit, hitlife, ndead, deadby, deadof;
static u8 pact[5][0x2a0]; static int id(int a){ if(a>=(int)pact&&a<(int)pact+(int)sizeof pact) return (a-(int)pact)/0x2a0; return a>=(int)iobj&&a<(int)iobj+(int)sizeof iobj?10+(a-(int)iobj)/0x2a0:a; }       /* 10..: the blocks of ice */
#define TH __attribute__((thiscall))
void TH anim(void*t,int a,int n,u32 z){ nanim++; }
static u8 clk[0x54]; static int made, killed, signalled, nclk, clkvis, last_time[2]; static char ctext[8]; static u32 clkvt[2];
static int same(const char*a,const char*b){ while(*a&&*a==*b) a++,b++; return *a==*b; }
float gettime(void){ return (float)(int)now; }
u8* newobj(struct{const char*s;u32 n;}*c,struct{const char*s;u32 n;}*d,int f){ if(!same(c->s,"ContadorTiempo")||c->n!=15||!same(d->s,"mp_ContadorTiempo.dll")||f!=1||made) fails++; made=1; memset(clk,0,sizeof clk); *(u32**)clk=clkvt; *(int*)(clk+0x44)=50; *(int*)(clk+0x48)=51; clk[0x34]=1; return clk; }
void delobj(u8*c){ if(c!=clk||!made) fails++; made=0; killed++; }
static u8 tab[5][0x200]; void labeltext(u8*h,struct{const char*s;u32 n;}*c){ int i; if((int)h==50){ for(i=0;i<(int)c->n&&i<8;i++) ctext[i]=c->s[i]; if(c->n!=6) fails++; return; } for(i=0;i<(int)c->n;i++) h[0xa4+i]=c->s[i]; }
void labelvis(int h,int v){ if(h!=50||!v) fails++; clkvis|=1; } void spritevis(int h,int v){ if(h!=51||!v) fails++; clkvis|=2; }
void TH clkdtor(void*c,int f){} void TH clkrun(u8*c){ float*sec=(float*)(c+0x30); int*min=(int*)(c+0x2c); if(!*(int*)(c+0x3c)||c[0x34]) return; nclk++; *sec-=((float)(int)now-*(float*)(c+0x38))*0.001f; *(float*)(c+0x38)=(float)(int)now; if(*sec<0){ if(!*min){ signalled++; c[0x34]=1; } else { --*min; *sec+=60; } } }
u8* byname(struct{const char*s;u32 n;}*c){ int id=c->s[0]-'0'; if(c->n==15) return made&&same(c->s,"ContadorTiempo")?clk:0; if(c->n!=2) return 0; return id>=0&&id<4&&id!=gone?obj[id]:0; }
float* getpos(int a){ return where[id(a)]; }
static int hm=0; static float icepos[64][3]; static int nset, npin; void setpos(int a,float*q){ a=id(a); if(a<10) { if(obj[a][0x544]&&!hm) fails++; npin++; memcpy(where[a],q,12); return; } if(a>60) fails++; nset++; memcpy(icepos[a],q,12); }      /* a player: only one in the ice */
void setvis(int a,int v){ a=id(a); icevis[a]=v; }
static int hull[64]; void setcol(int a,int v){ a=id(a); if(v&&a<10) fails++; col[a]=v; hull[a]&=~4; }
static int nrem; static u8* owner;
int addactor(u8*o,struct{const char*s;u32 n;}*c,float*m){ int i,n=0; while(c->s[n]) n++; if((int)c->n!=n+1) fails++; for(i=0;i<16;i++) if(m[i]!=(i%5?0.f:1.f)) fails++; owner=o; if(o) fails++; hull[10+nload]=7; icevis[10+nload]=1; return (int)iobj[nload++]; }
void sethull(int a,int v){ a=id(a); hull[a]=(hull[a]&~1)|v; } void setshadow(int a,int v){ a=id(a); if(v||a<10) fails++; hull[a]&=~2; } void removeobj(int a){ if(id(a)<10) fails++; nrem++; }
void settime(int a,float t){ if(t!=0) fails++; nstill++; }
int loadsnd(struct{const char*s;u32 n;}*c,int b3,float lo,float hi){ if(!b3||lo!=1000||hi!=5000||c->s[0]!='w') fails++; return 70+nload3++; }
void freesnd(int k){ nfree++; }
void playsnd(int k,int l){ nplay++; played=k; if(l) fails++; } void play3d(int k,float*at,int l){ n3d++; k3d=k; if(l) fails++; }
void TH tothird(void*c){ if(c!=cam) fails++; third++; cam[0xf9]=0; }
static const char* asked[4]; static int nasked, texless;
static u32 packobj[32]; static int pk=5; void* getpack(void){ return packobj; }
int __attribute__((stdcall)) find(const char*n){ if(texless&&n[0]=='T') return -1; for(;*n;n++) if((*n>=97&&*n<=122)||*n==47) fails++; return pk; }
u32 __attribute__((stdcall)) tick(void){ return now; }
void __attribute__((stdcall)) enter(void*c){ if(c!=srv+0x360) fails++; crit++; }
void __attribute__((stdcall)) leave(void*c){ crit--; }
static u8 S[0x1a000] __attribute__((aligned(4096))); static int nstd, stdmode, ownrva=0x12000; static char stdname[300];      /* mp_FreezeTag.dll, beside a map's own copy */
int __attribute__((stdcall)) filename(void*m,char*t,int n){ static const char a[]="C:\\Juego\\comun\\bin\\release\\mp_FreezeTag_mp_cont_x.dll"; if(m!=(void*)(B-ownrva)||n!=260) fails++; memcpy(t,a,sizeof a); return sizeof a-1; }
void* __attribute__((stdcall)) loaddll(const char*t){ int i=0; do stdname[i]=t[i]; while(t[i++]); if(!stdmode) return 0; nstd++; return stdmode==3?B-ownrva:S; }
int __attribute__((stdcall)) freedll(void*m){ if(m!=(stdmode==3?B-ownrva:S)) fails++; nstd--; return 1; }
static void stand(int i){ obj[i][0x544]=1; *(float*)(obj[i]+0x1b4)=100; col[i]=1; hull[i]|=1; }
void TH go(void*s,int id){ int k=*(int*)(srv+0x8e4); rtype=srv[0xa76]; memcpy(rpos,sp[k]+0x2c,12); resp[nresp++&7]=id; stand(id); memcpy(where[id],rpos,12); }
void TH all(void*s){ nall++; for(int i=0;i<4;i++) stand(i); }
void TH upd(void*s){ nupd++; }
static char lastline[64]; void TH big(void*t,struct{const char*s;u32 n;}*c,int a,int b){ nmsg++; lastmsg=c->s[0]; for(u32 i=0;i<c->n&&i<64;i++) lastline[i]=c->s[i]; cli[0x8fa0]=1; if(t!=cli||b) fails++; }
static u32 table_of[34]; static int nteam;
void TH senddead(void*s,int v,struct{const char*s;u32 n;}*c,int bone){ if(s!=srv||bone!=7) fails++; ndead++; if(srv[0xa76]!=1) nteam++; { int w=c->s[0]-'0'; *(short*)(srv+w*12+0x75e)+=w==v?*(short*)(srv+0xb50):*(int*)(obj[w]+0x608)==*(int*)(obj[v]+0x608)?*(short*)(srv+0xb54)+*(short*)(srv+0xb70):*(short*)(srv+0xb4c)+*(short*)(srv+0xb6c)+*(short*)(srv+0xb74); *(short*)(srv+v*12+0x760)+=1; } deadof=v; deadby=c->s[0]-'0'; cli[0x8fa0]=0; }       /* (its words take ours off) */
void TH sendhit(void*s,int v,int w,float a,float b,float c,float d,float e,float f,float life,int bone,int g,void*h,void*i){ if(s!=srv) fails++; nhit++; hitlife=(int)life; }
static int ninfo; void TH matchinfo(void*s,int k){ if(s!=srv||k!=-1) fails++; ninfo++; *(short*)(cli+0xeb2)=*(int*)(srv+0x8fc); *(short*)(cli+0xeb4)=*(int*)(srv+0x900); }
static u32 lab[64]; void labelcol(int k,u32 c){ if(k==50) return; if(k<1||k>63) fails++; lab[k]=c; }
static int nrun; static void* run_this; void TH run(void*t){ nrun++; run_this=t; }
static struct { int dx, dy; } mouse; static u8 turns[4], paused, walls, floors; static int ncam, nnew; static u32 camvt[2]; static float cpos[3], clook[3], croll, cfov, lup[3], lfwd[3], from[3];
void TH camdtor(void*c,int f){} void TH camrun(u8*c){ if(c!=cam) fails++; ncam++; croll=0.43f; }
void campos(int h,float*v){ if(h!=77) fails++; memcpy(cpos,v,12); } void lookat(int h,float*v){ if(h!=77) fails++; memcpy(clook,v,12); } void roll(int h,float v){ if(h!=77) fails++; croll=v; } void fov(int h,float v){ if(h!=77) fails++; cfov=v; }
void listener(float*at,float*up,float*fw){ if(at!=(float*)(v_me+0x2c)) fails++; memcpy(lup,up,12); memcpy(lfwd,fw,12); }
static float corners[24]; void* new_(u32 n){ if(n!=0x60) fails++; nnew++; return corners; } void delete_(void*q){ if(q!=corners) fails++; nnew--; }
int worldhit(int w,float*a,float*b,float*o,struct{float*at;int n,room,grow;}*q,float r,float*v){ if(w!=88||q->at!=corners||q->n!=8||q->room!=8||q->grow!=10||r!=50||v[0]!=10||v[2]!=10) fails++; memcpy(from,a,12); if(!walls) return 0; for(int i=0;i<3;i++) o[i]=(a[i]+b[i])/2; return 1; }
static int nbump, wallx=99999; int bump(int a,int sc,float*to,float*from,float w,void**who){ nbump++; if(sc!=88||w!=40||to[1]!=from[1]) fails++; return to[0]>wallx; }
int hmhit(float*a,float*b,float*o){ if(hm){ if(b[1]-a[1]!=150||o==a||o==b) fails++; return hm==1; } if(!floors) return 0; for(int i=0;i<3;i++) o[i]=(a[i]+b[i])/2; return 1; } int ispaused(void){ return paused; }
static int near(float a,float b){ a-=b; return a<0.6f&&a>-0.6f; }
static void* fn[I_N];
static P* const p=(P*)(B+PARAMS);
extern u32 regs_ok; u32 regs_ok; void frame(void);
__asm__(".text\n.globl frame\nframe: pusha\n movl $0x1111,%ebx\n movl $0x2222,%esi\n movl $0x3333,%edi\n movl $0x4444,%ebp\n movl $sc,%ecx\n movl $B,%eax\n movl %esp,sesp\n call *%eax\n"
 " xorl %eax,%eax\n cmpl %esp,sesp\n jne 1f\n cmpl $0x1111,%ebx\n jne 1f\n cmpl $0x2222,%esi\n jne 1f\n cmpl $0x3333,%edi\n jne 1f\n cmpl $0x4444,%ebp\n jne 1f\n movl $1,%eax\n1: movl %eax,regs_ok\n popa\n ret\n .comm sesp,4\n");
static int total=4, asks, ndtor; static u32 dead[4];
static void ask(int id); static void stand(int i);
static void serve(void){ float t=*(float*)(srv+0xb28); int i,c=*(int*)(srv+0x708);     /* mp_Servidor, every frame: its wave of respawns */
  if(!srv[0x91c]){ t-=20; if(t<0) t=0; if(t<=0||total<=1){ t=20000; for(i=0;i<c;i++){ stand(queue[i*0x18]); nwave++; } *(int*)(srv+0x708)=0; } *(float*)(srv+0xb28)=t; } }
static void play(int ms){ for(;ms>0;ms-=20){ now+=20; frame(); if(!regs_ok||crit) fails++; if(made) { typedef void TH R(void*); ((R*)(*(u32**)clk)[1])(clk); } if(*(u32*)(cam+0x38)){ typedef void TH R(void*); ((R*)(*(u32**)cam)[1])(cam); }
  if(asks) { for(int i=0;i<4;i++) if(obj[i][0x544]) dead[i]=now; else if(now-dead[i]>=2000&&(now-dead[i]-2000)%5000<20) ask(i); serve(); } } }
void TH dtor(void*t){ ndtor++; }
static void at(int i,float x,float y,float z){ where[i][0]=x; where[i][1]=y; where[i][2]=z; }
static void kill(int i){ obj[i][0x544]=0; *(float*)(obj[i]+0x1b4)=0; }
static void shot(int v,int w,float dmg){                                   /* mp_Oponente / mp_player on the server: a shot (its real order) */
  float*l=(float*)(obj[v]+0x1b4); typedef void TH H(void*,int,int,float,float,float,float,float,float,float,int,int,void*,void*); *l-=dmg; if(*l<1) *l=0;
  ((H*)(*(u32**)srv)[2])(srv,v,w,0,0,0,0,0,0,*l,7,0,srv,srv); if(*l<1) *l=0;
  if(*l>0) { obj[v][0x544]=1; col[v]=1; hull[v]|=1; } else if(obj[v][0x544]){ typedef void TH D(void*,int,void*,int); char n[2]={'0'+w,0}; struct{char*s;int n;} c={n,2}; obj[v][0x544]=0; ((D*)(*(u32**)srv)[5])(srv,v,&c,7); } }
static int nbot; void TH botdead(void*s,int v,void*c,int bone){ nbot++; senddead(s,v,c,bone); }      /* as BOTS.DLL: it calls the game's */
static void ask(int id){ int c=*(int*)(srv+0x708); memset(queue+c*0x18,0,0x18); queue[c*0x18]=id; *(int*)(srv+0x708)=c+1; }
static int pts(int id){ return *(short*)(srv+id*12+0x75e); }
static float b28(void){ return *(float*)(srv+0xb28); }
static int packat=-1, ntake; void TH checkdist(void*s,int it){ if(s!=srv||it!=0x123) fails++; if(packat>=0&&*(float*)(obj[packat]+0x1b4)>0&&*(float*)(obj[packat]+0x1b4)<100){ *(float*)(obj[packat]+0x1b4)+=25; ntake++; } }      /* (as the game's: only his life counts) */
static void takes(int i){ typedef void TH C(void*,int); packat=i; ((C*)(*(u32**)srv)[3])(srv,0x123); packat=-1; }
static void setup(int host,int server){
  memset(B,0,sizeof B); memcpy(B,CODE,sizeof CODE); memset(srv,0,sizeof srv); memset(table,0,sizeof table); memset(icevis,0,sizeof icevis); memset(iobj,0,sizeof iobj); memset(cli,0,sizeof cli); memset(col,0,sizeof col); memset(hull,0,sizeof hull);
  static u8* v_cam; v_cam=cam; void* f[I_N]={&v_srv,&v_cli,&v_me,&v_main,&v_cam,anim,&mouse,&turns[0],&turns[1],&turns[2],&turns[3],tothird,byname,getpos,setpos,setvis,setcol,sethull,setshadow,addactor,removeobj,K+0x1000+0x73e0,settime,loadsnd,freesnd,playsnd,play3d,labelcol,labeltext,labelvis,spritevis,newobj,delobj,gettime,campos,lookat,roll,fov,listener,worldhit,hmhit,ispaused,bump,new_,delete_,tick,enter,leave,filename,loaddll,freedll,go,all,upd,sendhit,senddead,matchinfo,big};
  for(int i=0;i<34;i++) table_of[i]=0x100+i; table_of[2]=(u32)sendhit; table_of[5]=(u32)senddead; table_of[3]=(u32)checkdist; ntake=0; *(u32**)srv=table_of; *(int*)(sc+0x504)=81; *(int*)(sc+0x508)=82; for(int i=0;i<16;i++) { *(int*)(sc+0x2f0+4*i)=1+i; *(int*)(sc+0x3f4+4*i)=21+i; } memset(lab,0,sizeof lab);
  for(int i=0;i<I_N;i++){ fn[i]=f[i]; p->imp[i]=(u8*)&fn[i]-B; }
  p->run=(u8*)run-B; p->dtor=(u8*)dtor-B; p->thaw_ms=5000; p->auto_ms=60000; p->radius=150; p->height=150; p->win_ms=5000; p->no_death=1; p->rounds=0; p->clock_ms=0; p->together=0; p->creak_ms=0; p->name_col=0xff880000; p->size=20; made=killed=signalled=nclk=clkvis=0; clkvt[0]=(u32)clkdtor; clkvt[1]=(u32)clkrun; srv[0xaff]=0; srv[0xb01]=30; ninfo=nteam=0; *(int*)(srv+0xb4c)=1; *(int*)(srv+0xb50)=-1; *(int*)(srv+0xb54)=-2; *(int*)(srv+0xb6c)=1; *(int*)(srv+0xb70)=-4; *(int*)(srv+0xb74)=1; srv[0xa76]=2;
  for(int i=0;i<M_N;i++){ B[0x5000+i*2]='A'+i; p->msg[i]=0x5000+i*2; } memcpy(B+0x5040,"nfos\\X/hielo.NFO",17); memcpy(B+0x5060,"texs\\X.tex",11); for(int i=0;i<4;i++) p->ice_name[i]=0x5040, p->ice_tex[i]=0x5060;
  memcpy(B+0x5080,"wavs/x.wav",11); memcpy(B+0x5090,"hqwavs/x.ogg",13); memcpy(B+0x50a0,"rojos \x11 de \x12, am \x13 de \x14",24); memcpy(B+0x50c0,"ro \x11, am \x12",11); memcpy(B+0x50e0,"\x11 libera a \x12",14); memcpy(B+0x5100,"ContadorTiempo",15); memcpy(B+0x5110,"mp_ContadorTiempo.dll",22);
  for(int i=0;i<3;i++) p->snd_name[i]=0x5080; for(int i=0;i<6;i++) p->snd_file[i]=0x5090; p->msg[M_COUNT]=0x50a0; p->msg[M_ROUNDS]=0x50c0; p->msg[M_RESCUE]=p->msg[M_RESCUE2]=p->msg[M_LAST]=p->msg[M_LASTRED]=p->msg[M_LASTYELLOW]=0; p->clock_name[0]=0x5100; p->clock_name[1]=0x5110;
  for(int i=0;i<32;i++) table[i*0x1028+0x11]=i>=4;
  for(int i=0;i<4;i++){ *(int*)(obj[i]+0xa0)=(int)pact[i]; *(float*)(pact[i]+0x294)=40; *(float*)(obj[i]+0x9c)=40; { static char nm[4][2]; nm[i][0]='0'+i; *(char**)(obj[i]+0x18)=nm[i]; } { static char nk[4][5]={"Ana","Beto","Caro","Dani"}; *(char**)(obj[i]+0x1e4)=nk[i]; *(int*)(obj[i]+0x1e8)=5; } obj[i][0x8f0]=0; *(int*)(obj[i]+0x608)=i/2; stand(i); at(i,i*1000.0f,0,0); *(int*)(table+i*0x1028+4)=i/2; }
  *(void**)(srv+0x30)=table; *(void**)(srv+0x700)=queue; srv[0xa76]=3; *(int*)(srv+0x8e4)=1; *(void**)(mainc+0x1a68)=spa; *(int*)(mainc+0x1a70)=2;
  for(int k=0;k<3;k++) ((float*)(sp[1]+0x2c))[k]=9000+k;
  if(host>=0) table[host*0x1028+0x10]=1; v_me=host>=0?obj[host]:0; v_srv=server?srv:0; gone=-1; nresp=nall=nupd=nmsg=nload=nanim=nrun=nwave=nrem=0; pk=5; third=nplay=played=n3d=k3d=nload3=nfree=nstill=nhit=hitlife=ndead=0; cam[0xf9]=1; cam[0x154]=1; camvt[0]=(u32)camdtor; camvt[1]=(u32)camrun; *(u32**)cam=camvt; *(int*)(cam+0x38)=0; *(int*)(sc+0xa4)=88; paused=walls=floors=0; memset(turns,0,4); mouse.dx=mouse.dy=0;
  { static const u8 order[4]={3,1,0,2}; for(int i=0;i<4;i++){ u8*m=cli+0xd30+12*i; m[2]=order[i]; m[10]=order[i]/2; *(short*)(m+12)=50; *(int*)(obj[i]+0x60c)=i; } } }      /* the table: yellow 3, red 1, red 0, yellow 2 */
void _start(void){
  for(int i=0;i<2;i++) { int r; __asm__ volatile("int $0x80":"=a"(r):"a"(125),"b"(i?(u32)K:(u32)B),"c"(i?0x9000:0x9000),"d"(7):"memory"); }
  { u8*f=K+0x1000,*g=f+0x73e0; static const u8 pr[]={0x83,0xec,8,0x53,0x5b,0x83,0xc4,8,0xb8}; memcpy(f,pr,9); *(u32*)(f+9)=(u32)find; f[13]=0xff; f[14]=0xe0; g[0]=0xb8; *(u32*)(g+1)=(u32)getpack; g[5]=0xff; g[6]=0xe0; }
  /* the host is player 0; 0 and 1 (team 0, red) against 2 and 3 (team 1, yellow) */
  setup(0,1); play(1000);
  CHECK(nrun==50&&run_this==(void*)sc,"the game's own Run, every frame");
  CHECK(nresp==0&&nmsg==0&&b28()==60000.0f,"all standing: nothing"); CHECK(nload3==3,"the three sounds loaded");
  CHECK(*(u32**)srv!=table_of&&(*(u32**)srv)[5]==(u32)(B+24)&&(*(u32**)srv)[3]==(u32)(B+48)&&(*(u32**)srv)[33]==0x100+33,"the server's table: only SendHit and SendDead are ours");
  /* a shot that does not kill; one that would */
  shot(2,0,60); CHECK(nhit==1&&hitlife==40&&obj[2][0x544],"a wound"); play(300); CHECK(nload==0&&n3d==0,"a wound: no ice");
  at(2,2000,50,30); play(200); shot(2,0,60); CHECK(nhit==2&&hitlife==1&&obj[2][0x544]&&*(float*)(obj[2]+0x1b4)==1.0f,"he would die: 1 of life, to all"); shot(2,0,60); CHECK(nhit==2&&*(float*)(obj[2]+0x1b4)==1.0f,"again in the same frame: nothing more");
  play(120); CHECK(ndead==1&&deadof==2&&deadby==0,"who beat him, to all, once"); CHECK(!obj[2][0x544]&&col[2]==0&&!(hull[2]&1)&&*(float*)(obj[2]+0x1b4)==1.0f,"held: his own code stops, shots do not hit him");
  CHECK(n3d==1&&k3d==70,"the sound of freezing"); CHECK(nload==1&&icevis[10]==1&&owner==0&&*(float*)(iobj[0]+0x294)==50.0f,"his ice"); CHECK(lab[1]==0xffffffff&&lab[2]==0xffffffff&&lab[21]==0xffffffff&&lab[22]==0xff880000&&!lab[3]&&!lab[23],"his name in dark red, the others white");
  CHECK(!(hull[10]&1),"not solid until it is still"); play(300); CHECK(hull[10]==1,"the ice is solid"); CHECK(col[10]==1,"and stops the shots"); nstill=0; play(400); CHECK(nstill==20,"still as a stone, every frame");
  shot(2,1,50); play(100); CHECK(nhit==2&&ndead==1&&!obj[2][0x544],"shot in the ice: nothing"); play(30000); CHECK(nresp==0&&!obj[2][0x544]&&ndead==1,"he stays"); CHECK(nanim>=20&&nanim<60,"his pose");
  CHECK(lastline[0]=='r'&&lastline[6]=='0'&&lastline[11]=='2'&&lastline[17]=='1'&&lastline[22]=='2',"how it goes: rojos 0 de 2, am 1 de 2");
  /* his mate frees him */
  at(3,2100,50,30); play(2900); CHECK(icevis[11]==1&&icevis[10]==0&&hull[11]==1&&!(hull[10]&1),"half way: cracked, solid too"); CHECK(col[11]==1&&col[10]==0,"the shots too"); play(2400); CHECK(nresp==1&&resp[0]==2&&rtype==4&&rpos[0]==2000.0f,"5 s: back where he was"); play(120);
  CHECK(obj[2][0x544]&&*(float*)(obj[2]+0x1b4)==100.0f&&n3d==2&&k3d==71&&icevis[11]==0&&!(hull[11]&1),"free: all his life, the ice breaks and is gone"); CHECK(pts(3)==0&&pts(1)==0&&pts(2)==0&&*(int*)(srv+0xb4c)==1&&*(int*)(srv+0xb74)==1,"no points for the players"); CHECK(lab[22]==0xffffffff,"his name white again"); 
  shot(2,0,10); CHECK(hitlife==90&&obj[2][0x544],"he fights again");
  /* not solid while this PC's player is in it */
  at(3,9000,50,0); at(2,60,50,0); at(0,0,50,0); play(200); shot(2,0,200); play(200); CHECK(!(hull[11]&1)&&!(hull[10]&1),"next to him: not solid yet"); CHECK(!col[10]&&!col[11],"nor for his shots"); at(0,-60,50,0); play(200); CHECK(hull[10]==1,"he steps back: solid"); at(0,-32,50,0); play(200); CHECK(hull[10]==1,"and stays solid"); at(0,0,50,0); play(200); CHECK(!(hull[10]&1),"but if he gets in, he can get out"); at(0,-60,50,0); play(200); CHECK(hull[10]==1,"solid again");
  at(0,0,400,0); play(200); CHECK(hull[10]&1,"on another floor: solid (the engine looks at the height)"); CHECK(col[10]==1,"but the shots stop there"); at(0,-300,50,0); play(200); CHECK(hull[10]==1,"back: solid");
  /* the last one: the round, over the game's own words */
  nmsg=nplay=0; shot(3,1,500); play(140); CHECK(ndead==3&&pts(0)==0&&pts(1)==0&&nall==0,"both in the ice: the round won"); play(1000); CHECK(nmsg==1&&lastmsg=='D'&&nplay==1&&played==81,"red wins: said, and the game's own voice");
  cli[0x8fa0]=0; play(400); CHECK(nmsg==2&&lastmsg=='D'&&nplay==1,"the game's words take it off: said again"); CHECK(*(int*)(srv+0x8fc)==1&&*(int*)(srv+0x900)==0&&ninfo==1&&nteam==0,"a round for red, to all; the kills do not count"); shot(0,3,500); CHECK(hitlife==10&&obj[0][0x544],"the round is won: nobody else falls"); play(3000); CHECK(nall==0,"5 s to see it"); CHECK(lastline[0]=='r'&&lastline[3]=='1'&&lastline[9]=='0',"the rounds, on the screen"); play(700); CHECK(nall==1,"the next round"); play(3000); CHECK(nall==1&&pts(0)==0,"once"); CHECK(!(hull[10]&1)&&icevis[10]==0,"no ice left");
  /* the host in the ice; the other team's players do not free him */
  at(2,0,50,0); at(0,0,50,0); at(1,3000,50,0); at(3,3000,50,3000); play(200); nmsg=nresp=0; shot(0,2,500); play(1100); CHECK(nmsg==0&&third==1&&obj[0][0x8f0]==1&&!obj[0][0x544],"he sees himself in the ice"); CHECK(icevis[10+nload-1]==1&&!(hull[10+nload-1]&1),"his own ice does not hold his own PC"); play(400); CHECK(nmsg==1&&lastmsg=='A',"told so"); CHECK(lab[2]==0xff880000,"his own name too");
  play(6000); CHECK(nresp==0,"an enemy next to him does not free him"); at(1,50,50,50); play(5400); CHECK(nresp==1&&resp[0]==0&&pts(1)==0&&lastmsg=='B',"his mate does");
  /* a real death (a fall): frozen just the same; 60 s: by itself; dead again at once: at a start point */
  at(1,9000,50,0); play(4000); nresp=0; at(0,500,-20,0); play(200); kill(0); play(59000); CHECK(nresp==0,"59 s"); play(1500);
  CHECK(nresp==1&&rpos[0]==500.0f,"60 s: by itself, in his place"); kill(0); play(60500); CHECK(nresp==2&&rpos[0]==9000.0f&&rtype==3,"he fell again at once: at a start point");
  CHECK(srv[0xa76]==3&&((float*)(sp[1]+0x2c))[0]==9000.0f&&((float*)(sp[1]+0x2c))[2]==9002.0f,"the start point and the mode as they were");
  /* somebody joins */
  play(4000); gone=3; play(200); gone=-1; kill(3); ask(3); play(100); CHECK(*(int*)(srv+0x708)==1&&b28()==0.0f,"who joins comes in at once"); stand(3); *(int*)(srv+0x708)=0; play(300);
  /* the red ones all in the ice; everybody */
  nplay=0; shot(0,2,500); shot(1,2,500); play(1200); CHECK(lastmsg=='E'&&played==82,"yellow wins"); play(8000); setup(0,1); play(300); for(int i=0;i<4;i++) kill(i); play(1300); CHECK(lastmsg=='F'&&nplay==0,"a draw");
  /* a player's PC: only pictures, words and sounds; the life comes in the message */
  setup(2,0); play(500); *(float*)(obj[0]+0x1b4)=1; play(300); CHECK(!obj[0][0x544]&&nload==1&&n3d==1,"a client: in the ice"); *(float*)(obj[1]+0x1b4)=1; play(1300); CHECK(nall==0&&lastmsg=='E'&&nload==2,"a client: yellow wins"); play(6000); CHECK(nall==0&&nresp==0,"a client decides nothing"); stand(0); stand(1); play(300);
  CHECK(n3d>=2&&obj[0][0x544],"a client: free"); kill(2); kill(3); play(1300); CHECK(lastmsg=='D',"a client: red wins");
  /* a dedicated server; no ice in demo.vpk */
  setup(-1,1); play(500); shot(1,2,500); at(0,1000,0,0); play(5600); CHECK(ndead==1&&nresp==1&&resp[0]==1&&nload==0&&nmsg==0&&n3d==0&&nload3==0&&pts(0)==0,"a dedicated server");
  setup(0,1); pk=-1; play(500); shot(1,2,500); play(500); CHECK(nload==0&&nload3==0,"no ice file: not loaded"); setup(0,1); texless=1; play(500); kill(1); play(500); CHECK(nload==0,"no picture of the ice: not loaded"); texless=0;
  /* another server's table, or the rule off: they die, frozen just the same */
  setup(0,1); table_of[2]=0x555; play(300); CHECK(*(u32**)srv==table_of,"an unknown server: left alone"); setup(0,1); p->no_death=0; play(300); shot(2,0,500); play(600); CHECK(ndead==1&&nteam==0&&!obj[2][0x544]&&*(float*)(obj[2]+0x1b4)==0.0f&&nload==1&&hull[10]==1,"he dies, in his solid ice"); play(61000); CHECK(nresp==1,"and comes back");
  /* with the server's own respawns running: never the wave, not even with one player */
  setup(0,1); asks=1; play(500); kill(1); play(30000); CHECK(nwave==0&&nresp==0&&!obj[1][0x544],"30 s: the wave does not revive him"); play(31000); CHECK(nwave==0&&nresp==1,"60 s: free");
  setup(0,1); play(500); gone=1; total=1; *(int*)(obj[2]+0x608)=*(int*)(obj[3]+0x608)=5; play(500); kill(0); play(9000); CHECK(nwave==0&&nresp==0,"alone on the server: frozen too"); play(1500); CHECK(nresp==1&&resp[0]==0,"alone on the server: 10 s"); total=4;
  setup(0,1); play(500); gone=3; kill(1); play(200); gone=-1; kill(3); ask(3); play(300); CHECK(nwave==1&&obj[3][0x544]&&srv[0x91c]==1,"who joins: the server lets him in, and shuts again");
  { typedef void TH D(void*); ((D*)(B+8))((void*)0x55); CHECK(ndtor==1&&srv[0x91c]==0&&nrem==nload&&nload>0&&nfree==3&&*(u32**)srv==table_of,"the scene ends: the server as it was, the ice gone"); } asks=0;
  /* the match: 2 rounds (the number of the menu); the kills of the team never end it */
  setup(0,1); srv[0xaff]=2; play(500);
  for(int k=1;k<=2;k++) { shot(2,0,500); shot(3,0,500); play(5000); CHECK(*(int*)(srv+0x8fc)==k,"a round"); play(300); CHECK(nall==1,"another one, or the end"); if(k==1) play(3000); }
  CHECK(*(int*)(srv+0x8f4)==(int)0xCE6E6B28&&*(int*)(srv+0x8f8)==0&&srv[0xb01]==30,"2 rounds: the time of the match is up"); srv[0x90c]=1; play(20000); CHECK(nall==1&&*(int*)(srv+0x8fc)==2,"over: nothing else happens");
  srv[0x90c]=0; *(int*)(srv+0x8fc)=*(int*)(srv+0x900)=0; play(300); CHECK(nall==2&&*(int*)(srv+0x8fc)==0,"a new match on the same map: from nothing"); play(2000); shot(2,0,500); shot(3,0,500); play(300); CHECK(*(int*)(srv+0x8fc)==1,"and it counts again");
  /* a dedicated server: the map's rounds; no limit of time */
  setup(-1,1); p->rounds=3; srv[0xb03]=1; srv[0xaff]=99; srv[0xb01]=0; play(500); CHECK(srv[0xaff]==3,"a dedicated server: the map's own number");
  for(int k=1;k<=3;k++) { shot(0,2,500); shot(1,2,500); play(5300); if(k<3) play(3000); } CHECK(*(int*)(srv+0x900)==3&&*(int*)(srv+0x8f4)==(int)0xCE6E6B28&&srv[0xb01]==1,"3 rounds: over"); srv[0x90c]=1; play(300); CHECK(srv[0xb01]==0,"the next one without a limit of time, as it was");
  { typedef void TH D(void*); ((D*)(B+8))((void*)0x55); CHECK(srv[0xaff]==99,"the server's own limit back"); }
  /* made from the menu: a list that still has the map as team deathmatch puts 99 by itself; any other number is the player's */
  setup(0,1); p->rounds=3; srv[0xa76]=3; srv[0xaff]=99; play(500); CHECK(srv[0xaff]==3,"the 99 of the menu: 3 rounds"); { typedef void TH D(void*); ((D*)(B+8))((void*)0x55); CHECK(srv[0xaff]==99,"and back"); }
  setup(0,1); p->rounds=3; srv[0xa76]=3; srv[0xaff]=7; play(500); CHECK(srv[0xaff]==7,"7 chosen: 7"); setup(0,1); p->rounds=3; srv[0xaff]=5; play(500); CHECK(srv[0xaff]==5,"5 chosen: 5"); setup(0,1); p->rounds=8; p->always=1; srv[0xaff]=3; play(500); CHECK(srv[0xaff]==8,"the map's own number, always"); { typedef void TH D(void*); ((D*)(B+8))((void*)0x55); CHECK(srv[0xaff]==3,"and back too"); }
  /* only a team mate frees him; who falls off the map comes back at a start point */
  setup(0,1); p->auto_ms=0; ((float*)(sp[0]+0x2c))[1]=0; ((float*)(sp[1]+0x2c))[1]=20; at(2,7000,50,0); play(500); shot(2,0,500); play(600000); CHECK(nresp==0&&!obj[2][0x544],"10 minutes: still in the ice"); at(3,7000,50,100); play(5400); CHECK(nresp==1&&resp[0]==2,"his mate");
  at(3,3000,-900,0); play(200); kill(3); play(9000); CHECK(nresp==1,"off the map: 9 s"); play(1500); CHECK(nresp==2&&resp[1]==3&&rtype==3,"10 s: at a start point"); play(4000); at(3,3000,-900,0); play(200); kill(3); play(60000); CHECK(nresp==3,"again");
  play(4000); at(3,9000,-100,0); play(200); kill(3); play(60000); CHECK(nresp==3,"a fall inside the map: he waits for his mate");
  /* one player only: no rounds */
  setup(0,1); gone=1; kill(2); kill(3); play(3000); CHECK(nall==0,"nobody else yet: no round");
  /* who freed whom; the seconds left; two mates: half the time; one left; the ice that creaks */
  setup(0,1); p->msg[M_RESCUE]=0x50e0; p->together=1; at(1,0,0,100); at(0,0,0,0); play(500); shot(1,2,500); play(300); at(0,0,0,9000); play(500); at(0,0,0,0); at(0,0,0,100); nmsg=0; { static const char* const w="5"; (void)w; }
  p->msg[M_THAWING]=0x50c0; memcpy(B+0x50c0,"faltan \x11",9); play(200); CHECK(same(lastline,"faltan 5"),"5 seconds left"); play(1000); CHECK(same(lastline,"faltan 4"),"4"); play(3000); CHECK(same(lastline,"faltan 1"),"1"); CHECK(nresp==0,"not yet"); play(1000); CHECK(nresp==1&&same(lastline,"Ana libera a Beto"),"who freed whom");
  setup(0,1); p->together=1; *(int*)(obj[2]+0x608)=0; play(500); at(1,5000,0,0); play(200); shot(1,3,500); play(300); CHECK(!obj[1][0x544],"in the ice"); at(0,5000,0,100); at(2,5000,0,-100); play(2400); CHECK(nresp==0,"two mates: 2.4 s"); play(500); CHECK(nresp==1,"two mates: half the time");
  setup(0,1); p->msg[M_LAST]=0x5000+2*M_LAST; p->msg[M_LASTYELLOW]=0x5000+2*M_LASTYELLOW; play(300); shot(3,0,500); play(3000); CHECK(lastmsg=='A'+M_LASTYELLOW,"one yellow left"); play(3000); shot(1,2,500); play(3000); CHECK(lastmsg=='A'+M_LAST,"he is the last one");
  setup(0,1); p->creak_ms=2000; play(300); shot(1,2,500); shot(3,1,500); play(200); n3d=0; play(6000); CHECK(n3d==3&&k3d==72,"a mate's ice creaks, the enemy's does not");
  /* the table's title */
  setup(0,1); { u8*t=tab[0]; memset(tab,0,sizeof tab); memcpy(t+0xa4,"DEATH MATCH EQUIPOS",20); *(int*)(t+0x78)=300; *(int*)(t+0x88)=10; *(u8**)(sc+0x2bc)=t; memcpy(B+0x5140,"CONGELADOS",11); p->board[B_TITLE]=0x5140; play(300); CHECK(same((char*)t+0xa4,"CONGELADOS")&&*(int*)(t+0x78)==345,"the title, in the middle"); play(300); CHECK(*(int*)(t+0x78)==345,"once"); *(u8**)(sc+0x2bc)=0; }
  /* who leaves in the ice and comes back is still in it, only in that round */
  setup(-1,1); play(500); shot(3,0,500); play(500); nhit=0; gone=3; play(500); stand(3); *(char**)(obj[3]+0x1e4)="Dani"; gone=-1; play(300); CHECK(!obj[3][0x544]&&nhit>=1&&hitlife==1&&ndead==1,"left frozen and back: frozen"); gone=2; play(300); gone=-1; stand(2); play(500); CHECK(obj[2][0x544],"who left standing comes back standing");
  setup(-1,1); play(500); shot(3,0,500); play(300); gone=3; play(300); shot(2,0,500); play(9000); gone=-1; stand(2); stand(3); play(500); CHECK(obj[3][0x544],"another round: free");
  /* the round's clock */
  setup(0,1); p->clock_ms=65000; play(500); CHECK(made&&clkvis==3&&*(int*)(clk+0x3c)==1&&*(int*)(clk+0x2c)==1,"the clock, on the screen"); play(20000); CHECK(*(int*)(clk+0x2c)==0&&*(float*)(clk+0x30)>43&&*(float*)(clk+0x30)<46,"it runs"); shot(2,0,500); play(44000); CHECK(signalled==0&&*(int*)(srv+0x8fc)==0,"not yet"); play(1200); CHECK(signalled==0&&same(ctext,"00:00")&&*(int*)(srv+0x8fc)==1&&lastmsg=='A'+M_TIMERED,"time is up: red has more standing"); play(5500); CHECK(nall==1,"another round"); play(2000); CHECK(*(int*)(clk+0x2c)==1&&!clk[0x34],"from the start");
  play(70000); CHECK(*(int*)(srv+0x8fc)==1&&*(int*)(srv+0x900)==0&&nall==2,"as many: nobody wins, another round"); { typedef void TH D(void*); ((D*)(B+8))((void*)0x55); CHECK(killed==1&&!made,"the scene ends: no clock"); }
  setup(0,1); p->clock_ms=30000; gone=1; *(int*)(obj[2]+0x608)=*(int*)(obj[3]+0x608)=0; play(60000); CHECK(clk[0x34]&&signalled==0&&same(ctext,"00:30")&&nall==0,"nobody to play with: it waits"); *(int*)(obj[3]+0x608)=1; play(500); CHECK(!clk[0x34],"a rival: it runs");
  setup(0,1); p->clock_ms=30000; play(27000); shot(2,0,500); shot(3,0,500); play(4000); CHECK(clk[0x34]&&signalled==0&&*(int*)(srv+0x8fc)==1,"won in time: it stops"); now+=3000; frame(); play(5000); CHECK(signalled==0,"a hitch");
  setup(2,0); p->clock_ms=20000; play(19000); CHECK(!clk[0x34],"a client's"); *(short*)(cli+0xeb2)=1; play(500); CHECK(lastmsg=='A'+M_TIMERED&&clk[0x34],"the server says red won"); play(8000); CHECK(!clk[0x34],"the next round"); play(19000); CHECK(signalled==0,"at 0:00"); CHECK(lastmsg=='A'+M_TIMEDRAW,"no score: a draw");
  setup(2,0); p->clock_ms=20000; play(1000); *(short*)(cli+0xeb2)=3; play(500); CHECK(!clk[0x34],"who joins gets the score: nothing ends"); play(18000); *(int*)(clk+0x2c)=0; *(float*)(clk+0x30)=9; *(float*)(clk+0x38)=(float)(int)now; clk[0x34]=0; play(8000); CHECK(!clk[0x34]&&nmsg==0,"the server's time holds"); now+=9000; frame(); if(made){ typedef void TH R(void*); ((R*)(*(u32**)clk)[1])(clk); } CHECK(signalled==0,"a long hitch at the end");
  setup(-1,1); p->clock_ms=20000; play(500); shot(0,2,500); play(20500); CHECK(*(int*)(srv+0x900)==1&&signalled==0,"a dedicated server");
  /* the camera of who is in the ice */
  { typedef void TH D(void*); setup(0,1); p->orbit=1; *(int*)(cam+0x38)=77; *(u8**)(cam+0xb4)=obj[0]; *(float*)(cam+0x8c)=0; ncam=0; memset(cpos,0,12); at(0,500,50,300); play(500); CHECK(ncam==25&&cpos[0]==0&&*(u32**)cam!=camvt,"standing: the game's own camera");
    shot(0,2,500); play(300); CHECK(((float*)(cam+0x158))[0]==500&&((float*)(cam+0x158))[2]==300,"the game too is told where he is"); CHECK(near(cpos[0],500)&&near(cpos[1],50+120+155.3f)&&near(cpos[2],300-579.6f)&&croll==0&&cfov==0.9f&&near(clook[1],170)&&nnew==0,"behind him, 6 m, looking at his ice");
    CHECK(near(lfwd[2]*100,96.6f)&&near(lup[1]*100,96.6f)&&near(from[0],500),"what he hears");
    mouse.dx=10; turns[1]=1; for(int i=0;i<39;i++) play(20); turns[1]=0; play(200); CHECK(near(cpos[0],500-579.6f)&&cpos[2]>290&&cpos[2]<310,"the mouse turns it"); paused=1; turns[1]=1; play(200); CHECK(near(cpos[0],500-579.6f)&&cpos[2]>290&&cpos[2]<310,"not in the menu"); paused=0; turns[1]=0;
    mouse.dy=-20; turns[2]=1; play(2000); CHECK(near(cpos[1],170-104.2f),"up to 10 degrees from under"); turns[2]=0; turns[3]=1; play(4000); CHECK(near(cpos[1],170+579.6f),"and 75 from over"); turns[3]=0;
    { float was[3]; memcpy(was,cpos,12); cam[0x154]=0; memset(cpos,0,12); play(200); CHECK(cpos[0]==0&&cpos[1]==0&&cpos[2]==0,"the menu shows its figure: not touched"); cam[0x154]=1; play(100); CHECK(near(cpos[1],was[1]),"closed: at the ice again"); }
    walls=1; play(100); CHECK(near(cpos[1],170+289.8f),"a wall: nearer"); walls=0; floors=1; cam[0x118]=1; play(100); CHECK(near(cpos[1],170+289.8f-24.1f),"the floor's too"); cam[0x118]=0; floors=0; 
    at(1,500,50,350); memset(cpos,0,12); play(5400); memset(cpos,0,12); play(200); CHECK(obj[0][0x544]&&cpos[0]==0,"free: the game's again"); shot(0,2,500); *(u8**)(cam+0xb4)=obj[1]; play(200); CHECK(cpos[0]==0,"he watches another one: the game's");
    ((D*)(B+8))((void*)0x55); CHECK(*(u32**)cam==camvt,"the scene ends: the camera as it was");
    setup(0,1); play(300); CHECK(*(u32**)cam==camvt,"without it: not touched"); }
  /* points for the players, when the map gives them */
  setup(0,1); for(int i=0;i<32;i++) srv[0x75c +12*i]=i<4?i:255, srv[0x764+12*i]=i/2; p->pts=2; p->round_pts=5; play(500); shot(2,0,500); play(200); CHECK(pts(0)==2&&pts(2)==0&&*(int*)(srv+0xb4c)==1&&*(int*)(srv+0xb54)==-2&&nteam==0,"2 for freezing");
  shot(3,1,500); play(300); CHECK(pts(0)==7&&pts(1)==7&&pts(2)==0&&pts(3)==0&&ninfo==1,"5 to each one of the team that wins"); play(9000); shot(1,0,500); play(200); CHECK(pts(0)==5,"a mate: taken off"); shot(0,0,500); play(200); CHECK(pts(0)==5,"himself: nothing"); CHECK(*(short*)(srv+0x75e +12*20)==0,"nobody there: nothing");
  /* points for who frees a mate */
  #define TABLE for(int i=0;i<32;i++) srv[0x75c +12*i]=i<4?i:255, srv[0x764+12*i]=i/2, *(int*)(srv+0x75e +12*i)=0
  setup(0,1); TABLE; p->save_pts=3; at(1,0,0,9000); play(500); shot(1,2,500); play(300); CHECK(ninfo==0,"nothing yet"); at(0,0,0,8900); play(4000); CHECK(pts(0)==0,"not freed yet"); play(1500); CHECK(obj[1][0x544]&&pts(0)==3&&pts(1)==0&&pts(2)==0&&ninfo==1,"3 for the host, who freed him"); play(6000); CHECK(pts(0)==3&&ninfo==1,"once");
  shot(0,2,500); play(6000); CHECK(obj[0][0x544]&&pts(1)==3&&pts(0)==3,"the other way round");
  setup(0,1); TABLE; p->save_pts=3; at(1,0,0,100); at(0,0,0,0); play(500); shot(1,0,500); play(6000); CHECK(obj[1][0x544]&&pts(0)==0,"a mate froze him: no points for it"); shot(1,2,500); play(6000); CHECK(obj[1][0x544]&&pts(0)==3,"then a rival: points");
  setup(0,1); TABLE; p->save_pts=3; p->auto_ms=3000; at(1,0,0,9000); at(0,0,0,0); play(500); shot(1,2,500); play(4000); CHECK(obj[1][0x544]&&pts(0)==0&&pts(1)==0,"out by himself: nobody's");
  setup(0,1); TABLE; p->save_pts=3; at(1,0,0,100); at(0,0,0,0); at(2,5000,0,0); at(3,9000,0,0); play(500); shot(1,2,500); play(3000); shot(2,0,500); shot(3,0,500); play(9000); CHECK(obj[1][0x544]&&pts(0)==0,"the round ends first: nobody's");
  setup(0,1); TABLE; at(1,0,0,100); at(0,0,0,0); play(500); shot(1,2,500); play(6000); CHECK(obj[1][0x544]&&pts(0)==0&&ninfo==0,"without it: none");
  setup(-1,1); TABLE; p->save_pts=1; at(1,0,0,100); at(0,0,0,0); play(500); shot(1,2,500); play(6000); CHECK(obj[1][0x544]&&pts(0)==1,"a dedicated server");
  /* one alone: 2; two together: 1 for each one */
  setup(0,1); TABLE; srv[0x764+24]=0; *(int*)(obj[2]+0x608)=0; p->save_pts=2; p->both_pts=1; at(1,0,0,100); at(0,0,0,0); at(2,9000,0,0); at(3,5000,0,5000); play(4500); shot(1,3,500); play(6000); CHECK(obj[1][0x544]&&pts(0)==2&&pts(2)==0&&ninfo==1,"alone: 2");
  at(2,0,0,50); play(4500); ninfo=0; shot(1,3,500); play(6000); CHECK(obj[1][0x544]&&pts(0)==3&&pts(2)==1&&pts(1)==0&&pts(3)==0&&ninfo==1,"together: 1 each, told once");
  play(4500); ninfo=0; shot(1,3,500); play(1000); obj[2][0x51e]=1; play(6000); obj[2][0x51e]=0; CHECK(obj[1][0x544]&&pts(0)==5&&pts(2)==1,"the other one protected: he is alone");
  play(4500); shot(1,3,500); play(2000); at(2,9000,0,0); play(5000); CHECK(obj[1][0x544]&&pts(0)==7&&pts(2)==1,"the other one went away: alone");
  p->save_pts=0; at(2,0,0,50); play(4500); shot(1,3,500); play(6000); CHECK(obj[1][0x544]&&pts(0)==7&&pts(2)==1,"0: none, together either");
  /* two on the same start point: they can get out, and are solid again when apart */
  setup(0,1); play(300); CHECK((hull[0]&1)&&(hull[1]&1),"apart: solid"); at(1,10,0,10); at(0,0,0,0); play(200); CHECK(!(hull[0]&1)&&!(hull[1]&1)&&(hull[2]&1)&&(hull[3]&1),"on the same spot: not solid, those two");
  hull[0]|=1; play(200); CHECK(!(hull[0]&1),"even if the game says so again"); at(1,70,0,0); play(200); CHECK(!(hull[1]&1),"not out yet"); at(1,90,0,0); play(200); CHECK((hull[0]&1)&&(hull[1]&1),"out: solid"); at(1,75,0,0); play(200); CHECK((hull[0]&1)&&(hull[1]&1),"touching as always: solid");
  at(1,0,300,0); play(200); CHECK((hull[0]&1)&&(hull[1]&1),"another floor"); at(1,5,0,0); play(200); shot(1,2,500); play(300); CHECK((hull[0]&1)&&!p->s[1].ghost,"one in the ice: the ice sees to it"); play(6000); 
  setup(2,0); at(1,10,0,10); at(0,0,0,0); play(200); CHECK(!(hull[0]&1)&&!(hull[1]&1),"a client's PC too"); setup(-1,1); at(1,10,0,10); at(0,0,0,0); play(200); CHECK(!(hull[0]&1)&&!(hull[1]&1),"a dedicated server too");
  /* blown up when the round is won (F11 too): nobody falls then, and he is seen */
  setup(0,1); play(500); shot(2,0,500); shot(3,0,500); play(500); CHECK(p->over==1,"the round is won"); obj[0][0x258]=1; icevis[0]=0; hull[0]&=~1; shot(0,0,500); play(200); CHECK(obj[0][0x544]&&!p->s[0].frozen&&!p->s[32].frozen&&icevis[0]==1&&(hull[0]&1)&&!obj[0][0x258],"he is whole and seen");
  obj[0][0x258]=1; obj[0][0x62a]=1; icevis[0]=0; play(200); CHECK(!obj[0][0x258]&&icevis[0]==0,"in his own eyes: his body is not"); obj[0][0x62a]=0;
  /* health packs: not for who is in the ice, nor right after the shot that puts him there */
  for (int who=0; who<2; who++) { setup(0,1); play(500); *(float*)(obj[who]+0x1b4)=50; takes(who); CHECK(ntake==1&&*(float*)(obj[who]+0x1b4)==75,"hurt: he takes it");
    ntake=0; nmsg=0; shot(who,2,500); takes(who); CHECK(ntake==0&&*(float*)(obj[who]+0x1b4)==1,"just shot: not"); play(300); CHECK(!obj[who][0x544]&&p->s[who?1:32].frozen,"so he freezes");
    for(int k=0;k<5;k++){ takes(who); play(100); } CHECK(ntake==0&&p->s[who?1:32].frozen&&*(float*)(obj[who]+0x1b4)==1,"in the ice: not either"); takes(2); CHECK(ntake==0,"whole: nothing to heal"); *(float*)(obj[2]+0x1b4)=40; takes(2); CHECK(ntake==1,"the others, as always"); }
  setup(0,1); play(500); shot(1,2,500); stand(1); play(300); CHECK(ndead==0&&!p->s[1].frozen&&!p->s[1].by,"shot as the round began again: forgotten"); shot(1,2,500); play(300); CHECK(p->s[1].frozen&&ndead==1,"the next one is not");
  /* a bot in the block: not solid for it either */
  setup(0,1); at(0,5000,0,0); at(2,60,50,0); at(3,60,50,30); at(1,3000,0,0); play(300); shot(2,0,500); play(1000); CHECK(!(hull[10]&1)&&!(hull[11]&1),"a bot in it: not solid"); at(3,400,50,0); play(300); CHECK((hull[10]|hull[11])&1,"it goes: solid");
  /* frozen on a mate's head (he jumped off the bridge): down to the floor, and the mate beside him frees him */
  for (int who=0; who<2; who++) { int m=1-who; setup(0,1); at(who,500,900,0); at(m,510,0,5); at(2,5000,0,0); at(3,9000,0,0); play(4500); at(who,500,560,0); play(100); shot(who,2,500); at(who,500,330,0); play(100); at(who,500,182,0); play(700);
    CHECK(where[who][1]==0&&p->s[who?1:32].fixed&&p->s[who?1:32].pos[1]==0,"down where his mate stands"); CHECK(!obj[who][0x544],"in the ice"); play(6000); CHECK(obj[who][0x544]&&nresp==1&&rpos[1]==0,"and freed, there"); }
  /* shot in the air: freed from where he fell */
  setup(0,1); at(1,500,900,0); at(0,550,0,120); play(4500); shot(1,2,500); at(1,500,400,0); play(100); at(1,500,0,0); play(6500); CHECK(obj[1][0x544]&&nresp==1&&rpos[1]==0,"freed from the floor");
  /* killed by the fall (nobody's shot: he dies for real), as in Aztec, under the bridge */
  for (int who=0; who<2; who++) { int m=1-who, k=who?1:32; setup(0,1); at(who,500,900,0); at(m,600,0,0); at(2,5000,0,0); at(3,9000,0,0); play(4500); at(who,500,300,0); play(100); at(who,500,0,0); *(float*)(obj[who]+0x1b4)=0; obj[who][0x544]=0; play(100); CHECK(p->s[k].frozen&&!p->s[k].soft&&*(float*)&p->s[k].pos[1]==300,"dead, last seen alive 3 m up");
    play(600); CHECK(*(float*)&p->s[k].pos[1]==0,"but he is on the floor"); play(5500); CHECK(nresp==1&&rpos[1]==0,"and freed there"); }
  /* on a box, his mate under him; a floor above, not */
  setup(0,1); at(1,500,200,0); at(0,600,0,0); play(4500); shot(1,2,500); play(6500); CHECK(nresp==1,"from under him"); setup(0,1); at(1,500,300,0); at(0,600,0,0); play(4500); shot(1,2,500); play(6500); CHECK(nresp==0,"not through a floor"); setup(0,1); at(1,500,0,0); at(0,600,200,0); play(4500); shot(1,2,500); play(6500); CHECK(nresp==0,"nor from the floor above");
  /* into the pit: his mates still go to where he was */
  setup(0,1); *(float*)(sp[0]+0x30)=0; *(float*)(sp[1]+0x30)=0; at(1,500,0,0); play(500); shot(1,2,500); at(1,500,-3000,0); play(700); CHECK(*(float*)&p->s[1].pos[1]==0,"nobody goes down there"); memset(sp,0,sizeof sp); 
  /* the push: this PC's player, less than a metre from it */
  { setup(0,1); hm=1; at(1,500,0,0); at(0,530,0,0); play(500); shot(1,2,500); play(600); CHECK(where[0][0]>=598&&where[0][0]<=610&&where[0][2]==0,"pushed out, away from it"); CHECK((hull[10]|hull[11])&1,"and it is solid"); float x=where[0][0]; play(1000); CHECK(where[0][0]==x,"no farther");
    setup(0,1); hm=1; wallx=560; at(1,500,0,0); at(0,530,0,0); play(500); shot(1,2,500); play(900); { float dx=where[0][0]-500, dz=where[0][2]; CHECK(where[0][0]<=560&&dx*dx+dz*dz>=9500,"a wall: round it"); } wallx=99999;
    setup(0,1); hm=2; at(1,500,0,0); at(0,530,0,0); play(500); shot(1,2,500); play(900); CHECK(where[0][0]==530,"no floor there: he stays"); CHECK(!((hull[10]|hull[11])&1),"and can walk out");
    setup(0,1); hm=1; at(1,500,0,0); at(0,500,0,0); play(500); shot(1,2,500); play(900); { float dx=where[0][0]-500, dz=where[0][2]; CHECK(dx*dx+dz*dz>=9500,"right on him: out too"); }
    setup(0,1); hm=1; at(1,500,0,0); at(0,900,0,0); play(500); shot(1,2,500); play(3000); at(0,530,0,0); play(500); CHECK(where[0][0]==530,"later: he is not pushed");
    setup(0,1); hm=1; at(1,500,0,0); at(0,530,0,0); play(500); shot(0,2,500); shot(1,2,500); play(900); CHECK(where[0][0]==530,"both in the ice: nobody is"); }
  hm=0;
  /* frozen with the options' menu open: the game's camera is left alone until it closes */
  setup(0,1); play(500); cam[0x154]=0; third=0; shot(0,2,500); play(1000); CHECK(!obj[0][0x544]&&third==0,"the menu is open: later"); cam[0x154]=1; play(300); CHECK(third==1&&obj[0][0x8f0]==1,"closed: from outside, once");
  /* the words: two names, when they fit */
  for (int side=0; side<3; side++) {                      /* the host, a client, the host again with long names */
    setup(side==1?3:0,side!=1); *(int*)(obj[2]+0x608)=0;
    p->msg[M_RESCUE]=0x5180; memcpy(B+0x5180,"\x11 a \x12",6); p->msg[M_RESCUE2]=0x51a0; memcpy(B+0x51a0,"\x11 y \x12 a \x13",10);
    static char lng[]="Un nombre larguisimo de verdad"; if(side==2){ *(char**)(obj[0]+0x1e4)=lng; *(int*)(obj[0]+0x1e8)=31; *(char**)(obj[2]+0x1e4)=lng; *(int*)(obj[2]+0x1e8)=31; }
    if (side==1) { at(1,0,0,100); at(0,0,0,0); at(2,0,0,50); at(3,5000,0,5000); play(4500); *(float*)(obj[1]+0x1b4)=1; play(300); CHECK(!obj[1][0x544],"a client: in the ice"); memset(lastline,0,sizeof lastline); play(5200); stand(1); play(300);
      CHECK(same(lastline,"Ana y Caro a Beto")||same(lastline,"Caro y Ana a Beto"),"a client says the two too"); }
    if (side!=1) { at(1,0,0,100); at(0,0,0,0); at(2,0,0,50); at(3,5000,0,5000); play(4500); shot(1,3,500); memset(lastline,0,sizeof lastline); play(6000);
      CHECK(obj[1][0x544]&&(side?same(lastline,"Un nombre larguisimo de verdad a Beto"):same(lastline,"Ana y Caro a Beto")||same(lastline,"Caro y Ana a Beto")),side?"too long: one name":"two names"); }
    if (!side) { at(2,9000,0,0); play(4500); shot(1,3,500); memset(lastline,0,sizeof lastline); play(6000); CHECK(obj[1][0x544]&&same(lastline,"Ana a Beto"),"alone: one name"); }
  }
  setup(2,0); TABLE; p->save_pts=1; at(1,0,0,100); at(0,0,0,0); play(500); shot(1,2,500); play(6000); CHECK(pts(0)==0&&ninfo==0,"a client gives none");
  /* his mate goes away: bit by bit */
  setup(0,1); p->hold_ms=5000; p->msg[M_THAWING]=0x50c0; memcpy(B+0x50c0,"faltan \x11",9); at(1,0,0,100); at(0,0,0,0); play(500); shot(1,2,500); play(4300); at(0,0,0,5000); play(1000); at(0,0,0,0); play(200); CHECK(same(lastline,"faltan 2"),"4 s, 1 s away: 2 left"); play(1200); CHECK(nresp==0,"not yet"); play(1100); CHECK(nresp==1&&obj[1][0x544],"free");
  setup(0,1); p->hold_ms=2000; at(1,0,0,100); at(0,0,0,0); play(500); shot(1,2,500); play(4300); at(0,0,0,5000); play(2500); at(0,0,0,0); play(4600); CHECK(nresp==0,"away for long: from nothing"); play(800); CHECK(nresp==1,"5 s then");
  setup(0,1); at(1,0,0,100); at(0,0,0,0); play(500); shot(1,2,500); play(4300); at(0,0,0,5000); play(300); at(0,0,0,0); play(4600); CHECK(nresp==0,"0: at once"); play(800); CHECK(nresp==1,"5 s");
  /* the last seconds of a round: nobody comes out */
  setup(0,1); p->clock_ms=60000; p->sudden_ms=20000; at(1,0,0,100); at(0,0,0,0); play(500); shot(1,2,500); play(6000); CHECK(nresp==1&&obj[1][0x544],"before: as always"); nmsg=0; play(33000); CHECK(!p->sudden,"21 s left"); lastmsg=0; play(2000); CHECK(p->sudden&&lastmsg=='A'+M_SUDDEN,"said"); shot(1,2,500); play(8000); CHECK(nresp==1&&!obj[1][0x544]&&p->s[1].thaw==0,"nobody is freed"); play(17000); CHECK(*(int*)(srv+0x900)==1&&nall==1,"00:00: the one with more standing wins"); play(3000); CHECK(!p->sudden,"the next round"); stand(1); at(1,0,0,100); at(0,0,0,0); play(300); nresp=0; shot(1,2,500); play(6000); CHECK(nresp==1,"and one is freed again");
  setup(0,1); p->clock_ms=60000; at(1,0,0,100); at(0,0,0,0); play(50000); shot(1,2,500); play(6000); CHECK(nresp==1&&!p->sudden,"without it: up to the end");
  setup(0,1); p->sudden_ms=20000; at(1,0,0,100); at(0,0,0,0); play(100000); shot(1,2,500); play(6000); CHECK(nresp==1,"no clock: never");
  setup(2,0); p->clock_ms=30000; p->sudden_ms=10000; play(19000); CHECK(!p->sudden,"a client: not yet"); play(2500); CHECK(p->sudden&&lastmsg=='A'+M_SUDDEN,"a client knows too");
  setup(-1,1); p->clock_ms=60000; p->sudden_ms=20000; at(1,0,0,100); at(0,0,0,0); play(42000); shot(1,2,500); play(7000); CHECK(nresp==0,"a dedicated server");
  /* Vertigo: who leaves the roof */
  setup(0,1); p->auto_ms=0; *(int*)(sc+0x510)=1; at(1,0,0,9500); play(200); shot(1,1,200); play(9500); CHECK(!obj[1][0x544]&&nresp==0,"off the roof: in the ice"); play(1000); CHECK(nresp==1&&resp[0]==1&&rtype==3,"10 s: at a start point"); stand(1); at(1,0,0,9000); play(4000); shot(1,2,500); play(30000); CHECK(nresp==1,"on the roof: he waits for his mate"); at(0,0,0,9000); play(5500); CHECK(nresp==2&&rtype==4,"where he was");
  at(1,12700,0,0); at(0,12600,0,0); play(4000); shot(1,1,200); play(5600); CHECK(nresp==3&&rtype==3,"a mate at the edge: at a start point too"); *(int*)(sc+0x510)=0; at(1,12700,0,0); play(4000); at(0,0,0,0); shot(1,2,500); play(30000); CHECK(nresp==3,"another map: no roof");
  /* who takes the server's SendDead for himself (BOTS.DLL): ours go on top, and he is still told */
  setup(0,1); table_of[5]=(u32)botdead; table_of[1]=0x777; nbot=0; p->rounds=5; *(int*)(srv+0x8fc)=0; play(300); CHECK(*(u32**)srv!=table_of&&(*(u32**)srv)[5]==(u32)(B+24)&&(*(u32**)srv)[2]==(u32)(B+16)&&(*(u32**)srv)[1]==0x777,"with the bots: ours too, and their Run");
  shot(2,0,500); CHECK(*(float*)(obj[2]+0x1b4)==1.0f&&obj[2][0x544],"with the bots: he does not die"); play(300); CHECK(ndead==1&&nbot==1&&nteam==0&&*(int*)(srv+0x8fc)==0,"with the bots: they are told, no point for the team"); CHECK(!obj[2][0x544]&&p->s[2].soft,"with the bots: in the ice");
  setup(0,1); nbot=0; play(500); table_of[5]=(u32)botdead; table_of[1]=0x778; play(200); CHECK((*(u32**)srv)[1]==0x778,"they come later: their Run"); shot(2,0,500); play(300); CHECK(nbot==1&&ndead==1&&nteam==0,"they come later: told"); { typedef void TH D(void*); ((D*)(B+8))((void*)sc); CHECK(*(u32**)srv==table_of,"and the server as it was"); }
  /* the ice does not move: neither does he, whatever the net says */
  setup(0,1); at(2,2000,50,30); at(3,9000,50,30); at(0,5000,50,30); play(200); shot(2,0,500); play(100); where[2][0]=2030; play(100); where[2][0]=2040; play(120); CHECK(icepos[10][0]==2040,"it goes with him until he is still"); CHECK(!(hull[10]&1),"not solid yet"); play(500); CHECK(hull[10]==1,"solid");
  for(int i=0;i<20;i++) { where[2][0]+=0.4f; where[2][2]-=3; where[2][1]-=1; play(100); } CHECK(icepos[10][0]==2040&&icepos[10][1]==50&&icepos[10][2]==30,"then it stays"); CHECK(where[2][0]==2040&&where[2][2]==30&&npin>0,"and he in it"); CHECK(p->s[2].frozen&&hull[10]==1,"solid all the time");
  setup(0,1); at(2,2000,50,30); at(3,9000,50,30); at(0,5000,50,30); play(200); shot(2,0,500); for(int i=0;i<20;i++) { where[2][0]+=4; play(100); } CHECK(p->s[2].fixed&&icepos[10][0]<=2064,"one that never stops: held after 1.5 s"); at(3,2100,50,30); play(5600); CHECK(nresp==1&&obj[2][0x544],"and freed as always"); where[2][0]=2500; play(300); CHECK(where[2][0]==2500,"free: nobody holds him");
  setup(0,1); at(2,2000,50,30); at(3,9000,50,30); play(200); obj[2][0x258]=1; icevis[2]=0; shot(2,0,500); play(300); CHECK(icevis[2]==1&&p->s[2].soft,"blown up: his body is in the ice"); icevis[3]=0; shot(3,0,500); play(300); CHECK(icevis[3]==0,"by a shot: nothing to do");
  /* who has just come back, protected: he does not free */
  setup(0,1); at(1,0,0,100); at(0,0,0,0); obj[0][0x51e]=1; play(500); nmsg=0; shot(1,2,500); play(8000); CHECK(nresp==0&&p->s[1].thaw==0,"protected: he does not free"); obj[0][0x51e]=0; play(5400); CHECK(nresp==1,"the protection is gone: he frees");
  setup(0,1); at(0,5000,0,0); at(1,0,0,0); at(2,9000,0,0); at(3,9000,0,100); play(500); shot(2,0,500); play(5600); CHECK(nresp==1&&obj[2][0x544],"3 frees 2"); shot(3,0,500); play(3000); CHECK(p->s[3].thaw==0,"2, who has just been freed, not yet"); play(6500); CHECK(nresp==2&&obj[3][0x544],"4 s later, he does");
  setup(0,1); p->shielded=1; at(1,0,0,100); at(0,0,0,0); obj[0][0x51e]=1; play(500); shot(1,2,500); play(5600); CHECK(nresp==1,"a map that lets him");
  setup(0,1); p->together=0; at(1,0,0,100); at(0,0,0,0); play(500); obj[0][0x51e]=1; shot(1,2,500); play(2000); CHECK(p->s[1].frozen&&p->s[1].thaw==0,"protected: nothing"); obj[0][0x51e]=0;
  /* the bots' window: version 7's places, in ours and in mp_FreezeTag.dll when the map has its own copy */
  for(int m=0;m<5;m++) { ownrva=m==4?0x15000:0x12000; u8*w=B+0x4000,*z=S+0x16000; memset(S,0,sizeof S); *(u32*)(S+0x3c)=0x80; *(u32*)(S+0xd0)=0x1a000; memcpy(S+0x18fe0,"VTOY-FREEZE4",12); *(u32*)(S+0x18fec)=m==2?11:0xc07; nstd=0; stdmode=m==4?1:m;      /* 4: a map with weather too, its section comes first */
    setup(0,1); if(m) p->rva=ownrva; at(2,2000,50,30); at(3,9000,50,30); play(200); shot(2,0,200); play(400);
    CHECK(*(u32*)(w+0x17c)&&now-*(u32*)(w+0x17c)<200&&*(u32*)(w+0x180)==0,"the bots: it is being played"); CHECK(w[0x370+64*2+1]==1&&w[0x370+64*3+1]==0&&w[0x370+64*2]==1,"the bots: who is in the ice");
    CHECK(((float*)(w+0x370+64*2+0x10))[0]==2000&&((float*)(w+0x370+64*2+0x10))[1]==50&&((float*)(w+0x370+64*2+0x10))[2]==30,"the bots: where"); at(3,2100,50,30); play(1000); CHECK(*(u32*)(w+0x370+64*2+8)>=800,"the bots: how far his thaw is");
    CHECK(nstd==(m==1||m==4),"mp_FreezeTag.dll is kept only when it is another one, new enough"); if(m==1||m==4) { CHECK(same(stdname,"C:\\Juego\\comun\\bin\\release\\mp_FreezeTag.dll"),"looked for beside ours"); for(int i=0x17c;i<0x370+64*33;i++) if((i<0x184||i>=0x370)&&z[i]!=w[i]) { CHECK(0,"the same in both"); break; } }
    else CHECK(!*(u32*)(z+0x17c),"nothing written in it"); { typedef void TH D(void*); ((D*)(B+8))((void*)sc); } CHECK(!*(u32*)(w+0x17c)&&!*(u32*)(z+0x17c)&&!nstd,"the bots: it is over"); }
  puts_(fails?"FAILED":"all ok"); __asm__ volatile("int $0x80"::"a"(1),"b"(fails)); for(;;); }
