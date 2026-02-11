from django.contrib import admin
from .models import Channel, Video, Playlist, PlaylistVideo

@admin.register(Channel)
class ChannelAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'created_at')
    search_fields = ('title', 'id')

@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'channel', 'views', 'created_at')
    list_filter = ('channel', 'created_at')
    search_fields = ('title', 'description', 'id')
    autocomplete_fields = ('channel',)

class PlaylistVideoInline(admin.TabularInline):
    model = PlaylistVideo
    extra = 1

@admin.register(Playlist)
class PlaylistAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'created_at')
    search_fields = ('title', 'id')
    inlines = [PlaylistVideoInline]
