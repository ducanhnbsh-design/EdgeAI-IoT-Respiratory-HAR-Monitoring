"""Dữ liệu tổng hợp chỉ dùng kiểm thử quy tắc; không phải phép đo trên người."""
import copy
import unittest
from edgeai.config import load
from edgeai.assessment import Assessor, local_time, UNKNOWN
from edgeai.review import ReviewCollector

BASE = 1793232000000


def snapshot(t=0, action='DUNG', rr=25.0, hr=80.0):
    return dict(generated_ms=BASE + t * 1000, seq=t + 1, hub_session='TEST_SYNTHETIC', data_origin='SYNTHETIC',
        sources=dict(rx_session='R1', rx_seq=t + 1, hr_session='H1', hr_seq=t // 2,
                     hr_received_at=local_time(BASE + (t // 2) * 2000), rr_receive_age_ms=0, hr_receive_age_ms=(t % 2) * 1000),
        respiration=dict(rr_display_bpm=rr, rr_raw_bpm=rr, held=False, regularity_state='CHUA_THAY_BIEN_THIEN_LON'),
        heart_rate=dict(latest_bpm=hr, decode_status='VERIFIED_BY_USER', measurement_freshness='CONFIRMED_NEW_MEASUREMENT'),
        motion=dict(action_rx=action, pose_age_s=120, window_mixed=False, motion_state='BIEN_THIEN_THAP'),
        quality=dict(rx_signal_good=True, rx_csi_pct=100, rx_max_gap_ms=0, rx_filter_good_s=60, wave_coverage_pct=100),
        data_updated=dict(respiration=True, heart_rate=t % 2 == 0))


class AssessmentTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load()
        self.a = Assessor(self.cfg)

    def test_exact_rr_thresholds_not_high(self):
        for action, high in self.cfg['analysis']['rr_upper_limits_bpm'].items():
            with self.subTest(action=action):
                self.assertEqual(self.a.build(snapshot(action=action, rr=high), 0)['respiration']['rate_status'], 'TRONG_NGUONG_CAU_HINH')
                self.assertEqual(self.a.build(snapshot(action=action, rr=high + .01), 1)['respiration']['rate_status'], 'THO_NHANH')

    def test_rr_low_boundary(self):
        self.assertEqual(self.a.build(snapshot(rr=12), 0)['respiration']['rate_status'], 'TRONG_NGUONG_CAU_HINH')
        self.assertEqual(self.a.build(snapshot(rr=11.9), 1)['respiration']['rate_status'], 'THO_CHAM')

    def test_walk_no_invented_low_limit(self):
        p = self.a.build(snapshot(action='DI_BO', rr=11), 0)
        self.assertIsNone(p['respiration']['low_limit_bpm'])

    def test_hr_rest_reference_and_walking_unknown(self):
        self.assertEqual(self.a.build(snapshot(hr=59), 0)['heart_rate']['rate_status'], 'TIM_CHAM')
        self.assertEqual(self.a.build(snapshot(hr=101), 1)['heart_rate']['rate_status'], 'TIM_NHANH')
        p = self.a.build(snapshot(action='DI_BO', hr=110), 2)
        self.assertEqual(p['heart_rate']['rate_status'], 'CHUA_CO_NGUONG_CA_NHAN')

    def test_reference_hr_not_personal_validation(self):
        for t in range(30):
            p = self.a.build(snapshot(t), t)
        self.assertEqual(p['heart_rate']['assessment_state'], 'SO_BO')
        self.assertIn('NGUONG_HR_THAM_CHIEU_CHUA_CA_NHAN_HOA', p['heart_rate']['reasons'])

    def test_confirmation_needs_new_measurement_messages(self):
        s = snapshot()
        for t in range(11):
            p = self.a.build(s, t)
        self.assertEqual(p['respiration']['assessment_state'], 'SO_BO')

    def test_confirmation_10_seconds_unique_rr(self):
        for t in range(11):
            p = self.a.build(snapshot(t), t)
        self.assertEqual(p['respiration']['assessment_state'], 'DU_DIEU_KIEN')

    def test_pose_change_resets_confirmation(self):
        for t in range(12):
            self.a.build(snapshot(t), t)
        p = self.a.build(snapshot(12, action='NGOI'), 12)
        self.assertEqual(p['respiration']['assessment_state'], 'SO_BO')

    def test_rx_session_change_resets_confirmation(self):
        for t in range(12):
            self.a.build(snapshot(t), t)
        s = snapshot(12); s['sources']['rx_session'] = 'R2'
        self.assertEqual(self.a.build(s, 12)['respiration']['assessment_state'], 'SO_BO')

    def test_mixed_window_is_provisional_without_erasing_rr(self):
        s = snapshot(); s['motion']['window_mixed'] = True
        p = self.a.build(s, 0)
        self.assertEqual(p['respiration']['rate_bpm'], 25)
        self.assertEqual(p['respiration']['assessment_state'], 'SO_BO')

    def test_bad_csi_not_irregular_breathing(self):
        s = snapshot(); s['quality'].update(rx_csi_pct=46, rx_max_gap_ms=2400, rx_filter_good_s=40.8)
        for t in range(12):
            s['sources']['rx_seq'] = t
            p = self.a.build(s, t)
        self.assertEqual(p['respiration']['regularity'], UNKNOWN)
        self.assertEqual(p['respiration']['assessment_state'], 'SO_BO')

    def test_missing_rr_not_zero_or_normal(self):
        p = self.a.build(snapshot(rr=None), 0)
        self.assertIsNone(p['respiration']['rate_bpm'])
        self.assertEqual(p['respiration']['rate_status'], UNKNOWN)

    def test_stale_pose_not_reused_for_hr(self):
        s = snapshot(); s['sources']['rr_receive_age_ms'] = 6000; s['respiration']['rr_display_bpm'] = None
        p = self.a.build(s, 0)
        self.assertEqual(p['action'], 'CHUA_RO')
        self.assertEqual(p['heart_rate']['rate_status'], 'CHUA_CO_NGUONG_CA_NHAN')

    def test_unsupported_pose_not_lying(self):
        p = self.a.build(snapshot(action='INVALID'), 0)
        self.assertEqual(p['action'], 'CHUA_RO')
        self.assertIsNone(p['respiration']['high_limit_bpm'])

    def test_human_local_datetime(self):
        p = self.a.build(snapshot(), 0)
        self.assertTrue(p['timestamp'].endswith('+07:00'))
        self.assertIn('/2026 ', p['datetime_local'])

    def test_hr_regularities_always_unknown_for_bpm(self):
        for t, value in enumerate((50, 100, 60, 110, 80)):
            self.assertEqual(self.a.build(snapshot(t, hr=value), t)['heart_rate']['regularity'], UNKNOWN)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load(); self.cfg['assessment']['confirmation_s'] = 0
        self.a = Assessor(self.cfg); self.c = ReviewCollector(self.cfg)

    def step(self, t, **kw):
        return self.c.consume(self.a.build(snapshot(t, **kw), t), t)

    def test_first_report_exactly_300_seconds_not_immediate(self):
        for t in range(300):
            self.assertIsNone(self.step(t))
        report = self.step(300)
        self.assertEqual(report['duration_s'], 300)
        self.assertEqual(report['coverage']['observed_s'], 300)
        self.assertEqual(report['findings_by_action'][0]['respiration']['valid_duration_s'], 300)

    def test_hr_samples_not_duplicated_as_1hz_measurements(self):
        for t in range(301):
            report = self.step(t)
        group = report['findings_by_action'][0]
        self.assertEqual(group['heart_rate']['new_source_samples'], 150)
        self.assertEqual(group['respiration']['new_source_samples'], 300)

    def test_actions_have_separate_statistics(self):
        for t in range(301):
            report = self.step(t, action='NGOI' if t < 150 else 'DI_BO', rr=20 if t < 150 else 28)
        groups = {r['action']: r for r in report['findings_by_action']}
        self.assertEqual(groups['NGOI']['respiration']['median_bpm'], 20)
        self.assertEqual(groups['DI_BO']['respiration']['median_bpm'], 28)
        self.assertEqual(groups['NGOI']['duration_s'], 150)
        self.assertEqual(groups['DI_BO']['duration_s'], 150)

    def test_old_value_during_long_gap_not_300_seconds(self):
        self.step(0)
        report = self.step(300)
        self.assertEqual(report['coverage']['observed_s'], 1.5)
        self.assertEqual(report['coverage']['missing_s'], 298.5)

    def test_all_missing_report_has_no_fake_normal(self):
        for t in range(301):
            report = self.step(t, rr=None, hr=None)
        r = report['findings_by_action'][0]
        self.assertIsNone(r['respiration']['median_bpm'])
        self.assertEqual(r['heart_rate']['rate_status'], UNKNOWN)

    def test_no_backlog_burst_after_sleep(self):
        self.step(0)
        report = self.step(1800)
        self.assertIsNotNone(report)
        self.assertEqual(self.c.skipped_windows, 5)
        self.assertIsNone(self.step(1801))

    def test_summary_provisional_not_confirmed(self):
        for t in range(301):
            s = snapshot(t); s['motion']['window_mixed'] = True
            report = self.c.consume(self.a.build(s, t), t)
        g = report['findings_by_action'][0]['respiration']
        self.assertEqual(g['assessment_state'], 'SO_BO')
        self.assertEqual(g['above_limit_assessed_s'], 0)
        self.assertEqual(g['above_limit_s'], 300)
        self.assertIn('SO_BO', report['summary'])

    def test_high_episode_breaks_on_pose_change(self):
        for t in range(301):
            report = self.step(t, action='NGOI' if t < 100 or t >= 200 else 'DUNG', rr=28)
        groups = {r['action']: r for r in report['findings_by_action']}
        self.assertEqual(groups['NGOI']['respiration']['longest_high_episode_s'], 100)


if __name__ == '__main__':
    unittest.main()
