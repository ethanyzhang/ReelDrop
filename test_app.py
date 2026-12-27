import http.client
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from yt_dlp import YoutubeDL
from yt_dlp.postprocessor.ffmpeg import FFmpegPostProcessor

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

    def test_versioned_windows_ffmpeg_path(self):
        with tempfile.TemporaryDirectory(prefix="测试 目录 ") as temp:
            executable = Path(temp) / "ffmpeg-win-x86_64-v9.0.2.exe"
            executable.touch()
            with (
                patch.object(
                    app.imageio_ffmpeg, "get_ffmpeg_exe", return_value=str(executable)
                ),
                patch.object(Path, "symlink_to", side_effect=AssertionError),
                patch.object(
                    app,
                    "run",
                    return_value=SimpleNamespace(returncode=1, stderr="no video"),
                ) as run,
                self.assertRaisesRegex(app.Problem, "没有找到视频"),
            ):
                app.download("Example", Path(temp))
            args = run.call_args.args[0]
            self.assertEqual(
                args[args.index("--ffmpeg-location") + 1], str(executable.resolve())
            )

    def test_yt_dlp_finds_bundled_ffmpeg(self):
        binary = str(app.ffmpeg())
        with YoutubeDL({"ffmpeg_location": binary, "quiet": True}) as downloader:
            processor = FFmpegPostProcessor(downloader)
            self.assertTrue(processor.available)
            self.assertEqual(processor.executable, binary)

    def test_silent_video(self):
        with tempfile.TemporaryDirectory(prefix="视频 测试 ") as temp:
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


class LocalPageTests(unittest.TestCase):
    def test_page_status_and_stop(self):
        with app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler) as server:
            host = f"127.0.0.1:{server.server_port}"
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            with (
                patch.object(app, "HOST", host),
                patch.object(app, "ORIGIN", f"http://{host}"),
            ):
                thread.start()
                conn = http.client.HTTPConnection(host, timeout=5)
                try:
                    conn.request("GET", "/")
                    response = conn.getresponse()
                    self.assertEqual(response.status, 200)
                    self.assertIn("下载 MP4", response.read().decode("utf-8"))
                    conn.request("GET", "/status")
                    self.assertEqual(conn.getresponse().read(), b"ReelDrop")
                    headers = {"Content-Type": "application/json", "Origin": app.ORIGIN}
                    conn.request("POST", "/stop", "{}", headers)
                    self.assertEqual(
                        conn.getresponse().read().decode("utf-8"), "已停止"
                    )
                    thread.join(timeout=3)
                    self.assertFalse(thread.is_alive())
                finally:
                    conn.close()
                    server.shutdown()
                    thread.join(timeout=3)
