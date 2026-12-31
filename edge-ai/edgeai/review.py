"""Cửa sổ 5 phút theo đồng hồ monotonic; thời gian thiếu không thành thời gian bình thường."""
import copy
import math
from .assessment import ACTIONS, UNKNOWN, local_time, rate_label


def weighted_median(pairs):
    pairs = sorted((x, w) for x, w in pairs if w > 0)
    total = sum(w for _, w in pairs)
    if not total:
        return None
    acc = 0
    for value, weight in pairs:
        acc += weight
        if acc >= total / 2:
            return round(value, 3)


def deterministic_summary(report):
    """Nhận xét từ bảng thống kê, dùng khi LLM chưa có hoặc gặp lỗi."""
    chunks = []
    for row in report['findings_by_action']:
        parts = []
        for key, name in [('respiration', 'RR'), ('heart_rate', 'HR')]:
            stat = row[key]
            if stat['median_bpm'] is None:
                parts.append(f'{name}: chưa đủ dữ liệu')
            else:
                level = stat['rate_status']
                parts.append(f"{name} trung vị {stat['median_bpm']:g} nhịp/phút, {level}, "
                             f"{stat['assessment_state']}; quan sát hợp lệ {stat['valid_duration_s']:g} giây")
        chunks.append(row['action'] + ': ' + '; '.join(parts) + '.')
    if not chunks:
        chunks = ['Chưa có dữ liệu theo hành động để đánh giá trong khoảng theo dõi.']
    chunks.append('Chưa đánh giá được độ đều nhịp tim từ nguồn BPM hiện tại.')
    return ' '.join(chunks)


