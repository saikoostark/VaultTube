import os
import requests
import subprocess
import tempfile
from datetime import timedelta
from django.core.files.base import ContentFile
from django.utils import timezone
from pytubefix import YouTube, Playlist, Channel as YTChannel
from .models import (
    Video,
    Channel,
    Playlist as VideoPlaylist,
    WatchHistory,
    PlaylistVideo,
)


def video_increment_views(*, video: Video) -> Video:
    video.views += 1
    video.save(update_fields=["views"])
    return video


def video_add_to_history(*, video: Video) -> WatchHistory:
    # If video already in history, delete the old entry to move it to the top
    WatchHistory.objects.filter(video=video).delete()
    return WatchHistory.objects.create(video=video)


def clear_watch_history():
    WatchHistory.objects.all().delete()


def delete_history_item(*, history_id: int):
    WatchHistory.objects.filter(id=history_id).delete()


def get_or_create_channel(
    *, channel_id: str, yt_author: str = None, thumbnail_url: str = None
) -> tuple[Channel, bool]:
    channel, created = Channel.objects.get_or_create(id=channel_id)
    if created:
        channel.title = yt_author or f"Channel {channel_id}"
        if thumbnail_url:
            response = requests.get(thumbnail_url, timeout=30)
            if response.status_code == 200:
                channel.thumbnail.save(
                    f"{channel_id}.jpg", ContentFile(response.content), save=False
                )
        channel.save()
    return channel, created


def sync_video_from_url(
    *, url: str, resolution: str = "720p", progress_callback: callable = None
) -> Video:
    yt = YouTube(
        url,
        use_oauth=False,
        allow_oauth_cache=True,
        on_progress_callback=progress_callback,
    )

    video_id = yt.video_id

    # Check if exists
    if Video.objects.filter(id=video_id).exists():
        video = Video.objects.get(id=video_id)
        print(f'ℹ️  "{video.title}" is already synced.')
        return video

    # Ensure channel exists
    channel, created = get_or_create_channel(
        channel_id=yt.channel_id, yt_author=yt.author, thumbnail_url=None
    )

    if created or not channel.thumbnail:
        try:
            yt_channel = YTChannel(yt.channel_url)
            if yt_channel.thumbnail_url:
                response = requests.get(yt_channel.thumbnail_url, timeout=30)
                if response.status_code == 200:
                    channel.thumbnail.save(
                        f"{yt.channel_id}.jpg", ContentFile(response.content), save=True
                    )
        except Exception:
            pass

    # Prepare Video object
    published_at = yt.publish_date
    if published_at and timezone.is_naive(published_at):
        published_at = timezone.make_aware(published_at)

    # Extract chapters if available
    chapters_data = []
    try:
        if yt.chapters:
            for chapter in yt.chapters:
                chapters_data.append(
                    {
                        "title": chapter.title,
                        "start_time": chapter.start_seconds,
                        "duration": chapter.duration,
                    }
                )
    except Exception:
        pass

    video = Video(
        id=video_id,
        channel=channel,
        title=yt.title,
        description=yt.description,
        duration=timedelta(seconds=yt.length),
        published_at=published_at,
        chapters=chapters_data,
        views=yt.views,
    )

    # Download thumbnail
    thumb_res = requests.get(yt.thumbnail_url, timeout=30)
    if thumb_res.status_code == 200:
        video.thumbnail.save(
            f"{video_id}.jpg", ContentFile(thumb_res.content), save=False
        )

    # Download Video & Audio using FFMPEG merge logic
    with tempfile.TemporaryDirectory() as tmp_dir:
        audio_stream = (
            yt.streams.filter(adaptive=True, only_audio=True)
            .order_by("abr")
            .desc()
            .first()
        )
        video_streams = (
            yt.streams.filter(adaptive=True, only_video=True)
            .order_by("resolution")
            .desc()
        )

        selected_video_stream = next(
            (
                s
                for s in video_streams
                if s.resolution == resolution and "mp4" in s.mime_type
            ),
            None,
        )
        if not selected_video_stream:
            selected_video_stream = video_streams.first()

        audio_filename = f"{video_id}_audio"
        video_tmp_filename = f"{video_id}_video"

        # pytubefix appends the extension automatically if not provided or to match stream
        # We'll capture the actual paths returned by download()
        actual_audio_path = audio_stream.download(
            output_path=tmp_dir, filename=audio_filename
        )
        actual_video_path = selected_video_stream.download(
            output_path=tmp_dir, filename=video_tmp_filename
        )
        final_path = os.path.join(tmp_dir, f"{video_id}.mp4")

        # Merge using the actual paths returned by pytubefix
        print(f'🎬 Merging audio and video for "{video.title}"...')
        ffmpeg_cmd = [
            "ffmpeg",
            "-y",
            "-i",
            actual_audio_path,
            "-i",
            actual_video_path,
            "-c",
            "copy",
            final_path,
        ]

        try:
            # We use subprocess.run without capture_output to show ffmpeg progress if it's run in interactive shell
            # but since we are in a script we might want to just know when it's done.
            subprocess.run(
                ffmpeg_cmd,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            print(f'✨ Done merging "{video.title}".')
        except subprocess.CalledProcessError as e:
            print(f"FFMPEG Error: {e.stderr}")
            raise e

        with open(final_path, "rb") as f:
            video.video_file.save(f"{video_id}.mp4", ContentFile(f.read()), save=False)

    video.save()
    return video


def sync_playlist_from_url(
    *, url: str, resolution: str = "720p", progress_callback: callable = None
) -> VideoPlaylist:
    pl = Playlist(url)
    playlist_id = pl.playlist_id

    video_playlist, created = VideoPlaylist.objects.get_or_create(id=playlist_id)
    if created:
        video_playlist.title = pl.title
        video_playlist.save()

    for index, video_url in enumerate(pl.video_urls):
        try:
            video = sync_video_from_url(
                url=video_url,
                resolution=resolution,
                progress_callback=progress_callback,
            )
            print(f"✅ Synced: {video.title}")

            PlaylistVideo.objects.update_or_create(
                playlist=video_playlist, video=video, defaults={"position": index}
            )
        except Exception as e:
            print(f"❌ Failed to sync video {video_url}: {e}")

    return video_playlist
