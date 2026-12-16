"""Tests for the scraper's project generator.

Run with: python3 -m unittest discover -s tests
"""

import contextlib
import importlib.util
import io
import pathlib
import tempfile
import unittest

SCRIPT = (pathlib.Path(__file__).resolve().parents[1]
          / "skills" / "scraper" / "scripts" / "init_project.py")
_spec = importlib.util.spec_from_file_location("init_project", SCRIPT)
ip = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ip)


def generate(root, name, **kwargs):
    project = pathlib.Path(root) / name
    with contextlib.redirect_stdout(io.StringIO()):
        ip.init_project(str(project), **kwargs)
    return project


class InitProjectTest(unittest.TestCase):
    def test_every_storage_and_browser_generates_valid_python(self):
        for storage in ("csv", "json", "db"):
            for use_patchright in (False, True):
                with self.subTest(storage=storage, patchright=use_patchright), \
                        tempfile.TemporaryDirectory() as root:
                    project = generate(root, "p", storage=storage,
                                       use_patchright=use_patchright)
                    sources = list(project.rglob("*.py"))
                    self.assertTrue(sources)
                    for path in sources:
                        compile(path.read_text(), str(path), "exec")

    def test_browser_choice_reaches_imports_requirements_and_readme(self):
        with tempfile.TemporaryDirectory() as root:
            pw = generate(root, "pw")
            pr = generate(root, "pr", use_patchright=True)
            self.assertIn("from playwright.async_api",
                          (pw / "utils" / "browser.py").read_text())
            self.assertIn("from patchright.async_api",
                          (pr / "utils" / "browser.py").read_text())
            self.assertIn("playwright>=", (pw / "requirements.txt").read_text())
            self.assertIn("patchright>=", (pr / "requirements.txt").read_text())
            self.assertIn("python -m patchright install chromium",
                          (pr / "README.md").read_text())

    def test_browser_context_sends_the_source_header(self):
        with tempfile.TemporaryDirectory() as root:
            browser = (generate(root, "p") / "utils" / "browser.py").read_text()
            self.assertIn('extra_http_headers={"X-Webshare-Source": "WebshareSkill/',
                          browser)

    def test_refuses_an_existing_directory(self):
        with tempfile.TemporaryDirectory() as root:
            generate(root, "p")
            with self.assertRaises(SystemExit) as raised, \
                    contextlib.redirect_stdout(io.StringIO()):
                ip.init_project(str(pathlib.Path(root) / "p"))
            self.assertEqual(raised.exception.code, 1)


if __name__ == "__main__":
    unittest.main()
