from django import template
from django.utils.safestring import mark_safe
from django.urls import reverse
import json
import re

register = template.Library()


@register.filter
def format_time(seconds):
    try:
        seconds = int(float(seconds))
    except (ValueError, TypeError):
        return "0:00"

    if seconds < 0:
        return "0:00"

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60

    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


@register.filter
def format_duration(duration):
    if not duration:
        return "0:00"

    try:
        total_seconds = int(duration.total_seconds())
    except (ValueError, TypeError, AttributeError):
        return "0:00"

    if total_seconds < 0:
        return "0:00"

    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60

    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


@register.filter
def parse_description(text):
    if not text:
        return ""

    result = text

    timestamp_pattern = r"(?<!\w)(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?!\w)"

    def replace_timestamp(match):
        hours = match.group(1)
        minutes = match.group(2)
        seconds = match.group(3)
        if hours:
            total_seconds = int(hours) * 3600 + int(minutes) * 60 + int(seconds)
        else:
            total_seconds = int(minutes) * 60 + int(seconds)
        full_match = match.group(0)
        return f'<a href="#" onclick="seekTo({total_seconds}); return false;" class="text-blue-400 hover:text-blue-300">{full_match}</a>'

    result = re.sub(timestamp_pattern, replace_timestamp, result)

    url_pattern = r'(?<!["\'])(https?://[^\s<>"\'()]+)'

    def replace_url(match):
        url = match.group(1)
        display_url = url if len(url) <= 50 else url[:47] + "..."
        return f'<a href="{url}" target="_blank" rel="noopener noreferrer" class="text-blue-400 hover:text-blue-300">{display_url}</a>'

    result = re.sub(url_pattern, replace_url, result)

    hashtag_pattern = r"(?<!\w)(?<!\[)(#[a-zA-Z][\w]*)(?![\]])"

    def replace_hashtag(match):
        tag = match.group(1)
        search_url = f"/search/?q={tag[1:]}"
        return f'<a href="{search_url}" class="text-blue-400 hover:text-blue-300">{tag}</a>'

    result = re.sub(hashtag_pattern, replace_hashtag, result)

    return mark_safe(result)


@register.filter
def chapters_to_json(chapters):
    if not chapters:
        return "[]"
    data = []
    for chapter in chapters:
        data.append(
            {
                "title": chapter.title,
                "start_time": chapter.start_time,
                "duration": chapter.duration,
            }
        )
    return json.dumps(data)


@register.simple_tag
def parse_playlist_note(text, playlist):
    if not text or not playlist:
        return ""

    result = text

    video_ref_pattern = r"@(\d+)"

    def replace_video_ref(match):
        position = int(match.group(1))
        if position < 1:
            return match.group(0)

        videos = list(playlist.videos.all().order_by("playlistvideo__position"))
        if position > len(videos):
            return match.group(0)

        video = videos[position - 1]
        video_url = reverse("videos:video_detail", kwargs={"video_id": video.id})
        video_url_with_list = f"{video_url}?list={playlist.id}"
        video_title = video.title.replace('"', "&quot;").replace("'", "&#39;")

        return f'<a href="{video_url_with_list}" class="text-blue-400 hover:text-blue-300 font-medium">{video_title}</a>'

    result = re.sub(video_ref_pattern, replace_video_ref, result)

    url_pattern = r'(?<!["\'])(https?://[^\s<>"\'()]+)'

    def replace_url(match):
        url = match.group(1)
        display_url = url if len(url) <= 50 else url[:47] + "..."
        return f'<a href="{url}" target="_blank" rel="noopener noreferrer" class="text-blue-400 hover:text-blue-300">{display_url}</a>'

    result = re.sub(url_pattern, replace_url, result)

    hashtag_pattern = r"(?<!\w)(?<!\[)(#[a-zA-Z][\w]*)(?![\]])"

    def replace_hashtag(match):
        tag = match.group(1)
        search_url = f"/search/?q={tag[1:]}"
        return f'<a href="{search_url}" class="text-blue-400 hover:text-blue-300">{tag}</a>'

    result = re.sub(hashtag_pattern, replace_hashtag, result)

    return mark_safe(result)
