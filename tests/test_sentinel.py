import json, tempfile, unittest
from pathlib import Path
from src.sentinel_minion import inspect_openminion_runtime, run_audit, scan_repository_files

class TestSentinelMinion(unittest.TestCase):
    def test_runtime_diagnostics(self):
        data = json.loads(inspect_openminion_runtime())
        self.assertEqual(data['openminion_version'], '0.1.26')

    def test_detects_exposed_env_and_secret(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / '.env').write_text('API_KEY=secret123\n', encoding='utf-8')
            (p / 'app.py').write_text('key = "AIzaSyDummyKeyForSecurityScannerTest1234567"\n', encoding='utf-8')
            res = json.loads(scan_repository_files(tmp))
            issues = [f['issue'] for f in res['raw_findings']]
            self.assertTrue(any('.env' in i for i in issues))
            self.assertTrue(any('Google/Gemini' in i for i in issues))

    def test_echo_end_to_end_session(self):
        out = run_audit('.', mode='echo', session_id='test-sentinel-suite-01')
        self.assertEqual(out['status'], 'ok')
        self.assertEqual(out['session_id'], 'test-sentinel-suite-01')

if __name__ == '__main__':
    unittest.main()
