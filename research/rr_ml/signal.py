"""Lọc nhân quả, cùng thứ tự tính với RX. Không nội suy bằng mẫu tương lai."""
import numpy as np
SC=[8,16,24,40,48,54]
SOS=np.array([[.9911535951,-1.9823071902,.9911535951,-1.9822289298,.9823854506],
 [.000002820031225,.000005640062450,.000002820031225,-1.8492407587,.8558145719],
 [1,2,1,-1.9307793754,.9376430478]],dtype=np.float32)
FEATURE_NAMES=[f'csi_{c}_{s}' for c in SC for s in ['spectrum_bpm','acf_bpm','acf','peak_noise']]
FEATURE_NAMES+=['csi_coverage','longest_empty_s','valid_channels','spectrum_sd','acc_norm_sd','acc_diff']
FEATURE_NAMES+=[f'csi_{c}_valid' for c in SC]

def make_grid(ts_ms,csi,acc,seconds=60):
    ts=np.asarray(ts_ms,float)
    if not np.all(np.isfinite(ts)) or np.any(np.diff(ts)<0): raise ValueError('BAD_TIMESTAMP')
    ids=np.floor((ts-ts[0])/20+1e-9).astype(int);n=int(seconds*50)
    a=np.zeros((n,9),np.float32);flags=np.zeros(n,np.uint8)
    for values,sl,bit,scale in [(csi,slice(0,6),1,64),(acc,slice(6,9),2,1000)]:
        values=np.asarray(values,float);valid=(ids>=0)&(ids<n)&np.all(np.isfinite(values),axis=1)
        if bit==1: valid&=np.all((values>=0)&(values<=181.1),axis=1)
        else: valid&=np.all(np.abs(values)<4,axis=1)
        count=np.bincount(ids[valid],minlength=n);sums=np.zeros((n,values.shape[1]))
        np.add.at(sums,ids[valid],values[valid]);mask=count>0;mean=sums[mask]/count[mask,None]*scale
        a[mask,sl]=np.sign(mean)*np.floor(np.abs(mean)+.5)/scale;flags[mask]|=bit
    return a,flags

def preprocess(a,flags):
    out=[];med=np.zeros((3,6),np.float32);states=np.zeros((3,4,6),np.float32)
    last=np.zeros(6,np.float32);baseline=last.copy();have=False;lastslot=-9999;warm=0;mh=mc=0
    prev=None;b=np.zeros(6,np.float32);ns=nq=ds=np.float32(0);nc=ac=dc=0;usable=True
    for i in range(len(a)):
        measured=bool(flags[i]&1)
        if measured and (not have or i-lastslot>7):
            states[:]=0;med[:]=0;mh=mc=0;baseline=a[i,:6].copy();last=baseline.copy();warm=i+100
        if measured: lastslot=i;last=a[i,:6];have=True;nc+=1
        can=have and i-lastslot<=7
        if not can or i<warm: usable=False
        if can:
            med[mh]=last;mh=(mh+1)%3;mc=min(3,mc+1)
            m=np.median(med,axis=0) if mc==3 else last;y=m-baseline
            for k,c in enumerate(SOS):
                x1,x2,y1,y2=states[k];v=c[0]*y+c[1]*x1+c[2]*x2-c[3]*y1-c[4]*y2
                states[k,1]=x1.copy();states[k,0]=y;states[k,3]=y1.copy();states[k,2]=v;y=v
            b+=y/np.float32(5)
        if flags[i]&2:
            xyz=a[i,6:];sq=np.sum(xyz*xyz,dtype=np.float32);ns+=np.sqrt(sq);nq+=sq;ac+=1
            if prev is not None: ds+=np.sum(np.abs(xyz-prev),dtype=np.float32)/np.float32(3);dc+=1
            prev=xyz
        else: prev=None
        if i%5==4:
            out.append((i+1,b.copy(),float(ns),float(nq),float(ds),nc,ac,dc,usable))
            b[:]=0;ns=nq=ds=np.float32(0);nc=ac=dc=0;usable=True
    return out

