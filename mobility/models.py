from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


EMISSIONS_PER_KM = {
    "bike": Decimal("0"),
    "walk": Decimal("0"),
    "transit": Decimal("0.05"),
    "carpool": Decimal("0.09"),
    "car": Decimal("0.21"),
}
CAR_EMISSIONS_PER_KM = Decimal("0.21")


class Trip(models.Model):
    class Mode(models.TextChoices):
        BIKE = "bike", "Vélo"
        WALK = "walk", "Marche"
        TRANSIT = "transit", "Transport en commun"
        CARPOOL = "carpool", "Covoiturage"
        CAR = "car", "Voiture individuelle"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="trips",
    )
    mode = models.CharField(max_length=10, choices=Mode.choices)
    distance = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.1")), MaxValueValidator(Decimal("1000"))],
    )
    date = models.DateField(default=timezone.localdate)
    note = models.CharField(max_length=60, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]

    def clean(self):
        super().clean()
        if self.date and self.date > timezone.localdate():
            raise ValidationError({"date": "La date du trajet ne peut pas être dans le futur."})

    @property
    def co2_saved_kg(self):
        avoided_per_km = CAR_EMISSIONS_PER_KM - EMISSIONS_PER_KM[self.mode]
        return (self.distance * avoided_per_km).quantize(Decimal("0.01"))

    def __str__(self):
        return f"{self.get_mode_display()} — {self.distance} km ({self.user})"


class RecommendationFeedback(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recommendation_feedback",
    )
    helpful = models.BooleanField()
    latency_ms = models.PositiveIntegerField(
        validators=[MaxValueValidator(120_000)],
        help_text="Durée mesurée par le navigateur lors de l’appel IA.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        rating = "utile" if self.helpful else "à améliorer"
        return f"{self.user} — conseil {rating}"
