import base64
import json
from datetime import datetime
from typing import Optional, TypeVar, Generic
from django.db.models import QuerySet, Q
from django.utils import timezone

T = TypeVar("T")


class CursorPaginator(Generic[T]):
    def __init__(
        self,
        queryset: QuerySet,
        cursor_field: str,
        limit: int = 12,
        descending: bool = True,
    ):
        self.queryset = queryset
        self.cursor_field = cursor_field
        self.limit = limit
        self.descending = descending

    def _encode_cursor(self, value) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, datetime):
            value = value.isoformat()
        data = json.dumps({"v": str(value)})
        return base64.urlsafe_b64encode(data.encode()).decode()

    def _decode_cursor(self, cursor: Optional[str]) -> Optional[str]:
        if not cursor:
            return None
        try:
            data = base64.urlsafe_b64decode(cursor.encode()).decode()
            return json.loads(data).get("v")
        except Exception:
            return None

    def get_page(self, cursor: Optional[str] = None) -> dict:
        qs = self.queryset

        decoded_cursor = self._decode_cursor(cursor)

        if decoded_cursor:
            if self.descending:
                qs = qs.filter(**{f"{self.cursor_field}__lt": decoded_cursor})
            else:
                qs = qs.filter(**{f"{self.cursor_field}__gt": decoded_cursor})

        if self.descending:
            qs = qs.order_by(f"-{self.cursor_field}")
        else:
            qs = qs.order_by(self.cursor_field)

        items = list(qs[: self.limit + 1])

        has_next = len(items) > self.limit
        if has_next:
            items = items[: self.limit]

        next_cursor = None
        if has_next and items:
            last_item = items[-1]
            next_cursor_value = getattr(last_item, self.cursor_field)
            next_cursor = self._encode_cursor(next_cursor_value)

        return {
            "items": items,
            "next_cursor": next_cursor,
            "has_next": has_next,
        }


def get_timeline_cursor(cursor: Optional[str] = None, limit: int = 12) -> dict:
    from .models import Video

    paginator = CursorPaginator(
        Video.objects.select_related("channel"),
        cursor_field="published_at",
        limit=limit,
        descending=True,
    )
    return paginator.get_page(cursor)


def get_watch_history_cursor(cursor: Optional[str] = None, limit: int = 12) -> dict:
    from .models import WatchHistory

    paginator = CursorPaginator(
        WatchHistory.objects.select_related("video__channel"),
        cursor_field="watched_at",
        limit=limit,
        descending=True,
    )
    return paginator.get_page(cursor)


def get_watch_later_cursor(cursor: Optional[str] = None, limit: int = 12) -> dict:
    from .models import WatchLater

    paginator = CursorPaginator(
        WatchLater.objects.select_related("video__channel"),
        cursor_field="added_at",
        limit=limit,
        descending=True,
    )
    return paginator.get_page(cursor)


def get_channel_videos_cursor(
    channel_id: str, cursor: Optional[str] = None, limit: int = 12
) -> dict:
    from .models import Video

    paginator = CursorPaginator(
        Video.objects.filter(channel_id=channel_id).select_related("channel"),
        cursor_field="published_at",
        limit=limit,
        descending=True,
    )
    return paginator.get_page(cursor)


def get_playlist_list_cursor(cursor: Optional[str] = None, limit: int = 12) -> dict:
    from .models import Playlist
    from django.db.models import Prefetch

    queryset = Playlist.objects.prefetch_related(
        Prefetch(
            "videos",
            queryset=Playlist._meta.get_field("videos")
            .related_model.objects.order_by("playlistvideo__position")
            .distinct(),
        )
    )

    paginator = CursorPaginator(
        queryset,
        cursor_field="id",
        limit=limit,
        descending=False,
    )
    return paginator.get_page(cursor)


def encode_search_cursor(offset: int) -> Optional[str]:
    if offset <= 0:
        return None
    data = json.dumps({"offset": offset})
    return base64.urlsafe_b64encode(data.encode()).decode()


def decode_search_cursor(cursor: Optional[str]) -> int:
    if not cursor:
        return 0
    try:
        data = base64.urlsafe_b64decode(cursor.encode()).decode()
        return json.loads(data).get("offset", 0)
    except Exception:
        return 0
