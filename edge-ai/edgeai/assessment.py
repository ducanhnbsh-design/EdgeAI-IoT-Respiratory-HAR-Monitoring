"""Đánh giá mô tả theo tư thế. Không đổi RR/HR và không điều khiển còi."""
from datetime import datetime, timezone, timedelta
import math

ACTIONS = ('NAM', 'NGOI', 'DUNG', 'DI_BO')
VN_TZ = timezone(timedelta(hours=7))
UNKNOWN = 'CHUA_DU_DU_LIEU'


def local_time(ms):
    return datetime.fromtimestamp(ms / 1000, VN_TZ).isoformat(timespec='milliseconds')


def rate_label(value, low, high, kind):
    if value is None or not math.isfinite(value):
        return UNKNOWN
    if low is None and high is None:
        return 'CHUA_CO_NGUONG_CA_NHAN'
    if low is not None and value < low:
        return 'THO_CHAM' if kind == 'respiration' else 'TIM_CHAM'
    if high is not None and value > high:
        return 'THO_NHANH' if kind == 'respiration' else 'TIM_NHANH'
    return 'TRONG_NGUONG_CAU_HINH'


class Confirmation:
    """Chỉ xác nhận bằng các bản tin nguồn mới, không đếm lại snapshot 1 Hz."""
    def __init__(self):
        self.items = {}

    def update(self, kind, label, context_key, sample_key, now, eligible, seconds, max_gap):
        if not eligible:
            self.items.pop(kind, None)
            return False
        old = self.items.get(kind)
        identity = (label, context_key)
        if old is None or old['identity'] != identity or now - old['last'] > max_gap:
            old = dict(identity=identity, first=now, last=now, sample=sample_key)
            self.items[kind] = old
        elif sample_key != old['sample']:
            old.update(last=now, sample=sample_key)
        return old['last'] - old['first'] >= seconds


