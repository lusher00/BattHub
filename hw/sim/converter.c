// cycle-by-cycle peak-current-mode converter, load step. Buck when vin>vo, boost otherwise
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
int main(int c,char**a){double p[24];for(int i=0;i<24;i++)p[i]=atof(a[i+1]);
double Vin=p[0],Vo=p[1],L=p[2],Rs=p[3],G=p[4],fs=p[5],Se=p[6],K=p[7],gm=p[8],Rc=p[9],Cc=p[10],Cp=p[11],C1=p[12],C2=p[13],E2=p[14],I0=p[15],I1=p[16],Ilim=p[17],Iea=p[18],Cl=p[19],Tset=p[20],Thold=p[21],R=p[22]+Rs;int dump=p[23];
double Ts=1/fs,dt=Ts/400,Vr=Vo/K,v1=Vo,v2=Vo,boost=Vin<Vo;double iL=boost?I0*Vo/Vin:I0;
double D=boost?1-Vin/Vo:Vo/Vin;double vp=G*Rs*iL+Se*D*Ts,vc=vp;double t=0,T=Tset+2*Thold;double lo=1e9,hi=-1e9,se=0,rec=0,rec2=0;double last=0,ipk=0;double rl=1e9,rh=-1e9;
int on=1;double tc=0;C1+=Cl;
while(t<T){tc=0;on=1;double ip=0;
 for(int k=0;k<400;k++){double IL=(t<Tset||t>=Tset+Thold)?I0:I1;
  if(on&&k>12&&(G*Rs*iL+Se*tc>vp||iL>Ilim))on=0; if(on&&k>=396)on=0;
  double id,vl;if(boost){vl=on?Vin:Vin-v1;id=on?0:iL;}else{vl=(on?Vin:0)-v1;id=iL;}
  iL+=(vl-R*iL)/L*dt;if(iL>ip)ip=iL;
  double i2=C2>0?(v1-v2)/E2:0;v2+=C2>0?i2/C2*dt:0;v1+=(id-i2-IL)/C1*dt;
  double ie=gm*(Vr-v1/K);if(ie>Iea)ie=Iea;if(ie<-Iea)ie=-Iea;double ir=(vp-vc)/Rc;vc+=ir/Cc*dt;vp+=(ie-ir)/Cp*dt;
  double top=G*Rs*Ilim*1.6+Se*Ts;if(vp>top)vp=top;if(vp<-0.2)vp=-0.2;
  t+=dt;tc+=dt;
  if(t>Tset-20*Ts&&t<Tset){if(v1<rl)rl=v1;if(v1>rh)rh=v1;}
  if(t>=Tset){if(v1<lo)lo=v1;if(v1>hi)hi=v1;if(t<Tset+Thold){if(fabs(v1-Vo)>.02*Vo)rec=t-Tset;}else if(fabs(v1-Vo)>.02*Vo)rec2=t-Tset-Thold;}}
 if(t>Tset&&ip>ipk)ipk=ip;
 if(dump)printf("%g %g %g\n",t,v1,iL);}
printf("dip %.2fV over %.2fV ripple %.0fmV settle(2%%) %.0f/%.0fus ipk %.1fA\n",Vo-lo,hi-Vo,(rh-rl)*1e3,rec*1e6,rec2*1e6,ipk);}
