"""Phân tích mô tả CSI 10 Hz và BPM; không tính HRV hoặc chẩn đoán bệnh."""
import math
import numpy as np
from scipy import signal

def statistics(values):
    a=np.asarray([x for x in values if x is not None and math.isfinite(x)],float)
    if not len(a): return dict(n=0,mean_bpm=None,median_bpm=None,min_bpm=None,max_bpm=None,sd_bpm=None)
    return dict(n=len(a),mean_bpm=float(a.mean()),median_bpm=float(np.median(a)),
        min_bpm=float(a.min()),max_bpm=float(a.max()),sd_bpm=float(a.std(ddof=1)) if len(a)>1 else None)

def trend(points):
    if len(points)<3 or points[-1][0]-points[0][0]<10000:
        return dict(state='CHUA_DANH_GIA',slope_bpm_per_min=None,change_bpm=None)
    t=np.asarray([x[0] for x in points],float)/60000
    y=np.asarray([x[1] for x in points],float)
    first=np.median(y[:max(1,len(y)//3)]); last=np.median(y[-max(1,len(y)//3):])
    delta=float(last-first)
    return dict(state='TANG' if delta>1 else 'GIAM' if delta< -1 else 'IT_THAY_DOI',
        slope_bpm_per_min=float(np.polyfit(t-t[0],y,1)[0]),change_bpm=delta,
        method='DESCRIPTIVE_MEDIAN_THIRDS_THRESHOLD_1BPM_UNVALIDATED')

def wave_analysis(rows,dt_ms,cfg):
    """Không nội suy qua mất mẫu; phân tích các đoạn liên tục riêng biệt."""
    out=dict(status='KHONG_DU_DU_LIEU',candidate_count=0,median_period_s=None,period_sd_s=None,
        period_cv=None,peak_source_ms=[],trough_source_ms=[],candidate_periods_s=[],
        regularity_state='CHUA_DANH_GIA',spectral_rr_bpm=None,acf_rr_bpm=None,
        motion_index_g=None,motion_state='CHUA_DANH_GIA',mean_acc_magnitude_g=None,
        phase_meaning='CSI_RISING_FALLING_NOT_CONFIRMED_INHALE_EXHALE')
    acc=np.array([[r['ax'],r['ay'],r['az']] for r in rows if r['acc_valid']],float)
    if len(acc)>1:
        motion=float(np.linalg.norm(np.std(acc,axis=0)))
        out.update(motion_index_g=motion,mean_acc_magnitude_g=float(np.linalg.norm(acc,axis=1).mean()),
            motion_state='BIEN_THIEN_CAO' if motion>.03 else 'BIEN_THIEN_THAP',
            motion_method='SD_VECTOR_THRESHOLD_0.03G_RESEARCH_ONLY')
    if not rows or not dt_ms: return out
    fs=1000/dt_ms
    segments=[]; current=[]
    for r in rows:
        if not r['valid']:
            if current: segments.append(current)
            current=[]; continue
        if current and r['unwrapped_ms']-current[-1]['unwrapped_ms']>1.5*dt_ms:
            segments.append(current); current=[]
        current.append(r)
    if current: segments.append(current)
    segments=[s for s in segments if len(s)>=max(20,int(fs*10))]
    if not segments: return out
    periods=[]; peaks_all=[]; troughs_all=[]
    longest=max(segments,key=len)
    for seg in segments:
        x=signal.detrend(np.array([r['csi'] for r in seg]))
        sd=float(np.std(x))
        if sd<1e-8: continue
        # Sóng RX đã lọc; ở đây chỉ bỏ xu hướng, không bandpass thêm để tạo sóng đẹp.
        peaks,_=signal.find_peaks(x,distance=max(1,int(fs*1.05)),prominence=.4*sd)
        troughs,_=signal.find_peaks(-x,distance=max(1,int(fs*1.05)),prominence=.4*sd)
        peaks_all += [seg[i]['source_ms'] for i in peaks]
        troughs_all += [seg[i]['source_ms'] for i in troughs]
        for a,b in zip(peaks[:-1],peaks[1:]):
            period=(seg[b]['unwrapped_ms']-seg[a]['unwrapped_ms'])/1000
            if 1.5<=period<=10: periods.append(period)
    out.update(candidate_count=len(periods),peak_source_ms=peaks_all,trough_source_ms=troughs_all,
        candidate_periods_s=periods)
    span=(rows[-1]['unwrapped_ms']-rows[0]['unwrapped_ms'])/1000
    coverage=sum(r['valid'] for r in rows)/max(1,round(span*fs)+1)
    if periods:
        a=np.array(periods); sd=float(a.std(ddof=1)) if len(a)>1 else None
        out.update(median_period_s=float(np.median(a)),period_sd_s=sd,
            period_cv=sd/float(a.mean()) if sd is not None else None)
    if span>=cfg['minimum_cycle_span_s'] and len(periods)>=cfg['minimum_cycles'] and coverage>=.8:
        out['status']='CSI_CANDIDATE_UNVALIDATED'
        out['regularity_state']='NGHI_KHONG_DEU' if out['period_cv']>cfg['research_cycle_cv_threshold'] else 'CHUA_THAY_BIEN_THIEN_LON'
    x=signal.detrend(np.array([r['csi'] for r in longest]))
    if np.std(x)>1e-8:
        f,p=signal.periodogram(x,fs=fs,window='hann')
        use=(f>=.1)&(f<=2/3)
        if use.any(): out['spectral_rr_bpm']=float(f[use][np.argmax(p[use])]*60)
        ac=signal.correlate(x,x,mode='full',method='fft')[len(x)-1:]
        lo,hi=round(fs*1.5),min(len(ac)-1,round(fs*10))
        loc,_=signal.find_peaks(ac[lo:hi+1])
        if len(loc):
            lag=lo+int(loc[np.argmax(ac[lo+loc])]);out['acf_rr_bpm']=60*fs/lag
    return out
