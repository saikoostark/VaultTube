from django.db.models import QuerySet, Q, Prefetch
from .models import Video, Channel, Playlist

def video_list(*, search: str = None) -> QuerySet[Video]:
    # We explicitly order by -created_at here so we can potentially change 
    # the model's default ordering without breaking the home page.
    qs = Video.objects.select_related('channel').order_by('-created_at')
    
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
    # Order videos by position in the through model for the thumbnail preview
    return Playlist.objects.prefetch_related(
        Prefetch('videos', queryset=Video.objects.order_by('playlistvideo__position'))
    ).all()

def playlist_detail(*, playlist_id: str) -> Playlist:
    # Order videos by position to match YouTube playlist order
    return Playlist.objects.prefetch_related(
        Prefetch('videos', queryset=Video.objects.select_related('channel').order_by('playlistvideo__position'))
    ).get(id=playlist_id)
