"""Cấu hình duy nhất; mật khẩu MQTT lấy từ biến môi trường."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def load(path=None):
    path = Path(path or ROOT / 'config.json').resolve()
    cfg = json.loads(path.read_text(encoding='utf-8-sig'))
    topics = [cfg['mqtt'][k] for k in ('rr_topic','hr_topic','output_topic')]
    if len(set(topics)) != 3 or any(not t or '+' in t or '#' in t for t in topics):
        raise ValueError('Ba topic phải khác nhau, không dùng wildcard.')
    age=cfg['subject']['age_years']
    if age is not None and (isinstance(age,bool) or not isinstance(age,int) or not 18<=age<=120):
        raise ValueError('Phạm vi bản thử nghiệm: người trưởng thành; tuổi là số nguyên 18..120 hoặc null.')
    if not .5 <= cfg['analysis']['publish_interval_s'] <= 60:
        raise ValueError('publish_interval_s ngoài 0.5..60')
    if not 20 <= cfg['analysis']['window_s'] <= 600:
        raise ValueError('window_s ngoài 20..600')
    if cfg['mqtt']['output_qos'] != 0 or cfg['mqtt']['retain']:
        raise ValueError('Luồng trực tiếp dùng QoS0, retain=false để không tích kết quả cũ.')
    for pose in ('NAM','NGOI','DUNG','DI_BO'):
        if not 12 < cfg['analysis']['rr_upper_limits_bpm'][pose] <= 60:
            raise ValueError('Ngưỡng RR không hợp lệ: '+pose)
    if cfg['analysis']['publish_interval_s'] != 1:
        raise ValueError('Bản 3.0 gửi assessment mỗi giây: publish_interval_s phải bằng 1.')
    if cfg['review']['interval_s'] != 300 or cfg['ai']['interval_s'] != 300:
        raise ValueError('Bản 3.0 tổng hợp review mỗi 300 giây.')
    def finite_range(value, low, high, name):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not low<=value<=high:
            raise ValueError('Cấu hình không hợp lệ: '+name)
    for name,low,high in [('pose_stable_s',0,120),('confirmation_s',0,120),('max_rr_observation_gap_s',1,5),
                          ('rr_min_csi_pct',0,100),('rr_max_gap_ms',0,60000),('rr_min_filter_good_s',0,60)]:
        finite_range(cfg['assessment'][name],low,high,name)
    finite_range(cfg['review']['minimum_assessed_fraction'],0,1,'minimum_assessed_fraction')
    finite_range(cfg['review']['max_accounted_gap_s'],1,2,'max_accounted_gap_s')
    finite_range(cfg['ai']['timeout_s'],1,240,'timeout_s')
    for name in ('hr_rest_limits_bpm','hr_walk_limits_bpm'):
        limits=cfg['assessment'][name]
        if not isinstance(limits,list) or len(limits)!=2:raise ValueError('Sai cặp ngưỡng HR: '+name)
        for value in limits:
            if value is not None:finite_range(value,20,250,name)
        if all(v is not None for v in limits) and limits[0]>=limits[1]:raise ValueError('Ngưỡng thấp phải nhỏ hơn ngưỡng cao: '+name)
    if type(cfg['assessment']['hr_limits_confirmed_by_clinician']) is not bool:raise ValueError('hr_limits_confirmed_by_clinician phải là bool')
    # Dashboard cũ đọc cùng ngưỡng với assessment, tránh hai cấu hình HR lệch nhau.
    cfg['analysis']['hr_rest_low_bpm'],cfg['analysis']['hr_rest_high_bpm']=cfg['assessment']['hr_rest_limits_bpm']
    cfg['analysis']['hr_walk_high_bpm']=cfg['assessment']['hr_walk_limits_bpm'][1]
    cfg['_root'] = str(path.parent)
    return cfg
