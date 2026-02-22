import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text

SOURCE_DB_PATH = r"D:\My_Projects\FullStack\StreamingButOffline\YoutubeDownloader\database\Youtube.db"
SOURCE_MEDIA_ROOT = r"D:\courses\Youtube"


class SourceDB:
    def __init__(self):
        self.engine = create_engine(f"sqlite:///{SOURCE_DB_PATH}")
        self.Session = sessionmaker(bind=self.engine)
        self.session = self.Session()

    def get_playlists_with_stats(self):
        query = text("""
            SELECT 
                p.id,
                p.name,
                COUNT(vp.video_id) as video_count
            FROM playlists p
            LEFT JOIN video_playlist vp ON p.id = vp.playlist_id
            GROUP BY p.id, p.name
            ORDER BY p.name
        """)
        return self.session.execute(query).fetchall()

    def get_playlist_videos(self, playlist_id):
        query = text("""
            SELECT 
                v.id,
                v.name,
                v.channel_id,
                v.created_time,
                v.is_watched,
                v.stop_in,
                c.name as channel_name,
                vp.video_order
            FROM videos v
            JOIN video_playlist vp ON v.id = vp.video_id
            JOIN channels c ON v.channel_id = c.id
            WHERE vp.playlist_id = :playlist_id
            ORDER BY vp.video_order
        """)
        return self.session.execute(query, {"playlist_id": playlist_id}).fetchall()

    def get_video_chapters(self, video_id):
        query = text("""
            SELECT 
                chapter_start,
                chapter_duration,
                chapter_name
            FROM chapters
            WHERE video_id = :video_id
            ORDER BY chapter_start
        """)
        return self.session.execute(query, {"video_id": video_id}).fetchall()

    def get_all_channel_ids_in_playlists(self, playlist_ids):
        query = text("""
            SELECT DISTINCT v.channel_id, c.name
            FROM videos v
            JOIN video_playlist vp ON v.id = vp.video_id
            JOIN channels c ON v.channel_id = c.id
            WHERE vp.playlist_id IN :playlist_ids
        """)
        return self.session.execute(
            query, {"playlist_ids": tuple(playlist_ids)}
        ).fetchall()

    def close(self):
        self.session.close()


def get_video_file_path(video_id):
    return os.path.join(SOURCE_MEDIA_ROOT, "Videos", f"{video_id}.mp4")


def get_video_thumbnail_path(video_id):
    return os.path.join(SOURCE_MEDIA_ROOT, "Thumbnails", "Videos", f"{video_id}.jpg")


def get_channel_thumbnail_path(channel_id):
    return os.path.join(
        SOURCE_MEDIA_ROOT, "Thumbnails", "Channels", f"{channel_id}.jpg"
    )


def get_video_description_path(video_id):
    return os.path.join(SOURCE_MEDIA_ROOT, "Descriptions", f"{video_id}.txt")


def get_file_size(path):
    if os.path.exists(path):
        return os.path.getsize(path)
    return 0


def format_size(bytes_size):
    for unit in ["B", "KB", "MB", "GB"]:
        if bytes_size < 1024:
            return f"{bytes_size:.2f} {unit}"
        bytes_size /= 1024
    return f"{bytes_size:.2f} TB"