class ReviewCollector:
    def __init__(self, cfg):
        self.cfg = cfg
        self.period = float(cfg['review']['interval_s'])
        self.start_mono = self.start_ms = None
        self.last = self.last_mono = None
        self.index = 0
        self.skipped_windows = 0
        self._reset()

    def _reset(self):
        self.groups = {}
        self.accounted = 0.0

    def _group(self, action):
        if action not in self.groups:
            group = dict(action=action, duration_s=0.0)
            for kind in ('respiration', 'heart_rate'):
                group[kind] = dict(pairs=[], valid_s=0.0, assessed_s=0.0, high_s=0.0, low_s=0.0,
                    high_assessed_s=0.0, low_assessed_s=0.0, longest_high_s=0.0, run=0.0,
                    sample_keys=set(), low=None, high=None, irregular_s=0.0, regularity_s=0.0)
            self.groups[action] = group
        return self.groups[action]

    def _accumulate(self, left, right):
        if self.last is None or right <= left:
            return
        # Không cấp toàn bộ khoảng máy ngủ/mất lịch cho mẫu trước đó.
        cap = self.last_mono + self.cfg['review']['max_accounted_gap_s']
        end = min(right, cap)
        duration = max(0.0, end - left)
        if not duration:
            for g in self.groups.values():
                for kind in ('respiration', 'heart_rate'):
                    g[kind]['run'] = 0.0
            return
        action = self.last['action']
        g = self._group(action)
        g['duration_s'] += duration
        self.accounted += duration
        for kind, stale_name, skeys in (
            ('respiration', 'rr_stale_s', ('rr_session', 'rr_seq')),
            ('heart_rate', 'hr_stale_s', ('hr_session', 'hr_seq', 'hr_received_at'))
        ):
            value = self.last[kind]
            b = g[kind]
            b['low'], b['high'] = value['low_limit_bpm'], value['high_limit_bpm']
            age = value['age_ms']
            valid_until = self.last_mono + max(0, self.cfg['analysis'][stale_name] - age / 1000) if age is not None else left
            weight = max(0.0, min(end, valid_until) - left)
            if not value['fresh'] or value['rate_bpm'] is None or not weight:
                b['run'] = 0.0
                continue
            b['pairs'].append((value['rate_bpm'], weight))
            b['valid_s'] += weight
            key = tuple(self.last['source_keys'].get(k) for k in skeys)
            b['sample_keys'].add(key)
            assessed = value['assessment_state'] == 'DU_DIEU_KIEN'
            if assessed:
                b['assessed_s'] += weight
            high = value['high_limit_bpm'] is not None and value['rate_bpm'] > value['high_limit_bpm']
            low = value['low_limit_bpm'] is not None and value['rate_bpm'] < value['low_limit_bpm']
            if high:
                b['high_s'] += weight
                b['high_assessed_s'] += weight if assessed else 0
                b['run'] += weight
                b['longest_high_s'] = max(b['longest_high_s'], b['run'])
            else:
                b['run'] = 0.0
            if low:
                b['low_s'] += weight
                b['low_assessed_s'] += weight if assessed else 0
            if value['regularity'] != UNKNOWN:
                b['regularity_s'] += weight
            if value['regularity'] == 'NGHI_NGO_KHONG_DEU':
                b['irregular_s'] += weight
            if weight < right - left:
                b['run'] = 0.0
        # Một tư thế khác không được nối cùng một đợt vượt ngưỡng.
        for other_action, other in self.groups.items():
            if other_action != action:
                for kind in ('respiration', 'heart_rate'):
                    other[kind]['run'] = 0.0

    def _report(self):
        rows = []
        for action, g in sorted(self.groups.items()):
            row = dict(action=action, duration_s=round(g['duration_s'], 2))
            for kind in ('respiration', 'heart_rate'):
                b = g[kind]
                med = weighted_median(b['pairs'])
                state = 'CHUA_DANH_GIA' if med is None else 'SO_BO'
                if (g['duration_s'] > 0 and b['assessed_s'] / g['duration_s'] >= self.cfg['review']['minimum_assessed_fraction']):
                    state = 'DU_DIEU_KIEN'
                values = [v for v, _ in b['pairs']]
                row[kind] = dict(median_bpm=med, min_bpm=min(values) if values else None,
                    max_bpm=max(values) if values else None, rate_status=rate_label(med, b['low'], b['high'], kind),
                    assessment_state=state, low_limit_bpm=b['low'], high_limit_bpm=b['high'],
                    valid_duration_s=round(b['valid_s'], 2), assessed_duration_s=round(b['assessed_s'], 2),
                    provisional_duration_s=round(b['valid_s'] - b['assessed_s'], 2),
                    above_limit_s=round(b['high_s'], 2), below_limit_s=round(b['low_s'], 2),
                    above_limit_assessed_s=round(b['high_assessed_s'], 2),
                    below_limit_assessed_s=round(b['low_assessed_s'], 2),
                    longest_high_episode_s=round(b['longest_high_s'], 2),
                    new_source_samples=len(b['sample_keys']),
                    regularity='NGHI_NGO_KHONG_DEU' if b['irregular_s'] else
                        'CHUA_PHAT_HIEN_BAT_THUONG' if b['regularity_s'] else UNKNOWN)
            rows.append(row)
        frame = self.last
        report = dict(version='3.0', type='review', subject_id=self.cfg['subject']['id'],
            device_id=self.cfg['subject']['rx_device_id'], hub_session=frame['hub_session'],
            report_id=f"{frame['hub_session']}:{self.index}", timestamp=local_time(self.start_ms + self.period * 1000),
            window_start=local_time(self.start_ms), window_end=local_time(self.start_ms + self.period * 1000),
            duration_s=self.period, data_origin=frame['data_origin'],
            time_basis='PC_MONOTONIC_ANCHORED_UTC_PLUS_07',
            coverage=dict(observed_s=round(self.accounted, 2), missing_s=round(max(0, self.period - self.accounted), 2),
                          skipped_windows=self.skipped_windows),
            statistics_method='TIME_WEIGHTED_RECEIVED_VALUES_NOT_INDEPENDENT_MEASUREMENTS',
            findings_by_action=rows, summary=None,
            ai_review=dict(status='CHO_NHAN_XET', model=self.cfg['ai']['model'], processing_ms=None),
            limitations=['NGUONG_THU_NGHIEM_CHUA_XAC_NHAN_LAM_SANG',
                         'KHONG_CO_DU_LIEU_TUNG_NHIP_TIM', 'SO_BO_KHONG_TUONG_DUONG_XAC_NHAN_BAT_THUONG'])
        report['summary'] = deterministic_summary(report)
        return report

    def consume(self, frame, mono):
        """Trả tối đa một báo cáo đến hạn; không phát hàng loạt sau máy ngủ lâu."""
        from datetime import datetime
        if self.start_mono is None:
            self.start_mono = mono
            self.start_ms = datetime.fromisoformat(frame['timestamp']).timestamp() * 1000
        if self.last_mono is not None and mono < self.last_mono:
            raise ValueError('Đồng hồ monotonic đi lùi')
        boundary = self.start_mono + self.period
        due = None
        if self.last is not None:
            self._accumulate(self.last_mono, min(mono, boundary))
        if mono >= boundary:
            self.index += 1
            due = self._report()
            elapsed = max(1, math.floor((mono - self.start_mono) / self.period))
            self.skipped_windows += elapsed - 1
            self.start_mono += elapsed * self.period
            self.start_ms += elapsed * self.period * 1000
            self._reset()
            # Với lịch bình thường, giữ phần khoảng thời gian nằm sau biên.
            self._accumulate(max(self.last_mono, self.start_mono), mono)
        self.last = copy.deepcopy(frame)
        self.last_mono = mono
        return due
