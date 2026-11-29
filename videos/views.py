import os
import re
from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import ListView, DetailView, FormView
from django.views import View
from django.http import HttpResponse, StreamingHttpResponse
from django.urls import reverse_lazy
from .selectors import (
    video_list,
    video_timeline,
    video_detail,
    channel_detail,
    channel_list,
    playlist_list,
    playlist_detail,
    paginated_unified_search,
    related_videos,
)
from .services import (
    sync_video_from_url,
    sync_playlist_from_url,
    video_add_to_history,
    clear_watch_history,
    delete_history_item,
    delete_video,
    delete_playlist,
    delete_channel,
    add_to_watch_later,
    remove_from_watch_later,
    clear_watch_later,
    is_in_watch_later,
    create_playlist_note,
    update_playlist_note,
    delete_playlist_note,
)
from .background_tasks import run_in_background
from .models import Video, WatchHistory, Channel, Playlist, Note, PlaylistNote
from .pagination import (
    get_timeline_cursor,
    get_watch_history_cursor,
    get_watch_later_cursor,
    get_channel_videos_cursor,
    get_playlist_list_cursor,
)


class VideoListView(ListView):
    template_name = "videos/video_list.html"
    context_object_name = "video_list"
    paginate_by = 12

    def get_queryset(self):
        return video_list()

    def get_template_names(self):
        if self.request.htmx:
            return ["videos/includes/_video_card_list.html"]
        return [self.template_name]


class TimelineView(View):
    template_name = "videos/timeline.html"
    partial_template = "videos/includes/_video_card_list.html"

    def get(self, request):
        cursor = request.GET.get("cursor")
        page_data = get_timeline_cursor(cursor=cursor, limit=12)

        context = {
            "video_list": page_data["items"],
            "next_cursor": page_data["next_cursor"],
            "has_next": page_data["has_next"],
        }

        if request.htmx:
            return render(request, self.partial_template, context)
        return render(request, self.template_name, context)


class ChannelListView(ListView):
    template_name = "videos/channel_list.html"
    context_object_name = "channel_list"
    paginate_by = 20

    def get_queryset(self):
        return channel_list()

    def get_template_names(self):
        if self.request.htmx:
            return ["videos/includes/_channel_card_list.html"]
        return [self.template_name]


class VideoDetailView(DetailView):
    template_name = "videos/video_detail.html"
    context_object_name = "video"
    pk_url_kwarg = "video_id"

    def get_object(self):
        video = video_detail(video_id=self.kwargs.get("video_id"))
        video_add_to_history(video=video)
        return video

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        playlist_id = self.request.GET.get("list")
        if playlist_id:
            try:
                playlist = playlist_detail(playlist_id=playlist_id)
                context["playlist"] = playlist
                playlist_videos = list(playlist.videos.all())
                context["playlist_videos"] = playlist_videos

                current_id = self.object.id
                current_index = -1
                for i, v in enumerate(playlist_videos):
                    if v.id == current_id:
                        current_index = i
                        break

                if current_index != -1:
                    context["playlist_index"] = current_index + 1
                    if current_index + 1 < len(playlist_videos):
                        context["next_video"] = playlist_videos[current_index + 1]
                    if current_index > 0:
                        context["prev_video"] = playlist_videos[current_index - 1]
            except Playlist.DoesNotExist:
                pass

        return context


class RelatedVideosView(View):
    def get(self, request, video_id):
        video = get_object_or_404(Video, id=video_id)
        videos = related_videos(video=video, limit=15)
        return render(
            request,
            "videos/includes/_related_videos.html",
            {"related_videos": videos},
        )


class ChannelDetailView(DetailView):
    template_name = "videos/channel_detail.html"
    context_object_name = "channel"
    pk_url_kwarg = "channel_id"

    def get_object(self):
        return channel_detail(channel_id=self.kwargs.get("channel_id"))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        page_data = get_channel_videos_cursor(
            channel_id=self.object.id, cursor=None, limit=12
        )

        context["video_list"] = page_data["items"]
        context["next_cursor"] = page_data["next_cursor"]
        context["has_next"] = page_data["has_next"]

        from .models import Playlist
        from django.db.models import Prefetch

        context["playlists"] = (
            Playlist.objects.filter(videos__channel=self.object)
            .prefetch_related(
                Prefetch(
                    "videos",
                    queryset=self.object.videos.model.objects.order_by(
                        "playlistvideo__position"
                    ),
                )
            )
            .distinct()
        )
        return context


class ChannelVideosView(View):
    template_name = "videos/includes/_channel_video_card_list.html"

    def get(self, request, channel_id):
        cursor = request.GET.get("cursor")
        page_data = get_channel_videos_cursor(
            channel_id=channel_id, cursor=cursor, limit=12
        )

        context = {
            "video_list": page_data["items"],
            "next_cursor": page_data["next_cursor"],
            "has_next": page_data["has_next"],
            "channel_id": channel_id,
        }

        return render(request, self.template_name, context)


