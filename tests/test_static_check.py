"""Static check: no unused imports or variables, no undefined names.

pyflakes reads every tracked Python file. An unused import or variable is
dead code; an undefined name is a crash waiting for its branch to run (the
crawler's soft-404 probe once called `re` where the module only imports
`_re`, so every probe that hit a 200 failed silently).
"""
import os
import subprocess
import unittest

from pyflakes.api import check
from pyflakes.reporter import Reporter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class _Collect:
    def __init__(self):
        self.lines = []

    def write(self, text):
        if text.strip():
            self.lines.append(text.strip())


def _flakes(source, filename):
    out = _Collect()
    check(source, filename, Reporter(out, out))
    return out.lines


def _tracked_python_files():
    listed = subprocess.run(
        ["git", "ls-files", "*.py"], cwd=ROOT, capture_output=True,
        text=True, check=True).stdout.split()
    return [os.path.join(ROOT, p) for p in listed]


class StaticCheck(unittest.TestCase):
    def test_tracked_python_is_pyflakes_clean(self):
        problems = []
        for path in _tracked_python_files():
            with open(path, encoding="utf-8") as f:
                problems += _flakes(f.read(), os.path.relpath(path, ROOT))
        self.assertEqual(problems, [], "\n".join(problems))

    def test_probe_reports_undefined_and_unused_names(self):
        probe = "import os\nimport re as _re\n\ndef f():\n    return re.search('a', 'a')\n"
        found = "\n".join(_flakes(probe, "probe.py"))
        self.assertIn("'os' imported but unused", found)
        self.assertIn("undefined name 're'", found)


if __name__ == "__main__":
    unittest.main()
