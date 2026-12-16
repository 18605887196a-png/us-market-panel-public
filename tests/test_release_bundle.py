from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_release import build_release  # noqa: E402
from check_release import REQUIRED, validate_release  # noqa: E402


class ReleaseBundleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="us-market-panel-release-test-")
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)

    def build(self, name: str = "bundle", overwrite: bool = False) -> Path:
        return build_release(self.tmp / name, overwrite=overwrite)

    def test_build_has_exactly_six_files_and_matches_reviewed_root_snapshot(self) -> None:
        bundle = self.build()
        self.assertEqual(set(path.name for path in bundle.iterdir()), set(REQUIRED))
        self.assertTrue(all(path.is_file() and not path.is_symlink() for path in bundle.iterdir()))
        for name in REQUIRED:
            with self.subTest(file=name):
                self.assertEqual((bundle / name).read_bytes(), (ROOT / name).read_bytes())
        self.assertEqual(validate_release(bundle, strict=True), [])

    def test_signal_json_is_blank_privacy_safe_template(self) -> None:
        bundle = self.build()
        payload = json.loads((bundle / "overseas-signal.json").read_text(encoding="utf-8"))
        self.assertEqual(payload["schema_version"], 1)
        self.assertEqual(payload["snapshot_type"], "privacy_safe_template")
        self.assertIsNone(payload["as_of"])
        self.assertIsNone(payload["generated_at"])
        self.assertIsNone(payload["source"])
        self.assertEqual(payload["signals"], [])
        for placeholder in ("domestic-100w.html", "overseas-100w.html"):
            text = (bundle / placeholder).read_text(encoding="utf-8")
            with self.subTest(file=placeholder):
                self.assertIn('name="panel-account-placeholder" content="safe-template"', text)
                self.assertNotIn("DIVO", text.upper())
                self.assertNotIn("SPMO", text.upper())
                self.assertNotIn("budget_cny", text)
                self.assertNotIn("per_trade_cny", text)

    def test_repeated_builds_are_byte_for_byte_deterministic(self) -> None:
        first = self.build("first")
        second = self.build("second")
        first_bytes = {path.name: path.read_bytes() for path in first.iterdir()}
        second_bytes = {path.name: path.read_bytes() for path in second.iterdir()}
        self.assertEqual(first_bytes, second_bytes)

    def test_existing_bundle_is_not_overwritten_without_explicit_flag(self) -> None:
        output = self.tmp / "existing"
        output.mkdir()
        marker = output / "index.html"
        marker.write_text("keep me", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            build_release(output)
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep me")

    def test_overwrite_refuses_unrelated_files_without_changing_them(self) -> None:
        output = self.tmp / "contaminated"
        output.mkdir()
        unrelated = output / "private-notes.txt"
        unrelated.write_text("preserve", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unrelated files"):
            build_release(output, overwrite=True)
        self.assertEqual(unrelated.read_text(encoding="utf-8"), "preserve")
        self.assertEqual(list(output.iterdir()), [unrelated])

    def test_overwrite_replaces_an_existing_six_file_bundle(self) -> None:
        output = self.build("replaceable")
        (output / "index.html").write_text("old content", encoding="utf-8")
        result = build_release(output, overwrite=True)
        self.assertEqual(result, output)
        self.assertEqual(validate_release(output, strict=True), [])
        self.assertEqual((output / "index.html").read_bytes(), (ROOT / "index.html").read_bytes())

    def test_builder_rejects_repository_root_as_output(self) -> None:
        with self.assertRaisesRegex(ValueError, "repository root"):
            build_release(ROOT)


if __name__ == "__main__":
    unittest.main()
