---
name: video-use
description: >-
  Use when editing, trimming, transcoding, burning subtitles, removing silence,
  color-grading, or automating video workflows from raw footage via FFmpeg and
  CLI tools.
---

# Video Use

Command-line video editing co-pilot powered by `ffmpeg` / `ffprobe` (and optional Whisper/Remotion).

## Preflight

1. Verify tools: `ffmpeg -version` and `ffprobe -version`.
2. Inspect input media first (never guess codec, fps, or resolution):
   ```bash
   ffprobe -v error -show_format -show_streams -of json input.mp4
   ```
3. Never overwrite source files; always write to a new output path (e.g. `out/`).

## Core Workflows

- **Detect silences** (to trim dead air cleanly):
  ```bash
  ffmpeg -i input.mp4 -af silencedetect=noise=-35dB:d=0.6 -f null -
  ```
- **Cut / concat segments without audio pops**: Apply short audio crossfades (`acrossfade=d=0.03`) or micro fade-in/out at cut boundaries.
- **Normalize loudness** (web/social standard -14 LUFS):
  ```bash
  ffmpeg -i input.mp4 -af loudnorm=I=-14:TP=-1.5:LRA=11 -c:v copy out_norm.mp4
  ```
- **Burn stylized subtitles** (`.srt`/`.ass` generated via Whisper or user script):
  ```bash
  ffmpeg -i input.mp4 -vf "subtitles=subs.ass" -c:a copy out_sub.mp4
  ```
- **Color / framing tweaks**: Use `eq=contrast=1.05:saturation=1.1`, `scale`/`crop` with even dimensions (`trunc(iw/2)*2`).

## Verification

- Check duration, streams, and file size with `ffprobe` on output.
- Extract 2-3 sample frames (`-ss <t> -frames:v 1`) and inspect visually if layout, crop, or subtitle placement matters.

