from django import template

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
