"""Synthetic design_studio jobs only. No host, network or system changes."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import watch_job as w

SCRIPT = b'# unique ticket f6e89024\n'
SHA = hashlib.sha256(SCRIPT).hexdigest()
ID = '20261230-112233-aabbccdd'
NEXT = '20261230-112234-55667788'
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')


class TestWatch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.host = self.base / 'work' / 'blender'
        self.host.mkdir(parents=True)
        self.out = self.base / '独立观察'
        self.index = self.out / 'index.html'

    def job(self, name=ID, script=SCRIPT):
        job = self.host / name
        job.mkdir()
        (job / 'input.py').write_bytes(script)
        return job

    def finish(self, folder, **changes):
        r = dict(host='blender', directory=str(folder), job=folder.name, sha256=SHA, ok=True, native=['demo.blend'])
        r.update(changes)
        (folder / 'receipt.json').write_text(json.dumps(r), encoding='utf-8')

    def command(self, *args):
        return [sys.executable, '-I', '-B', '-X', 'utf8', str(ROOT / 'scripts' / 'watch_job.py'),
                '--work', str(self.host.parent), '--host', 'blender', '--out', str(self.out), *args]

    def page(self):
        return self.index.read_text('utf-8')

    def test_observe_from_ready_to_success(self):
        stale = self.job()
        w.studio_stage(stale, 90, 'NOT_OURS')
        with subprocess.Popen(self.command('--sha256', SHA, '--timeout', '8'), stdout=subprocess.PIPE,
                              encoding='utf-8') as proc:
            self.assertEqual(json.loads(proc.stdout.readline())['ready'], str(self.index))
            self.assertIn('http-equiv="refresh"', self.page())
            other = self.job('20261230-112235-00000000', b'not our input')
            w.studio_stage(other, 10, 'NOT_OURS')
            current = self.job(NEXT)
            (current / 'step.png').write_bytes(PNG)
            w.studio_stage(current, 40, '主体 <script>', 'step.png')
            (current / 'blender.log').write_text('x' * 5000 + '\n<img src="http://example">', encoding='utf-8')
            for _ in range(30):
                if '40%' in self.page():
                    break
                time.sleep(.1)
            live = self.page()
            self.assertIn('40%', live)
            self.assertIn('data:image/png;base64,', live)
            self.assertNotIn('NOT_OURS', live)
            self.assertNotIn('<script>', live)
            self.assertNotIn('<img src="http', live)
            self.assertNotIn('x' * 200, live)
            (current / 'demo.blend').write_bytes(b'B' * 129)
            self.finish(current)
            tail, _ = proc.communicate(timeout=6)
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(json.loads(tail)['job'], NEXT)
            self.assertIn('100%', self.page())
            self.assertNotIn('http-equiv="refresh"', self.page())

    def test_receipt_fail_closed(self):
        job = self.job()
        for edits, state in [({}, 'unknown'), ({'ok': False}, 'failed'),
                             ({'ok': False, 'cancelled': True}, 'cancelled'),
                             ({'job': NEXT}, 'unknown'), ({'host': 'max'}, 'unknown'),
                             ({'sha256': 'a' * 64}, 'unknown'), ({'directory': str(self.base)}, 'unknown'),
                             ({'native': ['../escape.blend']}, 'unknown')]:
            self.finish(job, **edits)
            self.assertEqual(w.receipt(job, 'blender', SHA)[0], state)
        (job / 'receipt.json').write_bytes(b'{"ok":')
        self.assertEqual(w.receipt(job, 'blender', SHA)[0], 'unknown')

    def test_conflict_and_invalid_previews(self):
        job = self.job()
        self.job(NEXT)
        with self.assertRaises(ValueError):
            w.match(self.host, 'blender', set(), SHA)
        (self.host / 'other.png').write_bytes(PNG)
        (job / 'fake.png').write_bytes(b'<svg>bad</svg>')
        for name in ('../other.png', 'fake.png', 'input.py', 'file:///x.jpg', [], 'x:foo.png'):
            self.assertIsNone(w.image_data(job, name))
        with self.assertRaises(ValueError):
            w.studio_stage(job, 100, '伪完成')
        w.studio_stage(job, 30, '正常进度')
        w.studio_stage(job, 5, '逆序上报')
        with (job / '_stages.jsonl').open('ab') as f:
            f.write(b'broken\n{"percent":')
        self.assertEqual([e['percent'] for e in w.stages(job)], [30])

    def test_stop_does_not_touch_job(self):
        job = self.job()
        before = list(job.iterdir())
        with subprocess.Popen(self.command('--job', ID, '--timeout', '5'), stdout=subprocess.PIPE,
                              encoding='utf-8') as proc:
            self.assertTrue(json.loads(proc.stdout.readline())['ready'])
            (self.out / 'STOP').touch()
            tail, _ = proc.communicate(timeout=5)
            self.assertEqual(json.loads(tail)['state'], 'stopped')
            self.assertEqual(proc.returncode, 3)
        self.assertEqual(before, list(job.iterdir()))

    def test_timeout_and_refuse_overwrite(self):
        cmd = self.command('--job', ID, '--timeout', '1')
        result = subprocess.run(cmd, capture_output=True, timeout=6)
        self.assertEqual(result.returncode, 2)
        self.assertIn('状态未知', self.page())
        self.assertNotIn('http-equiv="refresh"', self.page())
        old = self.page()
        self.assertEqual(subprocess.run(cmd, capture_output=True, timeout=4).returncode, 2)
        self.assertEqual(self.page(), old)


if __name__ == '__main__':
    unittest.main()
