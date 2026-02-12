from django.db.models import QuerySet, Q, Prefetch
from .models import Video, Channel, Playlist


def unified_search(*, query: str = None, content_type: str = None) -> dict:
    results = {
        "videos": Video.objects.none(),
        "channels": Channel.objects.none(),
        "playlists": Playlist.objects.none(),
    }

    if not query:
        return results

    if content_type == "all" or content_type is None or content_type == "videos":
        results["videos"] = (
            Video.objects.select_related("channel")
            .filter(Q(title__icontains=query) | Q(channel__title__icontains=query))
            .order_by("-published_at")
        )

    if content_type == "all" or content_type is None or content_type == "channels":
        results["channels"] = Channel.objects.filter(
            Q(title__icontains=query)
        ).order_by("title")

    if content_type == "all" or content_type is None or content_type == "playlists":
        results["playlists"] = (
            Playlist.objects.filter(Q(title__icontains=query))
            .prefetch_related("videos")
            .order_by("title")
        )

    return results


def video_list() -> QuerySet[Video]:
    return Video.objects.select_related("channel").order_by("?")


def video_timeline() -> QuerySet[Video]:
    # Timeline: Chronological order by publication date
    return Video.objects.select_related("channel").order_by("-published_at")


def video_detail(*, video_id: str) -> Video:
    return (
        Video.objects.select_related("channel")
        .prefetch_related("chapters", "notes")
        .get(id=video_id)
    )


def channel_detail(*, channel_id: str) -> Channel:
    return Channel.objects.get(id=channel_id)


def channel_list() -> QuerySet[Channel]:
    return Channel.objects.all()


def playlist_list() -> QuerySet[Playlist]:
    return Playlist.objects.prefetch_related(
        Prefetch(
            "videos",
            queryset=Video.objects.order_by("playlistvideo__position").distinct(),
        )
    ).all()


def playlist_detail(*, playlist_id: str) -> Playlist:
    # Order videos by position to match YouTube playlist order
    return Playlist.objects.prefetch_related(
        Prefetch(
            "videos",
            queryset=Video.objects.select_related("channel")
            .order_by("playlistvideo__position")
            .distinct(),
        )
    ).get(id=playlist_id)
