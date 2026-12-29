"""Control loops of the module supplies: small-signal margins and a cycle-by-cycle load step.

Simplified models, checked against each other, not vendor models. Vin close to Vout is not covered.
Needs numpy. Build first: gcc -O2 -o converter converter.c -lm
"""
import numpy as np,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
def par(*z): return 1/sum(1/x for x in z)
def ss(Vin,Vo,L,Rs,G,fs,Se,K,gm,Rc,Cc,Cp,C1,C2,E2,I,Cl=0,dcr=.01):
    f=np.logspace(1,np.log10(fs/2),6000);s=2j*np.pi*f;Ts=1/fs;R=Vo/I;C1+=Cl
    Z=par(R,1/(s*C1)) if C2==0 else par(R,1/(s*C1),E2+1/(s*C2))
    Ri=Rs*G;b=Vin<Vo;r=dcr+Rs
    if b:
        D=1-Vin/Vo;d=1-D;IL=I/d;ZL=s*L+r
        # d->iL, d->vo : vL=Vin-(1-D)vo ; ic=(1-D)iL-d*IL
        den=ZL+d*d*Z;Gid=(Vo+d*Z*IL)/den;Gvd=Z*(d*Gid-IL);kr=d*d*Ts*Ri/(2*L);Sn=Vin/L*Ri
    else:
        D=Vo/Vin;Gid=Vin/(s*L+r+Z);Gvd=Gid*Z;kr=Ts*Ri/(2*L);Sn=(Vin-Vo)/L*Ri
    wn=np.pi*fs;He=1-s*np.pi/2/wn+s*s/wn**2;Fm=1/((Sn+Se)*Ts)
    Gvc=Fm*Gvd/(1+Fm*Gid*Ri*He-kr*Fm*Gvd)
    T=Gvc*gm/K*par(Rc+1/(s*Cc),1/(s*Cp),64e6)
    m=np.abs(T);ph=np.unwrap(np.angle(T))*180/np.pi
    while ph[0]>0:ph-=360
    x=np.where((m[:-1]>1)&(m[1:]<=1))[0]
    if not len(x):return 0,0,0
    pc=np.where((ph[:-1]>-180)&(ph[1:]<=-180))[0];gmr=-20*np.log10(m[pc[0]]) if len(pc) else 99
    return f[x[-1]],min(180+ph[i] for i in x),gmr
def run(n,Vin,Vo,L,Rs,G,fs,Se,K,gm,Rc,Cc,Cp,C1,C2,E2,I0,I1,Ilim,Iea,Cl=0,hold=3e-3):
    q=ss(Vin,Vo,L,Rs,G,fs,Se,K,gm,Rc,Cc,Cp,C1,C2,E2,I1,Cl)
    o=subprocess.run(["./converter"]+[repr(float(z)) for z in (Vin,Vo,L,Rs,G,fs,Se,K,gm,Rc,Cc,Cp,C1,C2,E2 or 1,I0,I1,Ilim,Iea,Cl,3e-3,hold,.01,0)],capture_output=True,text=True).stdout.strip()
    return "%-34s Vin%5.1f fc %5.1fk PM %4.0f GM %3.0fdB | %s"%(n,Vin,q[0]/1e3,q[1],q[2],o)
J=[]
def lm(n,Vin,Vo,Rs,K,Rc,Cc,Cp,C1,I0,I1,Cl=0): J.append((n,Vin,Vo,10e-6,Rs,10,400e3,.24*400e3,K,1.2e-3,Rc,Cc,Cp,C1,0,0,I0,I1,.056/Rs,200e-6,Cl))
def adj(n,Vin,Vo,Rc,Cc,Cp,E,I0,I1,Cl=0,C2=220e-6): J.append((n,Vin,Vo,10e-6,4e-3,10,400e3,Vo*4e-3*10/10e-6,Vo,600e-6,Rc,Cc,Cp,(5*4.7*(.95 if Vo<13 else .85)+10*(.9 if Vo<13 else .7))*1e-6,C2,E,I0,I1,12.5,65e-6,Cl))
if __name__=="__main__":
    for V in (9,15,24,54):
        lm("lowvolt 5V",V,5,6e-3,6.23,5760,6.8e-9,85e-12,82e-6,.3,2.9)
        for Vo,C,I in ((5,75e-6,5),(9,60e-6,3),(15,30e-6,3),(20,20e-6,3)):
            for Cl in (0,470e-6):
                if V>Vo+3: lm("usbc %gV +%gu"%(Vo,Cl*1e6),V,Vo,8e-3,26.6,12e3,4.7e-9,48e-12,C,.1*I,I,Cl)
    for Vo,I in ((3.3,5),(5,5),(9,5),(12,5),(18,3.3),(24,2.5)):
        for V in (7.5,16,54):
            for Cl in (0,1e-3):
                if abs(V-Vo)>1.6: adj("adjustable %gV +%gu"%(Vo,Cl*1e6),V,Vo,8200,68e-9,1e-9,.02,.3,I,Cl)
    with ThreadPoolExecutor(8) as e:
        for r in e.map(lambda z:run(*z),J): print(r)
