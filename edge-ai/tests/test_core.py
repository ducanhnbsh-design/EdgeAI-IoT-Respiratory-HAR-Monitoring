import copy
import json
import math
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from edgeai.config import load
from edgeai import codec
from edgeai.engine import Engine
from edgeai.ble import Band
from edgeai.demo import packets
from edgeai.analysis import wave_analysis,statistics
from edgeai.ai import validate
from edgeai.storage import Store

BASE=1793232000000

def fixture(t=0):return packets(t,BASE,'edgeRR','heart_rate/data')[0][1]
def wfixture(t=0):return next(p for k,p in packets(t,BASE,'edgeRR','heart_rate/data') if p.get('type')=='wave')

class CodecTests(unittest.TestCase):
    def test_legacy_result(self):self.assertEqual(codec.result(fixture())['rr'],19)
    def test_nested_result(self):
        p=dict(respiration={'rr_bpm':22.3,'raw_bpm':22,'valid':True,'held':False},device={'state':'NGOI'},signal_quality={'csi_pct':70},alarm={'buzzer_on':True})
        r=codec.result(p);self.assertEqual(r['rr'],22.3);self.assertTrue(r['valid']);self.assertTrue(r['alarm']['buzzer_on'])
    def test_scale_wave(self):
        rows,_=codec.wave(wfixture());self.assertEqual(rows[0]['az'],1);self.assertAlmostEqual(rows[0]['csi'],wfixture()['csi_filtered'][0]*.001)
    def test_nested_wave(self):
        p=wfixture();c=copy.deepcopy(p);c['csi']={'scale':c.pop('csi_scale'),'filtered':c.pop('csi_filtered'),'channel':8};c['imu']={'scale_g':c.pop('acc_scale_g'),'ax':c.pop('ax'),'ay':c.pop('ay'),'az':c.pop('az')}
        self.assertEqual(codec.wave(c)[0],codec.wave(p)[0])
    def test_missing_scale_rejected(self):
        p=wfixture();del p['acc_scale_g']
        with self.assertRaises(ValueError):codec.wave(p)
    def test_invalid_length(self):
        p=wfixture();p['ax']=[]
        with self.assertRaises(ValueError):codec.wave(p)
    def test_invalid_csi_flag(self):
        p=wfixture();p['flags'][0]=2;self.assertIsNone(codec.wave(p)[0][0]['csi'])
    def test_held_with_observed_samples(self):
        p=wfixture();p['flags'][0]=7;p['csi_count'][0]=3;self.assertTrue(codec.wave(p)[0][0]['valid'])
    def test_no_observed_csi(self):
        p=wfixture();p['csi_count'][0]=0;self.assertFalse(codec.wave(p)[0][0]['valid'])
    def test_clipping(self):
        p=wfixture();p['flags'][0]=11;self.assertIsNone(codec.wave(p)[0][0]['ax'])
    def test_spectrum_scale(self):
        p=packets(0,BASE,'edgeRR','heart_rate/data')[-1][1];s=codec.spectrum(p)
        self.assertEqual(s['peak_bpm'],19);self.assertAlmostEqual(s['power'][0],p['power'][0]*.1)
    def test_phase_scale(self):
        p=packets(0,BASE,'edgeRR','heart_rate/data')[-1][1];p['phase'][0]=1000
        self.assertEqual(codec.spectrum(p)['phase_rad'][0],1)
    def test_invalid_spectrum_preserved(self):self.assertFalse(codec.spectrum({'valid':False})['valid'])
    def test_json_nan_rejected(self):
        with self.assertRaises(ValueError):codec.decode('{"x":NaN}')
    def test_bool_not_number(self):self.assertIsNone(codec.number(True))
    def test_nonfinite_out_null(self):self.assertEqual(json.loads(codec.dumps({'v':float('nan')})),{'v':None})

