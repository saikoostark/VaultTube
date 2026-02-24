import os
import requests
import subprocess
import tempfile
from datetime import timedelta
from django.core.files.base import ContentFile
from django.utils import timezone
from django.db import transaction
from pytubefix import YouTube, Playlist, Channel as YTChannel
from .models import (
    Video,
    Channel,
    Playlist as VideoPlaylist,
    WatchHistory,
    WatchLater,
    PlaylistVideo,
    PlaylistNote,
    Chapter,
    Note,
)
from .vector_store import (
    delete_embedding,
    add_playlist_embedding,
    add_playlist_note_embedding,
    COLLECTION_VIDEOS,
    COLLECTION_CHANNELS,
    COLLECTION_PLAYLISTS,
    COLLECTION_NOTES,
    COLLECTION_PLAYLIST_NOTES,
)


def video_add_to_history(*, video: Video) -> WatchHistory:
    # If video already in history, delete the old entry to move it to the top
    WatchHistory.objects.filter(video=video).delete()
    return WatchHistory.objects.create(video=video)


def clear_watch_history():
    WatchHistory.objects.all().delete()


def delete_history_item(*, history_id: int):
    WatchHistory.objects.filter(id=history_id).delete()


def add_to_watch_later(*, video: Video) -> WatchLater:
    watch_later, created = WatchLater.objects.get_or_create(video=video)
    return watch_later


def remove_from_watch_later(*, video_id: str):
    WatchLater.objects.filter(video_id=video_id).delete()


def clear_watch_later():
    WatchLater.objects.all().delete()


def is_in_watch_later(*, video_id: str) -> bool:
    return WatchLater.objects.filter(video_id=video_id).exists()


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

    video = Video(
        id=video_id,
        channel=channel,
        title=yt.title,
        description=yt.description,
        duration=timedelta(seconds=yt.length),
        published_at=published_at,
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

    # Create chapters
    try:
        if yt.chapters:
            for index, chapter in enumerate(yt.chapters):
                Chapter.objects.create(
                    video=video,
                    title=chapter.title,
                    start_time=chapter.start_seconds,
                    duration=chapter.duration,
                    position=index,
                )
    except Exception:
        pass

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


def delete_video(*, video_id: str) -> Video:
    video = Video.objects.get(id=video_id)

    delete_embedding(COLLECTION_VIDEOS, video.id)

    for note in video.notes.all():
        delete_embedding(COLLECTION_NOTES, str(note.id))

    if video.thumbnail:
        try:
            if os.path.isfile(video.thumbnail.path):
                os.remove(video.thumbnail.path)
        except (ValueError, OSError):
            pass

    if video.video_file:
        try:
            if os.path.isfile(video.video_file.path):
                os.remove(video.video_file.path)
        except (ValueError, OSError):
            pass

    video.delete()
    return video


def delete_playlist(*, playlist_id: str, delete_videos: bool = False):
    playlist = VideoPlaylist.objects.get(id=playlist_id)

    delete_embedding(COLLECTION_PLAYLISTS, playlist.id)

    if delete_videos:
        for video in playlist.videos.all():
            delete_video(video_id=video.id)
        playlist.delete()
    else:
        playlist.delete()


def delete_channel(*, channel_id: str):
    channel = Channel.objects.get(id=channel_id)

    delete_embedding(COLLECTION_CHANNELS, channel.id)

    for video in channel.videos.all():
        delete_video(video_id=video.id)

    for playlist in VideoPlaylist.objects.filter(videos__channel=channel).distinct():
        delete_embedding(COLLECTION_PLAYLISTS, playlist.id)
        playlist.delete()

    if channel.thumbnail:
        try:
            if os.path.isfile(channel.thumbnail.path):
                os.remove(channel.thumbnail.path)
        except (ValueError, OSError):
            pass

    channel.delete()


def create_playlist_note(*, playlist_id: str, content: str) -> PlaylistNote:
    playlist = VideoPlaylist.objects.get(id=playlist_id)
    note = PlaylistNote.objects.create(playlist=playlist, content=content)

    add_playlist_note_embedding(
        str(note.id), content, metadata={"playlist_id": playlist_id}
    )

    update_playlist_search_embedding(playlist)

    return note


def update_playlist_note(*, note_id: int, content: str) -> PlaylistNote:
    note = PlaylistNote.objects.get(id=note_id)
    note.content = content
    note.save()

    add_playlist_note_embedding(
        str(note.id), content, metadata={"playlist_id": note.playlist.id}
    )

    update_playlist_search_embedding(note.playlist)

    return note


def delete_playlist_note(*, note_id: int):
    note = PlaylistNote.objects.get(id=note_id)
    playlist = note.playlist
    note.delete()

    delete_embedding(COLLECTION_PLAYLIST_NOTES, str(note_id))

    update_playlist_search_embedding(playlist)


def update_playlist_search_embedding(playlist):
    text_parts = [playlist.title]

    for note in playlist.notes.all():
        text_parts.append(note.content)

    combined_text = " ".join(text_parts)

    add_playlist_embedding(
        playlist.id, combined_text, metadata={"title": playlist.title}
    )
