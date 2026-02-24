from django.db.models import QuerySet, Q, Prefetch, Case, When, Value, IntegerField
from .models import Video, Channel, Playlist, Note, PlaylistNote
from .vector_store import search_similar
from .pagination import encode_search_cursor, decode_search_cursor


def unified_search(*, query: str = None, content_type: str = None) -> dict:
    results = {
        "videos": Video.objects.none(),
        "channels": Channel.objects.none(),
        "playlists": Playlist.objects.none(),
        "notes": Note.objects.none(),
        "playlist_notes": PlaylistNote.objects.none(),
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

    if (
        content_type == "all"
        or content_type is None
        or content_type == "playlist_notes"
    ):
        playlist_note_ids = vector_results["playlist_notes"]["ids"]
        if playlist_note_ids:
            preserved = Case(
                *[
                    When(id=nid, then=Value(idx))
                    for idx, nid in enumerate(playlist_note_ids)
                ],
                default=Value(len(playlist_note_ids)),
                output_field=IntegerField(),
            )
            results["playlist_notes"] = (
                PlaylistNote.objects.select_related("playlist")
                .filter(id__in=playlist_note_ids)
                .annotate(order=preserved)
                .order_by("order")
            )

    return results


def paginated_unified_search(
    *, query: str, content_type: str = None, cursor: str = None, limit: int = 12
) -> dict:
    if not query:
        return {
            "items": [],
            "next_cursor": None,
            "has_next": False,
            "total_count": 0,
        }

    offset = decode_search_cursor(cursor)
    max_fetch = 100
    fetch_limit = min(offset + limit + 1, max_fetch)

    all_items = []

    valid_types = ["videos", "channels", "playlists", "notes"]
    types_to_search = (
        valid_types
        if content_type in [None, "all"]
        else [content_type]
        if content_type in valid_types
        else valid_types
    )

    vector_results = search_similar(query, n_results=fetch_limit)

    if "videos" in types_to_search:
        video_data = vector_results["videos"]
        video_ids = video_data["ids"]
        distances = video_data["distances"]
        if video_ids:
            videos = {
                v.id: v
                for v in Video.objects.select_related("channel").filter(
                    id__in=video_ids
                )
            }
            for idx, vid in enumerate(video_ids):
                if vid in videos:
                    all_items.append(
                        {
                            "type": "video",
                            "id": vid,
                            "distance": distances[idx],
                            "obj": videos[vid],
                        }
                    )

    if "channels" in types_to_search:
        channel_data = vector_results["channels"]
        channel_ids = channel_data["ids"]
        distances = channel_data["distances"]
        if channel_ids:
            channels = {c.id: c for c in Channel.objects.filter(id__in=channel_ids)}
            for idx, cid in enumerate(channel_ids):
                if cid in channels:
                    all_items.append(
                        {
                            "type": "channel",
                            "id": cid,
                            "distance": distances[idx],
                            "obj": channels[cid],
                        }
                    )

    if "playlists" in types_to_search:
        playlist_data = vector_results["playlists"]
        playlist_ids = playlist_data["ids"]
        distances = playlist_data["distances"]
        if playlist_ids:
            playlists = {
                p.id: p
                for p in Playlist.objects.filter(id__in=playlist_ids).prefetch_related(
                    "videos"
                )
            }
            for idx, pid in enumerate(playlist_ids):
                if pid in playlists:
                    all_items.append(
                        {
                            "type": "playlist",
                            "id": pid,
                            "distance": distances[idx],
                            "obj": playlists[pid],
                        }
                    )

    if "notes" in types_to_search:
        note_data = vector_results["notes"]
        note_ids = note_data["ids"]
        distances = note_data["distances"]
        if note_ids:
            notes = {
                n.id: n
                for n in Note.objects.select_related("video__channel").filter(
                    id__in=note_ids
                )
            }
            for idx, nid in enumerate(note_ids):
                if nid in notes:
                    all_items.append(
                        {
                            "type": "note",
                            "id": nid,
                            "distance": distances[idx],
                            "obj": notes[nid],
                        }
                    )

    all_items.sort(key=lambda x: x["distance"])

    total_count = len(all_items)
    page_items = all_items[offset : offset + limit]
    has_next = len(all_items) > offset + limit

    next_cursor = encode_search_cursor(offset + limit) if has_next else None

    return {
        "items": page_items,
        "next_cursor": next_cursor,
        "has_next": has_next,
        "total_count": total_count,
    }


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
