from django.db import models
from django.utils.translation import gettext_lazy as _

class Channel(models.Model):
    id = models.CharField(primary_key=True, max_length=24, help_text=_("YouTube-like Channel ID"))
    title = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True)
    thumbnail = models.ImageField(upload_to='channels/thumbnails/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title

    class Meta:
        indexes = [
            models.Index(fields=['title']),
        ]

class Video(models.Model):
    id = models.CharField(primary_key=True, max_length=11, help_text=_("YouTube-like Video ID"))
    channel = models.ForeignKey(Channel, on_delete=models.CASCADE, related_name='videos')
    title = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True)
    thumbnail = models.ImageField(upload_to='videos/thumbnails/')
    video_file = models.FileField(upload_to='videos/files/')
    duration = models.DurationField(null=True, blank=True)
    views = models.PositiveBigIntegerField(default=0)
    published_at = models.DateTimeField(null=True, blank=True)
    chapters = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title

    class Meta:
        indexes = [
            models.Index(fields=['title']),
            models.Index(fields=['created_at']),
        ]
        # We specify ordering in selectors to avoid confusion with M2M through models


class Playlist(models.Model):
    id = models.CharField(primary_key=True, max_length=34, help_text=_("YouTube-like Playlist ID"))
    title = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True)
    videos = models.ManyToManyField(Video, related_name='playlists', through='PlaylistVideo')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title

    class Meta:
        indexes = [
            models.Index(fields=['title']),
        ]

class PlaylistVideo(models.Model):
    playlist = models.ForeignKey(Playlist, on_delete=models.CASCADE)
    video = models.ForeignKey(Video, on_delete=models.CASCADE)
    position = models.PositiveIntegerField()

    class Meta:
        ordering = ['position']
        unique_together = ('playlist', 'video')

class WatchHistory(models.Model):
    video = models.ForeignKey(Video, on_delete=models.CASCADE, related_name='watch_history')
    watched_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Watch History"
        ordering = ['-watched_at']
