import os
import threading
import logging
from typing import Optional
from django.conf import settings

logging.getLogger("sentence_transformers").setLevel(logging.WARNING)
logging.getLogger("transformers").setLevel(logging.ERROR)

_embedding_model = None
_model_lock = threading.Lock()
_encode_lock = threading.Lock()
_preload_thread = None

MODEL_NAME = "all-MiniLM-L6-v2"
MODEL_CACHE_DIR = os.path.join(settings.BASE_DIR, ".model_cache")


def _is_model_cached() -> bool:
    model_path = os.path.join(
        MODEL_CACHE_DIR,
        "models--sentence-transformers--" + MODEL_NAME.replace("/", "--"),
    )
    if os.path.exists(model_path):
        snapshots_path = os.path.join(model_path, "snapshots")
        if os.path.exists(snapshots_path) and os.listdir(snapshots_path):
            return True
    alt_path = os.path.join(MODEL_CACHE_DIR, "sentence-transformers", MODEL_NAME)
    if os.path.exists(alt_path) and os.listdir(alt_path):
        return True
    return False


os.environ["HF_HOME"] = MODEL_CACHE_DIR
os.environ["HF_HUB_CACHE"] = MODEL_CACHE_DIR
os.environ["TRANSFORMERS_CACHE"] = MODEL_CACHE_DIR
os.environ["SENTENCE_TRANSFORMERS_HOME"] = MODEL_CACHE_DIR


def get_embedding_model():
    global _embedding_model
    if _embedding_model is None:
        with _model_lock:
            if _embedding_model is None:
                os.makedirs(MODEL_CACHE_DIR, exist_ok=True)

                from sentence_transformers import SentenceTransformer

                _embedding_model = SentenceTransformer(
                    f"sentence-transformers/{MODEL_NAME}",
                    cache_folder=MODEL_CACHE_DIR,
                    local_files_only=_is_model_cached(),
                )
    return _embedding_model


def preload_model():
    get_embedding_model()


def start_background_preload():
    global _preload_thread

    if _preload_thread is not None:
        return

    def _load():
        get_embedding_model()

    _preload_thread = threading.Thread(target=_load, daemon=True)
    _preload_thread.start()


def get_embedding(text: str) -> Optional[list[float]]:
    if not text or not text.strip():
        return None
    model = get_embedding_model()
    with _encode_lock:
        embedding = model.encode(text.strip(), convert_to_numpy=True)
    return embedding.tolist()


def get_embeddings(texts: list[str]) -> list[Optional[list[float]]]:
    if not texts:
        return []

    valid_texts = []
    valid_indices = []
    for i, text in enumerate(texts):
        if text and text.strip():
            valid_texts.append(text.strip())
            valid_indices.append(i)

    if not valid_texts:
        return [None] * len(texts)

    model = get_embedding_model()
    with _encode_lock:
        embeddings = model.encode(valid_texts, convert_to_numpy=True)

    result = [None] * len(texts)
    for idx, embedding in zip(valid_indices, embeddings):
        result[idx] = embedding.tolist()

    return result
