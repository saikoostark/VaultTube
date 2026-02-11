from django.db.models import QuerySet, Q, Prefetch
from .models import Video, Channel, Playlist

def video_list(*, search: str = None) -> QuerySet[Video]:
    # Home page: return videos in random order or shuffled
    # For real 'random' we can use ?, but it's expensive.
    # Let's just use a mixed order or recent for now, or true random if DB is small.
    qs = Video.objects.select_related('channel').order_by('?')
    
    if search:
        # Search should probably be relevant/recent, not random
        qs = Video.objects.select_related('channel').filter(
            Q(title__icontains=search) | 
            Q(description__icontains=search) |
            Q(channel__title__icontains=search)
        ).order_by('-published_at')
    
    return qs

def video_timeline() -> QuerySet[Video]:
    # Timeline: Chronological order by publication date
    return Video.objects.select_related('channel').order_by('-published_at')

def video_detail(*, video_id: str) -> Video:
    return Video.objects.select_related('channel').get(id=video_id)

def channel_detail(*, channel_id: str) -> Channel:
    return Channel.objects.get(id=channel_id)

def channel_list() -> QuerySet[Channel]:
    return Channel.objects.all()

def playlist_list() -> QuerySet[Playlist]:
    # Order videos by position in the through model for the thumbnail preview
    return Playlist.objects.prefetch_related(
        Prefetch('videos', queryset=Video.objects.order_by('playlistvideo__position').distinct())
    ).order_by('-updated_at')

def playlist_detail(*, playlist_id: str) -> Playlist:
    # Order videos by position to match YouTube playlist order
    return Playlist.objects.prefetch_related(
        Prefetch('videos', queryset=Video.objects.select_related('channel').order_by('playlistvideo__position').distinct())
    ).get(id=playlist_id)