def channel_features(series):
    x=np.asarray(series,np.float32).copy();n=len(x);mean=np.float32(0)
    for v in x: mean+=v
    x-=mean/np.float32(n)
    if float(np.mean(x*x))<.0025: return np.zeros(4,np.float32),False
    hann=(.5-.5*np.cos(2*np.pi*np.arange(n)/(n-1))).astype(np.float32)
    coef=(2*np.cos(2*np.pi*((6+.25*np.arange(137))/60)/10)).astype(np.float32)
    aa=np.zeros(137,np.float32);bb=aa.copy()
    for v in x*hann: tmp=v+coef*aa-bb;bb=aa;aa=tmp
    power=np.maximum(0,aa*aa+bb*bb-coef*aa*bb);best=int(np.argmax(power))
    noise=float(np.mean(power[np.abs(np.arange(137)-best)>8],dtype=np.float64));ratio=float(power[best])/max(1e-9,noise)
    xd=x.astype(np.float64);acf=np.zeros(102)
    for lag in range(14,102):
        aa=xd[lag:];bb=xd[:-lag];acf[lag]=np.dot(aa,bb)/np.sqrt(max(1e-12,np.dot(aa,aa)*np.dot(bb,bb)))
    peaks=[i for i in range(15,101) if acf[i]>=acf[i-1] and acf[i]>=acf[i+1]]
    lag=max(peaks or list(range(15,101)),key=lambda i:acf[i]);den=acf[lag-1]-2*acf[lag]+acf[lag+1]
    sub=np.clip(.5*(acf[lag-1]-acf[lag+1])/den,-.5,.5) if abs(den)>1e-6 else 0
    return np.array([6+.25*best,600/(lag+sub),acf[lag],ratio],np.float32),True

def features(points,target_seconds=60):
    start=max(0,(target_seconds-60)*50);end=target_seconds*50;p=[p for p in points if start<p[0]<=end]
    if len(p)!=600: return None,'CHUA_DU_60_GIAY'
    csi=sum(r[5] for r in p);acc=sum(r[6] for r in p);nonempty=sum(r[5]>0 for r in p)
    if csi<2250 or nonempty<570: return None,'THIEU_MAU_CSI'
    use=[r for r in p if r[0]>100]
    if any(not r[8] for r in use): return None,'KHOANG_CSI_QUA_150_MS_HOAC_DANG_PHUC_HOI'
    if acc<2400: return None,'THIEU_GIA_TOC_KIEM_TRA_CHUYEN_DONG'
    def motion(q):
        an=sum(r[6] for r in q);dn=sum(r[7] for r in q);ns=sum(r[2] for r in q);sq=sum(r[3] for r in q);ds=sum(r[4] for r in q)
        return np.sqrt(max(0,sq/max(1,an)-(ns/max(1,an))**2)),ds/max(1,dn)
    sd,diff=motion(p)
    if sd>.06 or diff>.035: return None,'NHIEU_CHUYEN_DONG'
    for i in range(0,600,10):
        q=p[i:i+10]
        if sum(r[6] for r in q)>=40:
            sd1,d1=motion(q)
            if sd1>.06 or d1>.035: return None,'NHIEU_CHUYEN_DONG'
    f=np.zeros(36,np.float32);rates=[]
    for c in range(6):
        v,ok=channel_features([r[1][c] for r in use]);f[c*4:c*4+4]=v;f[30+c]=ok
        if ok: rates.append(v[0])
    if len(rates)<3: return None,'IT_KENH_CO_BIEN_THIEN'
    run=longest=0
    for r in p: run=run+1 if r[5]==0 else 0;longest=max(run,longest)
    f[24:30]=[csi/3000,longest*.1,len(rates),np.std(rates),sd,diff]
    if not np.all(np.isfinite(f)): return None,'DAC_TRUNG_KHONG_HOP_LE'
    return f,'OK'
