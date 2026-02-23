import os
import django
import inquirer
from tqdm import tqdm
from pytubefix import Playlist
from concurrent.futures import ThreadPoolExecutor, as_completed

# Setup Django Environment
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

# Local imports MUST happen after django.setup()
from videos.services import sync_video_from_url, sync_playlist_from_url


class UniversalTracker:
    def __init__(self, color="green"):
        self.pbar = None
        self.color = color

    def __call__(self, stream, chunk, bytes_remaining):
        total_size = stream.filesize
        current_progress = total_size - bytes_remaining

        if self.pbar is None:
            desc = f"  📥 Downloading {stream.type.capitalize()}"
            self.pbar = tqdm(
                total=total_size,
                unit="B",
                unit_scale=True,
                desc=desc,
                leave=True,
                colour=self.color,
                dynamic_ncols=True,
            )

        self.pbar.update(current_progress - self.pbar.n)

        if bytes_remaining == 0:
            self.pbar.close()
            self.pbar = None


def fetch_video_info(video_url, index):
    from pytubefix import YouTube

    try:
        yt = YouTube(video_url)
        return {"url": video_url, "title": yt.title, "id": yt.video_id, "index": index}
    except Exception:
        return {
            "url": video_url,
            "title": f"Video {index + 1}",
            "id": None,
            "index": index,
        }


def get_playlist_videos_preview(url):
    pl = Playlist(url)
    video_urls = list(pl.video_urls)
    videos = [None] * len(video_urls)

    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {
            executor.submit(fetch_video_info, url, idx): idx
            for idx, url in enumerate(video_urls)
        }

        with tqdm(
            total=len(video_urls),
            desc="  🔍 Fetching video info",
            unit="video",
            colour="cyan",
        ) as pbar:
            for future in as_completed(futures):
                result = future.result()
                videos[result["index"]] = {
                    "url": result["url"],
                    "title": result["title"],
                    "id": result["id"],
                }
                pbar.update(1)

    return pl.title, videos


def main():
    questions = [
        inquirer.List(
            "type",
            message="What would you like to sync?",
            choices=["Video", "Playlist"],
        ),
        inquirer.Text("url", message="Enter the YouTube URL"),
        inquirer.List(
            "resolution",
            message="Choose the video resolution",
            choices=["1080p", "720p", "480p", "360p", "240p", "144p"],
            default="720p",
        ),
    ]

    answers = inquirer.prompt(questions)

    if not answers:
        return

    sync_type = answers["type"]
    url = answers["url"]
    res = answers["resolution"]

    try:
        if sync_type == "Video":
            print(f"\n🚀 Fetching Video Info: {url}")
            video = sync_video_from_url(
                url=url,
                resolution=res,
                progress_callback=UniversalTracker(color="green"),
            )
            print(f'✅ Finished: "{video.title}"\n')
        else:
            print(f"\n🔍 Fetching playlist info...")
            playlist_title, videos = get_playlist_videos_preview(url)

            print(f"\n📺 Playlist: {playlist_title}")
            print(f"   Found {len(videos)} videos\n")

            video_choices = [(v["title"], v["url"]) for v in videos]

            select_question = [
                inquirer.Checkbox(
                    "selected_videos",
                    message="Select videos to download (space to toggle, enter to confirm)",
                    choices=video_choices,
                    default=[v[1] for v in video_choices],
                )
            ]

            select_answers = inquirer.prompt(select_question)

            if not select_answers:
                print("❌ Cancelled.")
                return

            selected_urls = select_answers["selected_videos"]

            if not selected_urls:
                print("❌ No videos selected.")
                return

            skipped = len(videos) - len(selected_urls)
            print(f"\n📥 Downloading {len(selected_urls)} videos ({skipped} skipped)\n")

            from videos.models import Playlist as VideoPlaylist, PlaylistVideo

            playlist_obj, _ = VideoPlaylist.objects.get_or_create(
                id=Playlist(url).playlist_id, defaults={"title": playlist_title}
            )

            downloaded = 0
            for index, video_url in enumerate(selected_urls):
                try:
                    video = sync_video_from_url(
                        url=video_url,
                        resolution=res,
                        progress_callback=UniversalTracker(color="blue"),
                    )
                    PlaylistVideo.objects.update_or_create(
                        playlist=playlist_obj, video=video, defaults={"position": index}
                    )
                    print(f"✅ Synced: {video.title}")
                    downloaded += 1
                except Exception as e:
                    print(f"❌ Failed: {video_url} - {e}")

            print(
                f'\n✅ Complete: {downloaded}/{len(selected_urls)} videos synced to "{playlist_title}"'
            )

    except Exception as e:
        print(f"\n❌ Error during sync: {e}")


if __name__ == "__main__":
    main()
