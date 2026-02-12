from django.core.management.base import BaseCommand
from django.db import transaction
from tqdm import tqdm
from videos.models import Video, Channel, Playlist, Note
from videos.vector_store import (
    add_video_embedding,
    add_channel_embedding,
    add_playlist_embedding,
    add_note_embedding,
    init_collections,
    get_collection_count,
    COLLECTION_VIDEOS,
    COLLECTION_CHANNELS,
    COLLECTION_PLAYLISTS,
    COLLECTION_NOTES,
)


class Command(BaseCommand):
    help = "Vectorize all existing data and store in ChromaDB"

    def add_arguments(self, parser):
        parser.add_argument(
            "--batch-size", type=int, default=100, help="Batch size for processing"
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Clear existing embeddings before re-indexing",
        )
        parser.add_argument(
            "--videos", action="store_true", help="Only vectorize videos"
        )
        parser.add_argument(
            "--channels", action="store_true", help="Only vectorize channels"
        )
        parser.add_argument(
            "--playlists", action="store_true", help="Only vectorize playlists"
        )
        parser.add_argument("--notes", action="store_true", help="Only vectorize notes")

    def handle(self, *args, **options):
        batch_size = options["batch_size"]
        clear = options["clear"]
        only_videos = options["videos"]
        only_channels = options["channels"]
        only_playlists = options["playlists"]
        only_notes = options["notes"]

        do_all = not (only_videos or only_channels or only_playlists or only_notes)

        init_collections()

        if clear:
            self.stdout.write(self.style.WARNING("Clearing existing embeddings..."))
            self._clear_collections()

        self.stdout.write(self.style.SUCCESS("Starting vectorization..."))

        if do_all or only_videos:
            self._vectorize_videos(batch_size)
        if do_all or only_channels:
            self._vectorize_channels(batch_size)
        if do_all or only_playlists:
            self._vectorize_playlists(batch_size)
        if do_all or only_notes:
            self._vectorize_notes(batch_size)

        self.stdout.write(self.style.SUCCESS("\nVectorization complete!"))
        self._print_stats()

    def _clear_collections(self):
        from videos.vector_store import get_chroma_client

        client = get_chroma_client()
        for name in [
            COLLECTION_VIDEOS,
            COLLECTION_CHANNELS,
            COLLECTION_PLAYLISTS,
            COLLECTION_NOTES,
        ]:
            try:
                client.delete_collection(name)
            except Exception:
                pass
        init_collections()

    def _vectorize_videos(self, batch_size):
        videos = Video.objects.select_related("channel").all()
        total = videos.count()
        if total == 0:
            self.stdout.write("No videos to vectorize.")
            return

        self.stdout.write(f"\nVectorizing {total} videos...")
        for video in tqdm(
            videos.iterator(chunk_size=batch_size), total=total, desc="Videos"
        ):
            text = f"{video.title}"
            if video.description:
                text += f" {video.description}"
            metadata = {
                "title": video.title,
                "channel_id": video.channel_id,
            }
            add_video_embedding(video.id, text, metadata)

    def _vectorize_channels(self, batch_size):
        channels = Channel.objects.all()
        total = channels.count()
        if total == 0:
            self.stdout.write("No channels to vectorize.")
            return

        self.stdout.write(f"\nVectorizing {total} channels...")
        for channel in tqdm(
            channels.iterator(chunk_size=batch_size), total=total, desc="Channels"
        ):
            metadata = {"title": channel.title}
            add_channel_embedding(channel.id, channel.title, metadata)

    def _vectorize_playlists(self, batch_size):
        playlists = Playlist.objects.all()
        total = playlists.count()
        if total == 0:
            self.stdout.write("No playlists to vectorize.")
            return

        self.stdout.write(f"\nVectorizing {total} playlists...")
        for playlist in tqdm(
            playlists.iterator(chunk_size=batch_size), total=total, desc="Playlists"
        ):
            metadata = {"title": playlist.title}
            add_playlist_embedding(playlist.id, playlist.title, metadata)

    def _vectorize_notes(self, batch_size):
        notes = Note.objects.select_related("video").all()
        total = notes.count()
        if total == 0:
            self.stdout.write("No notes to vectorize.")
            return

        self.stdout.write(f"\nVectorizing {total} notes...")
        for note in tqdm(
            notes.iterator(chunk_size=batch_size), total=total, desc="Notes"
        ):
            metadata = {
                "video_id": note.video_id,
                "timestamp": note.timestamp or 0,
            }
            add_note_embedding(note.id, note.content, metadata)

    def _print_stats(self):
        self.stdout.write("\n--- ChromaDB Stats ---")
        self.stdout.write(
            f"Videos:    {get_collection_count(COLLECTION_VIDEOS)} embeddings"
        )
        self.stdout.write(
            f"Channels:  {get_collection_count(COLLECTION_CHANNELS)} embeddings"
        )
        self.stdout.write(
            f"Playlists: {get_collection_count(COLLECTION_PLAYLISTS)} embeddings"
        )
        self.stdout.write(
            f"Notes:     {get_collection_count(COLLECTION_NOTES)} embeddings"
        )
