# TikTok Downloader for Windows

A Windows desktop starter app for downloading TikTok videos you own or are authorized to save, where the source is publicly or otherwise legitimately accessible.

## Features
- Single video, playlist/collection, profile URL and batch URL modes
- Download video files where supported by yt-dlp
- Use the video's title/caption as its filename, with video ID to avoid collisions
- Extract title, caption, hashtags, uploader, date, views and likes
- Export metadata to CSV and JSON
- Check for yt-dlp updates at startup and offer to update the engine

## Important
This app does not bypass private-account restrictions, login walls, DRM, or other access controls. For your own private content, use TikTok's official download/data-export features or another authorized method. TikTok may change its website and cause extraction to stop working.

## Setup
1. Install Python 3.10+ on Windows.
2. Run `install_and_run.bat`.
3. To build a standalone EXE, run `build_exe.bat`.
4. The EXE will be in `dist/TikTokDownloader.exe`.

## Updates
The app checks PyPI for a newer yt-dlp engine version at startup and offers a one-click engine update. The Windows app itself is not yet self-updating; new app releases are published through GitHub Releases.
