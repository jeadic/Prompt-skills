---
name: video-lens
description: >-
  Use when the user shares a YouTube URL or video transcript and wants a
  structured summary, timestamped outline, key takeaways, or an interactive HTML
  video study/report.
---

# Video Lens

Turn YouTube videos or transcripts into structured notes and interactive timestamped HTML reports.

## Preflight & Transcript Extraction

1. Check available tools: `yt-dlp`, `youtube-transcript-api` (Python), or pasted transcript text.
2. Fetch metadata + captions (prefer manual subtitles, fallback to auto-generated):
   ```bash
   yt-dlp --skip-download --write-auto-sub --write-sub --sub-lang en,es --sub-format vtt -o "%(id)s" "<URL>"
   ```
   *(Or via Python `youtube-transcript-api` when installed.)*
3. If captions are unavailable and the user wants local transcription, check `whisper` / `faster-whisper` before downloading audio.

## Analysis Structure

1. **Header**: Title, channel, duration, link, 1-line thesis.
2. **Executive Summary**: 3-5 sentences capturing core argument and conclusion.
3. **Key Takeaways**: 5-8 numbered, concrete insights (no vague filler).
4. **Timestamped Outline**: `[MM:SS]` clickable chapters/topics with 1-2 sentence summaries and notable quotes/commands/code mentioned.

## Interactive HTML Report (When Requested)

Generate a self-contained single-file `.html` report:
- Embedded responsive YouTube `<iframe>` (`enablejsapi=1`) or link-synced timestamp player.
- Clicking any `[MM:SS]` chapter jumps the video to that second (`?t=<seconds>` / `seekTo`).
- Clean searchable/filterable notes sidebar, print-friendly CSS.

