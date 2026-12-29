// place in.txt seed iters > out : simulated annealing of rectangles with pads
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#define MP 600
#define ME 6000
typedef struct{double x0,y0,x1,y1; int fixed,np,rot,tw; double x,y; double px[64],py[64]; double X0,Y0,X1,Y1,wt;}P;
static P p[MP]; static int n,ne; static double W,H,G;
static struct{int a,pa,b,pb;double w;}e[ME]; static int inc[MP][400],ni[MP];
static unsigned long long s; static double rnd(){s^=s<<13;s^=s>>7;s^=s<<17;return (s>>11)*(1.0/9007199254740992.0);}
static void rot(int r,double x,double y,double*u,double*v){switch(r&3){case 0:*u=x;*v=y;break;case 1:*u=y;*v=-x;break;case 2:*u=-x;*v=-y;break;default:*u=-y;*v=x;}}
static void box(P*q){double a,b,c,d;rot(q->rot,q->x0,q->y0,&a,&b);rot(q->rot,q->x1,q->y1,&c,&d);q->X0=q->x+fmin(a,c);q->X1=q->x+fmax(a,c);q->Y0=q->y+fmin(b,d);q->Y1=q->y+fmax(b,d);}
static double PEN;
static double ov(int i){P*q=p+i;double t=0;for(int j=0;j<n;j++){P*r=p+j;double ox=fmin(q->X1,r->X1)-fmax(q->X0,r->X0);if(ox<=1e-6||j==i)continue;double oy=fmin(q->Y1,r->Y1)-fmax(q->Y0,r->Y0);if(oy<=1e-6)continue;t+=ox*oy+.5*fmin(ox,oy)+.02;}
 if(!q->fixed){double m=G;double z=fmax(0,m-q->X0)+fmax(0,q->X1-W+m)+fmax(0,m-q->Y0)+fmax(0,q->Y1-H+m);t+=30*z;}return t;}
static double el(int k){P*a=p+e[k].a,*b=p+e[k].b;double u,v,x,y;rot(a->rot,a->px[e[k].pa],a->py[e[k].pa],&u,&v);rot(b->rot,b->px[e[k].pb],b->py[e[k].pb],&x,&y);double dx=fabs(a->x+u-b->x-x),dy=fabs(a->y+v-b->y-y);return e[k].w*(sqrt(dx*dx+dy*dy)*.5+(dx+dy)*.5);}
static double wl(int i){double t=0;for(int k=0;k<ni[i];k++)t+=el(inc[i][k]);return t;}
static double tot(double*o){double w=0,v=0;for(int k=0;k<ne;k++)w+=el(k);for(int i=0;i<n;i++)v+=ov(i);*o=v;return w;}
int main(int c,char**v){FILE*f=fopen(v[1],"r");s=88172645463325252ULL+atoi(v[2])*7919;for(int i=0;i<20;i++)rnd();double it=atof(v[3]);int ini=c>4;
 if(fscanf(f,"%lf %lf %lf %d %d",&W,&H,&G,&n,&ne)!=5)return 1;
 for(int i=0;i<n;i++){P*q=p+i;if(fscanf(f,"%lf %lf %lf %lf %d %lf %lf %d %d",&q->x0,&q->y0,&q->x1,&q->y1,&q->fixed,&q->x,&q->y,&q->rot,&q->np)!=9)return 2;for(int j=0;j<q->np;j++)if(fscanf(f,"%lf %lf",q->px+j,q->py+j)!=2)return 3;
  if(!q->fixed&&!ini){q->x=W*(.2+.6*rnd());q->y=H*(.2+.6*rnd());q->rot=rnd()*4;}box(q);}
 for(int k=0;k<ne;k++){if(fscanf(f,"%d %d %d %d %lf",&e[k].a,&e[k].pa,&e[k].b,&e[k].pb,&e[k].w)!=5)return 4;inc[e[k].a][ni[e[k].a]++]=k;if(e[k].b!=e[k].a)inc[e[k].b][ni[e[k].b]++]=k;}
 int mv[MP],m=0;for(int i=0;i<n;i++)if(!p[i].fixed)mv[m++]=i;
 double T0=ini?3:40,T1=.02;
 for(double z=0;z<it;z++){double fr=z/it,T=T0*pow(T1/T0,fr);PEN=(ini?20:.5)*pow(ini?20:400,fr<.85?fr/.85:1);if(fr>.85)T=T0*pow(T1/T0,.85)*(1-(fr-.85)/.15)+1e-9;
  int i=mv[(int)(rnd()*m)];P*q=p+i;P o=*q;double R=rnd();
  if(R<.12){int j=mv[(int)(rnd()*m)];if(j==i)continue;P*r=p+j;P o2=*r;double a=wl(i)+wl(j)+PEN*(ov(i)+ov(j));double tx=q->x,ty=q->y;q->x=r->x;q->y=r->y;r->x=tx;r->y=ty;if(rnd()<.5){int t=q->rot;q->rot=r->rot;r->rot=t;}box(q);box(r);double b=wl(i)+wl(j)+PEN*(ov(i)+ov(j));if(b>a&&rnd()>=exp((a-b)/T)){*q=o;*r=o2;}continue;}
  double a=wl(i)+PEN*ov(i);
  if(R<.27)q->rot=(q->rot+1+(int)(rnd()*3))&3;
  else if(R<.40&&ni[i]){int k=inc[i][(int)(rnd()*ni[i])];int side=e[k].a==i;P*r=p+(side?e[k].b:e[k].a);double u,w,x,y;rot(r->rot,r->px[side?e[k].pb:e[k].pa],r->py[side?e[k].pb:e[k].pa],&u,&w);q->rot=rnd()*4;rot(q->rot,q->px[side?e[k].pa:e[k].pb],q->py[side?e[k].pa:e[k].pb],&x,&y);q->x=r->x+u-x+(rnd()-.5)*8;q->y=r->y+w-y+(rnd()-.5)*8;}
  else{double S=fmax(.25,(ini?6:fmax(W,H)*.6)*pow(1-fr,2));q->x+=(rnd()-.5)*2*S;q->y+=(rnd()-.5)*2*S;}
  q->x=round(q->x*8)/8;q->y=round(q->y*8)/8;box(q);
  double b=wl(i)+PEN*ov(i);if(b>a&&rnd()>=exp((a-b)/T))*q=o;}
 double o,w=tot(&o);printf("%f %f\n",w,o);for(int i=0;i<n;i++)printf("%f %f %d\n",p[i].x,p[i].y,p[i].rot&3);fprintf(stderr,"seed %s wire %.0f overlap %.3f\n",v[2],w,o);}
