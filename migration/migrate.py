import os
import sys
import shutil
import subprocess
from datetime import datetime, timedelta
from tqdm import tqdm
import inquirer
import arabic_reshaper
from bidi.algorithm import get_display

sys.path.insert(0, r"D:\My_Projects\FullStack\VaultTube")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.utils import timezone
from videos.models import Video, Channel, Playlist, Chapter, PlaylistVideo
from videos.vector_store import (
    add_video_embedding,
    add_channel_embedding,
    add_playlist_embedding,
)
from migration.source_db import (
    SourceDB,
    get_video_file_path,
    get_video_thumbnail_path,
    get_channel_thumbnail_path,
    get_video_description_path,
    get_file_size,
    format_size,
)


def calculate_playlist_storage(source_db, playlist_id):
    videos = source_db.get_playlist_videos(playlist_id)
    total_size = 0
    for video in videos:
        video_path = get_video_file_path(video.id)
        total_size += get_file_size(video_path)
    return total_size


def copy_file(src_path, dest_path):
    if os.path.exists(src_path):
        os.makedirs(os.path.dirname(dest_path), exist_ok=True)
        shutil.copy2(src_path, dest_path)
        return True
    return False


def fix_arabic(text):
    try:
        reshaped = arabic_reshaper.reshape(text)
        return get_display(reshaped)
    except:
        return text


def get_video_duration(video_path):
    if not os.path.exists(video_path):
        return None
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                video_path,
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            seconds = float(result.stdout.strip())
            return timedelta(seconds=seconds)
    except Exception:
        pass
    return None


def migrate_channel(source_db, channel_id, channel_name, media_root):
    if Channel.objects.filter(id=channel_id).exists():
        return Channel.objects.get(id=channel_id), False

    channel = Channel.objects.create(id=channel_id, title=channel_name)

    src_thumbnail = get_channel_thumbnail_path(channel_id)
    dest_thumbnail = os.path.join(
        media_root, "channels", "thumbnails", f"{channel_id}.jpg"
    )
    if copy_file(src_thumbnail, dest_thumbnail):
        channel.thumbnail.name = f"channels/thumbnails/{channel_id}.jpg"
        channel.save()

    add_channel_embedding(channel.id, channel.title, {"title": channel.title})

    return channel, True


def migrate_video(source_db, video_data, media_root):
    if Video.objects.filter(id=video_data.id).exists():
        return Video.objects.get(id=video_data.id), False

    channel, _ = migrate_channel(
        source_db, video_data.channel_id, video_data.channel_name, media_root
    )

    description = ""
    desc_path = get_video_description_path(video_data.id)
    if os.path.exists(desc_path):
        with open(desc_path, "r", encoding="utf-8") as f:
            description = f.read()

    video = Video(
        id=video_data.id,
        channel=channel,
        title=video_data.name,
        description=description,
    )

    if video_data.created_time and video_data.created_time > 0:
        try:
            naive_dt = datetime.fromtimestamp(video_data.created_time)
            video.published_at = timezone.make_aware(naive_dt)
        except:
            pass

    src_video = get_video_file_path(video_data.id)
    video_duration = get_video_duration(src_video)
    if video_duration:
        video.duration = video_duration

    video.save()

    dest_video = os.path.join(media_root, "videos", "files", f"{video_data.id}.mp4")
    if copy_file(src_video, dest_video):
        video.video_file.name = f"videos/files/{video_data.id}.mp4"

    src_thumb = get_video_thumbnail_path(video_data.id)
    dest_thumb = os.path.join(
        media_root, "videos", "thumbnails", f"{video_data.id}.jpg"
    )
    if copy_file(src_thumb, dest_thumb):
        video.thumbnail.name = f"videos/thumbnails/{video_data.id}.jpg"

    video.save()

    chapters = source_db.get_video_chapters(video_data.id)
    for idx, chapter in enumerate(chapters):
        Chapter.objects.create(
            video=video,
            title=chapter.chapter_name,
            start_time=chapter.chapter_start,
            duration=chapter.chapter_duration,
            position=idx,
        )

    text = f"{video.title}"
    if video.description:
        text += f" {video.description}"
    add_video_embedding(
        video.id, text, {"title": video.title, "channel_id": video.channel_id}
    )

    return video, True


