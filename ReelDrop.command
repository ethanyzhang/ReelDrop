#!/bin/zsh
set -eu
umask 077
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
if [[ ! -x .venv/bin/python || ! -x .venv/bin/yt-dlp ]] || ! .venv/bin/python -c 'import imageio_ffmpeg,yt_dlp' 2>/dev/null; then
    if ! command -v uv >/dev/null; then
        echo "首次安装需要 uv，请先安装 https://docs.astral.sh/uv/"
        exit 1
    fi
    uv venv --allow-existing --python '>=3.11' .venv
    uv pip install --python .venv/bin/python -r requirements.txt
fi
exec .venv/bin/python app.py "$@"
