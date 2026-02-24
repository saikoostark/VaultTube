import os
import time
from typing import Optional
import chromadb
from chromadb.config import Settings
from chromadb.api.types import Metadata, Embedding
from django.conf import settings

CHROMA_PERSIST_DIR = os.path.join(settings.BASE_DIR, "chroma_db")
COLLECTION_VIDEOS = "videos"
COLLECTION_CHANNELS = "channels"
COLLECTION_PLAYLISTS = "playlists"
COLLECTION_NOTES = "notes"
COLLECTION_PLAYLIST_NOTES = "playlist_notes"

SIMILARITY_THRESHOLD = 0.3
DEFAULT_N_RESULTS = 20

_chroma_client = None
_collection_cache = {}


def get_chroma_client():
    global _chroma_client
    if _chroma_client is None:
        _chroma_client = chromadb.PersistentClient(
            path=CHROMA_PERSIST_DIR,
            settings=Settings(
                anonymized_telemetry=False,
                allow_reset=True,
            ),
        )
    return _chroma_client


def get_or_create_collection(name: str):
    client = get_chroma_client()

    cache_ttl = getattr(settings, "CHROMADB_COLLECTION_CACHE_TTL", 30)
    now = time.time()
    cached = _collection_cache.get(name)

    if cached and (now - cached["timestamp"]) < cache_ttl:
        return cached["collection"]

    try:
        collection = client.get_collection(name)
    except Exception:
        collection = client.create_collection(
            name=name, metadata={"hnsw:space": "cosine"}
        )

    _collection_cache[name] = {"collection": collection, "timestamp": now}
    return collection


def init_collections():
    for collection_name in [
        COLLECTION_VIDEOS,
        COLLECTION_CHANNELS,
        COLLECTION_PLAYLISTS,
        COLLECTION_NOTES,
        COLLECTION_PLAYLIST_NOTES,
    ]:
        get_or_create_collection(collection_name)


def add_video_embedding(video_id: str, text: str, metadata: dict = None):
    from .embeddings import get_embedding

    embedding = get_embedding(text)
    if embedding is None:
        return

    collection = get_or_create_collection(COLLECTION_VIDEOS)
    meta = metadata or {}
    meta["type"] = "video"

    collection.upsert(
        ids=[video_id], embeddings=[embedding], metadatas=[meta], documents=[text]
    )


def add_channel_embedding(channel_id: str, text: str, metadata: dict = None):
    from .embeddings import get_embedding

    embedding = get_embedding(text)
    if embedding is None:
        return

    collection = get_or_create_collection(COLLECTION_CHANNELS)
    meta = metadata or {}
    meta["type"] = "channel"

    collection.upsert(
        ids=[channel_id], embeddings=[embedding], metadatas=[meta], documents=[text]
    )


def add_playlist_embedding(playlist_id: str, text: str, metadata: dict = None):
    from .embeddings import get_embedding

    embedding = get_embedding(text)
    if embedding is None:
        return

    collection = get_or_create_collection(COLLECTION_PLAYLISTS)
    meta = metadata or {}
    meta["type"] = "playlist"

    collection.upsert(
        ids=[playlist_id], embeddings=[embedding], metadatas=[meta], documents=[text]
    )


def add_note_embedding(note_id: str, text: str, metadata: dict = None):
    from .embeddings import get_embedding

    embedding = get_embedding(text)
    if embedding is None:
        return

    collection = get_or_create_collection(COLLECTION_NOTES)
    meta = metadata or {}
    meta["type"] = "note"

    collection.upsert(
        ids=[str(note_id)], embeddings=[embedding], metadatas=[meta], documents=[text]
    )


def add_playlist_note_embedding(note_id: str, text: str, metadata: dict = None):
    from .embeddings import get_embedding

    embedding = get_embedding(text)
    if embedding is None:
        return

    collection = get_or_create_collection(COLLECTION_PLAYLIST_NOTES)
    meta = metadata or {}
    meta["type"] = "playlist_note"

    collection.upsert(
        ids=[str(note_id)], embeddings=[embedding], metadatas=[meta], documents=[text]
    )


def delete_embedding(collection_name: str, item_id: str):
    collection = get_or_create_collection(collection_name)
    try:
        collection.delete(ids=[str(item_id)])
    except Exception:
        pass


def search_similar(
    query: str,
    collection_name: str = None,
    n_results: int = DEFAULT_N_RESULTS,
) -> dict:
    from .embeddings import get_embedding

    query_embedding = get_embedding(query)
    if query_embedding is None:
        return {
            "videos": {"ids": [], "distances": [], "metadatas": [], "count": 0},
            "channels": {"ids": [], "distances": [], "metadatas": [], "count": 0},
            "playlists": {"ids": [], "distances": [], "metadatas": [], "count": 0},
            "notes": {"ids": [], "distances": [], "metadatas": [], "count": 0},
            "playlist_notes": {"ids": [], "distances": [], "metadatas": [], "count": 0},
        }

    results = {
        "videos": {"ids": [], "distances": [], "metadatas": [], "count": 0},
        "channels": {"ids": [], "distances": [], "metadatas": [], "count": 0},
        "playlists": {"ids": [], "distances": [], "metadatas": [], "count": 0},
        "notes": {"ids": [], "distances": [], "metadatas": [], "count": 0},
        "playlist_notes": {"ids": [], "distances": [], "metadatas": [], "count": 0},
    }

    collections_to_search = (
        [collection_name]
        if collection_name
        else [
            COLLECTION_VIDEOS,
            COLLECTION_CHANNELS,
            COLLECTION_PLAYLISTS,
            COLLECTION_NOTES,
            COLLECTION_PLAYLIST_NOTES,
        ]
    )

    for coll_name in collections_to_search:
        try:
            collection = get_or_create_collection(coll_name)
            count = collection.count()
            if count == 0:
                continue

            search_results = collection.query(
                query_embeddings=[query_embedding],
                n_results=min(n_results, count),
            )

            results[coll_name] = {
                "ids": search_results.get("ids", [[]])[0],
                "distances": search_results.get("distances", [[]])[0],
                "metadatas": search_results.get("metadatas", [[]])[0],
                "count": count,
            }
        except Exception as e:
            continue

    return results


def get_collection_count(collection_name: str) -> int:
    collection = get_or_create_collection(collection_name)
    return collection.count()
