from django.db import models
from django.utils.translation import gettext_lazy as _


class Channel(models.Model):
    id = models.CharField(
        primary_key=True, max_length=24, help_text=_("YouTube-like Channel ID")
    )
    title = models.CharField(max_length=255, db_index=True)
    thumbnail = models.ImageField(
        upload_to="channels/thumbnails/", blank=True, null=True
    )

    def __str__(self):
        return self.title

    class Meta:
        indexes = [
            models.Index(fields=["title"]),
        ]


class Video(models.Model):
    id = models.CharField(
        primary_key=True, max_length=11, help_text=_("YouTube-like Video ID")
    )
    channel = models.ForeignKey(
        Channel, on_delete=models.CASCADE, related_name="videos"
    )
    title = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True)
    thumbnail = models.ImageField(upload_to="videos/thumbnails/")
    video_file = models.FileField(upload_to="videos/files/")
    duration = models.DurationField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.title

    class Meta:
        indexes = [
            models.Index(fields=["title"]),
        ]


class Chapter(models.Model):
    video = models.ForeignKey(Video, on_delete=models.CASCADE, related_name="chapters")
    title = models.CharField(max_length=255)
    start_time = models.PositiveIntegerField(help_text=_("Start time in seconds"))
    duration = models.PositiveIntegerField(help_text=_("Duration in seconds"))
    position = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.video.title} - {self.title}"

    class Meta:
        ordering = ["position", "start_time"]
        indexes = [
            models.Index(fields=["video", "position"]),
        ]


class Note(models.Model):
    video = models.ForeignKey(Video, on_delete=models.CASCADE, related_name="notes")
    content = models.TextField()
    timestamp = models.PositiveIntegerField(
        null=True, blank=True, help_text=_("Timestamp in seconds (optional)")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Note for {self.video.title}"

    class Meta:
        ordering = ["timestamp", "-created_at"]
        indexes = [
            models.Index(fields=["video", "timestamp"]),
        ]


class Playlist(models.Model):
    id = models.CharField(
        primary_key=True, max_length=34, help_text=_("YouTube-like Playlist ID")
    )
    title = models.CharField(max_length=255, db_index=True)
    videos = models.ManyToManyField(
        Video, related_name="playlists", through="PlaylistVideo"
    )

    def __str__(self):
        return self.title

    class Meta:
        indexes = [
            models.Index(fields=["title"]),
        ]


class PlaylistVideo(models.Model):
    playlist = models.ForeignKey(Playlist, on_delete=models.CASCADE)
    video = models.ForeignKey(Video, on_delete=models.CASCADE)
    position = models.PositiveIntegerField()

    class Meta:
        ordering = ["position"]
        unique_together = ("playlist", "video")


class PlaylistNote(models.Model):
    playlist = models.ForeignKey(
        Playlist, on_delete=models.CASCADE, related_name="notes"
    )
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Note for {self.playlist.title}"

    class Meta:
        ordering = ["-created_at"]


class WatchHistory(models.Model):
    video = models.ForeignKey(
        Video, on_delete=models.CASCADE, related_name="watch_history"
    )
    watched_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Watch History"
        ordering = ["-watched_at"]


class WatchLater(models.Model):
    video = models.OneToOneField(
        Video, on_delete=models.CASCADE, related_name="watch_later_entry"
    )
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Watch Later"
        ordering = ["-added_at"]

    def __str__(self):
        return f"Watch Later: {self.video.title}"
