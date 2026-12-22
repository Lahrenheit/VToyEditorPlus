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
u8 B[0x7000] __attribute__((aligned(4096))); static u8 K[0x9000] __attribute__((aligned(4096)));
static u8 obj[5][0x800], srv[0xd00], table[0x20500], mainc[0x2000], cli[0x9000], cam[0x100], sc[0x600], sp[2][0x50], queue[8*0x18]; static u8* spa[2]={sp[0],sp[1]};
static float where[8][3]; static u8 *v_srv,*v_cli=cli,*v_me,*v_main=mainc;
static u32 now=5000; static int resp[8], nresp, nall, nupd, nmsg, lastmsg, nload, nanim, crit, icevis[64], gone; static float rpos[3]; static int nwave; static int rtype;
static u8 iobj[64][0x2a0]; static int col[64], third, nplay, played, n3d, k3d, nload3, nfree, nstill, nhit, hitlife, ndead, deadby, deadof;
static int id(int a){ return a>=(int)iobj&&a<(int)iobj+(int)sizeof iobj?10+(a-(int)iobj)/0x2a0:a; }       /* 10..: the blocks of ice */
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
float* getpos(int a){ return where[a]; }
void setpos(int a,float*p){ a=id(a); if(a<10||a>60) fails++; }
void setvis(int a,int v){ a=id(a); icevis[a]=v; }
static int hull[64]; void setcol(int a,int v){ a=id(a); if(v&&a<10) fails++; col[a]=v; hull[a]&=~4; }
static int nrem; static u8* owner;
int addactor(u8*o,struct{const char*s;u32 n;}*c,float*m){ int i,n=0; while(c->s[n]) n++; if((int)c->n!=n+1) fails++; for(i=0;i<16;i++) if(m[i]!=(i%5?0.f:1.f)) fails++; owner=o; if(o) fails++; hull[10+nload]=7; icevis[10+nload]=1; return (int)iobj[nload++]; }
void sethull(int a,int v){ a=id(a); if(v&&a<10) fails++; hull[a]=(hull[a]&~1)|v; } void setshadow(int a,int v){ a=id(a); if(v||a<10) fails++; hull[a]&=~2; } void removeobj(int a){ if(id(a)<10) fails++; nrem++; }
void settime(int a,float t){ if(t!=0) fails++; nstill++; }
int loadsnd(struct{const char*s;u32 n;}*c,int b3,float lo,float hi){ if(!b3||lo!=1000||hi!=5000||c->s[0]!='w') fails++; return 70+nload3++; }
void freesnd(int k){ nfree++; }
void playsnd(int k,int l){ nplay++; played=k; if(l) fails++; } void play3d(int k,float*at,int l){ n3d++; k3d=k; if(l) fails++; }
void TH tothird(void*c){ if(c!=cam) fails++; third++; }
static const char* asked[4]; static int nasked, texless;
static u32 packobj[32]; static int pk=5; void* getpack(void){ return packobj; }
int __attribute__((stdcall)) find(const char*n){ if(texless&&n[0]=='T') return -1; for(;*n;n++) if((*n>=97&&*n<=122)||*n==47) fails++; return pk; }
u32 __attribute__((stdcall)) tick(void){ return now; }
void __attribute__((stdcall)) enter(void*c){ if(c!=srv+0x360) fails++; crit++; }
void __attribute__((stdcall)) leave(void*c){ crit--; }
static void stand(int i){ obj[i][0x544]=1; *(float*)(obj[i]+0x1b4)=100; col[i]=1; hull[i]|=1; }
void TH go(void*s,int id){ int k=*(int*)(srv+0x8e4); rtype=srv[0xa76]; memcpy(rpos,sp[k]+0x2c,12); resp[nresp++&7]=id; stand(id); memcpy(where[id],rpos,12); }
void TH all(void*s){ nall++; for(int i=0;i<4;i++) stand(i); }
void TH upd(void*s){ nupd++; }
static char lastline[64]; void TH big(void*t,struct{const char*s;u32 n;}*c,int a,int b){ nmsg++; lastmsg=c->s[0]; for(u32 i=0;i<c->n&&i<64;i++) lastline[i]=c->s[i]; cli[0x8fa0]=1; if(t!=cli||b) fails++; }
static u32 table_of[34]; static int nteam;
void TH senddead(void*s,int v,struct{const char*s;u32 n;}*c,int bone){ if(s!=srv||bone!=7) fails++; ndead++; if(srv[0xa76]!=1) nteam++; { int w=c->s[0]-'0'; *(short*)(srv+w*12+0x75e)+=*(short*)(srv+0xb4c)+*(short*)(srv+0xb6c)+*(short*)(srv+0xb74); *(short*)(srv+v*12+0x75e)+=*(short*)(srv+0xb50)+*(short*)(srv+0xb54)+*(short*)(srv+0xb70); *(short*)(srv+v*12+0x760)+=1; } deadof=v; deadby=c->s[0]-'0'; cli[0x8fa0]=0; }       /* (its words take ours off) */
void TH sendhit(void*s,int v,int w,float a,float b,float c,float d,float e,float f,float life,int bone,int g,void*h,void*i){ if(s!=srv) fails++; nhit++; hitlife=(int)life; }
static int ninfo; void TH matchinfo(void*s,int k){ if(s!=srv||k!=-1) fails++; ninfo++; *(short*)(cli+0xeb2)=*(int*)(srv+0x8fc); *(short*)(cli+0xeb4)=*(int*)(srv+0x900); }
static u32 lab[64]; void labelcol(int k,u32 c){ if(k==50) return; if(k<1||k>63) fails++; lab[k]=c; }
static int nrun; static void* run_this; void TH run(void*t){ nrun++; run_this=t; }
static void* fn[I_N];
static P* const p=(P*)(B+PARAMS);
extern u32 regs_ok; u32 regs_ok; void frame(void);
__asm__(".text\n.globl frame\nframe: pusha\n movl $0x1111,%ebx\n movl $0x2222,%esi\n movl $0x3333,%edi\n movl $0x4444,%ebp\n movl $sc,%ecx\n movl $B,%eax\n movl %esp,sesp\n call *%eax\n"
 " xorl %eax,%eax\n cmpl %esp,sesp\n jne 1f\n cmpl $0x1111,%ebx\n jne 1f\n cmpl $0x2222,%esi\n jne 1f\n cmpl $0x3333,%edi\n jne 1f\n cmpl $0x4444,%ebp\n jne 1f\n movl $1,%eax\n1: movl %eax,regs_ok\n popa\n ret\n .comm sesp,4\n");
