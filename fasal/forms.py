from decimal import Decimal
import re

from django import forms
from django.utils import timezone

from .demo_data import LOCATIONS

STOPS = [(place, place) for place in LOCATIONS]
WEIGHT_INPUT = forms.NumberInput(attrs={"step": "0.1", "inputmode": "decimal"})
PRICE_INPUT = forms.NumberInput(attrs={"step": "1", "inputmode": "numeric"})


class SpaceRequestForm(forms.Form):
    weight_kg = forms.DecimalField(
        label="Load weight (kg)", min_value=Decimal("0.1"), max_value=10000,
        max_digits=7, decimal_places=1, widget=WEIGHT_INPUT,
    )


class ShipmentForm(forms.Form):
    travel_date = forms.DateField(
        label="Trip date (optional)", required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Choose a date to search driver listings. Leave blank for examples.",
    )
    pickup = forms.ChoiceField(label="Pickup point", choices=STOPS)
    dropoff = forms.ChoiceField(label="Destination", choices=STOPS)
    weight_kg = forms.DecimalField(
        label="Load weight (kg)", min_value=Decimal("0.1"), max_value=10000,
        max_digits=7, decimal_places=1, widget=WEIGHT_INPUT,
    )
    latest_arrival = forms.TimeField(
        label="Arrive by (Pakistan time)", input_formats=["%H:%M"],
        widget=forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
    )
    farm_price = forms.DecimalField(
        label="Farm-gate offer (PKR/kg)", min_value=0, max_digits=8, decimal_places=0, widget=PRICE_INPUT,
    )
    mandi_price = forms.DecimalField(
        label="Expected sale price (PKR/kg)", min_value=0, max_digits=8, decimal_places=0, widget=PRICE_INPUT,
    )
    handling_fees = forms.DecimalField(
        label="Loading, market or storage fees (PKR)", min_value=0, max_digits=10, decimal_places=0, widget=PRICE_INPUT,
    )
    unsold_kg = forms.DecimalField(
        label="Expected unsold after transport (kg)", min_value=0, max_value=10000,
        max_digits=7, decimal_places=1, required=False, widget=WEIGHT_INPUT,
        help_text="Include damaged, rejected, or unsold produce that earns nothing.",
    )
    hire_quote = forms.DecimalField(
        label="Whole 500 kg pickup quote (PKR)", min_value=0, max_digits=10,
        decimal_places=0, required=False, widget=PRICE_INPUT,
        help_text="Example only. Replace it with a quote for the same route and load.",
    )

    def clean(self):
        data = super().clean()
        if data.get("pickup") and data["pickup"] == data.get("dropoff"):
            self.add_error("dropoff", "Choose a destination different from the pickup point.")
        if "unsold_kg" in data:
            data["unsold_kg"] = data["unsold_kg"] or Decimal("0")
            weight = data.get("weight_kg")
            if weight is not None and data["unsold_kg"] > weight:
                self.add_error("unsold_kg", "Unsold weight cannot exceed the load weight.")
        return data


class OfferCheckForm(forms.Form):
    weight = forms.DecimalField(label="Load (kg)", min_value=Decimal("0.1"), max_digits=7, decimal_places=1, widget=WEIGHT_INPUT)
    farm = forms.DecimalField(label="Farm buyer offers (PKR/kg)", min_value=0, max_digits=8, decimal_places=0, widget=PRICE_INPUT)
    mandi = forms.DecimalField(label="Mandi buyer offers (PKR/kg)", min_value=0, max_digits=8, decimal_places=0, widget=PRICE_INPUT)
    freight = forms.DecimalField(label="Cost to transport the whole load (PKR)", min_value=0, max_digits=10, decimal_places=0, widget=PRICE_INPUT)
    fees = forms.DecimalField(label="Loading and market fees (PKR)", min_value=0, max_digits=10, decimal_places=0, widget=PRICE_INPUT)
    unsold = forms.DecimalField(label="Expected unsold (kg)", min_value=0, max_digits=7, decimal_places=1, widget=WEIGHT_INPUT)

    def clean(self):
        data = super().clean()
        if "unsold" in data and "weight" in data and data["unsold"] > data["weight"]:
            self.add_error("unsold", "Unsold kilos cannot exceed the load.")
        return data


class DriverTripForm(forms.Form):
    pickup = forms.ChoiceField(label="Pickup point", choices=STOPS)
    dropoff = forms.ChoiceField(label="Destination", choices=STOPS)
    departure = forms.DateTimeField(
        label="Departure (Pakistan time)", widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"},
        ),
    )
    arrival = forms.DateTimeField(
        label="Arrival (Pakistan time)", widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"},
        ),
    )
    spare_kg = forms.DecimalField(label="Spare capacity (kg)", min_value=Decimal("0.1"), max_value=10000,
                                  max_digits=7, decimal_places=1, widget=WEIGHT_INPUT)
    rate_per_kg = forms.IntegerField(label="Transport cost (PKR/kg)", min_value=1, max_value=10000)
    share_phone = forms.BooleanField(
        label="Show my WhatsApp number to anyone searching for a matching trip", required=False,
    )
    phone = forms.CharField(label="Pakistan WhatsApp number", required=False, max_length=30)

    def clean(self):
        data = super().clean()
        if data.get("pickup") and data["pickup"] == data.get("dropoff"):
            self.add_error("dropoff", "Choose a different destination.")
        departure, arrival = data.get("departure"), data.get("arrival")
        if departure and departure <= timezone.now():
            self.add_error("departure", "Choose a future departure.")
        if departure and arrival and (
            arrival <= departure or timezone.localtime(arrival).date() != timezone.localtime(departure).date()
        ):
            self.add_error("arrival", "Arrival must be later on the same Pakistan calendar day.")
        if data.get("share_phone"):
            phone = re.sub(r"[\s()-]", "", data.get("phone", ""))
            if not re.fullmatch(r"(?:\+92|92|0)3[0-9]{9}", phone):
                self.add_error("phone", "Enter a valid Pakistan mobile number to share it.")
            else:
                data["phone"] = "92" + phone[1:] if phone.startswith("0") else phone.lstrip("+")
        else:
            data["phone"] = ""
        return data
