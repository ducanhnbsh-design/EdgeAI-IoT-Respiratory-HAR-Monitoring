"""Adapter hai khung edgeRR: schema 5 và MQTT 2.0 của ESP3 đã cung cấp."""
import json
import math
from datetime import datetime, timezone

POSES = {'LYING':'NAM','SITTING':'NGOI','STANDING':'DUNG','WALKING':'DI_BO'}

def number(v):
    if isinstance(v, bool) or v is None: return None
    try: f = float(v)
    except (TypeError, ValueError): return None
    return f if math.isfinite(f) else None

def utc(ms):
    return datetime.fromtimestamp(ms/1000, timezone.utc).isoformat(timespec='milliseconds')

def clean(v):
    if isinstance(v, dict): return {str(k):clean(x) for k,x in v.items()}
    if isinstance(v, (list,tuple)): return [clean(x) for x in v]
    if isinstance(v, float) and not math.isfinite(v): return None
    return v

def dumps(v): return json.dumps(clean(v),ensure_ascii=False,allow_nan=False,separators=(',',':'))

def decode(raw):
    def bad(value): raise ValueError('JSON không chuẩn: '+value)
    obj = json.loads(raw,parse_constant=bad)
    if not isinstance(obj,dict): raise ValueError('Payload phải là object JSON')
    return obj

def result(p):
    r=p.get('respiration') or {}; d=p.get('device') or {}; q=p.get('signal_quality') or {}
    a=p.get('alarm') or {}; t=p.get('timing') or {}; m=p.get('measurement') or {}
    if not all(isinstance(x,dict) for x in (r,d,q,a,t,m)): raise ValueError('Sai kiểu block result')
    rr=number(r.get('rr_bpm',p.get('RR_EST')))
    raw=number(r.get('raw_bpm',p.get('RR_RAW')))
    pose=str(d.get('state',p.get('action','CHUA_RO'))).upper()
    pose=POSES.get(pose,pose)
    valid=r.get('valid',p.get('rr_valid',False)) is True and rr is not None and rr>0
    held=r.get('held',p.get('held',False)) is True
    age=number(t.get('result_age_ms',p.get('result_age_ms')))
    return dict(rr=rr,raw=raw,pose=pose,valid=valid,held=held,result_age_ms=age,
        pose_age_s=number(d.get('state_age_s',p.get('pose_age_s'))),
        profile_age_s=number(d.get('profile_age_s',p.get('profile_age_s'))),
        window_mixed=d.get('window_mixed',p.get('window_mixed')),
        filter_good_s=number(q.get('filter_good_s',p.get('filter_good_s'))),
        max_gap_ms=number(q.get('max_gap_ms',p.get('max_gap_ms'))),
        signal_good=q.get('signal_good',p.get('signal_good')),
        csi_pct=number(q.get('csi_pct',p.get('CSI_pct'))),
        acc_pct=number(q.get('acc_pct',p.get('ACC_pct'))),
        fresh_result=m.get('fresh_result',True) is True,
        alarm=dict(alarm_type=a.get('type',p.get('alarm_type')),
            alarm_active=a.get('active',p.get('alarm_active')),
            buzzer_on=a.get('buzzer_on',p.get('buzzer_on')),
            fall_event_session=a.get('fall_event_session',p.get('fall_event_session')),
            fall_event_seq=a.get('fall_event_seq',p.get('fall_event_seq'))))