static int total=4, asks, ndtor; static u32 dead[4];
static void ask(int id); static void stand(int i);
static void serve(void){ float t=*(float*)(srv+0xb28); int i,c=*(int*)(srv+0x708);     /* mp_Servidor, every frame: its wave of respawns */
  if(!srv[0x91c]){ t-=20; if(t<0) t=0; if(t<=0||total<=1){ t=20000; for(i=0;i<c;i++){ stand(queue[i*0x18]); nwave++; } *(int*)(srv+0x708)=0; } *(float*)(srv+0xb28)=t; } }
static void play(int ms){ for(;ms>0;ms-=20){ now+=20; frame(); if(!regs_ok||crit) fails++; if(made) { typedef void TH R(void*); ((R*)(*(u32**)clk)[1])(clk); }
  if(asks) { for(int i=0;i<4;i++) if(obj[i][0x544]) dead[i]=now; else if(now-dead[i]>=2000&&(now-dead[i]-2000)%5000<20) ask(i); serve(); } } }
void TH dtor(void*t){ ndtor++; }
static void at(int i,float x,float y,float z){ where[i][0]=x; where[i][1]=y; where[i][2]=z; }
static void kill(int i){ obj[i][0x544]=0; *(float*)(obj[i]+0x1b4)=0; }
static void shot(int v,int w,float dmg){                                   /* mp_Oponente / mp_player on the server: a shot (its real order) */
  float*l=(float*)(obj[v]+0x1b4); typedef void TH H(void*,int,int,float,float,float,float,float,float,float,int,int,void*,void*); *l-=dmg; if(*l<1) *l=0;
  ((H*)(*(u32**)srv)[2])(srv,v,w,0,0,0,0,0,0,*l,7,0,srv,srv); if(*l<1) *l=0;
  if(*l>0) { obj[v][0x544]=1; col[v]=1; hull[v]|=1; } else if(obj[v][0x544]){ typedef void TH D(void*,int,void*,int); char n[2]={'0'+w,0}; struct{char*s;int n;} c={n,2}; obj[v][0x544]=0; ((D*)(*(u32**)srv)[5])(srv,v,&c,7); } }
