"""Dữ liệu mô phỏng có nhãn rõ; không dùng đánh giá độ chính xác."""
import math

def packets(t,base_ms,rr_topic,hr_topic):
    rr=19+2*math.sin(t/20);pose=('NAM','NGOI','DUNG','DI_BO')[(t//30)%4]
    out=[(rr_topic,dict(schema=5,type='result',session=900001,seq=t+1,source_ms=(t+1)*1000,
        RR_RAW=rr+.3*math.sin(t),RR_EST=rr,rr_valid=True,held=False,action=pose,
        pose_age_s=t%30,CSI_pct=90,ACC_pct=100,signal_good=True,result_age_ms=50,
        alarm_type='NONE',alarm_active=False,buzzer_on=False,fall_event_session=None,fall_event_seq=None,
        data_origin='SYNTHETIC'))]
    source=(t+1)*1000
    w=dict(schema=5,type='wave',session=900001,seq=t+1,source_ms=source,t0_ms=source-900,dt_ms=100,n=10,
        channel=8,rssi_dbm=-55,acc_scale_g=.001,csi_scale=.001,
        ax=[int(30+2*math.sin(t+i/10)) for i in range(10)],ay=[10]*10,az=[1000]*10,
        csi_filtered=[int(900*math.sin(2*math.pi*(19/60)*(t+(i+1)/10))) for i in range(10)],
        flags=[3]*10,csi_count=[4]*10,acc_count=[5]*10,data_origin='SYNTHETIC')
    # Có đoạn mất sóng để quan sát khoảng trống, không nối giả.
    if t%60 not in (35,36):out.append((rr_topic,w))
    if t%3==0:out.append((hr_topic,dict(heart_rate=66+round(6*math.sin(t/30)),timestamp_ms=base_ms+(t+1)*1000,
        unit='bpm',session_id='DEMO',seq=t//3+1,device_id='MIBAND5_01',decode_status='SYNTHETIC_NOT_MEASURED',data_origin='SYNTHETIC')))
    if t%10==0:
        freq=[6+.25*i for i in range(137)]
        out.append((rr_topic,dict(schema=5,type='spectrum',session=900001,seq=t//10+1,source_ms=source,
            window_start_ms=max(0,source-60000),first_sample_ms=max(0,source-59900),samples=600,
            fs_hz=10,channel=8,valid=True,f0_bpm=6,df_bpm=.25,n=137,
            power_scale_db=.1,power_unit='dB_relative_to_peak',phase_scale_rad=.001,
            phase_reference='FIRST_SAMPLE',power=[int(-min(80,(x-19)**2)*10) for x in freq],
            phase=[None]*137,filter_bad_bins=0,data_origin='SYNTHETIC')))
    return out
