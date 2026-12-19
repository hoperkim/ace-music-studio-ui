import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import studio_update as u


class Updates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = self.root / "base", self.root / "python"
        self.info = dict(tag_name="v0.3.10", draft=False, prerelease=False,
                         assets=[dict(name=u.ASSET, digest="sha256:" + "0"*64)])

    def test_release_filter(self):
        self.assertGreater(u.number("0.3.10"), u.number("0.3.9"))
        self.assertFalse(u.confirm("0.3.10", self.info))
        self.assertFalse(u.confirm("0.4.0", self.info))
        self.assertFalse(u.confirm("0.3.0", dict(self.info, prerelease=True)))
        with self.assertRaises(ValueError):
            u.confirm("0.3.0", dict(self.info, tag_name="v0.4.0-beta"))

    @patch.dict(os.environ, ACEMUSIC_SKIP_UPDATE="0")
    @patch.object(u, "install")
    @patch.object(u, "confirm", return_value=False)
    @patch.object(u, "latest")
    def test_decline_and_offline(self, latest, confirm, install):
        self.assertEqual(u.choose(*self.base, self.root), self.base)
        latest.side_effect = TimeoutError()
        self.assertEqual(u.choose(*self.base, self.root), self.base)
        install.assert_not_called()

    @patch.dict(os.environ, ACEMUSIC_SKIP_UPDATE="0")
    @patch.object(u, "confirm", return_value=True)
    @patch.object(u, "latest")
    @patch.object(u, "fetch")
    @patch.object(u.subprocess, "run")
    @patch.object(u.subprocess, "check_output")
    def test_upgrade_and_failed_retry(self, cli, run, fetch, latest, confirm):
        latest.return_value = self.info
        staged = self.root / "staged"
        staged.write_bytes(b"verified")
        fetch.return_value = staged
        py = self.root / "new-python"
        py.touch()
        cli.side_effect = [b"acemusic 0.3.10", b"help", json.dumps(dict(python=str(py))),
                           b'{"remaining_bytes":0}']
        result = u.choose(*self.base, self.root)
        self.assertEqual(result[1], py)
        self.assertEqual(result[0].read_bytes(), b"verified")
        fetch.side_effect = ValueError("bad download")
        latest.return_value = dict(self.info, tag_name="v0.4.0")
        self.assertEqual(u.choose(*self.base, self.root), result)
        with patch.dict(os.environ, ACEMUSIC_SKIP_UPDATE="1"):
            self.assertEqual(u.choose(*self.base, self.root), result)
            result[0].write_bytes(b"tampered")
            self.assertEqual(u.choose(*self.base, self.root), self.base)
