from django.db.models import QuerySet, Q
from .models import Video, Channel, Playlist

def video_list(*, search: str = None) -> QuerySet[Video]:
    qs = Video.objects.select_related('channel').all()
    
    if search:
        qs = qs.filter(
            Q(title__icontains=search) | 
            Q(description__icontains=search) |
            Q(channel__title__icontains=search)
        )
    
    return qs

def video_detail(*, video_id: str) -> Video:
    return Video.objects.select_related('channel').get(id=video_id)

def channel_detail(*, channel_id: str) -> Channel:
    return Channel.objects.get(id=channel_id)

def channel_list() -> QuerySet[Channel]:
    return Channel.objects.all()

def playlist_list() -> QuerySet[Playlist]:
    return Playlist.objects.prefetch_related('videos').all()

def playlist_detail(*, playlist_id: str) -> Playlist:
    return Playlist.objects.prefetch_related('videos__channel').get(id=playlist_id)
