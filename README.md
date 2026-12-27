# ReelDrop

Save a public Instagram video post as an MP4 on macOS or Windows. The local web interface is in Chinese. Only download material you have permission to save.

## Get started

Extract the entire ZIP into a writable folder, or clone the repository. Keep the files together. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) once. On first launch, uv sets up Python and the required packages in a local `.venv` folder. No separate FFmpeg installation is needed.

### Windows

Install uv from PowerShell if needed, then open a new terminal or File Explorer window.

```powershell
winget install --id astral-sh.uv -e
```

Double-click **ReelDrop.cmd** in the extracted folder. If extensions are hidden, choose the Windows Command Script. To run it from PowerShell in that folder, use `.\ReelDrop.cmd`.

### macOS

Double-click **ReelDrop.command** in Finder or run `./ReelDrop.command` in Terminal from the project folder.

### Download and stop

Keep the first terminal open. The launcher opens [ReelDrop](http://127.0.0.1:18731/) in your browser. Paste a link such as `https://www.instagram.com/p/POST_ID/` and click **下载 MP4**. Your browser handles the download.

Click **退出服务** to stop the server after the download. Closing the browser tab leaves the server running. Starting ReelDrop again while it is running opens the page and returns immediately. You can also use a second terminal in the project folder.

| Action | Windows PowerShell | macOS Terminal |
| --- | --- | --- |
| Start or reopen | `.\ReelDrop.cmd start` | `./ReelDrop.command start` |
| Check status | `.\ReelDrop.cmd status` | `./ReelDrop.command status` |
| Stop | `.\ReelDrop.cmd stop` | `./ReelDrop.command stop` |

## Scope

- Accepts public video posts with a `/p/` URL. For a carousel, the app requests the first video. The output limit is 512 MiB.
- Uses yt-dlp to fetch public media and FFmpeg to prepare an H.264/AAC MP4. Silent videos stay silent.
- Binds to the loopback interface. It does not import browser cookies. Posts that require login or are rate-limited may fail.

## Local checks

After setup, run the relevant tests from the repository directory. The media test generates a short silent clip locally.

- Windows PowerShell: `.\.venv\Scripts\python.exe -m unittest -v test_app`
- macOS Terminal: `.venv/bin/python -m unittest -v test_app` and `zsh -n ReelDrop.command`

On either platform, check formatting and lint with `uvx ruff format --check app.py test_app.py` and `uvx ruff check app.py test_app.py`.

## Publish a release

Push a new version tag in the form `vMAJOR.MINOR.PATCH` on the intended commit. The [Release workflow](https://github.com/ethanyzhang/ReelDrop/actions/workflows/release.yml) builds one ZIP, checks its SHA-256 digest, and tests the extracted app on macOS and Windows. Both platforms must pass before the workflow publishes the ZIP and `SHA256SUMS` to [GitHub Releases](https://github.com/ethanyzhang/ReelDrop/releases).

To publish an existing version tag that has no release yet, open the Release workflow, select **Run workflow** on `main`, and enter the tag. The same checks apply. The release job verifies that the tag still points to the commit used for the ZIP.