def migrate_playlist(source_db, playlist_id, playlist_name, media_root):
    playlist, created = Playlist.objects.get_or_create(
        id=playlist_id, defaults={"title": playlist_name}
    )

    if created:
        add_playlist_embedding(playlist.id, playlist.title, {"title": playlist.title})

    videos = source_db.get_playlist_videos(playlist_id)

    for video_data in videos:
        video, video_created = migrate_video(source_db, video_data, media_root)

        PlaylistVideo.objects.get_or_create(
            playlist=playlist,
            video=video,
            defaults={"position": video_data.video_order},
        )

    return playlist, len(videos)


def main():
    print("=" * 60)
    print("  VaultTube Migration Tool")
    print("  Source: StreamingButOffline")
    print("=" * 60)
    print()

    source_db = SourceDB()
    media_root = os.path.join(os.path.dirname(os.path.dirname(__file__)), "media")

    print("📊 Fetching playlists from source database...\n")
    playlists = source_db.get_playlists_with_stats()

    playlist_choices = []
    print("─" * 60)
    print(f"{'Playlist Name':<40} {'Videos':>8} {'Size':>12}")
    print("─" * 60)

    for p in playlists:
        size = calculate_playlist_storage(source_db, p.id)
        playlist_choices.append(
            {
                "id": p.id,
                "name": p.name,
                "video_count": p.video_count,
                "size": size,
            }
        )
        display_name = fix_arabic(p.name)
        print(f"{display_name[:38]:<40} {p.video_count:>8} {format_size(size):>12}")

    print("─" * 60)
    print(f"Total: {len(playlists)} playlists\n")

    choices_for_inquirer = [
        (
            f"{fix_arabic(p['name'])} - {p['video_count']} videos ({format_size(p['size'])})",
            p["id"],
        )
        for p in playlist_choices
    ]

    questions = [
        inquirer.Checkbox(
            "selected",
            message="Select playlists to migrate (space to toggle, enter to confirm)",
            choices=choices_for_inquirer,
        )
    ]

    answers = inquirer.prompt(questions)

    if not answers or not answers["selected"]:
        print("\n❌ No playlists selected. Exiting.")
        source_db.close()
        return

    selected_ids = answers["selected"]
    selected_playlists = [p for p in playlist_choices if p["id"] in selected_ids]

    total_videos = sum(p["video_count"] for p in selected_playlists)
    total_size = sum(p["size"] for p in selected_playlists)

    print("\n📦 Migration Summary:")
    print(f"   Playlists: {len(selected_playlists)}")
    print(f"   Videos: {total_videos}")
    print(f"   Total Size: {format_size(total_size)}")
    print()

    confirm = inquirer.prompt(
        [inquirer.Confirm("proceed", message="Proceed with migration?", default=True)]
    )

    if not confirm or not confirm["proceed"]:
        print("\n❌ Migration cancelled.")
        source_db.close()
        return

    print("\n🚀 Starting migration...\n")

    total_migrated = 0
    total_skipped = 0

    for playlist_data in tqdm(selected_playlists, desc="Playlists", unit="pl"):
        playlist, video_count = migrate_playlist(
            source_db, playlist_data["id"], playlist_data["name"], media_root
        )
        total_migrated += video_count

    print(f"\n✅ Migration Complete!")
    print(f"   Playlists migrated: {len(selected_playlists)}")
    print(f"   Videos processed: {total_migrated}")
    print(f"   Storage transferred: {format_size(total_size)}")

    source_db.close()


if __name__ == "__main__":
    main()