class PlaylistListView(View):
    template_name = "videos/playlist_list.html"
    partial_template = "videos/includes/_playlist_card_list.html"

    def get(self, request):
        cursor = request.GET.get("cursor")
        page_data = get_playlist_list_cursor(cursor=cursor, limit=12)

        context = {
            "playlist_list": page_data["items"],
            "next_cursor": page_data["next_cursor"],
            "has_next": page_data["has_next"],
        }

        if request.htmx:
            return render(request, self.partial_template, context)
        return render(request, self.template_name, context)


class PlaylistDetailView(DetailView):
    template_name = "videos/playlist_detail.html"
    context_object_name = "playlist"
    pk_url_kwarg = "playlist_id"

    def get_object(self):
        return playlist_detail(playlist_id=self.kwargs.get("playlist_id"))


class WatchHistoryListView(View):
    template_name = "videos/history.html"
    partial_template = "videos/includes/_history_item_list.html"

    def get(self, request):
        cursor = request.GET.get("cursor")
        page_data = get_watch_history_cursor(cursor=cursor, limit=12)

        context = {
            "history_list": page_data["items"],
            "next_cursor": page_data["next_cursor"],
            "has_next": page_data["has_next"],
        }

        if request.htmx:
            return render(request, self.partial_template, context)
        return render(request, self.template_name, context)


class ClearHistoryView(View):
    def post(self, request):
        clear_watch_history()
        if request.htmx:
            return render(request, "videos/includes/_history_empty.html")
        return redirect("videos:history")


class DeleteHistoryItemView(View):
    def delete(self, request, history_id):
        delete_history_item(history_id=history_id)
        return HttpResponse("")


class WatchLaterListView(View):
    template_name = "videos/watch_later.html"
    partial_template = "videos/includes/_watch_later_item_list.html"

    def get(self, request):
        cursor = request.GET.get("cursor")
        page_data = get_watch_later_cursor(cursor=cursor, limit=12)

        context = {
            "watch_later_list": page_data["items"],
            "next_cursor": page_data["next_cursor"],
            "has_next": page_data["has_next"],
        }

        if request.htmx:
            return render(request, self.partial_template, context)
        return render(request, self.template_name, context)


class AddToWatchLaterView(View):
    def post(self, request, video_id):
        video = get_object_or_404(Video, id=video_id)
        add_to_watch_later(video=video)
        response = HttpResponse("")
        response["HX-Trigger"] = "watch-later-updated"
        return response


class RemoveFromWatchLaterView(View):
    def delete(self, request, video_id):
        remove_from_watch_later(video_id=video_id)
        response = HttpResponse("")
        response["HX-Trigger"] = "watch-later-removed"
        return response


class ClearWatchLaterView(View):
    def post(self, request):
        clear_watch_later()
        if request.htmx:
            return render(request, "videos/includes/_watch_later_empty.html")
        return redirect("videos:watch_later")


class VideoFileStreamView(View):
    def get(self, request, video_id):
        video = get_object_or_404(Video, id=video_id)
        path = video.video_file.path

        range_header = request.META.get("HTTP_RANGE", "").strip()
        range_match = re.match(r"bytes=(\d+)-(\d*)", range_header)
        size = os.path.getsize(path)
        content_type = "video/mp4"

        if range_match:
            first_byte, last_byte = range_match.groups()
            first_byte = int(first_byte) if first_byte else 0
            last_byte = int(last_byte) if last_byte else size - 1
            if last_byte >= size:
                last_byte = size - 1
            length = last_byte - first_byte + 1

            def file_iterator(file_path, offset, chunk_size=8192):
                with open(file_path, "rb") as f:
                    f.seek(offset)
                    remaining = length
                    while remaining > 0:
                        to_read = min(chunk_size, remaining)
                        data = f.read(to_read)
                        if not data:
                            break
                        yield data
                        remaining -= len(data)

            response = StreamingHttpResponse(
                file_iterator(path, first_byte), status=206, content_type=content_type
            )
            response["Content-Range"] = f"bytes {first_byte}-{last_byte}/{size}"
            response["Accept-Ranges"] = "bytes"
            response["Content-Length"] = str(length)
        else:

            def full_file_iterator(file_path, chunk_size=8192):
                with open(file_path, "rb") as f:
                    while True:
                        data = f.read(chunk_size)
                        if not data:
                            break
                        yield data

            response = StreamingHttpResponse(
                full_file_iterator(path), content_type=content_type
            )
            response["Content-Length"] = str(size)
            response["Accept-Ranges"] = "bytes"

        return response


def _notes_scope(request):
    """Which copy of the notes UI (normal / cinema layout) made the request."""
    scope = request.POST.get("scope") or request.GET.get("scope") or ""
    return scope if scope in {"normal", "cinema"} else ""