class Assessor:
    def __init__(self, cfg):
        self.cfg = cfg
        self.confirm = Confirmation()

    def build(self, snapshot, mono):
        cfg = self.cfg['assessment']
        src, motion, quality = (snapshot[k] for k in ('sources', 'motion', 'quality'))
        rr, hr = snapshot['respiration'], snapshot['heart_rate']
        pose_age = motion.get('pose_age_s')
        ra, ha = src.get('rr_receive_age_ms'), src.get('hr_receive_age_ms')
        pose_fresh = ra is not None and ra < self.cfg['analysis']['rr_stale_s'] * 1000
        raw_action = motion.get('action_rx', 'CHUA_RO')
        action = raw_action if pose_fresh and raw_action in ACTIONS + ('NGA', 'DANG_NGA') else 'CHUA_RO'
        stable = action in ACTIONS and pose_age is not None and pose_age >= cfg['pose_stable_s']
        mixed = motion.get('window_mixed')
        motion_high = motion.get('motion_state') == 'BIEN_THIEN_CAO' and action != 'DI_BO'
        limits = self.cfg['analysis']['rr_upper_limits_bpm']
        rr_low = self.cfg['analysis']['rr_low_reference_bpm'] if action in ('NAM', 'NGOI', 'DUNG') else None
        rr_high = limits.get(action)
        rest_limits = cfg['hr_rest_limits_bpm'] if action in ('NAM', 'NGOI', 'DUNG') else [None, None]
        hr_low, hr_high = cfg['hr_walk_limits_bpm'] if action == 'DI_BO' else rest_limits
        rr_value, hr_value = rr.get('rr_display_bpm'), hr.get('latest_bpm')
        rr_reasons, hr_reasons = [], []
        if not stable:
            rr_reasons.append('TU_THE_CHUA_ON_DINH_HOAC_CHUA_RO')
            hr_reasons.append('TU_THE_CHUA_ON_DINH_HOAC_CHUA_RO')
        if mixed is not False:
            rr_reasons.append('CUA_SO_RR_TRON_TU_THE_HOAC_CHUA_XAC_DINH')
        if motion_high:
            rr_reasons.append('GIA_TOC_BIEN_THIEN_CAO')
            hr_reasons.append('GIA_TOC_BIEN_THIEN_CAO')
        csi = quality.get('rx_csi_pct')
        gap, good_s = quality.get('rx_max_gap_ms'), quality.get('rx_filter_good_s')
        if (quality.get('rx_signal_good') is not True or csi is None or csi < cfg['rr_min_csi_pct']
                or gap is None or gap > cfg['rr_max_gap_ms']
                or good_s is None or good_s < cfg['rr_min_filter_good_s']):
            rr_reasons.append('CSI_THIEU_HOAC_CHAT_LUONG_HAN_CHE')
        if rr_value is None:
            rr_reasons.append('RR_THIEU_CU_HOAC_DANG_GIU_GIA_TRI')
        if hr_value is None:
            hr_reasons.append('HR_THIEU_CU_HOAC_KHONG_HOP_LE')
        if hr.get('decode_status') != 'VERIFIED_BY_USER':
            hr_reasons.append('CHUA_XAC_MINH_GIAI_MA_MIBAND')
        # Bản tin BLE mới không chứng minh vòng vừa đo mới.
        if hr.get('measurement_freshness') != 'CONFIRMED_NEW_MEASUREMENT':
            hr_reasons.append('CHUA_XAC_MINH_THOI_DIEM_DO_HR')
        if not cfg['hr_limits_confirmed_by_clinician']:
            hr_reasons.append('NGUONG_HR_THAM_CHIEU_CHUA_CA_NHAN_HOA')
        rr_label = rate_label(rr_value, rr_low, rr_high, 'respiration')
        hr_label = rate_label(hr_value, hr_low, hr_high, 'heart_rate')
        if hr_label == 'CHUA_CO_NGUONG_CA_NHAN':
            hr_reasons.append('CHUA_DAT_NGUONG_HR_CHO_HANH_DONG')
        out = {}
        for kind, value, low, high, label, reasons, age, sample, max_gap in (
            ('respiration', rr_value, rr_low, rr_high, rr_label, rr_reasons, ra,
             (src.get('rx_session'), src.get('rx_seq')), cfg['max_rr_observation_gap_s']),
            ('heart_rate', hr_value, hr_low, hr_high, hr_label, hr_reasons, ha,
             (src.get('hr_session'), src.get('hr_seq'), src.get('hr_received_at')), self.cfg['analysis']['hr_stale_s'])
        ):
            eligible = value is not None and not reasons and label not in (UNKNOWN, 'CHUA_CO_NGUONG_CA_NHAN')
            confirmed = self.confirm.update(kind, label, (src.get('rx_session'), action), sample, mono,
                                             eligible, cfg['confirmation_s'], max_gap)
            state = 'CHUA_DANH_GIA' if value is None else 'DU_DIEU_KIEN' if confirmed else 'SO_BO'
            if eligible and not confirmed:
                reasons.append('DANG_XAC_NHAN_XU_HUONG')
            out[kind] = dict(rate_bpm=value, low_limit_bpm=low, high_limit_bpm=high,
                             rate_status=label, regularity=UNKNOWN, assessment_state=state,
                             fresh=value is not None, age_ms=age, reasons=reasons)
        out['respiration'].update(raw_bpm=rr.get('rr_raw_bpm'), held=rr.get('held', False))
        if out['respiration']['assessment_state'] == 'DU_DIEU_KIEN' and action != 'DI_BO':
            mapped = {'NGHI_KHONG_DEU': 'NGHI_NGO_KHONG_DEU',
                      'CHUA_THAY_BIEN_THIEN_LON': 'CHUA_PHAT_HIEN_BAT_THUONG'}
            # Chỉ là chu kỳ CSI ứng viên, không xác nhận nhịp thở sinh lý.
            if quality.get('wave_coverage_pct', 0) is not None and quality.get('wave_coverage_pct', 0) >= 80:
                out['respiration']['regularity'] = mapped.get(rr.get('regularity_state'), UNKNOWN)
        out['heart_rate']['regularity'] = UNKNOWN
        out['heart_rate']['regularity_reason'] = 'KHONG_CO_DU_LIEU_TUNG_NHIP'
        states = [v['assessment_state'] for v in out.values()]
        ms = snapshot['generated_ms']
        return dict(version='3.0', type='assessment', timestamp=local_time(ms),
                    datetime_local=datetime.fromtimestamp(ms / 1000, VN_TZ).strftime('%d/%m/%Y %H:%M:%S'),
                    subject_id=self.cfg['subject']['id'], device_id=self.cfg['subject']['rx_device_id'],
                    hub_session=snapshot['hub_session'], seq=snapshot['seq'], data_origin=snapshot['data_origin'],
                    action=action, action_stable_s=pose_age if pose_fresh else None, rr_window_mixed=mixed,
                    assessment_state='DU_DIEU_KIEN' if all(s == 'DU_DIEU_KIEN' for s in states)
                                     else 'CHUA_DANH_GIA' if all(s == 'CHUA_DANH_GIA' for s in states) else 'SO_BO',
                    **out, data_updated={k: snapshot['data_updated'][k] for k in ('respiration', 'heart_rate')},
                    source_keys=dict(rr_session=src.get('rx_session'), rr_seq=src.get('rx_seq'),
                                     hr_session=src.get('hr_session'), hr_seq=src.get('hr_seq'), hr_received_at=src.get('hr_received_at')))
