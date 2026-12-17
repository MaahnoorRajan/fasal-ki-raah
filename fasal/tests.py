from dataclasses import asdict, replace
from datetime import time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from .demo_data import DEMO_SHIPMENT, DEMO_TRIPS, OKARA
from .matching import evaluate_trip
from .models import BookingEvent, DriverTrip, SpaceRequest


class MatchingTests(SimpleTestCase):
    def test_suitable_trip_can_beat_farm_gate_after_all_fees(self):
        result = evaluate_trip(DEMO_SHIPMENT, DEMO_TRIPS[0])
        self.assertEqual(result.rejection, "")
        self.assertEqual(result.freight, Decimal("1500"))
        self.assertEqual(result.hire_saving, Decimal("3500"))
        self.assertEqual(result.mandi_net, Decimal("2050"))
        self.assertEqual(result.difference, Decimal("850"))

    def test_compatible_trip_can_still_pay_less(self):
        result = evaluate_trip(replace(DEMO_SHIPMENT, unsold_kg=Decimal("40")), DEMO_TRIPS[1])
        self.assertEqual(result.rejection, "")
        self.assertEqual(result.difference, Decimal("-450"))

    def test_unsold_crop_reduces_revenue_not_the_weight_to_transport(self):
        shipment = replace(DEMO_SHIPMENT, unsold_kg=Decimal("80"))
        result = evaluate_trip(shipment, DEMO_TRIPS[0])
        self.assertEqual(result.mandi_net, Decimal("50"))
        self.assertEqual(result.difference, Decimal("-1150"))
        self.assertIn("weight", evaluate_trip(shipment, DEMO_TRIPS[2]).rejection)

    def test_rejections_explain_distinct_constraints(self):
        for trip, reason in zip(DEMO_TRIPS[2:6], ("weight", "deadline", "before the pickup", "Pickup is not"), strict=True):
            with self.subTest(trip=trip.name):
                self.assertIn(reason, evaluate_trip(DEMO_SHIPMENT, trip).rejection)

    def test_exact_capacity_and_deadline_are_allowed(self):
        shipment = replace(DEMO_SHIPMENT, weight_kg=Decimal("500"), latest_arrival=time(10, 30))
        self.assertEqual(evaluate_trip(shipment, DEMO_TRIPS[0]).rejection, "")

    def test_no_saving_when_full_hire_vehicle_cannot_carry_load(self):
        result = evaluate_trip(replace(DEMO_SHIPMENT, weight_kg=Decimal("550")), DEMO_TRIPS[1])
        self.assertEqual(result.freight, Decimal("6600"))
        self.assertIsNone(result.hire_saving)


