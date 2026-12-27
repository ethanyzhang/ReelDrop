import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import app


class PostTests(unittest.TestCase):
    def test_post_links(self):
        for url in (
            "https://www.instagram.com/p/Test_ID-123/",
            "https://instagram.com/p/Test_ID-123?igsh=abc#xyz",
            "https://m.instagram.com/user.name/p/Test_ID-123/",
        ):
            self.assertEqual(app.shortcode(url), "Test_ID-123")

    def test_other_links(self):
        for url in (
            None,
            "",
            "http://instagram.com/p/Abcdef/",
            "https://instagram.com/reel/Abcdef/",
            "https://example.com/p/Abcdef/",
            "https://instagram.com/p/Abcdef/further",
        ):
            with self.assertRaises(app.Problem):
                app.shortcode(url)

    def test_unavailable(self):
        for reason, message in (
            ("login required", "登录"),
            ("no video", "没有找到视频"),
            ("larger than max-filesize", "512 MB"),
        ):
            with (
                patch.object(
                    app,
                    "run",
                    return_value=SimpleNamespace(returncode=1, stderr=reason),
                ),
                self.assertRaisesRegex(app.Problem, message),
            ):
                app.download("Example", Path.cwd())

    def test_silent_video(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            original = directory / "post.mp4"
            generated = app.run(
                [
                    str(app.ffmpeg()),
                    "-f",
                    "lavfi",
                    "-i",
                    "color=green:s=160x240:d=1",
                    "-an",
                    "-c:v",
                    "libx264",
                    str(original),
                ],
                directory,
                20,
            )
            self.assertEqual(generated.returncode, 0)
            mp4 = app.convert(original)
            decoded = app.run(
                [str(app.ffmpeg()), "-xerror", "-i", str(mp4), "-f", "null", "-"],
                directory,
                20,
            )
            self.assertEqual(decoded.returncode, 0)
            self.assertIn("Video: h264", decoded.stderr)
            self.assertNotIn("Audio:", decoded.stderr)
