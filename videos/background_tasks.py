import threading
import logging
from django.db import connection

logger = logging.getLogger(__name__)


def run_in_background(func, **kwargs):
    """
    Run a function in a background daemon thread.
    Handles Django DB connection cleanup automatically.

    Usage:
        run_in_background(delete_video, video_id="abc123")
    """

    def wrapper():
        try:
            connection.close()
            func(**kwargs)
        except Exception as e:
            logger.error(f"Background task failed: {func.__name__} - {e}")
        finally:
            connection.close()

    thread = threading.Thread(target=wrapper, daemon=True)
    thread.start()
    return thread
