from django.contrib import admin
from .models import (
    Channel,
    Video,
    Playlist,
    PlaylistVideo,
    PlaylistNote,
    Chapter,
    Note,
    WatchLater,
)


class ChapterInline(admin.TabularInline):
    model = Chapter
    extra = 1


class NoteInline(admin.TabularInline):
    model = Note
    extra = 1


class PlaylistNoteInline(admin.TabularInline):
    model = PlaylistNote
    extra = 1


@admin.register(Channel)
class ChannelAdmin(admin.ModelAdmin):
    list_display = ("id", "title")
    search_fields = ("title", "id")


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "channel")
    list_filter = ("channel",)
    search_fields = ("title", "description", "id")
    autocomplete_fields = ("channel",)
    inlines = [ChapterInline, NoteInline]


class PlaylistVideoInline(admin.TabularInline):
    model = PlaylistVideo
    extra = 1


@admin.register(Playlist)
class PlaylistAdmin(admin.ModelAdmin):
    list_display = ("id", "title")
    search_fields = ("title", "id")
    inlines = [PlaylistVideoInline, PlaylistNoteInline]


@admin.register(WatchLater)
class WatchLaterAdmin(admin.ModelAdmin):
    list_display = ("video", "added_at")
    list_filter = ("added_at",)
    search_fields = ("video__title", "video__id")
    autocomplete_fields = ("video",)
