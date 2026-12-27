import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import imageio_ffmpeg

ROOT = Path(__file__).resolve().parent
PORT = 18731
HOST = f"127.0.0.1:{PORT}"
ORIGIN = "http://" + HOST
POST = re.compile(
    r"https://(?:(?:www|m)\.)?instagram\.com/(?:[A-Za-z0-9._]{1,30}/)?p/([A-Za-z0-9_-]{5,32})/?(?:[?#][^\s]*)?",
    re.IGNORECASE | re.ASCII,
)
BUSY = threading.Lock()
MAX_BYTES = 512 * 1024 * 1024


class Problem(Exception):
    pass


def shortcode(url):
    found = POST.fullmatch(url.strip()) if isinstance(url, str) else None
    if not found:
        raise Problem(
            "请粘贴公开的 Instagram 视频帖链接，格式为 https://www.instagram.com/p/帖子编号/"
        )
    return found[1]


def ffmpeg():
    # yt-dlp accepts a full executable path, including versioned Windows .exe names.
    binary = imageio_ffmpeg.get_ffmpeg_exe()
    return Path(shutil.which(binary) or binary).resolve()


def run(args, folder, timeout):
    return subprocess.run(
        args,
        cwd=folder,
        check=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=timeout,
        text=True,
        errors="replace",
    )


def convert(source):
    binary = str(ffmpeg())
    probe = run([binary, "-hide_banner", "-i", str(source)], source.parent, 15).stderr
    if "Video:" not in probe:
        raise Problem("下载结果没有可用视频。请检查帖子是否包含视频。")
    output = source.parent / "result.mp4"
    video = (
        ["-c:v", "copy"]
        if "Video: h264" in probe
        else [
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-vf",
            "pad=ceil(iw/2)*2:ceil(ih/2)*2",
        ]
    )
    audio = (
        ["-c:a", "copy"] if "Audio: aac" in probe else ["-c:a", "aac", "-b:a", "160k"]
    )
    result = run(
        [
            binary,
            "-v",
            "error",
            "-nostdin",
            "-i",
            str(source),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            *video,
            *audio,
            "-map_metadata",
            "-1",
            "-movflags",
            "+faststart",
            str(output),
        ],
        source.parent,
        420,
    )
    if result.returncode or not output.is_file() or not output.stat().st_size:
        raise Problem("视频转换失败，检查磁盘空间后重试。")
    if output.stat().st_size > MAX_BYTES:
        raise Problem("转换后的文件超过 512 MB，请换一个短视频。")
    return output