class EngineTests(unittest.TestCase):
    def setUp(self):self.cfg=load();self.e=Engine(self.cfg,'SYNTHETIC')
    def put(self,p,t=1,topic='edgeRR',retained=False):return self.e.ingest(topic,p,BASE+t*1000,float(t),retained)
    def test_duplicate_not_fresh(self):
        p=fixture();self.put(p);self.assertFalse(self.put(p,10));self.assertEqual(self.e.last_rr['mono'],1)
    def test_conflicting_duplicate(self):
        p=fixture();self.put(p);p['RR_EST']=30;self.assertFalse(self.put(p,2));self.assertEqual(self.e.metrics['rejected'],1)
    def test_history(self):
        p=fixture();p['history']=True;self.assertFalse(self.put(p));self.assertIsNone(self.e.last_rr)
    def test_retained(self):self.assertFalse(self.put(fixture(),retained=True))
    def test_foreign_device(self):
        p=fixture();p['device_id']='OTHER';self.assertFalse(self.put(p));self.assertEqual(self.e.metrics['foreign_device'],1)
    def test_out_of_order(self):self.put(fixture(4),5);self.assertFalse(self.put(fixture(1),6))
    def test_new_session_clears(self):
        self.put(fixture());self.put(wfixture());p=fixture(1);p['session']=3;self.put(p,2)
        self.assertEqual(len(self.e.rr),1);self.assertEqual(len(self.e.waves),0)
    def test_retired_session_rejected(self):
        self.put(fixture());p=fixture(1);p['session']=3;self.put(p,2);self.assertFalse(self.put(fixture(2),3))
    def test_stale_rr_null(self):
        self.put(fixture());s=self.e.snapshot(BASE+10000,10);self.assertIsNone(s['respiration']['rr_display_bpm']);self.assertEqual(s['respiration']['rr_last_received_bpm'],19)
    def test_held_not_new_rr(self):
        p=fixture();p['held']=True;self.put(p);self.assertIsNone(self.e.snapshot(BASE+1000,1)['respiration']['rr_display_bpm'])
    def test_packet_old_age(self):
        p=fixture();p['result_age_ms']=4000;self.put(p);self.assertFalse(self.e.last_rr['usable'])
    def test_threshold_exact(self):
        p=fixture();p['RR_EST']=21;self.put(p);self.assertFalse(self.e.snapshot(BASE+1000,1)['alert']['rr_above_limit'])
    def test_threshold_above(self):
        p=fixture();p['RR_EST']=21.01;self.put(p);self.assertTrue(self.e.snapshot(BASE+1000,1)['alert']['rr_above_limit'])
    def test_unknown_pose_no_limit(self):
        p=fixture();p['action']='CHUA_RO';self.put(p);self.assertIsNone(self.e.snapshot(BASE+1000,1)['alert']['active_rr_upper_limit_bpm'])
    def test_no_fake_buzzer_state(self):
        p=fixture();del p['buzzer_on'];self.put(p);self.assertIsNone(self.e.snapshot(BASE+1000,1)['alert']['esp3_reported']['buzzer_on'])
    def test_delta_only_new(self):
        self.put(wfixture());self.assertEqual(self.e.snapshot(BASE+1000,1)['charts']['wave']['n'],10)
        self.assertEqual(self.e.snapshot(BASE+2000,2)['charts']['wave']['n'],0)
    def test_missing_wave_gap(self):
        self.put(wfixture(0),1);self.put(wfixture(2),3);s=self.e.snapshot(BASE+3000,3)
        self.assertEqual(len(self.e.waves),20);self.assertGreater(s['quality']['max_wave_gap_ms'],0)
    def test_wave_valid_coverage(self):
        p=wfixture();p['flags'][0]=2;self.put(p);q=self.e.snapshot(BASE+1000,1)['quality']
        self.assertEqual(q['wave_coverage_pct'],1.5);self.assertEqual(q['wave_coverage_observed_span_pct'],90);self.assertFalse(q['wave_window_ready'])
    def test_wrap_uptime(self):
        self.assertEqual(self.e.unwrap(2**32-10),2**32-10);self.assertEqual(self.e.unwrap(90),2**32+90)
    def test_hr_same_bpm_new_sample(self):
        for i in (1,2):self.put(dict(heart_rate=70,timestamp_ms=BASE+i*3000,seq=i,session_id='HR'),i*3,'heart_rate/data')
        self.assertEqual(len(self.e.hr),2)
    def test_hr_duplicate(self):
        p=dict(heart_rate=70,timestamp_ms=BASE+1000);self.put(p,1,'heart_rate/data');self.assertFalse(self.put(p,2,'heart_rate/data'))
    def test_hr_suspect_preserved(self):
        self.put(dict(heart_rate=166,timestamp_ms=BASE+1000),1,'heart_rate/data');s=self.e.snapshot(BASE+1000,1)
        self.assertEqual(s['heart_rate']['last_received_bpm'],166);self.assertIsNone(s['heart_rate']['latest_bpm'])
    def test_hr_stale_time(self):self.assertFalse(self.put(dict(heart_rate=70,timestamp_ms=BASE-50000),1,'heart_rate/data'))
    def test_hr_future_time(self):self.assertFalse(self.put(dict(heart_rate=70,timestamp_ms=BASE+50000),1,'heart_rate/data'))
    def test_empty_snapshot_valid_json(self):self.assertIn('null',codec.dumps(self.e.snapshot(BASE,0)))
    def test_spectrum_stale_not_compared(self):
        p=packets(0,BASE,'edgeRR','heart_rate/data')[-1][1];self.put(p);self.assertIsNone(self.e.snapshot(BASE+40000,40)['comparison']['spectral_rr_bpm'])
    def test_source_legacy_device_assumed(self):
        self.put(fixture());self.assertTrue(self.e.snapshot(BASE+1000,1)['sources']['rx_device_assumed'])

