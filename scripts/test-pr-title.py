"""Exercise the actual PR-title workflow shell with untrusted titles."""

import os
from pathlib import Path
import subprocess
import textwrap
import unittest


WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/pr-title.yml"
SCRIPT = textwrap.dedent(WORKFLOW.read_text(encoding="utf-8").split("        run: |\n", 1)[1])


class TitleTest(unittest.TestCase):
    def test_titles(self):
        cases = {
            "feat: add model search": True,
            "fix: correct pricing": True,
            "refactor(api)!: change response": True,
            "feat!: breaking change": True,
            "feat: $(exit 42)": True,
            "$(exit 42)": False,
            "unknown: description": False,
            "feat: ": False,
            "feat:    ": False,
            "feat(scope):": False,
            "feat(): empty scope": False,
            "feat:description": False,
        }
        for title, accepted in cases.items():
            with self.subTest(title=title):
                result = subprocess.run(
                    ["bash", "-e", "-o", "pipefail", "-c", SCRIPT],
                    env={**os.environ, "PR_TITLE": title},
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode == 0, accepted, result.stderr)
                if not accepted:
                    self.assertEqual(result.returncode, 1)


if __name__ == "__main__":
    unittest.main()
