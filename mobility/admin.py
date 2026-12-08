from django.contrib import admin

from .models import RecommendationFeedback, Trip


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ("user", "mode", "distance", "date")
    list_filter = ("mode", "date")
    search_fields = ("user__username", "note")


@admin.register(RecommendationFeedback)
class RecommendationFeedbackAdmin(admin.ModelAdmin):
    list_display = ("user", "helpful", "latency_ms", "created_at")
    list_filter = ("helpful", "created_at")
