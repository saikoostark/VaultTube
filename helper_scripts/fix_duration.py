import os
import sys
import subprocess
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, r"D:\My_Projects\FullStack\VaultTube")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.conf import settings
from videos.models import Video
from tqdm import tqdm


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
    except Exception as e:
        pass
    return None


def process_video(video):
    media_root = settings.MEDIA_ROOT
    video_path = os.path.join(media_root, video.video_file.name)

    duration = get_video_duration(video_path)

    if duration:
        video.duration = duration
        video.save(update_fields=["duration"])
        return ("updated", video.id)
    else:
        if not os.path.exists(video_path):
            return ("no_file", video.id)
        return ("failed", video.id)


def main():
    print("=" * 50)
    print("  VaultTube Duration Fix Tool")
    print("=" * 50)
    print()

    videos = Video.objects.filter(duration__isnull=True).exclude(video_file="")
    total_count = videos.count()

    if total_count == 0:
        print("✅ All videos already have duration set!")
        return

    print(f"📊 Found {total_count} videos with null duration")
    print("⏳ Processing...\n")

    updated = 0
    no_file = 0
    failed = 0
    failed_ids = []

    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = {executor.submit(process_video, video): video for video in videos}

        for future in tqdm(as_completed(futures), total=total_count, unit="videos"):
            status, video_id = future.result()
            if status == "updated":
                updated += 1
            elif status == "no_file":
                no_file += 1
            else:
                failed += 1
                failed_ids.append(video_id)

    print(f"\n✅ Complete!")
    print(f"   Updated: {updated} videos")
    print(f"   Skipped (no file): {no_file} videos")
    if failed > 0:
        print(f"   Failed: {failed} videos")
        print(
            f"   Failed IDs: {', '.join(failed_ids[:10])}{'...' if len(failed_ids) > 10 else ''}"
        )
    print("=" * 50)


if __name__ == "__main__":
    main()
