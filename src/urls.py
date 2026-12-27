"""
URL configuration for src project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from django.views.generic import TemplateView


def api_health(request):
    return JsonResponse(
        {
            'status': 'ok',
            'project': 'Squad Finder + Local Tournament Bracket API',
            'api': '/api/',
            'admin': '/admin/',
        }
    )


urlpatterns = [
    path('', TemplateView.as_view(template_name='main/index.html'), name='page-home'),
    path('lfg/', TemplateView.as_view(template_name='main/lfg.html'), name='page-lfg'),
    path('teams/', TemplateView.as_view(template_name='main/teams.html'), name='page-teams'),
    path('tournaments/', TemplateView.as_view(template_name='main/tournaments.html'), name='page-tournaments'),
    path('chats/', TemplateView.as_view(template_name='main/chats.html'), name='page-chats'),
    path('auth/', TemplateView.as_view(template_name='main/auth.html'), name='page-auth'),
    path('profile/', TemplateView.as_view(template_name='main/profile.html'), name='page-profile'),
    path('api/health/', api_health, name='api-health'),
    path('admin/', admin.site.urls),
    path('api/', include('main.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
