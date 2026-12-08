from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("mobility.urls")),
]

handler404 = "mobility.views.page_not_found"
handler500 = "mobility.views.server_error"
