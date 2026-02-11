from django.shortcuts import render, redirect
from django.views.generic import ListView, DetailView, FormView
from django.views import View
from django.http import HttpResponse
from django.urls import reverse_lazy
from .selectors import (
    video_list, video_timeline, video_detail, channel_detail, 
    playlist_list, playlist_detail, channel_list
)
from .services import (
    video_increment_views, sync_video_from_url, sync_playlist_from_url, 
    video_add_to_history, clear_watch_history, delete_history_item
)
from .models import WatchHistory, Channel, Playlist

class VideoListView(ListView):
    template_name = 'videos/video_list.html'
    context_object_name = 'video_list'
    paginate_by = 12

    def get_queryset(self):
        search = self.request.GET.get('search')
        return video_list(search=search)

    def get_template_names(self):
        if self.request.htmx:
            return ['videos/includes/_video_card_list.html']
        return [self.template_name]

class TimelineView(ListView):
    template_name = 'videos/timeline.html'
    context_object_name = 'video_list'
    paginate_by = 12

    def get_queryset(self):
        return video_timeline()

    def get_template_names(self):
        if self.request.htmx:
            return ['videos/includes/_video_card_list.html']
        return [self.template_name]

class ChannelListView(ListView):
    template_name = 'videos/channel_list.html'
    context_object_name = 'channel_list'
    paginate_by = 20

    def get_queryset(self):
        return channel_list()

class VideoDetailView(DetailView):
    template_name = 'videos/video_detail.html'
    context_object_name = 'video'
    pk_url_kwarg = 'video_id'

    def get_object(self):
        video = video_detail(video_id=self.kwargs.get('video_id'))
        video_increment_views(video=video)
        video_add_to_history(video=video)
        return video

class ChannelDetailView(DetailView):
    template_name = 'videos/channel_detail.html'
    context_object_name = 'channel'
    pk_url_kwarg = 'channel_id'

    def get_object(self):
        return channel_detail(channel_id=self.kwargs.get('channel_id'))

class PlaylistListView(ListView):
    template_name = 'videos/playlist_list.html'
    context_object_name = 'playlist_list'
    
    def get_queryset(self):
        return playlist_list()

class PlaylistDetailView(DetailView):
    template_name = 'videos/playlist_detail.html'
    context_object_name = 'playlist'
    pk_url_kwarg = 'playlist_id'

    def get_object(self):
        return playlist_detail(playlist_id=self.kwargs.get('playlist_id'))

class WatchHistoryListView(ListView):
    template_name = 'videos/history.html'
    context_object_name = 'history_list'
    paginate_by = 20

    def get_queryset(self):
        return WatchHistory.objects.select_related('video__channel').all()

class ClearHistoryView(View):
    def post(self, request):
        clear_watch_history()
        if request.htmx:
            return render(request, 'videos/includes/_history_empty.html')
        return redirect('videos:history')

class DeleteHistoryItemView(View):
    def delete(self, request, history_id):
        delete_history_item(history_id=history_id)
        return HttpResponse("")
