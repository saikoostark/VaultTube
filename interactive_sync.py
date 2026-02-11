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
    def __init__(self, title=""):
        self.pbar = None
        self.title = title

    def __call__(self, stream, chunk, bytes_remaining):
        if self.pbar is None:
            total_size = stream.filesize
            desc = f"Downloading {stream.type.capitalize()}"
            if self.title:
                desc = f"{self.title[:30]}... ({stream.type.capitalize()})"
            
            self.pbar = tqdm(
                total=total_size, 
                unit='B', 
                unit_scale=True, 
                desc=desc,
                leave=False,
                bar_format='{l_bar}{bar:20}{r_bar}{bar:-20b}'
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
                      choices=['1080p', '720p', '480p', '360p', '240p', '144p'],
                      default='720p'
                      ),
    ]

    answers = inquirer.prompt(questions)
    
    if not answers:
        return

    sync_type = answers['type']
    url = answers['url']
    res = answers['resolution']

    try:
        if sync_type == 'Video':
            print(f"\n🚀 Fetching Video Info: {url}")
            # We don't have the title yet, sync_video_from_url will fetch it.
            # But we can pass a tracker that will be initialized inside.
            def tracker_factory(stream, chunk, bytes_remaining):
                # This is a bit tricky because we want the title.
                # Let's modify sync_video_from_url to take a callback factory or just handle it better.
                pass
            
            # Simple approach: pass a tracker class that gets the title from the stream's parent (yt)
            class DynamicTracker:
                def __init__(self):
                    self.pbar = None
                def __call__(self, stream, chunk, bytes_remaining):
                    if self.pbar is None:
                        yt = stream.monostate.get('title') # pytubefix internal
                        title = stream.title or "Video"
                        desc = f"{title[:25]}... [{stream.type}]"
                        self.pbar = tqdm(total=stream.filesize, unit='B', unit_scale=True, desc=desc, leave=False)
                    self.pbar.update(stream.filesize - bytes_remaining - self.pbar.n)
                    if bytes_remaining == 0:
                        self.pbar.close()
                        self.pbar = None

            video = sync_video_from_url(url=url, resolution=res, progress_callback=DynamicTracker())
            print(f"🎬 Merging Video & Audio...")
            print(f"✅ Success: \"{video.title}\" has been synced.\n")
        else:
            print(f"\n🚀 Syncing Playlist: {url}")
            # For playlist, we'll let sync_playlist_from_url handle the prints
            class PlaylistTracker:
                def __init__(self):
                    self.pbar = None
                def __call__(self, stream, chunk, bytes_remaining):
                    if self.pbar is None:
                        title = getattr(stream, 'title', 'Video')
                        desc = f"  -> {title[:20]}... [{stream.type}]"
                        self.pbar = tqdm(total=stream.filesize, unit='B', unit_scale=True, desc=desc, leave=False)
                    self.pbar.update(stream.filesize - bytes_remaining - self.pbar.n)
                    if bytes_remaining == 0:
                        self.pbar.close()
                        self.pbar = None

            playlist = sync_playlist_from_url(url=url, resolution=res, progress_callback=PlaylistTracker())
            print(f"\n✅ Success: Playlist \"{playlist.title}\" has been synced.")
            
    except Exception as e:
        print(f"\n❌ Error during sync: {e}")

if __name__ == "__main__":
    main()