def wave(p):
    c=p.get('csi') or {}; im=p.get('imu') or {}
    if not isinstance(c,dict) or not isinstance(im,dict): raise ValueError('Sai block wave')
    n=int(p.get('n',0)); dt=number(p.get('dt_ms'))
    if not 1<=n<=1000 or dt is None or not 1<=dt<=1000: raise ValueError('Sai n/dt_ms')
    t0=number(p.get('t0_ms')); end=number(p.get('source_ms'))
    if t0 is None:
        if end is None: raise ValueError('Wave thiếu thời gian nguồn')
        t0=end-(n-1)*dt
    arrays=[p.get(k,im.get(k)) for k in ('ax','ay','az')]+[p.get('csi_filtered',c.get('filtered'))]
    if any(not isinstance(x,list) or len(x)!=n for x in arrays): raise ValueError('Wave sai độ dài mảng')
    flags=p.get('flags'); counts=p.get('csi_count')
    for x in (flags,counts,p.get('acc_count')):
        if x is not None and (not isinstance(x,list) or len(x)!=n): raise ValueError('Wave sai flags/count')
    cs=number(p.get('csi_scale',c.get('scale'))); ac=number(p.get('acc_scale_g',im.get('scale_g')))
    if cs is None or ac is None or cs<=0 or ac<=0: raise ValueError('Thiếu/sai scale wave')
    rows=[]
    for i in range(n):
        vals=[number(x[i]) for x in arrays]
        vals=[None if v==-32768 else v for v in vals]
        flag=int(flags[i]) if flags is not None else None
        count=number(counts[i]) if counts is not None else None
        csi_ok=vals[3] is not None and (flag is None or bool(flag&1)) and (count is None or count>0)
        acc_ok=all(v is not None for v in vals[:3]) and (flag is None or bool(flag&2))
        # Bit HELD báo có giữ mẫu ở 50 Hz; không đồng nghĩa cả bin 10 Hz là giả.
        # Theo firmware, chu kỳ dùng CSI_VALID và csi_count > 0.
        if flag is not None and flag&8: csi_ok=acc_ok=False
        rows.append(dict(source_ms=(t0+i*dt)%(2**32),
            ax=vals[0]*ac if acc_ok else None,ay=vals[1]*ac if acc_ok else None,
            az=vals[2]*ac if acc_ok else None,csi=vals[3]*cs if csi_ok else None,
            valid=csi_ok,acc_valid=acc_ok,flags=flag,csi_count=count))
    return rows,dict(dt_ms=dt,channel=p.get('channel',c.get('channel')),
        rssi_dbm=p.get('rssi_dbm',c.get('rssi_dbm')),quantity=c.get('quantity','FILTERED_RELATIVE_AMPLITUDE'))

def spectrum(p):
    if p.get('valid') is not True:
        return dict(valid=False,reason=p.get('reason','RX_SPECTRUM_INVALID'),frequency_bpm=[],power=[],phase_rad=[])
    power=p.get('power'); phase=p.get('phase',[]); n=int(p.get('n',0))
    if not isinstance(power,list) or len(power)!=n or not 1<=n<=4096: raise ValueError('Sai phổ')
    if phase and (not isinstance(phase,list) or len(phase)!=n): raise ValueError('Sai pha')
    f0=number(p.get('f0_bpm')); df=number(p.get('df_bpm')); scale=number(p.get('power_scale_db'))
    ps=number(p.get('phase_scale_rad'))
    if f0 is None or df is None or df<=0 or scale is None: raise ValueError('Thiếu trục/scale phổ')
    powvals=[number(x) for x in power]
    powvals=[x*scale if x is not None and x!=-32768 else None for x in powvals]
    ph=[number(x) for x in phase]
    ph=[x*ps if x is not None and x!=-32768 and ps is not None else None for x in ph]
    freq=[f0+i*df for i in range(n)]
    available=[i for i,x in enumerate(powvals) if x is not None]
    top=max((powvals[i] for i in available),default=None)
    tops=[freq[i] for i in available if powvals[i]==top]
    peak=number(p.get('peak_bpm'))
    if peak is None and tops:peak=(min(tops)+max(tops))/2
    return dict(valid=bool(available),frequency_bpm=freq,power=powvals,phase_rad=ph,
        power_unit=p.get('power_unit','dB_relative_to_peak'),phase_reference=p.get('phase_reference'),
        peak_bpm=peak,peak_plateau_bpm=[min(tops),max(tops)] if tops else [],window_start_source_ms=p.get('window_start_ms'),
        window_end_source_ms=p.get('source_ms'),channel=p.get('channel'),
        filter_bad_bins=p.get('filter_bad_bins'),power_reference=p.get('power_reference'))
