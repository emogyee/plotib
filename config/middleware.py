from django.conf import settings
from django.shortcuts import render


class BrandedDebug404Middleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if settings.DEBUG and response.status_code == 404:
            return render(request, '404.html', status=404)
        return response