static void ask(int id){ int c=*(int*)(srv+0x708); memset(queue+c*0x18,0,0x18); queue[c*0x18]=id; *(int*)(srv+0x708)=c+1; }
static int pts(int id){ return *(short*)(srv+id*12+0x75e); }
static float b28(void){ return *(float*)(srv+0xb28); }
static void setup(int host,int server){
  memset(B,0,sizeof B); memcpy(B,CODE,sizeof CODE); memset(srv,0,sizeof srv); memset(table,0,sizeof table); memset(icevis,0,sizeof icevis); memset(iobj,0,sizeof iobj); memset(cli,0,sizeof cli); memset(col,0,sizeof col); memset(hull,0,sizeof hull);
  static u8* v_cam; v_cam=cam; void* f[I_N]={&v_srv,&v_cli,&v_me,&v_main,&v_cam,anim,tothird,byname,getpos,setpos,setvis,setcol,sethull,setshadow,addactor,removeobj,K+0x1000+0x73e0,settime,loadsnd,freesnd,playsnd,play3d,labelcol,labeltext,labelvis,spritevis,newobj,delobj,gettime,tick,enter,leave,go,all,upd,sendhit,senddead,matchinfo,big};
  for(int i=0;i<34;i++) table_of[i]=0x100+i; table_of[2]=(u32)sendhit; table_of[5]=(u32)senddead; *(u32**)srv=table_of; *(int*)(sc+0x504)=81; *(int*)(sc+0x508)=82; for(int i=0;i<16;i++) { *(int*)(sc+0x2f0+4*i)=1+i; *(int*)(sc+0x3f4+4*i)=21+i; } memset(lab,0,sizeof lab);
  for(int i=0;i<I_N;i++){ fn[i]=f[i]; p->imp[i]=(u8*)&fn[i]-B; }
  p->run=(u8*)run-B; p->dtor=(u8*)dtor-B; p->thaw_ms=5000; p->auto_ms=60000; p->radius=150; p->height=150; p->win_ms=5000; p->no_death=1; p->rounds=0; p->clock_ms=0; p->together=0; p->creak_ms=0; p->name_col=0xff880000; p->size=20; made=killed=signalled=nclk=clkvis=0; clkvt[0]=(u32)clkdtor; clkvt[1]=(u32)clkrun; srv[0xaff]=0; srv[0xb01]=30; ninfo=nteam=0; *(int*)(srv+0xb4c)=1; *(int*)(srv+0xb50)=-1; *(int*)(srv+0xb54)=-2; *(int*)(srv+0xb6c)=1; *(int*)(srv+0xb70)=-4; *(int*)(srv+0xb74)=1; srv[0xa76]=2;
  for(int i=0;i<M_N;i++){ B[0x5000+i*2]='A'+i; p->msg[i]=0x5000+i*2; } memcpy(B+0x5040,"nfos\\X/hielo.NFO",17); memcpy(B+0x5060,"texs\\X.tex",11); for(int i=0;i<4;i++) p->ice_name[i]=0x5040, p->ice_tex[i]=0x5060;
  memcpy(B+0x5080,"wavs/x.wav",11); memcpy(B+0x5090,"hqwavs/x.ogg",13); memcpy(B+0x50a0,"rojos \x11 de \x12, am \x13 de \x14",24); memcpy(B+0x50c0,"ro \x11, am \x12",11); memcpy(B+0x50e0,"\x11 libera a \x12",14); memcpy(B+0x5100,"ContadorTiempo",15); memcpy(B+0x5110,"mp_ContadorTiempo.dll",22);
  for(int i=0;i<3;i++) p->snd_name[i]=0x5080; for(int i=0;i<6;i++) p->snd_file[i]=0x5090; p->msg[M_COUNT]=0x50a0; p->msg[M_ROUNDS]=0x50c0; p->msg[M_RESCUE]=p->msg[M_LAST]=p->msg[M_LASTRED]=p->msg[M_LASTYELLOW]=0; p->clock_name[0]=0x5100; p->clock_name[1]=0x5110;
  for(int i=0;i<32;i++) table[i*0x1028+0x11]=i>=4;
  for(int i=0;i<4;i++){ *(int*)(obj[i]+0xa0)=i; *(float*)(obj[i]+0x9c)=40; { static char nm[4][2]; nm[i][0]='0'+i; *(char**)(obj[i]+0x18)=nm[i]; } { static char nk[4][5]={"Ana","Beto","Caro","Dani"}; *(char**)(obj[i]+0x1e4)=nk[i]; *(int*)(obj[i]+0x1e8)=5; } obj[i][0x8f0]=0; *(int*)(obj[i]+0x608)=i/2; stand(i); at(i,i*1000.0f,0,0); *(int*)(table+i*0x1028+4)=i/2; }
  *(void**)(srv+0x30)=table; *(void**)(srv+0x700)=queue; srv[0xa76]=3; *(int*)(srv+0x8e4)=1; *(void**)(mainc+0x1a68)=spa; *(int*)(mainc+0x1a70)=2;
  for(int k=0;k<3;k++) ((float*)(sp[1]+0x2c))[k]=9000+k;
  if(host>=0) table[host*0x1028+0x10]=1; v_me=host>=0?obj[host]:0; v_srv=server?srv:0; gone=-1; nresp=nall=nupd=nmsg=nload=nanim=nrun=nwave=nrem=0; pk=5; third=nplay=played=n3d=k3d=nload3=nfree=nstill=nhit=hitlife=ndead=0; cam[0xf9]=1;
  { static const u8 order[4]={3,1,0,2}; for(int i=0;i<4;i++){ u8*m=cli+0xd30+12*i; m[2]=order[i]; m[10]=order[i]/2; *(short*)(m+12)=50; *(int*)(obj[i]+0x60c)=i; } } }      /* the table: yellow 3, red 1, red 0, yellow 2 */
