from .models import Channel


def sidebar_context(request):
    return {
        "sidebar_channels": Channel.objects.all()[:10],
        "query": request.GET.get("q", ""),
    }
