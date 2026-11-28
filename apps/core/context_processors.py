from .models import PlatformSettings


def platform(request):
    return {"platform": PlatformSettings.load()}
