"""HTTP Ollama giả lập: kiểm tra đường gọi, không đánh giá Qwen thật."""
import copy
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from edgeai.config import load
from edgeai.assessment import Assessor
from edgeai.review import ReviewCollector
from edgeai.review_ai import ReviewWorker, validate_summary
from test_assessment import snapshot


def report_fixture():
    cfg = load(); a = Assessor(cfg); collector = ReviewCollector(cfg)
    for t in range(301):
        report = collector.consume(a.build(snapshot(t), t), t)
    return cfg, report


class ReviewAITests(unittest.TestCase):
    def test_unseen_number_rejected(self):
        cfg, report = report_fixture()
        with self.assertRaises(ValueError):
            validate_summary({'summary': 'RR trung vị 181.27.'}, report)

    def test_diagnosis_rejected(self):
        cfg, report = report_fixture()
        with self.assertRaises(ValueError):
            validate_summary({'summary': 'Rung nhĩ.'}, report)

    def test_disabled_uses_algorithm_without_fake_llm(self):
        cfg, report = report_fixture(); cfg['ai']['enabled'] = False
        worker = ReviewWorker(cfg['ai']); worker.start()
        try:
            worker.submit(report); result = worker.ready.get(timeout=3)
            self.assertEqual(result['ai_review']['status'], 'TAT_LLM_THONG_KE_THUAT_TOAN')
            self.assertEqual(result['summary'], report['summary'])
        finally:
            worker.close()

    def test_http_schema_and_immutable_statistics(self):
        cfg, report = report_fixture(); cfg['ai']['allow_demo'] = True
        requests = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                requests.append(payload)
                body = json.dumps({'done': True, 'message': {'content': json.dumps({'summary': 'DUNG: RR trung vị 25 nhịp/phút; cần đối chiếu chất lượng dữ liệu.'})}}).encode()
                self.send_response(200); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        cfg['ai']['url'] = f'http://127.0.0.1:{server.server_port}/api/chat'
        worker = ReviewWorker(cfg['ai']); worker.start()
        try:
            original = copy.deepcopy(report['findings_by_action'])
            worker.submit(report); result = worker.ready.get(timeout=4)
            self.assertEqual(result['ai_review']['status'], 'DA_PHAN_TICH')
            self.assertEqual(result['findings_by_action'], original)
            self.assertEqual(len(requests), 1)
            self.assertFalse(requests[0]['think']); self.assertFalse(requests[0]['stream'])
            self.assertIn('format', requests[0])
            context = json.loads(requests[0]['messages'][-1]['content'])
            self.assertNotIn('subject_id', context)
            self.assertEqual(context['duration_s'], 300)
        finally:
            worker.close(); server.shutdown(); server.server_close(); thread.join(timeout=2)

    def test_network_error_preserves_statistics(self):
        cfg, report = report_fixture(); cfg['ai']['allow_demo'] = True
        worker = ReviewWorker(cfg['ai'])
        with patch('edgeai.review_ai.urllib.request.urlopen', side_effect=OSError('TEST_ENDPOINT_DOWN')):
            worker.start()
            try:
                worker.submit(report); result = worker.ready.get(timeout=3)
                self.assertEqual(result['ai_review']['status'], 'LOI_LLM_DUNG_THONG_KE_THUAT_TOAN')
                self.assertEqual(result['findings_by_action'], report['findings_by_action'])
                self.assertEqual(result['summary'], report['summary'])
            finally:
                worker.close()


if __name__ == '__main__':
    unittest.main()
