import json
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Avg, Count, Q
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.formats import date_format
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, UpdateView

from .ai import AIServiceError, generate_recommendation
from .forms import LoginForm, RegisterForm, TripForm
from .models import RecommendationFeedback, Trip


@login_required
def dashboard(request):
    trips = request.user.trips.all()
    trip_list = list(trips)
    today = timezone.localdate()
    month_trips = trips.filter(date__year=today.year, date__month=today.month).count()
    distance_total = sum((trip.distance for trip in trip_list), Decimal("0"))
    co2_total = sum((trip.co2_saved_kg for trip in trip_list), Decimal("0"))

    recent_days = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    daily_totals = {
        day: sum(
            (trip.co2_saved_kg for trip in trip_list if trip.date == day),
            Decimal("0"),
        )
        for day in recent_days
    }
    chart_scale = max(max(daily_totals.values(), default=Decimal("0")), Decimal("3"))
    week_data = [
        {
            "label": date_format(day, "D"),
            "date": day,
            "saved": daily_totals[day],
            "height": max(4, int(daily_totals[day] / chart_scale * 100)),
        }
        for day in recent_days
    ]

    feedback = request.user.recommendation_feedback.aggregate(
        total=Count("id"),
        helpful=Count("id", filter=Q(helpful=True)),
        average_latency=Avg("latency_ms"),
    )
    helpful_percent = (
        round(feedback["helpful"] * 100 / feedback["total"])
        if feedback["total"]
        else None
    )
    return render(
        request,
        "mobility/dashboard.html",
        {
            "trips": trip_list,
            "trip_count": month_trips,
            "distance_total": distance_total,
            "co2_total": co2_total,
            "week_data": week_data,
            "week_total": sum(daily_totals.values(), Decimal("0")),
            "feedback_count": feedback["total"],
            "helpful_percent": helpful_percent,
            "average_latency": round(feedback["average_latency"])
            if feedback["average_latency"] is not None
            else None,
        },
    )


class TripCreateView(LoginRequiredMixin, CreateView):
    form_class = TripForm
    template_name = "mobility/trip_form.html"

    def form_valid(self, form):
        form.instance.user = self.request.user
        messages.success(self.request, "Votre trajet a bien été ajouté.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy("dashboard")


class TripUpdateView(LoginRequiredMixin, UpdateView):
    form_class = TripForm
    template_name = "mobility/trip_form.html"

    def get_queryset(self):
        return Trip.objects.filter(user=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["editing"] = True
        return context

    def form_valid(self, form):
        messages.success(self.request, "Votre trajet a bien été modifié.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy("dashboard")


class TripDeleteView(LoginRequiredMixin, DeleteView):
    template_name = "mobility/trip_confirm_delete.html"
    success_url = reverse_lazy("dashboard")

    def get_queryset(self):
        return Trip.objects.filter(user=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "Votre trajet a bien été supprimé.")
        return super().form_valid(form)


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Bienvenue sur EcoTrack !")
        return redirect("dashboard")
    return render(request, "registration/register.html", {"form": form})


@login_required
@require_POST
def ai_recommendation(request):
    user_trips = list(request.user.trips.all()[:20])
    summary = {
        "nombre_de_trajets": len(user_trips),
        "distances_km_par_mode": {
            Trip.Mode(mode).label: round(float(distance), 1)
            for mode, distance in _distances_by_mode(user_trips).items()
        },
    }
    try:
        result = generate_recommendation(summary)
    except AIServiceError as error:
        return JsonResponse({"error": str(error)}, status=503)
    return JsonResponse(result)


def _distances_by_mode(trips):
    totals = {}
    for trip in trips:
        totals[trip.mode] = totals.get(trip.mode, Decimal("0")) + trip.distance
    return totals


@login_required
@require_POST
def recommendation_feedback(request):
    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "La réponse envoyée est invalide."}, status=400)
    helpful = payload.get("helpful") if isinstance(payload, dict) else None
    latency = payload.get("latency_ms") if isinstance(payload, dict) else None
    if (
        type(helpful) is not bool
        or type(latency) is not int
        or not 0 <= latency <= 120_000
    ):
        return JsonResponse({"error": "Évaluation invalide."}, status=400)
    RecommendationFeedback.objects.create(
        user=request.user,
        helpful=helpful,
        latency_ms=latency,
    )
    return JsonResponse({"message": "Merci pour votre retour."}, status=201)


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        next_url = request.POST.get("next") or request.GET.get("next")
        if next_url and url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(next_url)
        return redirect("dashboard")
    return render(
        request,
        "registration/login.html",
        {"form": form, "next": request.GET.get("next", "")},
    )


def page_not_found(request, exception):
    return render(request, "404.html", status=404)


def server_error(request):
    return render(request, "500.html", status=500)
