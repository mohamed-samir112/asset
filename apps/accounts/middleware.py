from django.shortcuts import redirect
from django.conf import settings
from django.utils.cache import add_never_cache_headers

class NoCacheMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
    def __call__(self, request):
        response = self.get_response(request)
        if request.user.is_authenticated:
            add_never_cache_headers(response)
        return response

class GlobalLoginRequiredMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
    def __call__(self, request):
        if not request.user.is_authenticated:
            if not request.path.startswith(settings.LOGIN_URL) and \
               not request.path.startswith('/static/') and \
               not request.path.startswith('/media/') and \
               not request.path.startswith('/admin/'):
                return redirect(settings.LOGIN_URL)
        response = self.get_response(request)
        return response