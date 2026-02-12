from django.db.models import QuerySet, Q, Prefetch, Case, When, Value, IntegerField
from .models import Video, Channel, Playlist, Note
from .vector_store import search_similar


def unified_search(*, query: str = None, content_type: str = None) -> dict:
    results = {
        "videos": Video.objects.none(),
        "channels": Channel.objects.none(),
        "playlists": Playlist.objects.none(),
        "notes": Note.objects.none(),
    }

    if not query:
        return results

    vector_results = search_similar(query)

    if content_type == "all" or content_type is None or content_type == "videos":
        video_ids = vector_results["videos"]["ids"]
        if video_ids:
            preserved = Case(
                *[When(id=vid, then=Value(idx)) for idx, vid in enumerate(video_ids)],
                default=Value(len(video_ids)),
                output_field=IntegerField(),
            )
            results["videos"] = (
                Video.objects.select_related("channel")
                .filter(id__in=video_ids)
                .annotate(order=preserved)
                .order_by("order")
            )

    if content_type == "all" or content_type is None or content_type == "channels":
        channel_ids = vector_results["channels"]["ids"]
        if channel_ids:
            preserved = Case(
                *[When(id=cid, then=Value(idx)) for idx, cid in enumerate(channel_ids)],
                default=Value(len(channel_ids)),
                output_field=IntegerField(),
            )
            results["channels"] = (
                Channel.objects.filter(id__in=channel_ids)
                .annotate(order=preserved)
                .order_by("order")
            )

    if content_type == "all" or content_type is None or content_type == "playlists":
        playlist_ids = vector_results["playlists"]["ids"]
        if playlist_ids:
            preserved = Case(
                *[
                    When(id=pid, then=Value(idx))
                    for idx, pid in enumerate(playlist_ids)
                ],
                default=Value(len(playlist_ids)),
                output_field=IntegerField(),
            )
            results["playlists"] = (
                Playlist.objects.filter(id__in=playlist_ids)
                .prefetch_related("videos")
                .annotate(order=preserved)
                .order_by("order")
            )

    if content_type == "all" or content_type is None or content_type == "notes":
        note_ids = vector_results["notes"]["ids"]
        if note_ids:
            preserved = Case(
                *[When(id=nid, then=Value(idx)) for idx, nid in enumerate(note_ids)],
                default=Value(len(note_ids)),
                output_field=IntegerField(),
            )
            results["notes"] = (
                Note.objects.select_related("video")
                .filter(id__in=note_ids)
                .annotate(order=preserved)
                .order_by("order")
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
    return Playlist.objects.prefetch_related(
        Prefetch(
            "videos",
            queryset=Video.objects.select_related("channel")
            .order_by("playlistvideo__position")
            .distinct(),
        )
    ).get(id=playlist_id)


def related_videos(*, video: Video, limit: int = 15) -> QuerySet[Video]:
    text = f"{video.title}"
    if video.description:
        text += f" {video.description}"

    vector_results = search_similar(text, collection_name="videos", n_results=limit + 1)
    video_ids = vector_results["videos"]["ids"]

    video_ids = [vid for vid in video_ids if vid != video.id][:limit]

    if not video_ids:
        return Video.objects.none()

    preserved = Case(
        *[When(id=vid, then=Value(idx)) for idx, vid in enumerate(video_ids)],
        default=Value(len(video_ids)),
        output_field=IntegerField(),
    )

    return (
        Video.objects.select_related("channel")
        .filter(id__in=video_ids)
        .annotate(order=preserved)
        .order_by("order")
    )
