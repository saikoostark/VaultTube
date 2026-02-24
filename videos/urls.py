from django.urls import path
from . import views

app_name = "videos"

urlpatterns = [
    path("", views.VideoListView.as_view(), name="video_list"),
    path("search/", views.SearchView.as_view(), name="search"),
    path("timeline/", views.TimelineView.as_view(), name="timeline"),
    path("v/<str:video_id>/", views.VideoDetailView.as_view(), name="video_detail"),
    path(
        "v/<str:video_id>/related/",
        views.RelatedVideosView.as_view(),
        name="video_related",
    ),
    path("v/<str:video_id>/notes/", views.CreateNoteView.as_view(), name="note_create"),
    path(
        "v/<str:video_id>/notes/form/", views.NoteFormView.as_view(), name="note_form"
    ),
    path(
        "notes/<int:note_id>/update/",
        views.UpdateNoteView.as_view(),
        name="note_update",
    ),
    path(
        "notes/<int:note_id>/delete/",
        views.DeleteNoteView.as_view(),
        name="note_delete",
    ),
    path(
        "c/<str:channel_id>/", views.ChannelDetailView.as_view(), name="channel_detail"
    ),
    path(
        "c/<str:channel_id>/videos/",
        views.ChannelVideosView.as_view(),
        name="channel_videos",
    ),
    path("channels/", views.ChannelListView.as_view(), name="channel_list"),
    path("playlists/", views.PlaylistListView.as_view(), name="playlist_list"),
    path(
        "p/<str:playlist_id>/",
        views.PlaylistDetailView.as_view(),
        name="playlist_detail",
    ),
    path(
        "p/<str:playlist_id>/notes/",
        views.CreatePlaylistNoteView.as_view(),
        name="playlist_note_create",
    ),
    path(
        "p/<str:playlist_id>/notes/form/",
        views.PlaylistNoteFormView.as_view(),
        name="playlist_note_form",
    ),
    path(
        "playlist-notes/<int:note_id>/update/",
        views.UpdatePlaylistNoteView.as_view(),
        name="playlist_note_update",
    ),
    path(
        "playlist-notes/<int:note_id>/delete/",
        views.DeletePlaylistNoteView.as_view(),
        name="playlist_note_delete",
    ),
    path("history/", views.WatchHistoryListView.as_view(), name="history"),
    path("history/clear/", views.ClearHistoryView.as_view(), name="history_clear"),
    path(
        "history/<int:history_id>/delete/",
        views.DeleteHistoryItemView.as_view(),
        name="history_delete",
    ),
    path("watch-later/", views.WatchLaterListView.as_view(), name="watch_later"),
    path(
        "watch-later/add/<str:video_id>/",
        views.AddToWatchLaterView.as_view(),
        name="watch_later_add",
    ),
    path(
        "watch-later/<str:video_id>/",
        views.RemoveFromWatchLaterView.as_view(),
        name="watch_later_remove",
    ),
    path(
        "watch-later/clear/",
        views.ClearWatchLaterView.as_view(),
        name="watch_later_clear",
    ),
    path(
        "stream/<str:video_id>/",
        views.VideoFileStreamView.as_view(),
        name="video_stream",
    ),
    path(
        "v/<str:video_id>/delete/",
        views.DeleteVideoView.as_view(),
        name="video_delete",
    ),
    path(
        "p/<str:playlist_id>/delete/",
        views.DeletePlaylistView.as_view(),
        name="playlist_delete",
    ),
    path(
        "c/<str:channel_id>/delete/",
        views.DeleteChannelView.as_view(),
        name="channel_delete",
    ),
]