class BandTests(unittest.TestCase):
    def setUp(self):
        self.b=Band(load()['ble'],'TEST');self.dev=SimpleNamespace(address=load()['ble']['mac']);self.adv=SimpleNamespace(service_data={},manufacturer_data={1:bytes([2,2,1,70])+bytes(20)})
    def test_millisecond_timestamp(self):self.assertEqual(self.b.packet(self.dev,self.adv,BASE+123,0)['timestamp_ms'],BASE+123)
    def test_timezone(self):self.assertTrue(self.b.packet(self.dev,self.adv,BASE,0)['received_at_local'].endswith('+07:00'))
    def test_measurement_time_unknown(self):self.assertIsNone(self.b.packet(self.dev,self.adv,BASE,0)['measurement_timestamp_ms'])
    def test_rate_limit_monotonic(self):
        self.b.packet(self.dev,self.adv,BASE,0);self.assertIsNone(self.b.packet(self.dev,self.adv,BASE+5000,1))
        self.assertIsNotNone(self.b.packet(self.dev,self.adv,BASE-10000,2))
    def test_suspect_not_erased(self):
        self.adv.manufacturer_data[1]=bytes([2,2,1,166])+bytes(20);p=self.b.packet(self.dev,self.adv,BASE,0)
        self.assertEqual(p['heart_rate'],166);self.assertFalse(p['valid'])

class SignalTests(unittest.TestCase):
    def rows(self):
        return [dict(csi=math.sin(2*math.pi*.3*i/10),source_ms=i*100,unwrapped_ms=i*100,
            ax=0,ay=0,az=1,valid=True,acc_valid=True) for i in range(600)]
    def test_known_sine(self):
        a=wave_analysis(self.rows(),100,load()['analysis']);self.assertAlmostEqual(a['spectral_rr_bpm'],18,delta=1)
        self.assertAlmostEqual(a['median_period_s'],60/18,delta=.15)
    def test_gap_not_interpolated(self):
        rows=self.rows();rows=[r for r in rows if r['source_ms']<20000 or r['source_ms']>40000]
        a=wave_analysis(rows,100,load()['analysis']);self.assertEqual(a['regularity_state'],'CHUA_DANH_GIA')
    def test_flat(self):
        rows=self.rows()
        for r in rows:r['csi']=1
        self.assertIsNone(wave_analysis(rows,100,load()['analysis'])['median_period_s'])
    def test_sd_not_hrv(self):self.assertAlmostEqual(statistics([10,20,30])['sd_bpm'],10)

class AIAndStorageTests(unittest.TestCase):
    def test_valid_ai(self):self.assertTrue(validate(dict(summary='Dữ liệu đang thiếu.',findings=[],suggested_checks=[]))['summary'].startswith('[Suy luận]'))
    def test_ai_missing_keys(self):
        with self.assertRaises(ValueError):validate({'summary':'x'})
    def test_ai_unsupported_diagnosis(self):
        with self.assertRaises(ValueError):validate(dict(summary='Rung nhĩ.',findings=[],suggested_checks=[]))
    def test_ai_missing_evidence(self):
        with self.assertRaises(ValueError):validate(dict(summary='x',findings=[dict(code='DU_LIEU',evidence_keys=[],text='x')],suggested_checks=[]))
    def test_storage_roundtrip(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as d:
            s=Store(d);s.start();s.put('output','edgeAI',BASE,{'v':None});s.close()
            self.assertEqual(json.loads(Path(d,'chart_snapshots.jsonl').read_text()),{'v':None})
            # sqlite3.Connection.__exit__ commits/rolls back; it does not close.
            # Windows cannot remove the temporary database until close() runs.
            with closing(sqlite3.connect(Path(d,'edgeai.sqlite3'))) as db:
                self.assertEqual(db.execute('select count(*) from records').fetchone()[0],1)
            with self.assertRaises(sqlite3.ProgrammingError):
                db.execute('SELECT 1')

if __name__=='__main__':unittest.main()
