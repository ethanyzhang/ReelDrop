# ReelDrop

Save the first video in a public Instagram video post as an MP4 using a local web page on macOS. The interface is in Chinese. Only download material you have permission to save.

## Run on macOS

Install [uv](https://docs.astral.sh/uv/) and double-click `ReelDrop.command` in Finder, or run it in Terminal from the repository directory.

```sh
./ReelDrop.command
```

The launcher creates a local Python environment on first use and opens [ReelDrop](http://127.0.0.1:18731/). Keep the terminal open. Paste a link such as `https://www.instagram.com/p/POST_ID/` and click **下载 MP4**. Your browser handles the download. Click **退出服务** to stop the server.

Use `./ReelDrop.command status` to check the server or `./ReelDrop.command stop` to stop it from another terminal.

## Scope

- Accepts public video posts with a `/p/` URL. For a carousel, the app requests the first video. The output limit is 512 MiB.
- Uses yt-dlp to fetch public media and FFmpeg to prepare an H.264/AAC MP4. Silent videos stay silent.
- Binds to the loopback interface. It does not import browser cookies. Posts that require login or are rate-limited may fail.

## Local checks

After initial setup, run the focused tests and checks from the repository directory. The media test generates a short silent clip locally.

```sh
.venv/bin/python -m unittest -v test_app
uvx ruff check app.py test_app.py
uvx ruff format --check app.py test_app.py
zsh -n ReelDrop.command
```
