from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from .models import Video, Channel, Playlist, Note
from .vector_store import (
    add_video_embedding,
    add_channel_embedding,
    add_playlist_embedding,
    add_note_embedding,
    delete_embedding,
    COLLECTION_VIDEOS,
    COLLECTION_CHANNELS,
    COLLECTION_PLAYLISTS,
    COLLECTION_NOTES,
)


@receiver(post_save, sender=Video)
def index_video(sender, instance, created, **kwargs):
    text = f"{instance.title}"
    if instance.description:
        text += f" {instance.description}"

    metadata = {
        "title": instance.title,
        "channel_id": instance.channel_id,
    }
    add_video_embedding(instance.id, text, metadata)


@receiver(post_delete, sender=Video)
def remove_video(sender, instance, **kwargs):
    delete_embedding(COLLECTION_VIDEOS, instance.id)


@receiver(post_save, sender=Channel)
def index_channel(sender, instance, created, **kwargs):
    metadata = {"title": instance.title}
    add_channel_embedding(instance.id, instance.title, metadata)


@receiver(post_delete, sender=Channel)
def remove_channel(sender, instance, **kwargs):
    delete_embedding(COLLECTION_CHANNELS, instance.id)


@receiver(post_save, sender=Playlist)
def index_playlist(sender, instance, created, **kwargs):
    metadata = {"title": instance.title}
    add_playlist_embedding(instance.id, instance.title, metadata)


@receiver(post_delete, sender=Playlist)
def remove_playlist(sender, instance, **kwargs):
    delete_embedding(COLLECTION_PLAYLISTS, instance.id)


@receiver(post_save, sender=Note)
def index_note(sender, instance, created, **kwargs):
    metadata = {
        "video_id": instance.video_id,
        "timestamp": instance.timestamp or 0,
    }
    add_note_embedding(instance.id, instance.content, metadata)


@receiver(post_delete, sender=Note)
def remove_note(sender, instance, **kwargs):
    delete_embedding(COLLECTION_NOTES, instance.id)
