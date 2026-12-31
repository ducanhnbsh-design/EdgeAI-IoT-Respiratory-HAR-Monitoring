"""Trạng thái một người dùng: không ghép phiên, không coi gói lặp là phép đo mới."""
import copy
import hashlib
import math
import threading
import time
import uuid
from collections import deque
from . import codec
from .analysis import statistics,trend,wave_analysis

class Engine:
    def __init__(self,cfg,origin='LIVE'):
        self.cfg=cfg; self.origin=origin; self.lock=threading.RLock(); self.session_id=uuid.uuid4().hex
        self.seq=0; self.rx_session=None; self.retired=deque(maxlen=16); self.seen={}; self.highwater={}
        self.rr=deque(maxlen=10000); self.hr=deque(maxlen=10000); self.waves=deque(maxlen=30000)
        self.last_rr=None; self.last_hr=None; self.spec=None; self.wave_meta={}; self.wave_analysis={}
        self.events=deque(maxlen=500); self.event_seq=0; self.last_fall=None
        self.deltas={'rr':[],'hr':[],'wave':[]}; self.spec_dirty=False;self.changed=set()
        self.source_anchor=None;self.source_last=None;self.source_unwrapped=None
        self.last_hr_key=None;self.hr_seen={};self.latest={};self.pairs=deque(maxlen=120);self.last_pair=None
        self.metrics={'duplicates':0,'rejected':0,'retained_skipped':0,'history_skipped':0,'foreign_device':0}
        self.ai=dict(status='CHUA_PHAN_TICH',method='LLM',model=cfg['ai']['model'],analyzed_at=None,
            input_snapshot_seq=None,summary=None,findings=[],suggested_checks=[],limitations=[],processing_ms=None)

    def event(self,kind,now,**extra):
        self.event_seq+=1
        self.events.append(dict(id=self.event_seq,time=codec.utc(now),kind=kind,**extra))

    def ingest(self,topic,p,now_ms=None,mono=None,retained=False):
        now_ms=int(time.time()*1000) if now_ms is None else int(now_ms)
        mono=time.monotonic() if mono is None else mono
        with self.lock:
            if retained: self.metrics['retained_skipped']+=1;return False
            try:
                if topic==self.cfg['mqtt']['hr_topic']: return self._hr(p,now_ms,mono)
                if topic!=self.cfg['mqtt']['rr_topic']: return False
                return self._rx(p,now_ms,mono)
            except (ValueError,TypeError,KeyError,OverflowError) as exc:
                self.metrics['rejected']+=1;self.event('GOI_KHONG_HOP_LE',now_ms,reason=str(exc))
                return False

    def _hr(self,p,now,mono):
        if not isinstance(p,dict): raise ValueError('HR không phải object')
        dev=p.get('device_id',self.cfg['ble']['device_id'])
        if dev!=self.cfg['ble']['device_id']: self.metrics['foreign_device']+=1;return False
        value=codec.number(p.get('heart_rate',p.get('heart_rate_bpm')))
        if value is None or not 0<value<=500: raise ValueError('HR không có số hữu hạn hợp lệ')
        if p.get('unit','bpm')!='bpm': raise ValueError('HR sai đơn vị')
        ts=codec.number(p.get('timestamp_ms'))
        if ts is None:
            sec=codec.number(p.get('timestamp'));ts=sec*1000 if sec is not None else None
        if ts is not None and (ts>now+10000 or now-ts>self.cfg['analysis']['hr_stale_s']*1000):
            raise ValueError('HR timestamp cũ hoặc đồng hồ lệch; không dùng như dữ liệu mới')
        key=(str(dev),str(p.get('session_id')),str(p.get('seq',ts)))
        digest=hashlib.sha256(codec.dumps(p).encode()).hexdigest()
        if key in self.hr_seen:
            if self.hr_seen[key]!=digest: raise ValueError('HR cùng định danh nhưng khác nội dung')
            self.metrics['duplicates']+=1;return False
        self.hr_seen[key]=digest
        if len(self.hr_seen)>2048:self.hr_seen.pop(next(iter(self.hr_seen)))
        if self.last_hr and self.last_hr['session']==p.get('session_id') and ts is not None and ts<self.last_hr['time_ms']:
            raise ValueError('HR đảo thứ tự thời gian')
        usable=40<=value<=220 and value not in self.cfg['ble']['suspect_values'] and p.get('valid',True) is True
        item=dict(value=value,time_ms=int(ts if ts is not None else now),received_ms=now,mono=mono,
            session=p.get('session_id'),seq=p.get('seq'),valid=usable,
            decode_status=p.get('decode_status','UNVERIFIED'),time_basis=p.get('time_basis','PUBLISHER_TIMESTAMP_UNVERIFIED'),
            measurement_freshness=p.get('measurement_freshness','UNKNOWN'))
        self.last_hr=item;self.hr.append(item);self.changed.add('heart_rate');self.deltas['hr'].append(item)
        self._prune(now);return True

    def _rx(self,p,now,mono):
        if not isinstance(p,dict):raise ValueError('edgeRR không phải object')
        kind=p.get('type','result')
        if kind=='history' or p.get('history') is True:self.metrics['history_skipped']+=1;return False
        if kind not in ('result','wave','spectrum'):return False
        d=p.get('device') or {}; dev=p.get('device_id',d.get('id') if isinstance(d,dict) else None)
        if dev and dev!=self.cfg['subject']['rx_device_id']:self.metrics['foreign_device']+=1;return False
        session=str(p.get('session','MISSING_SESSION'));seq=codec.number(p.get('seq'))
        src=codec.number(p.get('source_ms'))
        if session=='MISSING_SESSION' or seq is None or src is None:raise ValueError('Thiếu session/seq/source_ms')
        if not 0<=seq<2**32 or seq!=int(seq) or not 0<=src<2**32:raise ValueError('Sai bộ đếm nguồn')
        if session in self.retired:raise ValueError('Phiên RX cũ đã kết thúc')
        # Parse trước khi thay đổi trạng thái để gói hỏng không phá phiên đang dùng.
        parsed=codec.result(p) if kind=='result' else codec.wave(p) if kind=='wave' else codec.spectrum(p)
        packet_age=codec.number(p.get('result_age_ms'))
        if kind=='wave' and packet_age is not None and packet_age>=self.cfg['analysis']['max_result_age_ms']:
            raise ValueError('Wave đã cũ tại nguồn')
        key=(session,kind,int(seq));digest=hashlib.sha256(codec.dumps(p).encode()).hexdigest()
        if key in self.seen:
            if self.seen[key]!=digest:raise ValueError('RX cùng seq nhưng khác nội dung')
            self.metrics['duplicates']+=1;return False
        watermark=self.highwater.get((session,kind))
        if watermark is not None:
            step=(int(seq)-watermark)%(2**32)
            if not 0<step<2**31:raise ValueError('RX đảo thứ tự seq')
        if self.rx_session!=session:
            if self.rx_session is not None:self.retired.append(self.rx_session)
            self.rx_session=session;self.rr.clear();self.waves.clear();self.spec=None;self.pairs.clear();self.last_pair=None
            self.last_rr=None;self.last_fall=None;self.source_anchor=None;self.source_last=None;self.source_unwrapped=None
            self.deltas['rr']=[];self.deltas['wave']=[];self.spec_dirty=True;self.wave_analysis={};self.wave_meta={}
            self.event('PHIEN_RX_MOI',now,session=session)
        self.seen[key]=digest;self.highwater[(session,kind)]=int(seq)
        if len(self.seen)>4096:self.seen.pop(next(iter(self.seen)))
        unwrapped=self.unwrap(src)
        if self.source_anchor is None:self.source_anchor=now-unwrapped
        estimate=int(self.source_anchor+unwrapped)
        if kind=='result':
            v=parsed;v.update(time_ms=estimate,received_ms=now,mono=mono,seq=int(seq),source_ms=src,
                source_device_assumed=dev is None)
            v['usable']=v['valid'] and not v['held'] and v['fresh_result'] and (v['result_age_ms'] is None or v['result_age_ms']<self.cfg['analysis']['max_result_age_ms'])
            self.last_rr=v;self.rr.append(v);self.deltas['rr'].append(v);self.changed.add('respiration')
            fall=v['alarm'];fid=(fall['fall_event_session'],fall['fall_event_seq'])
            if fid[0] is not None and fid[1] is not None and fid!=self.last_fall:
                self.last_fall=fid;self.event('RX_BAO_SU_KIEN_NGA',now,source_session=fid[0],source_seq=fid[1])
        elif kind=='wave':
            rows,meta=parsed;self.wave_meta=meta;self.changed.add('wave')
            for row in rows:
                delta=(src-row['source_ms'])%(2**32)
                row['unwrapped_ms']=unwrapped-delta;row['time_ms']=int(self.source_anchor+row['unwrapped_ms'])
                if self.waves and row['unwrapped_ms']<=self.waves[-1]['unwrapped_ms']:
                    continue
                self.waves.append(row);self.deltas['wave'].append(row)
            self.wave_meta.update(mono=mono,received_ms=now)
            self._prune(now)
            self.wave_analysis=wave_analysis(list(self.waves),meta['dt_ms'],self.cfg['analysis'])
        else:
            self.spec=dict(parsed,mono=mono,received_ms=now,session=session,seq=int(seq))
            self.spec_dirty=True;self.changed.add('spectrum')
        self._prune(now);return True

    def unwrap(self,src):
        if self.source_last is None:
            self.source_last=src;self.source_unwrapped=src;return src
        delta=(src-self.source_last+2**31)%(2**32)-2**31
        value=self.source_unwrapped+delta
        if delta>=0:self.source_last=src;self.source_unwrapped=value
        return value

    def _prune(self,now):
        cut=now-self.cfg['analysis']['window_s']*1000
        for queue in (self.hr,self.rr):
            while queue and queue[0]['time_ms']<cut:queue.popleft()
        if self.waves:
            cutoff=self.waves[-1]['unwrapped_ms']-self.cfg['analysis']['window_s']*1000+self.wave_meta.get('dt_ms',0)
            while self.waves and self.waves[0]['unwrapped_ms']<cutoff:self.waves.popleft()
        # Bộ đệm delta luôn có giới hạn, kể cả khi đầu ra tạm ngừng.
        for k in self.deltas:self.deltas[k]=self.deltas[k][-3000:]

    def snapshot(self,now_ms=None,mono=None):
        now=int(time.time()*1000) if now_ms is None else int(now_ms);mono=time.monotonic() if mono is None else mono
        with self.lock:
            self._prune(now);self.seq+=1;cfg=self.cfg['analysis']
            rr=self.last_rr or {};hr=self.last_hr or {};wa=self.wave_analysis
            age=lambda x: max(0,int((mono-x['mono'])*1000)) if x.get('mono') is not None else None
            ra,ha=age(rr),age(hr);waveage=age(self.wave_meta);specage=age(self.spec or {})
            rf=ra is not None and ra<cfg['rr_stale_s']*1000 and rr.get('usable',False)
            hf=ha is not None and ha<cfg['hr_stale_s']*1000 and hr.get('valid',False)
            wf=waveage is not None and waveage<cfg['wave_stale_s']*1000
            sf=bool(self.spec and self.spec.get('valid') and specage<cfg['spectrum_stale_s']*1000)
            pose=rr.get('pose','CHUA_RO');limit=cfg['rr_upper_limits_bpm'].get(pose)
            rv=rr.get('rr') if rf else None;hv=hr.get('value') if hf else None
            state='KHONG_DU_DU_LIEU'
            if rv is not None:
                state='THO_CHAM_THEO_CAU_HINH' if rv<cfg['rr_low_reference_bpm'] else 'THO_NHANH_THEO_CAU_HINH' if limit is not None and rv>limit else 'TRONG_NGUONG_CAU_HINH' if limit else 'CHUA_CO_NGUONG_TU_THE'
            validrr=[r for r in self.rr if r['usable']];validhr=[h for h in self.hr if h['valid']]
            rst=statistics([r['rr'] for r in validrr]);hst=statistics([h['value'] for h in validhr]);hst['sd_of_received_bpm']=hst.pop('sd_bpm')
            reasons=['CANH_BAO_THU_NGHIEM_CHUA_XAC_NHAN_LAM_SANG','DONG_BO_THOI_GIAN_UOC_TINH']
            if not rf:reasons.append('RR_THIEU_CU_HOAC_KHONG_HOP_LE')
            if not hf:reasons.append('HR_THIEU_CU_HOAC_NGHI_VAN')
            if hr.get('decode_status')!='VERIFIED_BY_USER':reasons.append('CHUA_XAC_MINH_GIAI_MA_MIBAND')
            if rr.get('signal_good') is False:reasons.append('RX_BAO_CHAT_LUONG_THAP')
            if not wf:reasons.append('WAVE_THIEU_HOAC_CU')
            # Các cặp thống kê cách nhau >=60s, không dùng mọi snapshot 1Hz làm cặp độc lập.
            if rf and validhr and (self.last_pair is None or now-self.last_pair>=60000):
                hwin=[h['value'] for h in validhr if rr['time_ms']-60000<=h['time_ms']<=rr['time_ms']]
                htimes=[h['time_ms'] for h in validhr if rr['time_ms']-60000<=h['time_ms']<=rr['time_ms']]
                if len(hwin)>=6 and max(htimes)-min(htimes)>=45000:
                    self.pairs.append((rv,sum(hwin)/len(hwin)));self.last_pair=now
            corr=None
            if len(self.pairs)>=5:
                import numpy as np
                a=np.array(self.pairs)
                if np.std(a[:,0])>1e-8 and np.std(a[:,1])>1e-8:corr=float(np.corrcoef(a.T)[0,1])
            rows=list(self.waves);dt=self.wave_meta.get('dt_ms')
            span=rows[-1]['unwrapped_ms']-rows[0]['unwrapped_ms'] if rows else 0
            observed_expected=round(span/dt)+1 if rows and dt else 0
            expected=round(cfg['window_s']*1000/dt) if rows and dt else 0
            coverage=100*sum(x['valid'] for x in rows)/expected if expected else None
            gaps=[max(0,b['unwrapped_ms']-a['unwrapped_ms']-dt) for a,b in zip(rows[:-1],rows[1:])] if dt else []
            # Bin thiếu nằm trong gói cũng là khoảng mất tín hiệu, không chỉ mất gói.
            run=0;maxrun=0
            for x in rows:
                run=run+dt if not x['valid'] else 0;maxrun=max(maxrun,run)
            hr_gaps=[b['time_ms']-a['time_ms'] for a,b in zip(validhr[:-1],validhr[1:])]
            hrlow=cfg['hr_rest_low_bpm'] if pose!='DI_BO' else None
            hrhigh=cfg['hr_walk_high_bpm'] if pose=='DI_BO' else cfg['hr_rest_high_bpm']
            hrstate='CHUA_DAT_NGUONG_CA_NHAN'
            if hv is None:hrstate='KHONG_DU_DU_LIEU'
            elif hrlow is not None and hv<hrlow:hrstate='DUOI_NGUONG_CAU_HINH'
            elif hrhigh is not None and hv>hrhigh:hrstate='VUOT_NGUONG_CAU_HINH'
            elif hrlow is not None or hrhigh is not None:hrstate='TRONG_NGUONG_CAU_HINH'
            spec=copy.deepcopy(self.spec) if self.spec_dirty and self.spec else None
            if spec:
                spec.pop('mono',None);spec['fresh']=sf
            dr=self.deltas['rr'];dh=self.deltas['hr'];dw=self.deltas['wave']
            obj=dict(schema='edgeAI.v1',type='combined_analysis',seq=self.seq,hub_session=self.session_id,
                generated_at=codec.utc(now),generated_ms=now,data_origin=self.origin,
                identity=dict(subject_id=self.cfg['subject']['id'],age_years=self.cfg['subject']['age_years'],
                    user_profile=self.cfg['subject']['profile'],rx_device_id=self.cfg['subject']['rx_device_id'],miband_device_id=self.cfg['ble']['device_id']),
                sources=dict(respiration_topic=self.cfg['mqtt']['rr_topic'],heart_rate_topic=self.cfg['mqtt']['hr_topic'],
                    rx_session=self.rx_session,rx_seq=rr.get('seq'),hr_session=hr.get('session'),hr_seq=hr.get('seq'),
                    rr_received_at=codec.utc(rr['received_ms']) if rr else None,hr_received_at=codec.utc(hr['received_ms']) if hr else None,
                    rr_receive_age_ms=ra,hr_receive_age_ms=ha,hr_measurement_time=None,
                    alignment_method='RX_UPTIME_ANCHORED_TO_PC_RECEIPT',alignment_status='UOC_TINH_CHUA_XAC_MINH',
                    rx_device_assumed=rr.get('source_device_assumed')),
                window=dict(start=codec.utc(now-cfg['window_s']*1000),end=codec.utc(now),duration_s=cfg['window_s'],
                    rr_valid_count=len(validrr),hr_valid_count=len(validhr),rr_source_window_s=60),
                respiration=dict(rr_raw_bpm=rr.get('raw') if rf else None,rr_display_bpm=rv,
                    held=rr.get('held',False),source_valid=rr.get('valid',False),result_age_ms=rr.get('result_age_ms'),
                    rr_last_received_bpm=rr.get('rr'),rr_postprocessed_bpm=None,
                    postprocessing_method='NONE_RX_DISPLAY_PRESERVED',frequency_hz=rv/60 if rv else None,
                    period_from_rr_s=60/rv if rv else None,rate_state=state,
                    regularity_state=wa.get('regularity_state','CHUA_DANH_GIA') if wf else 'CHUA_DANH_GIA',
                    statistics=rst,trend=trend([(r['time_ms'],r['rr']) for r in validrr]),
                    csi_cycles=wa if wf else dict(status='WAVE_THIEU_HOAC_CU')),
                heart_rate=dict(latest_bpm=hv,last_received_bpm=hr.get('value'),unit='bpm',
                    decode_status=hr.get('decode_status','UNVERIFIED'),measurement_freshness=hr.get('measurement_freshness','UNKNOWN'),
                    rate_state=hrstate,statistics=hst,trend=trend([(h['time_ms'],h['value']) for h in validhr])),
                motion=dict(action_rx=pose,pose_age_s=rr.get('pose_age_s'),profile_age_s=rr.get('profile_age_s'),window_mixed=rr.get('window_mixed'),
                    latest_ax_g=rows[-1]['ax'] if rows and wf else None,latest_ay_g=rows[-1]['ay'] if rows and wf else None,
                    latest_az_g=rows[-1]['az'] if rows and wf else None,motion_index_g=wa.get('motion_index_g') if wf else None,
                    motion_state=wa.get('motion_state','CHUA_DANH_GIA') if wf else 'CHUA_DANH_GIA'),
                quality=dict(overall_state='DU_LIEU_UOC_LUONG_CHUA_XAC_NHAN' if rf and hf else 'THIEU_MOT_HOAC_NHIEU_NGUON',
                    rx_signal_good=rr.get('signal_good'),rx_csi_pct=rr.get('csi_pct'),rx_acc_pct=rr.get('acc_pct'),
                    rx_filter_good_s=rr.get('filter_good_s'),rx_max_gap_ms=rr.get('max_gap_ms'),wave_received_samples=len(rows),
                    wave_expected_samples=expected or None,wave_coverage_pct=coverage,
                    wave_observed_span_s=(span+dt)/1000 if rows and dt else None,
                    wave_coverage_observed_span_pct=100*sum(x['valid'] for x in rows)/observed_expected if observed_expected else None,
                    wave_window_ready=bool(rows and dt and span+dt>=cfg['window_s']*1000),max_wave_gap_ms=max(gaps+[maxrun],default=None),
                    hr_received_count=len(self.hr),max_hr_receive_gap_ms=max(hr_gaps,default=None),reasons=reasons),
                comparison=dict(spectral_rr_bpm=self.spec.get('peak_bpm') if sf else None,
                    pc_spectral_candidate_bpm=wa.get('spectral_rr_bpm') if wf else None,
                    cycle_candidate_rr_bpm=60/wa['median_period_s'] if wf and wa.get('median_period_s') else None,
                    acf_candidate_rr_bpm=wa.get('acf_rr_bpm') if wf else None,
                    rx_vs_spectrum_difference_bpm=rv-self.spec['peak_bpm'] if rf and sf and self.spec.get('peak_bpm') else None,
                    spectrum_receive_age_ms=specage,
                    hr_rr_relationship=dict(status='MO_TA_KHONG_SUY_RA_NGUYEN_NHAN' if corr is not None else 'KHONG_DU_DU_LIEU',
                        paired_window_count=len(self.pairs),pearson_r=corr,sampling='AT_MOST_ONE_PAIR_PER_60S')),
                alert=dict(policy='NGUONG_THU_NGHIEM',rr_upper_limits_bpm=cfg['rr_upper_limits_bpm'],
                    active_rr_upper_limit_bpm=limit,rr_above_limit=rv>limit if rv is not None and limit is not None else None,
                    level='YEU_CAU_KIEM_TRA' if rv is not None and (rv<12 or limit is not None and rv>limit) else 'CHUA_XAC_NHAN_AN_TOAN',
                    reasons=[state],esp3_reported=dict(rr.get('alarm',{}),report_age_ms=ra,report_fresh=ra is not None and ra<5000)),
                charts=dict(update_mode='APPEND_NEW_SAMPLES',rr=dict(timestamps=[codec.utc(x['time_ms']) for x in dr],
                    source_seq=[x['seq'] for x in dr],raw_bpm=[x['raw'] for x in dr],display_bpm=[x['rr'] for x in dr],valid=[x['usable'] for x in dr]),
                    hr=dict(timestamps=[codec.utc(x['time_ms']) for x in dh],source_seq=[x['seq'] for x in dh],bpm=[x['value'] for x in dh],valid=[x['valid'] for x in dh]),
                    wave=dict(rx_session=self.rx_session,timestamps=[codec.utc(x['time_ms']) for x in dw],
                        source_ms=[x['source_ms'] for x in dw],n=len(dw),dt_ms=dt,
                        ax_g=[x['ax'] for x in dw],ay_g=[x['ay'] for x in dw],az_g=[x['az'] for x in dw],
                        csi_filtered=[x['csi'] for x in dw],valid=[x['valid'] for x in dw],
                        flags=[x['flags'] for x in dw],csi_unit='FILTERED_RELATIVE_AMPLITUDE',channel=self.wave_meta.get('channel')),
                    spectrum=spec),events=list(self.events)[-20:],ai_review=copy.deepcopy(self.ai),
                data_updated=dict(respiration='respiration' in self.changed,heart_rate='heart_rate' in self.changed,
                    wave='wave' in self.changed,spectrum='spectrum' in self.changed,ai_review='ai_review' in self.changed),
                diagnostics=dict(self.metrics))
            self.deltas={'rr':[],'hr':[],'wave':[]};self.changed.clear();self.spec_dirty=False
            self.latest=codec.clean(obj);return copy.deepcopy(self.latest)

    def set_ai(self,review):
        with self.lock:self.ai=review;self.changed.add('ai_review')

    def set_assessment(self,assessment):
        """Dashboard đọc đúng kết quả đang gửi MQTT; không tự phân loại lần hai."""
        with self.lock:self.latest['assessment']=copy.deepcopy(assessment)

    def history(self):
        with self.lock:
            return codec.clean(dict(rx_session=self.rx_session,paired_windows=list(self.pairs),rr=[dict(t=x['time_ms'],v=x['rr'],valid=x['usable'],pose=x['pose']) for x in self.rr],
                hr=[dict(t=x['time_ms'],v=x['value'],valid=x['valid']) for x in self.hr],
                wave=[dict(t=x['time_ms'],csi=x['csi'],ax=x['ax'],ay=x['ay'],az=x['az']) for x in self.waves],
                spectrum={k:v for k,v in (self.spec or {}).items() if k!='mono'},events=list(self.events)))
