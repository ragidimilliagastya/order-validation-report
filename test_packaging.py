"""Regression checks for launching the CLI from an unrelated directory."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent


class PackagingTests(unittest.TestCase):
    def run_cli(self, prefix):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'reports'
            env = os.environ.copy()
            env.pop('PYTHONPATH', None)
            result = subprocess.run([*prefix, str(ROOT / 'sample_orders.csv'), '--format', 'json', '--output-dir', str(output)],
                                    cwd=folder, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads((output / 'report.json').read_text(encoding='utf-8'))
            self.assertIn('13 valid', result.stdout)
            self.assertIn('2,546.66', result.stdout)
            self.assertEqual(report['input_file'], 'sample_orders.csv')

    def test_legacy_launcher_from_another_directory(self):
        self.run_cli([sys.executable, str(ROOT / 'main.py')])

    def test_installed_package_from_another_directory(self):
        self.run_cli([sys.executable, '-m', 'order_validation'])


if __name__ == '__main__':
    unittest.main()
