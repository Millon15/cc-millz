"""Exercise both installations through the CLI, without a live agterm session."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/annotate-document"
STUB = """
def build_page(webrev, data):
    return 'ADAPTED ' + str(webrev.__file__) + ' ' + data.title
"""


class LauncherTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.source = self.root / "plan.md"
        self.source.write_text("# Example\n")
        self.output = self.root / "page.html"

    def install(self, exported=False, adapter=STUB):
        scripts = self.root / ("_plugin/scripts" if exported else "scripts")
        (scripts / "graphics").mkdir(parents=True)
        self.launcher = scripts / "webrev.py"
        shutil.copy(PLUGIN / "scripts/webrev.py", self.launcher)
        if adapter:
            (scripts / "graphics/webrev_graphics.py").write_text(adapter)
        skill = self.root if exported else self.root / "skills/webrev"
        shutil.copytree(PLUGIN / "skills/webrev", skill, dirs_exist_ok=True)
        self.vendor = skill / "scripts/webrev.py"

    def call(self, *args, code=0, **env):
        result = subprocess.run([self.launcher, *args], cwd=self.root, capture_output=True, text=True,
                                env=dict(PATH=os.environ["PATH"], TMPDIR=str(self.root), **env))
        self.assertEqual(result.returncode, code, result.stderr)
        return result.stderr

    def check_render(self):
        self.call("render", self.source, self.output, "--title", "Plan")
        self.assertEqual(self.output.read_text(), f"ADAPTED {self.vendor} Plan")

    def test_lone_plugin(self):
        self.install()
        self.check_render()

    def test_export(self):
        self.install(exported=True)
        self.check_render()

    def test_missing_vendor_names_both_layouts(self):
        scripts = self.root / "plugin/scripts"
        scripts.mkdir(parents=True)
        self.launcher = scripts / "webrev.py"
        shutil.copy(PLUGIN / "scripts/webrev.py", self.launcher)
        error = self.call("render", self.source, self.output, code=1)
        self.assertIn(str(self.root / "plugin/skills/webrev/scripts/webrev.py"), error)
        self.assertIn(str(self.root / "scripts/webrev.py"), error)

    def test_import_failure_falls_back_with_one_warning(self):
        self.install(adapter="raise ImportError('missing asset')")
        error = self.call("render", self.source, self.output)
        self.assertEqual(error.splitlines(), ["webrev: graphics off: missing asset"])
        self.assertIn("# Example", self.output.read_text())

    def test_review_and_fit(self):
        self.install()
        with self.vendor.open("a") as vendor:
            vendor.write("""
def review(file, opts):
    render(file, file.with_suffix('.html'))
    return 7
""")
        self.call("review", self.source, code=7)
        self.assertTrue(self.source.with_suffix(".html").read_text().startswith("ADAPTED "))
        self.call("review", self.source, "--fit", code=7)
        self.assertIn("# Example", self.source.with_suffix(".html").read_text())

    def test_html_preview_uses_native_template(self):
        self.install()
        html = self.root / "sample.html"
        html.write_text("<p>Hello</p>")
        self.call("render", html, self.output, "--render")
        self.assertNotIn("ADAPTED ", self.output.read_text())


if __name__ == "__main__":
    unittest.main()
