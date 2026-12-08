import json
import os
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .ai import AIServiceError, generate_recommendation
from .models import RecommendationFeedback, Trip


class TripModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="hazem", password="Strong-pass-123")

    def test_co2_savings_are_calculated_against_a_car_trip(self):
        trip = Trip(user=self.user, mode=Trip.Mode.BIKE, distance=Decimal("5.00"))

        self.assertEqual(trip.co2_saved_kg, Decimal("1.05"))

    def test_car_trip_does_not_claim_avoided_emissions(self):
        trip = Trip(user=self.user, mode=Trip.Mode.CAR, distance=Decimal("5.00"))

        self.assertEqual(trip.co2_saved_kg, Decimal("0.00"))

    def test_trip_rejects_future_dates_and_out_of_range_distances(self):
        trip = Trip(
            user=self.user,
            mode=Trip.Mode.WALK,
            distance=Decimal("1001"),
            date=timezone.localdate() + timedelta(days=1),
        )

        with self.assertRaises(ValidationError) as error:
            trip.full_clean()

        self.assertIn("date", error.exception.message_dict)
        self.assertIn("distance", error.exception.message_dict)


class TripAccessAndCrudTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="owner", password="Strong-pass-123")
        self.other_user = User.objects.create_user(username="other", password="Strong-pass-123")
        self.trip = Trip.objects.create(
            user=self.user,
            mode=Trip.Mode.BIKE,
            distance=Decimal("4.50"),
            date=timezone.localdate(),
            note="Marché",
        )

    def test_dashboard_requires_login_and_only_shows_the_current_users_trips(self):
        response = self.client.get(reverse("dashboard"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('dashboard')}")

        self.client.force_login(self.other_user)
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Marché")

    def test_user_can_create_edit_and_delete_their_trip(self):
        self.client.force_login(self.user)
        create_response = self.client.post(
            reverse("trip_create"),
            {
                "mode": Trip.Mode.TRANSIT,
                "distance": "8.20",
                "date": timezone.localdate().isoformat(),
                "note": "Bus",
            },
        )
        self.assertRedirects(create_response, reverse("dashboard"))
        created = Trip.objects.get(note="Bus")
        self.assertEqual(created.user, self.user)

        update_response = self.client.post(
            reverse("trip_update", args=[created.pk]),
            {
                "mode": Trip.Mode.WALK,
                "distance": "2.00",
                "date": timezone.localdate().isoformat(),
                "note": "À pied",
            },
        )
        self.assertRedirects(update_response, reverse("dashboard"))
        created.refresh_from_db()
        self.assertEqual(created.mode, Trip.Mode.WALK)

        delete_response = self.client.post(reverse("trip_delete", args=[created.pk]))
        self.assertRedirects(delete_response, reverse("dashboard"))
        self.assertFalse(Trip.objects.filter(pk=created.pk).exists())

    def test_user_cannot_edit_or_delete_another_users_trip(self):
        self.client.force_login(self.other_user)

        self.assertEqual(
            self.client.get(reverse("trip_update", args=[self.trip.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse("trip_delete", args=[self.trip.pk])).status_code,
            404,
        )

    def test_trip_form_reports_invalid_distance(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("trip_create"),
            {
                "mode": Trip.Mode.BIKE,
                "distance": "0",
                "date": timezone.localdate().isoformat(),
                "note": "",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "distance")
        self.assertEqual(Trip.objects.count(), 1)

    def test_date_input_uses_the_browser_iso_format(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("trip_create"))

        self.assertContains(response, f'value="{timezone.localdate().isoformat()}"')

    def test_csrf_protection_is_enabled_for_trip_creation(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        response = csrf_client.post(
            reverse("trip_create"),
            {
                "mode": Trip.Mode.BIKE,
                "distance": "2.00",
                "date": timezone.localdate().isoformat(),
                "note": "",
            },
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Trip.objects.count(), 1)


class AuthenticationTests(TestCase):
    def test_registration_creates_a_user_and_logs_them_in(self):
        response = self.client.post(
            reverse("register"),
            {"username": "new-cyclist", "password1": "A-strong-password-123", "password2": "A-strong-password-123"},
        )

        self.assertRedirects(response, reverse("dashboard"))
        self.assertTrue(User.objects.filter(username="new-cyclist").exists())
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_login_rejects_external_redirect_destinations(self):
        User.objects.create_user(username="cyclist", password="Strong-pass-123")

        response = self.client.post(
            reverse("login"),
            {
                "username": "cyclist",
                "password": "Strong-pass-123",
                "next": "https://example.invalid/",
            },
        )

        self.assertRedirects(response, reverse("dashboard"))


class AIServiceTests(TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_missing_api_key_returns_a_clear_service_error(self):
        with self.assertRaisesMessage(AIServiceError, "OPENAI_API_KEY"):
            generate_recommendation({"nombre_de_trajets": 0})

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"})
    @patch("mobility.ai.urlopen")
    def test_service_returns_recommendation_and_measured_latency(self, mock_urlopen):
        response = mock_urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"choices": [{"message": {"content": "Essayez le vélo sur votre prochain trajet."}}]}
        ).encode("utf-8")

        result = generate_recommendation({"nombre_de_trajets": 2})

        self.assertEqual(result["recommendation"], "Essayez le vélo sur votre prochain trajet.")
        self.assertIsInstance(result["latency_ms"], int)
        self.assertGreaterEqual(result["latency_ms"], 0)
        request = mock_urlopen.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(mock_urlopen.call_args.kwargs["timeout"], 8)

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"})
    @patch("mobility.ai.urlopen", side_effect=TimeoutError)
    def test_api_timeout_returns_an_explicit_error(self, _mock_urlopen):
        with self.assertRaisesMessage(AIServiceError, "ne répond pas"):
            generate_recommendation({"nombre_de_trajets": 0})


class AIViewsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ai-user", password="Strong-pass-123")
        self.client.force_login(self.user)

    def test_ai_endpoint_requires_post_and_returns_configuration_error(self):
        self.assertEqual(self.client.get(reverse("ai_recommendation")).status_code, 405)
        with override_settings(ALLOWED_HOSTS=["testserver"]):
            with patch.dict(os.environ, {}, clear=True):
                response = self.client.post(reverse("ai_recommendation"))

        self.assertEqual(response.status_code, 503)
        self.assertIn("OPENAI_API_KEY", response.json()["error"])

    def test_ai_endpoint_returns_recommendation_and_latency(self):
        with patch(
            "mobility.views.generate_recommendation",
            return_value={"recommendation": "Testez le bus demain.", "latency_ms": 245},
        ):
            response = self.client.post(reverse("ai_recommendation"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["latency_ms"], 245)

    def test_ai_endpoint_only_sends_the_current_users_trip_summary(self):
        Trip.objects.create(
            user=self.user,
            mode=Trip.Mode.BIKE,
            distance=Decimal("3.00"),
            date=timezone.localdate(),
        )
        other_user = User.objects.create_user(username="private-user")
        Trip.objects.create(
            user=other_user,
            mode=Trip.Mode.CAR,
            distance=Decimal("40.00"),
            date=timezone.localdate(),
        )
        with patch(
            "mobility.views.generate_recommendation",
            return_value={"recommendation": "Testez le bus demain.", "latency_ms": 100},
        ) as generate:
            response = self.client.post(reverse("ai_recommendation"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            generate.call_args.args[0],
            {"nombre_de_trajets": 1, "distances_km_par_mode": {"Vélo": 3.0}},
        )

    def test_feedback_endpoint_validates_and_records_user_rating(self):
        response = self.client.post(
            reverse("recommendation_feedback"),
            data=json.dumps({"helpful": True, "latency_ms": 245}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        feedback = RecommendationFeedback.objects.get()
        self.assertEqual(feedback.user, self.user)
        self.assertTrue(feedback.helpful)

        invalid = self.client.post(
            reverse("recommendation_feedback"),
            data=json.dumps({"helpful": "yes", "latency_ms": -1}),
            content_type="application/json",
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(RecommendationFeedback.objects.count(), 1)