void _start(void){
  for(int i=0;i<2;i++) { int r; __asm__ volatile("int $0x80":"=a"(r):"a"(125),"b"(i?(u32)K:(u32)B),"c"(i?0x9000:0x7000),"d"(7):"memory"); }
  { u8*f=K+0x1000,*g=f+0x73e0; static const u8 pr[]={0x83,0xec,8,0x53,0x5b,0x83,0xc4,8,0xb8}; memcpy(f,pr,9); *(u32*)(f+9)=(u32)find; f[13]=0xff; f[14]=0xe0; g[0]=0xb8; *(u32*)(g+1)=(u32)getpack; g[5]=0xff; g[6]=0xe0; }
  /* the host is player 0; 0 and 1 (team 0, red) against 2 and 3 (team 1, yellow) */
  setup(0,1); play(1000);
  CHECK(nrun==50&&run_this==(void*)sc,"the game's own Run, every frame");
  CHECK(nresp==0&&nmsg==0&&b28()==60000.0f,"all standing: nothing"); CHECK(nload3==3,"the three sounds loaded");
  CHECK(*(u32**)srv!=table_of&&(*(u32**)srv)[5]==(u32)(B+24)&&(*(u32**)srv)[33]==0x100+33,"the server's table: only SendHit and SendDead are ours");
  /* a shot that does not kill; one that would */
  shot(2,0,60); CHECK(nhit==1&&hitlife==40&&obj[2][0x544],"a wound"); play(300); CHECK(nload==0&&n3d==0,"a wound: no ice");
  at(2,2000,50,30); play(200); shot(2,0,60); CHECK(nhit==2&&hitlife==1&&obj[2][0x544]&&*(float*)(obj[2]+0x1b4)==1.0f,"he would die: 1 of life, to all"); shot(2,0,60); CHECK(nhit==2&&*(float*)(obj[2]+0x1b4)==1.0f,"again in the same frame: nothing more");
  play(120); CHECK(ndead==1&&deadof==2&&deadby==0,"who beat him, to all, once"); CHECK(!obj[2][0x544]&&col[2]==0&&!(hull[2]&1)&&*(float*)(obj[2]+0x1b4)==1.0f,"held: his own code stops, shots do not hit him");
  CHECK(n3d==1&&k3d==70,"the sound of freezing"); CHECK(nload==1&&icevis[10]==1&&owner==0&&*(float*)(iobj[0]+0x294)==50.0f,"his ice"); CHECK(lab[1]==0xffffffff&&lab[2]==0xffffffff&&lab[21]==0xffffffff&&lab[22]==0xff880000&&!lab[3]&&!lab[23],"his name in dark red, the others white");
  CHECK(hull[10]==1,"the ice is solid"); CHECK(col[10]==1,"and stops the shots"); nstill=0; play(400); CHECK(nstill==20,"still as a stone, every frame");
  shot(2,1,50); play(100); CHECK(nhit==2&&ndead==1&&!obj[2][0x544],"shot in the ice: nothing"); play(30000); CHECK(nresp==0&&!obj[2][0x544]&&ndead==1,"he stays"); CHECK(nanim>=20&&nanim<60,"his pose");
  CHECK(lastline[0]=='r'&&lastline[6]=='0'&&lastline[11]=='2'&&lastline[17]=='1'&&lastline[22]=='2',"how it goes: rojos 0 de 2, am 1 de 2");
  /* his mate frees him */
  at(3,2100,50,30); play(2900); CHECK(icevis[11]==1&&icevis[10]==0&&hull[11]==1&&!(hull[10]&1),"half way: cracked, solid too"); CHECK(col[11]==1&&col[10]==0,"the shots too"); play(2400); CHECK(nresp==1&&resp[0]==2&&rtype==4&&rpos[0]==2000.0f,"5 s: back where he was"); play(120);
  CHECK(obj[2][0x544]&&*(float*)(obj[2]+0x1b4)==100.0f&&n3d==2&&k3d==71&&icevis[11]==0&&!(hull[11]&1),"free: all his life, the ice breaks and is gone"); CHECK(pts(3)==0&&pts(1)==0&&pts(2)==0&&*(int*)(srv+0xb4c)==1&&*(int*)(srv+0xb74)==1,"no points for the players"); CHECK(lab[22]==0xffffffff,"his name white again"); 
  shot(2,0,10); CHECK(hitlife==90&&obj[2][0x544],"he fights again");
  /* not solid while this PC's player is in it */
  at(3,9000,50,0); at(2,60,50,0); at(0,0,50,0); play(200); shot(2,0,200); play(200); CHECK(!(hull[11]&1)&&!(hull[10]&1),"next to him: not solid yet"); CHECK(!col[10]&&!col[11],"nor for his shots"); at(0,-60,50,0); play(200); CHECK(hull[10]==1,"he steps back: solid"); at(0,0,50,0); play(200); CHECK(hull[10]==1,"and stays solid");
  at(0,0,400,0); play(200); CHECK(!(hull[10]&1),"on another floor: not in the way"); CHECK(col[10]==1,"but the shots stop there"); at(0,-300,50,0); play(200); CHECK(hull[10]==1,"back: solid");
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
  setup(0,1); table_of[2]=0x555; play(300); CHECK(*(u32**)srv==table_of,"an unknown server: left alone"); setup(0,1); p->no_death=0; play(300); shot(2,0,500); play(300); CHECK(ndead==1&&nteam==0&&!obj[2][0x544]&&*(float*)(obj[2]+0x1b4)==0.0f&&nload==1&&hull[10]==1,"he dies, in his solid ice"); play(61000); CHECK(nresp==1,"and comes back");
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
  puts_(fails?"FAILED":"all ok"); __asm__ volatile("int $0x80"::"a"(1),"b"(fails)); for(;;); }