class CreateNoteView(View):
    def post(self, request, video_id):
        video = get_object_or_404(Video, id=video_id)
        content = request.POST.get("content", "").strip()
        timestamp = request.POST.get("timestamp")

        if content:
            Note.objects.create(
                video=video,
                content=content,
                timestamp=int(timestamp) if timestamp else None,
            )

        response = render(
            request,
            "videos/includes/_notes_list.html",
            {
                "video": video,
                "notes": video.notes.all(),
                "scope": _notes_scope(request),
            },
        )
        response["HX-Trigger"] = "noteCreated"
        return response


class UpdateNoteView(View):
    def post(self, request, note_id):
        note = get_object_or_404(Note, id=note_id)
        content = request.POST.get("content", "").strip()
        timestamp = request.POST.get("timestamp")

        if content:
            note.content = content
            note.timestamp = int(timestamp) if timestamp else None
            note.save()

        response = render(
            request,
            "videos/includes/_notes_list.html",
            {
                "video": note.video,
                "notes": note.video.notes.all(),
                "scope": _notes_scope(request),
            },
        )
        response["HX-Trigger"] = "noteUpdated"
        return response


class DeleteNoteView(View):
    def delete(self, request, note_id):
        note = get_object_or_404(Note, id=note_id)
        video = note.video
        note.delete()

        return render(
            request,
            "videos/includes/_notes_list.html",
            {
                "video": video,
                "notes": video.notes.all(),
                "scope": _notes_scope(request),
            },
        )


class NoteFormView(View):
    def get(self, request, video_id):
        video = get_object_or_404(Video, id=video_id)
        note_id = request.GET.get("note_id")

        if note_id:
            note = get_object_or_404(Note, id=note_id)
        else:
            note = None

        return render(
            request,
            "videos/includes/_note_form.html",
            {"video": video, "note": note, "scope": _notes_scope(request)},
        )


class SearchView(View):
    template_name = "videos/search.html"
    partial_template = "videos/includes/_search_results.html"

    def get(self, request):
        query = request.GET.get("q", "").strip()
        content_type = request.GET.get("type", "all")
        cursor = request.GET.get("cursor")

        results = paginated_unified_search(
            query=query, content_type=content_type, cursor=cursor, limit=12
        )

        context = {
            "query": query,
            "content_type": content_type,
            "results": results,
            "total_results": results["total_count"],
            "next_cursor": results["next_cursor"],
            "has_next": results["has_next"],
        }

        if request.htmx and cursor:
            return render(request, self.partial_template, context)
        return render(request, self.template_name, context)


class DeleteVideoView(View):
    def delete(self, request, video_id):
        run_in_background(delete_video, video_id=video_id)
        response = HttpResponse()
        response["HX-Redirect"] = reverse_lazy("videos:timeline")
        return response


class DeletePlaylistView(View):
    def delete(self, request, playlist_id):
        delete_videos = request.GET.get("delete_videos") == "true"
        if delete_videos:
            run_in_background(
                delete_playlist, playlist_id=playlist_id, delete_videos=True
            )
        else:
            delete_playlist(playlist_id=playlist_id, delete_videos=False)
        response = HttpResponse()
        response["HX-Redirect"] = reverse_lazy("videos:playlist_list")
        return response


class DeleteChannelView(View):
    def delete(self, request, channel_id):
        run_in_background(delete_channel, channel_id=channel_id)
        response = HttpResponse()
        response["HX-Redirect"] = reverse_lazy("videos:channel_list")
        return response


class CreatePlaylistNoteView(View):
    def post(self, request, playlist_id):
        content = request.POST.get("content", "").strip()
        if content:
            create_playlist_note(playlist_id=playlist_id, content=content)

        playlist = get_object_or_404(Playlist, id=playlist_id)
        response = render(
            request,
            "videos/includes/_playlist_notes_list.html",
            {"playlist": playlist, "notes": playlist.notes.all()},
        )
        response["HX-Trigger"] = "playlistNoteCreated"
        return response


class UpdatePlaylistNoteView(View):
    def post(self, request, note_id):
        content = request.POST.get("content", "").strip()
        if content:
            note = update_playlist_note(note_id=note_id, content=content)
        else:
            note = get_object_or_404(PlaylistNote, id=note_id)

        response = render(
            request,
            "videos/includes/_playlist_notes_list.html",
            {"playlist": note.playlist, "notes": note.playlist.notes.all()},
        )
        response["HX-Trigger"] = "playlistNoteUpdated"
        return response


class DeletePlaylistNoteView(View):
    def delete(self, request, note_id):
        note = get_object_or_404(PlaylistNote, id=note_id)
        playlist = note.playlist
        delete_playlist_note(note_id=note_id)

        return render(
            request,
            "videos/includes/_playlist_notes_list.html",
            {"playlist": playlist, "notes": playlist.notes.all()},
        )


class PlaylistNoteFormView(View):
    def get(self, request, playlist_id):
        playlist = get_object_or_404(Playlist, id=playlist_id)
        note_id = request.GET.get("note_id")

        if note_id:
            note = get_object_or_404(PlaylistNote, id=note_id)
        else:
            note = None

        return render(
            request,
            "videos/includes/_playlist_note_form.html",
            {"playlist": playlist, "note": note},
        )
