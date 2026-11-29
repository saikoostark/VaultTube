# VaultTube

## Run

```bash
uv sync
uv run python manage.py migrate
uv run python manage.py runserver 127.0.0.1:3030
```

A richer offline YouTube experience that goes beyond basic script-based downloads. Instead of ending up with a folder of raw files with no context, VaultTube gives you a web app that feels closer to the real platform — playlists, watch later, channel pages, video chapters, notes, descriptions, and semantic (vector) search, all tied together with a Django frontend and a CLI downloader that grabs videos at up to the highest resolution the source supports.

## What problem does this solve?

Most download scripts and third-party downloader sites focus on one thing: get the file. What you usually lose is everything that makes a video useful offline:

- playlists as organized collections, not scattered files
- a watch later queue you can actually browse
- channel context and video relationships
- descriptions, chapters, and notes connected to the video
- thumbnails and metadata preserved alongside the download
- search that goes beyond filenames and titles

VaultTube is the attempt to keep that fuller context around the content you bring in.

### What it offers

- **Playlists** — download a YouTube playlist and browse it as a unit, with its own notes.
- **Watch later** — save videos to watch later without leaving them in a random folder.
- **Semantic / vector search** — search across downloaded content rather than just filenames.
- **Thumbnails** — video and channel thumbnails are preserved.
- **Video chapters** — chapters are captured and stored where available.
- **Channels** — channels are tracked as their own records with associated videos and playlists.
- **Notes** — you can write notes on videos and playlists.
- **Descriptions** — video and playlist descriptions are stored and shown.
- **Download resolution** — the downloader targets the maximum supported resolution for a video, not a fixed preset.

### What is not here yet

- transcript / translation support is planned but not implemented yet.

## Project structure (brief)

- Django app lives under `videos/` and serves the web UI, models, and the downloaded-content logic.
- `youtube_downloader.py` is the standalone CLI downloader script.
- Video/audio merging is done with ffmpeg, and downloads use `pytubefix`.
- Downloaded videos are stored in the app so they can be browsed, searched, and organized, not just left as loose files.

## Requirements

Before running the project, make sure you have:

- Python >= 3.11
- ffmpeg installed and available on your PATH
- A database configured for Django (SQLite works for local use unless you change settings)

## How to run the fullstack project

1. Install dependencies with uv:
   ```bash
   uv sync
   ```

2. Run Django setup:
   ```bash
   uv run python manage.py migrate
   ```

3. Start the server:
   ```bash
   uv run python manage.py runserver
   ```

The app should now be available locally, with the video/playlist downloads, watch history, watch later, notes, channels, and search flows available through the web UI.

## How to download videos and playlists

The standalone downloader is a CLI script: `youtube_downloader.py`.

Run it with uv:
```bash
uv run python youtube_downloader.py
```

It will prompt you for:

- **Type** — Video or Playlist
- **YouTube URL**
- **Resolution** — for example `1080p`, `720p`, `480p`, `360p`, `240p`, `144p`

For a single video, it fetches the video info and downloads it.  
For a playlist, it shows the playlist title and video list, lets you choose which videos to download, and downloads the selected ones.

The downloader uses `pytubefix` for YouTube data and download, with ffmpeg used to merge audio and video where needed. Resolution selection tries to match the requested resolution and falls back to the best available stream when an exact match is not found.

## Notes on downloaded content

- If a video is already downloaded, the downloader returns the existing record instead of downloading it again.
- Playlists are processed by walking the playlist’s video URLs and downloading each video individually.
- Thumbnails, descriptions, chapters, and channel data are stored when available.

## Current status

This is a working-in-progress project. The main gaps right now are transcript/translation support and whatever polish or edge cases still need attention as usage grows.

## Tech used

- Django
- pytubefix
- ffmpeg
- chromadb / sentence-transformers for semantic search
- tqdm and inquirer for the CLI downloader experience