class PlannerTests(SimpleTestCase):
    def form_values(self, **changes):
        return {**asdict(DEMO_SHIPMENT), "latest_arrival": "14:00", **changes}

    def test_example_shows_compatible_and_excluded_trips(self):
        response = self.client.get(reverse("planner"))
        self.assertContains(response, "Fictional demo")
        self.assertEqual([r.trip.name for r in response.context["matches"]], ["Morning goods van", "Shared pickup"])
        self.assertEqual(len(response.context["rejections"]), len(DEMO_TRIPS) - 2)
        self.assertContains(response, "PKR 2,050")
        self.assertContains(response, "350 kg of capacity would be unused")
        self.assertContains(response, "Prepare carrier message", count=2)
        self.assertNotContains(response, "Request space")

    def test_submission_uses_form_weight_and_deadline(self):
        response = self.client.post(reverse("planner"), self.form_values(weight_kg="550", latest_arrival="12:00"))
        self.assertEqual([r.trip.name for r in response.context["matches"]], ["Shared pickup"])
        self.assertEqual(response.context["farm_net"], Decimal("4400"))
        self.assertFalse(response.context["is_example"])

    def test_sindh_and_warehouse_examples_are_separate_routes(self):
        sindh = self.client.get(reverse("planner"), {"example": "sindh"})
        self.assertEqual([r.trip.name for r in sindh.context["matches"]], ["Hyderabad shared pickup"])
        self.assertEqual(sindh.context["matches"][0].hire_saving, Decimal("6000"))
        warehouse = self.client.get(reverse("planner"), {"example": "warehouse"})
        self.assertEqual([r.trip.name for r in warehouse.context["matches"]], ["Morning goods van"])

    def test_warehouse_examples_match_remaining_space_and_deadline(self):
        for example, expected in (("depalpur", 3), ("bulk", 1), ("evening", 4)):
            response = self.client.get(reverse("planner"), {"example": example})
            self.assertEqual(len(response.context["matches"]), expected)
            self.assertContains(response, "200 of 500 kg available")

    def test_no_match_is_a_valid_result(self):
        response = self.client.post(reverse("planner"), self.form_values(weight_kg="900"))
        self.assertContains(response, "No demo trips fit this shipment")
        self.assertEqual(response.context["matches"], [])

    def test_entered_unsold_weight_changes_the_comparison(self):
        response = self.client.post(reverse("planner"), self.form_values(unsold_kg="20"))
        self.assertEqual(response.context["farm_net"], Decimal("1200"))
        self.assertEqual(response.context["matches"][0].mandi_net, Decimal("1550"))
        self.assertContains(response, "130 kg expected to sell")

    def test_all_unsold_still_leaves_trip_costs(self):
        response = self.client.post(reverse("planner"), self.form_values(unsold_kg="150"))
        self.assertEqual(response.context["matches"][0].mandi_net, Decimal("-1700"))

    def test_unsold_weight_cannot_exceed_load(self):
        response = self.client.post(reverse("planner"), self.form_values(unsold_kg="150.1"))
        self.assertContains(response, "Unsold weight cannot exceed the load weight.")
        self.assertNotContains(response, "Estimated proceeds after transport")

    def test_blank_unsold_weight_defaults_to_zero(self):
        response = self.client.post(reverse("planner"), self.form_values(unsold_kg=""))
        self.assertEqual(response.context["matches"][0].mandi_net, Decimal("2050"))

    def test_tenths_of_a_kilo_work_and_prices_require_whole_pkr(self):
        response = self.client.post(reverse("planner"), self.form_values(weight_kg="150.1"))
        self.assertEqual(response.context["farm_net"], Decimal("1201"))
        self.assertEqual(response.context["matches"][0].mandi_net, Decimal("2052"))
        self.assertContains(response, "150.1 kg expected to sell")
        self.assertContains(response, "PKR 2,052")
        self.assertIn("weight_kg", self.client.post(reverse("planner"), self.form_values(weight_kg="150.12")).context["form"].errors)
        self.assertIn("farm_price", self.client.post(reverse("planner"), self.form_values(farm_price="8.5")).context["form"].errors)

    def test_invalid_data_preserves_form_errors_without_results(self):
        response = self.client.post(reverse("planner"), self.form_values(dropoff=OKARA, weight_kg="0"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("dropoff", response.context["form"].errors)
        self.assertIn("weight_kg", response.context["form"].errors)
        self.assertNotContains(response, "Estimated proceeds after transport")

    def test_post_requires_csrf_token(self):
        response = Client(enforce_csrf_checks=True).post("/", self.form_values())
        self.assertEqual(response.status_code, 403)


class DriverListingTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="driver-example")
        self.other = get_user_model().objects.create_user(username="another-driver")
        tomorrow = timezone.localdate() + timedelta(days=1)
        self.day = tomorrow.isoformat()
        self.trip_data = {
            "pickup": DEMO_SHIPMENT.pickup, "dropoff": DEMO_SHIPMENT.dropoff,
            "departure": self.day + "T08:00", "arrival": self.day + "T10:30",
            "spare_kg": "200", "rate_per_kg": "7",
            "phone": "0300 0000000", "share_phone": "on",
        }

    def search(self, **updates):
        data = {**asdict(DEMO_SHIPMENT), "latest_arrival": "14:00", "travel_date": self.day}
        return self.client.post(reverse("planner"), {**data, **updates})

    def test_signup_and_sign_in(self):
        password = "example-grain-warehouse-51"
        response = self.client.post(reverse("driver-signup"), {
            "username": "grower-driver", "password1": password, "password2": password,
        })
        self.assertRedirects(response, reverse("driver-trips"))
        self.client.post(reverse("driver-logout"))
        self.assertRedirects(self.client.post(reverse("driver-login"), {
            "username": "grower-driver", "password": password,
        }), reverse("driver-trips"))

    def test_post_contact_search_and_withdraw(self):
        self.assertEqual(self.client.post(reverse("driver-trips"), self.trip_data).status_code, 302)
        self.assertFalse(DriverTrip.objects.exists())
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(reverse("driver-trips"), self.trip_data), reverse("driver-trips"))
        trip = DriverTrip.objects.get(driver=self.owner)
        self.client.logout()
        response = self.search()
        self.assertContains(response, 'data-phone="923000000000"')
        self.assertContains(response, "Contact driver")
        self.assertContains(response, "PKR 1,050")
        self.assertContains(self.search(weight_kg="201"), "No driver listings fit")
        self.assertContains(self.search(latest_arrival="10:00"), "No driver listings fit")
        self.assertContains(self.search(travel_date=(timezone.localdate() + timedelta(days=2)).isoformat()),
                            "No driver listings fit")
        self.assertNotContains(self.client.get(reverse("planner")), 'data-phone="923000000000"')
        self.client.force_login(self.other)
        withdraw = reverse("withdraw-trip", args=[trip.pk])
        self.assertEqual(self.client.post(withdraw).status_code, 404)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(withdraw).status_code, 405)
        self.assertRedirects(self.client.post(withdraw), reverse("driver-trips"))
        trip.refresh_from_db()
        self.assertEqual(trip.phone, "")
        self.assertNotContains(self.search(), "923000000000")
        self.assertContains(self.search(), "No driver listings fit")

    def test_opt_in_required_to_retain_or_display_number(self):
        self.client.force_login(self.owner)
        data = {key: value for key, value in self.trip_data.items() if key != "share_phone"}
        self.assertRedirects(self.client.post(reverse("driver-trips"), data), reverse("driver-trips"))
        self.assertEqual(DriverTrip.objects.get().phone, "")
        self.assertContains(self.search(), "This driver has not shared a contact number.")
        self.assertNotContains(self.search(), "Contact driver")

    def test_invalid_phone_or_arrival_cannot_post(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse("driver-trips"), {
            **self.trip_data, "phone": "123", "arrival": self.day + "T07:00",
        })
        self.assertIn("phone", response.context["form"].errors)
        self.assertIn("arrival", response.context["form"].errors)
        self.assertFalse(DriverTrip.objects.exists())

    def test_driver_capacity_accepts_tenths_and_rate_requires_whole_pkr(self):
        self.client.force_login(self.owner)
        data = {**self.trip_data, "spare_kg": "200.5"}
        self.assertRedirects(self.client.post(reverse("driver-trips"), data), reverse("driver-trips"))
        self.assertEqual(DriverTrip.objects.get().spare_kg, Decimal("200.5"))
        self.assertContains(self.search(weight_kg="200.5"), "Request space")
        self.assertContains(self.search(weight_kg="200.6"), "No driver listings fit")
        self.assertIn("spare_kg", self.client.post(reverse("driver-trips"), {**data, "spare_kg": "200.51"}).context["form"].errors)
        self.assertIn("rate_per_kg", self.client.post(reverse("driver-trips"), {**data, "rate_per_kg": "7.5"}).context["form"].errors)

    def post_trip_for_edit(self):
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(reverse("driver-trips"), self.trip_data), reverse("driver-trips"))
        trip = DriverTrip.objects.get()
        return trip, reverse("edit-trip", args=[trip.pk])

    def test_edit_reuses_listing_and_updates_search_and_contact(self):
        trip, edit = self.post_trip_for_edit()
        self.assertContains(self.client.get(reverse("driver-trips")), f'href="{edit}"')
        self.assertContains(self.client.get(edit), f'value="{self.day}T08:00"')
        self.assertContains(self.search(), "PKR 1,050")
        changes = {**self.trip_data, "spare_kg": "100", "rate_per_kg": "8"}
        del changes["share_phone"]
        self.assertRedirects(self.client.post(edit, changes), reverse("driver-trips"))
        trip.refresh_from_db()
        self.assertEqual(DriverTrip.objects.count(), 1)
        self.assertEqual(trip.spare_kg, 100)
        self.assertEqual(trip.phone, "")
        self.assertContains(self.search(), "No driver listings fit")
        smaller = self.search(weight_kg="100")
        self.assertContains(smaller, "PKR 800")
        self.assertNotContains(smaller, "Contact driver")

    def test_only_owner_may_edit_and_withdrawn_listing_cannot_be_edited(self):
        trip, edit = self.post_trip_for_edit()
        self.client.logout()
        self.assertEqual(self.client.get(edit).status_code, 302)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(edit).status_code, 404)
        self.assertEqual(self.client.post(edit, self.trip_data).status_code, 404)
        self.client.force_login(self.owner)
        self.client.post(reverse("withdraw-trip", args=[trip.pk]))
        self.assertEqual(self.client.get(edit).status_code, 404)
        self.assertEqual(self.client.post(edit, self.trip_data).status_code, 404)
        trip.refresh_from_db()
        self.assertFalse(trip.active)
        self.assertEqual(trip.phone, "")

    def test_invalid_edit_keeps_original_capacity(self):
        trip, edit = self.post_trip_for_edit()
        response = self.client.post(edit, {**self.trip_data, "spare_kg": "0"})
        self.assertIn("spare_kg", response.context["form"].errors)
        trip.refresh_from_db()
        self.assertEqual(trip.spare_kg, 200)

    def test_farmer_requests_space_and_only_trip_owner_sees_it_on_dashboard(self):
        self.client.force_login(self.owner)
        data = {key: value for key, value in self.trip_data.items() if key != "share_phone"}
        self.client.post(reverse("driver-trips"), data)
        trip = DriverTrip.objects.get()
        url = reverse("request-space", args=[trip.pk])
        self.client.logout()
        self.assertContains(self.search(), f'href="{url}?weight=150"')
        self.assertContains(self.client.get(url + "?weight=150"), "create an account")
        self.client.post(url, {"weight_kg": "150"})
        self.assertFalse(SpaceRequest.objects.exists())

        signup = self.client.post(reverse("driver-signup"), {
            "username": "grower-example", "password1": "example-sack-warehouse-42",
            "password2": "example-sack-warehouse-42", "next": url + "?weight=150",
        })
        self.assertRedirects(signup, url + "?weight=150")
        self.assertContains(self.client.get(url + "?weight=150"), 'value="150"')
        response = self.client.post(url, {"weight_kg": "150"}, follow=True)
        self.assertContains(response, "Pending")
        saved = SpaceRequest.objects.get()
        self.assertEqual(saved.sender.username, "grower-example")
        self.assertEqual(saved.weight_kg, Decimal("150"))
        self.assertEqual(saved.status, "pending")
        self.assertContains(self.client.post(url, {"weight_kg": "125"}), "150 kg requested")
        self.assertEqual(SpaceRequest.objects.count(), 1)
        self.assertContains(self.search(weight_kg="200"), "Request space")
        self.assertNotContains(self.client.get(reverse("driver-trips")), "Space requests")

        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse("driver-trips")), "grower-example")
        self.assertNotContains(self.client.get(url), "150 kg requested")
        self.client.force_login(self.owner)
        dashboard = self.client.get(reverse("driver-trips"))
        self.assertContains(dashboard, "grower-example")
        self.assertContains(dashboard, "150 kg · Pending")

    def test_request_rechecks_capacity_and_rejects_own_or_closed_trip(self):
        trip, edit = self.post_trip_for_edit()
        url = reverse("request-space", args=[trip.pk])
        self.assertContains(self.client.post(url, {"weight_kg": "150"}), "This is your listing")
        self.client.post(edit, {**self.trip_data, "spare_kg": "100"})
        self.client.force_login(self.other)
        response = self.client.post(url, {"weight_kg": "100.1"})
        self.assertContains(response, "This trip does not have enough spare capacity")
        self.assertFalse(SpaceRequest.objects.exists())
        self.assertRedirects(self.client.post(url, {"weight_kg": "100"}), url)

        self.client.force_login(self.owner)
        self.client.post(reverse("withdraw-trip", args=[trip.pk]))
        self.assertContains(self.client.get(reverse("driver-trips")), "100 kg · Closed")
        self.client.force_login(self.other)
        self.assertContains(self.client.get(url), "Closed")
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_signup_rejects_offsite_return_url(self):
        response = self.client.post(reverse("driver-signup"), {
            "username": "local-farmer", "password1": "example-sack-warehouse-42",
            "password2": "example-sack-warehouse-42", "next": "https://example.com/",
        })
        self.assertRedirects(response, reverse("driver-trips"))

    def test_accepting_reserves_capacity_once_and_updates_both_dashboards(self):
        trip, edit = self.post_trip_for_edit()
        grower = get_user_model().objects.create_user(username="first-grower")
        first = trip.space_requests.create(sender=grower, weight_kg=Decimal("150"))
        second = trip.space_requests.create(sender=self.other, weight_kg=Decimal("50.1"))
        accept_first = reverse("accept-space-request", args=[trip.pk, first.pk])
        accept_second = reverse("accept-space-request", args=[trip.pk, second.pk])
        self.assertEqual(self.client.get(accept_first).status_code, 405)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(accept_first).status_code, 404)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(reverse("driver-trips")), "Accept request", count=2)
        self.assertRedirects(self.client.post(accept_first), reverse("driver-trips"))
        self.assertRedirects(self.client.post(accept_first), reverse("driver-trips"))
        first.refresh_from_db()
        self.assertEqual(first.status, SpaceRequest.ACCEPTED)
        self.assertContains(self.client.get(reverse("driver-trips")), "50 kg available")
        self.assertContains(self.client.post(accept_second), "not enough remaining capacity", status_code=409)
        second.refresh_from_db()
        self.assertEqual(second.status, SpaceRequest.PENDING)
        self.assertContains(self.search(weight_kg="50.1"), "No driver listings fit")
        self.assertContains(self.search(weight_kg="50"), "Request space")

        self.assertContains(self.client.post(edit, {**self.trip_data, "spare_kg": "149"}), "weight already reserved")
        self.assertContains(self.client.post(edit, {**self.trip_data, "rate_per_kg": "8"}), "rate are fixed")
        self.assertContains(self.client.post(reverse("withdraw-trip", args=[trip.pk])),
                            "cannot be withdrawn", status_code=409)
        changes = {**self.trip_data, "spare_kg": "210", "share_phone": ""}
        self.assertRedirects(self.client.post(edit, changes), reverse("driver-trips"))
        self.assertContains(self.client.get(reverse("driver-trips")), "60 kg available")

        self.client.force_login(grower)
        self.assertContains(self.client.get(reverse("my-requests")), "150 kg · Accepted")
        self.assertNotContains(self.client.get(reverse("my-requests")), "50.1")
        self.assertContains(self.client.get(reverse("request-space", args=[trip.pk])),
                            "reserved 150 kg for your load")

    def test_fractional_requests_can_fill_the_last_tenth_of_a_kg(self):
        trip, _ = self.post_trip_for_edit()
        grower = get_user_model().objects.create_user(username="fractional-grower")
        first = trip.space_requests.create(sender=grower, weight_kg=Decimal("199.9"))
        self.assertRedirects(
            self.client.post(reverse("accept-space-request", args=[trip.pk, first.pk])), reverse("driver-trips"),
        )
        self.client.force_login(self.other)
        self.assertContains(self.search(weight_kg="0.1"), "Request space")
        receipt = reverse("request-space", args=[trip.pk])
        self.assertRedirects(self.client.post(receipt, {"weight_kg": "0.1"}), receipt)
        last = trip.space_requests.get(sender=self.other)
        self.client.force_login(self.owner)
        self.assertRedirects(
            self.client.post(reverse("accept-space-request", args=[trip.pk, last.pk])), reverse("driver-trips"),
        )
        self.assertContains(self.search(weight_kg="0.1"), "No driver listings fit")
        self.assertContains(self.client.get(reverse("driver-trips")), "0 kg available")

    def test_cannot_accept_request_after_withdrawal(self):
        trip, _ = self.post_trip_for_edit()
        item = trip.space_requests.create(sender=self.other, weight_kg=Decimal("150"))
        self.client.post(reverse("withdraw-trip", args=[trip.pk]))
        accept = reverse("accept-space-request", args=[trip.pk, item.pk])
        self.assertContains(self.client.post(accept), "This trip has closed", status_code=409)
        item.refresh_from_db()
        self.assertEqual(item.status, SpaceRequest.PENDING)

    def accepted_booking(self):
        trip, edit = self.post_trip_for_edit()
        item = trip.space_requests.create(sender=self.other, weight_kg=Decimal("150"))
        accept = reverse("accept-space-request", args=[trip.pk, item.pk])
        self.assertRedirects(self.client.post(accept), reverse("driver-trips"))
        item.refresh_from_db()
        return trip, item, reverse("booking-detail", args=[item.pk]), accept

    def test_cancellation_restores_capacity_once_and_cannot_be_accepted_again(self):
        trip, item, detail, accept = self.accepted_booking()
        self.assertEqual(item.agreement["freight_pkr"], "1050")
        self.client.force_login(self.other)
        self.assertContains(self.client.get(detail), "Transport cost PKR 1,050")
        for _ in range(2):
            self.assertRedirects(self.client.post(detail, {"action": "cancel"}), detail)
        item.refresh_from_db()
        self.assertEqual(item.status, SpaceRequest.CANCELLED)
        self.assertEqual(item.events.filter(status="cancelled").count(), 1)
        self.assertEqual(DriverTrip.objects.with_capacity().get(pk=trip.pk).remaining_kg, 200)
        self.assertContains(self.search(weight_kg="200"), "Request space")
        self.client.force_login(self.owner)
        self.assertContains(self.client.post(accept), "cancelled", status_code=409)
        self.assertEqual(item.events.count(), 2)

    def test_collection_then_sender_delivery_preserves_history_and_capacity(self):
        trip, item, detail, _ = self.accepted_booking()
        self.client.force_login(self.other)
        self.assertContains(self.client.post(detail, {"action": "deliver"}), "no longer available", status_code=409)
        self.assertContains(self.client.post(detail, {"action": "collect"}), "cannot perform", status_code=409)
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(detail, {"action": "collect"}), detail)
        self.assertRedirects(self.client.post(detail, {"action": "collect"}), detail)
        self.assertContains(self.client.post(detail, {"action": "cancel"}), "no longer available", status_code=409)
        self.assertContains(self.client.post(detail, {"action": "deliver"}), "cannot perform", status_code=409)
        self.client.force_login(self.other)
        self.assertContains(self.client.get(detail), "Confirm delivery")
        self.assertRedirects(self.client.post(detail, {"action": "deliver"}), detail)
        self.assertRedirects(self.client.post(detail, {"action": "deliver"}), detail)
        item.refresh_from_db()
        self.assertEqual(item.status, SpaceRequest.DELIVERED)
        self.assertEqual(list(item.events.order_by("pk").values_list("status", flat=True)),
                         ["accepted", "collected", "delivered"])
        self.assertEqual(DriverTrip.objects.with_capacity().get(pk=trip.pk).remaining_kg, 50)
        self.assertContains(self.client.get(reverse("my-requests")), "Delivered")
        self.assertNotContains(self.client.get(detail), "Cancel request")

    def test_booking_is_private_and_post_requires_csrf(self):
        trip, item, detail, _ = self.accepted_booking()
        stranger = get_user_model().objects.create_user(username="stranger")
        self.client.force_login(stranger)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.post(detail, {"action": "cancel"}).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(detail).status_code, 302)
        secure = Client(enforce_csrf_checks=True)
        secure.force_login(self.other)
        self.assertEqual(secure.post(detail, {"action": "cancel"}).status_code, 403)

    def test_pending_cancellation_and_driver_cancellation(self):
        trip, item, detail, _ = self.accepted_booking()
        self.assertRedirects(self.client.post(detail, {"action": "cancel"}), detail)
        pending = trip.space_requests.create(sender=self.owner, weight_kg=Decimal("30"))
        url = reverse("booking-detail", args=[pending.pk])
        self.assertRedirects(self.client.post(url, {"action": "cancel"}), url)
        self.assertEqual(DriverTrip.objects.with_capacity().get(pk=trip.pk).remaining_kg, 200)

    def test_past_accepted_trip_keeps_accepted_status_until_action(self):
        trip, item, detail, _ = self.accepted_booking()
        DriverTrip.objects.filter(pk=trip.pk).update(departure=timezone.now() - timedelta(hours=2))
        self.client.force_login(self.other)
        self.assertContains(self.client.get(reverse("my-requests")), "Accepted")
        self.assertContains(self.client.get(detail), "Accepted")
