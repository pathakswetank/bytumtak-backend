"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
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
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

admin.site.site_header = "ByTumTak Studio"
admin.site.site_title = "ByTumTak Studio"
admin.site.index_title = "Orders and pages"

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path('api/', include('pages.urls')),
]

import os

# Local development, or a server with a persistent disk (SERVE_MEDIA=1). With S3/R2 storage files are served by the bucket.
if settings.DEBUG or os.environ.get("SERVE_MEDIA") == "1":
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
