from django.core.management.base import BaseCommand
from videos.services import sync_video_from_url, sync_playlist_from_url

class Command(BaseCommand):
    help = 'Sync video or playlist from YouTube'

    def add_arguments(self, parser):
        parser.add_argument('url', type=str, help='YouTube URL')
        parser.add_argument('--res', type=str, default='720p', help='Resolution (e.g. 1080p, 720p)')
        parser.add_argument('--playlist', action='store_true', help='Is it a playlist?')

    def handle(self, *args, **options):
        url = options['url']
        res = options['res']
        is_playlist = options['playlist']

        if is_playlist:
            self.stdout.write(f'Syncing playlist: {url}...')
            sync_playlist_from_url(url=url, resolution=res)
            self.stdout.write(self.style.SUCCESS('Playlist synced successfully'))
        else:
            self.stdout.write(f'Syncing video: {url}...')
            video = sync_video_from_url(url=url, resolution=res)
            self.stdout.write(self.style.SUCCESS(f'Video "{video.title}" synced successfully'))
