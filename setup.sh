#!/bin/bash
# One-time setup in a fresh workspace (~3-5 min)
set -e
pip install --break-system-packages -q bpy kokoro-onnx soundfile numpy pillow
mkdir -p /home/claude/tts
cd /home/claude/tts
[ -f kokoro.onnx ] || curl -sL -o kokoro.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
[ -f voices.bin ] || curl -sL -o voices.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
F=/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf
if [ ! -f "$F" ]; then mkdir -p "$(dirname $F)"; cp "$(dirname "$0")/fonts/ArchivoBlack-Regular.ttf" "$F" 2>/dev/null || cp /home/claude/splendid-moment-/fonts/ArchivoBlack-Regular.ttf "$F"; fi
which ffmpeg >/dev/null || (apt-get install -y -q ffmpeg)
echo setup ok