def download(code, folder):
    result = run(
        [
            sys.executable,
            "-m",
            "yt_dlp",
            "--ignore-config",
            "--no-cache-dir",
            "--no-progress",
            "--socket-timeout",
            "20",
            "--retries",
            "1",
            "--extractor-retries",
            "1",
            "--fragment-retries",
            "1",
            "--max-filesize",
            "512M",
            "--playlist-items",
            "1",
            "--ffmpeg-location",
            str(ffmpeg()),
            "-f",
            "bv[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b/bv",
            "--merge-output-format",
            "mp4",
            "-o",
            "post.%(ext)s",
            "--",
            f"https://www.instagram.com/p/{code}/",
        ],
        folder,
        240,
    )
    msg = result.stderr.lower()
    if "larger than" in msg or "max-filesize" in msg:
        raise Problem("视频超过 512 MB，换一个短视频试试。")
    if result.returncode:
        if "no video" in msg or "no format" in msg or "image post" in msg:
            raise Problem("没有找到视频，确认一下这是不是纯图片帖。")
        if "login" in msg or "private" in msg or "rate-limit" in msg or "429" in msg:
            raise Problem(
                "Instagram 要求登录、限制访问或暂时限流。请确认帖子公开，稍后再试。"
            )
        raise Problem("暂时无法获取这个帖子。请检查网络，确认链接公开且没有失效。")
    source = next(
        (
            p
            for p in folder.glob("post.*")
            if p.suffix in {".mp4", ".mkv", ".webm", ".mov"} and p.name.count(".") == 1
        ),
        None,
    )
    if source is None:
        raise Problem("帖子里没有可下载的视频，或文件超出大小限制。")
    return convert(source)


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        pass

    def send(self, status, body, mime="text/plain; charset=utf-8", filename=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        )
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        if filename:
            self.send_header(
                "Content-Disposition", f'attachment; filename="{filename}"'
            )
            size = body.stat().st_size
        else:
            body = body.encode()
            size = len(body)
        self.send_header("Content-Length", str(size))
        self.end_headers()
        if filename:
            with body.open("rb") as f:
                shutil.copyfileobj(f, self.wfile)
        else:
            self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != HOST:
            return self.send(403, "")
        if self.path == "/status":
            return self.send(200, "ReelDrop")
        if self.path != "/":
            return self.send(404, "")
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.send(200, html, "text/html; charset=utf-8")

    def do_POST(self):
        if (
            self.headers.get("Host") != HOST
            or self.headers.get("Origin") != ORIGIN
            or self.headers.get("Content-Type") != "application/json"
        ):
            return self.send(403, "请求来源无效。")
        if self.path not in ("/download", "/stop"):
            return self.send(404, "")
        if not BUSY.acquire(blocking=False):
            return self.send(409, "已有任务在运行，请等下载结束。")
        try:
            if self.path == "/stop":
                self.send(200, "已停止")
                self.server.shutdown()
                return
            length = self.headers.get("Content-Length", "")
            if not re.fullmatch("[0-9]{1,4}", length) or int(length) > 4096:
                return self.send(400, "链接过长。")
            self.connection.settimeout(30)
            try:
                data = json.loads(self.rfile.read(int(length)))
                code = shortcode(data.get("url") if isinstance(data, dict) else None)
            except ValueError:
                return self.send(400, "链接格式不正确。")
            with tempfile.TemporaryDirectory(prefix="reeldrop-") as tmp:
                path = download(code, Path(tmp))
                self.send(200, path, "video/mp4", f"Instagram-{code}.mp4")
                print("视频已传输到浏览器。", flush=True)
        except Problem as e:
            self.send(422, str(e))
        except subprocess.TimeoutExpired:
            self.send(504, "下载或处理超时，请稍后重试。")
        except (ConnectionError, TimeoutError):
            pass
        except OSError:
            self.send(500, "本地处理失败，请检查可用空间和依赖。")
        finally:
            BUSY.release()


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "start"
    if action not in ("start", "status", "stop"):
        launcher = r".\ReelDrop.cmd" if os.name == "nt" else "./ReelDrop.command"
        raise SystemExit(f"用法：{launcher} [start|status|stop]")
    conn = http.client.HTTPConnection(HOST, timeout=5)
    try:
        conn.request("GET", "/status")
        if conn.getresponse().read(32) != b"ReelDrop":
            raise SystemExit(f"端口 {PORT} 已被其他程序占用。")
        if action == "stop":
            conn.request(
                "POST",
                "/stop",
                "{}",
                {"Origin": ORIGIN, "Content-Type": "application/json"},
            )
            print(conn.getresponse().read().decode())
        else:
            print(ORIGIN)
            if action == "start":
                webbrowser.open(ORIGIN)
        return
    except ConnectionRefusedError:
        if action != "start":
            return print("ReelDrop 未运行。")
    except (OSError, http.client.HTTPException):
        raise SystemExit(f"无法使用本地端口 {PORT}。")
    finally:
        conn.close()
    ffmpeg()
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as server:
        print(
            f"ReelDrop   {ORIGIN}\n请保持此窗口打开。按 Control+C 或在网页中点击退出。",
            flush=True,
        )
        webbrowser.open(ORIGIN)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("正在退出。")
        # Wait for active downloads, never for idle browser connections.
        with BUSY:
            pass


if __name__ == "__main__":
    os.umask(0o077)
    main()
