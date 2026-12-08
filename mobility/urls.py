from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("inscription/", views.register, name="register"),
    path("connexion/", views.login_view, name="login"),
    path(
        "deconnexion/",
        auth_views.LogoutView.as_view(next_page="login"),
        name="logout",
    ),
    path("trajets/ajouter/", views.TripCreateView.as_view(), name="trip_create"),
    path("trajets/<int:pk>/modifier/", views.TripUpdateView.as_view(), name="trip_update"),
    path("trajets/<int:pk>/supprimer/", views.TripDeleteView.as_view(), name="trip_delete"),
    path("ia/conseil/", views.ai_recommendation, name="ai_recommendation"),
    path("ia/evaluation/", views.recommendation_feedback, name="recommendation_feedback"),
]
