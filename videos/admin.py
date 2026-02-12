from django.contrib import admin
from .models import Channel, Video, Playlist, PlaylistVideo, Chapter, Note


class ChapterInline(admin.TabularInline):
    model = Chapter
    extra = 1


class NoteInline(admin.TabularInline):
    model = Note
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
    inlines = [PlaylistVideoInline]
