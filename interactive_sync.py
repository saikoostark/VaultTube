import os
import django
import inquirer
from tqdm import tqdm

# Setup Django Environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

# Local imports MUST happen after django.setup()
from videos.services import sync_video_from_url, sync_playlist_from_url

class ProgressTracker:
    def __init__(self):
        self.pbar = None
        self.current_video_title = ""

    def __call__(self, stream, chunk, bytes_remaining):
        if self.pbar is None:
            total_size = stream.filesize
            self.pbar = tqdm(
                total=total_size, 
                unit='B', 
                unit_scale=True, 
                desc=f"Downloading {stream.type.capitalize()}",
                leave=False
            )
        
        current_progress = stream.filesize - bytes_remaining
        self.pbar.update(current_progress - self.pbar.n)
        
        if bytes_remaining == 0:
            self.pbar.close()
            self.pbar = None

def main():
    questions = [
        inquirer.List('type',
                      message="What would you like to sync?",
                      choices=['Video', 'Playlist'],
                      ),
        inquirer.Text('url', message="Enter the YouTube URL"),
        inquirer.List('resolution',
                      message="Choose the video resolution",
                      choices=['1080p', '720p', '480p', '360p'],
                      default='720p'
                      ),
    ]

    answers = inquirer.prompt(questions)
    
    if not answers:
        return

    sync_type = answers['type']
    url = answers['url']
    res = answers['resolution']

    tracker = ProgressTracker()

    try:
        if sync_type == 'Video':
            print(f"\n🚀 Syncing Video: {url}")
            video = sync_video_from_url(url=url, resolution=res, progress_callback=tracker)
            print(f"🎬 Processing: {video.title} (FFMPEG merge & Save)")
            print(f"✅ Success: \"{video.title}\" has been synced.\n")
        else:
            print(f"\n🚀 Syncing Playlist: {url}")
            playlist = sync_playlist_from_url(url=url, resolution=res, progress_callback=tracker)
            print(f"\n✅ Success: Playlist \"{playlist.title}\" has been synced.")
            
    except Exception as e:
        print(f"\n❌ Error during sync: {e}")

if __name__ == "__main__":
    main()
