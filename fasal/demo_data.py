from dataclasses import replace
from datetime import time
from decimal import Decimal

from .matching import Shipment, Stop, Trip

OKARA = "Okara collection point"
DEPALPUR = "Depalpur collection point"
SAHIWAL = "Sahiwal mandi"
WAREHOUSE = "Sahiwal warehouse"
KARACHI = "Karachi collection point"
HYDERABAD = "Hyderabad mandi"
LOCATIONS = (OKARA, DEPALPUR, SAHIWAL, WAREHOUSE, KARACHI, HYDERABAD)

# Fictional vehicles, stop orders, schedules and prices. No carriers are listed.
DEMO_TRIPS = (
    Trip("Morning goods van", (Stop(OKARA, time(8)), Stop(SAHIWAL, time(10, 30)), Stop(WAREHOUSE, time(11))), 500, 10),
    Trip("Shared pickup", (Stop(DEPALPUR, time(8)), Stop(OKARA, time(9)), Stop(SAHIWAL, time(12))), 600, 12),
    Trip("Small van", (Stop(OKARA, time(9)), Stop(SAHIWAL, time(11))), 75, 9),
    Trip("Afternoon goods van", (Stop(OKARA, time(14)), Stop(SAHIWAL, time(15, 30))), 500, 8),
    Trip("Return pickup", (Stop(SAHIWAL, time(9)), Stop(OKARA, time(11))), 250, 8),
    Trip("Hyderabad shared pickup", (Stop(KARACHI, time(8)), Stop(HYDERABAD, time(12, 30))), 500, 20),
)

DEMO_SHIPMENT = Shipment(OKARA, SAHIWAL, Decimal("150"), time(14), Decimal("8"),
                         Decimal("25"), Decimal("200"), hire_quote=Decimal("5000"))
DEMO_CASES = {
    "punjab": DEMO_SHIPMENT,
    "warehouse": Shipment(OKARA, WAREHOUSE, Decimal("150"), time(14), Decimal("8"),
                          Decimal("25"), Decimal("200"), hire_quote=Decimal("5000")),
    "sindh": Shipment(KARACHI, HYDERABAD, Decimal("150"), time(14), Decimal("8"),
                      Decimal("35"), Decimal("200"), hire_quote=Decimal("9000")),
}

# Sample requests on a single warehouse corridor. Only accepted loads reserve space.
WAREHOUSE_RUNS = (
    ("Dawn mini-truck", 6, 9, 500, 9, ((180, "Accepted"), (120, "Accepted"), (80, "Pending"))),
    ("Growers' pickup", 8, 11, 400, 11, ((160, "Accepted"), (60, "Pending"))),
    ("Noon goods carrier", 10, 13, 650, 8, ((250, "Accepted"), (90, "Accepted"), (100, "Pending"))),
    ("Evening farm van", 14, 17, 300, 7, ((100, "Accepted"), (50, "Pending"))),
)
WAREHOUSE_BOARD = []
for name, departure, arrival, capacity, rate, requests in WAREHOUSE_RUNS:
    remaining = capacity - sum(weight for weight, status in requests if status == "Accepted")
    trip = Trip(name, (Stop(DEPALPUR, time(departure)), Stop(WAREHOUSE, time(arrival))), remaining, rate)
    WAREHOUSE_BOARD.append((trip, capacity, requests))

DEMO_TRIPS += tuple(trip for trip, capacity, requests in WAREHOUSE_BOARD)
DEMO_CASES.update({
    "depalpur": replace(DEMO_SHIPMENT, pickup=DEPALPUR, dropoff=WAREHOUSE),
    "bulk": replace(DEMO_SHIPMENT, pickup=DEPALPUR, dropoff=WAREHOUSE, weight_kg=Decimal("300")),
    "evening": replace(DEMO_SHIPMENT, pickup=DEPALPUR, dropoff=WAREHOUSE, latest_arrival=time(18)),
})
