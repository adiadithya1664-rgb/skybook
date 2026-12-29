import tempfile
import unittest
from pathlib import Path

from app import create_app


class AirlineAppTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "test.db"
        self.app = create_app({
            "TESTING": True,
            "DATABASE": str(self.database),
            "SECRET_KEY": "test-secret",
        })
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def register_and_login(self):
        register = self.client.post("/register", data={
            "name": "Test Passenger",
            "email": "test@example.com",
            "mobile": "9876543210",
            "password": "secret123",
        })
        self.assertEqual(register.status_code, 302)
        login = self.client.post("/login", data={
            "email": "test@example.com",
            "password": "secret123",
        })
        self.assertEqual(login.status_code, 302)
        with self.client.session_transaction() as session:
            self.assertTrue(session.permanent)

    def test_health_and_flights(self):
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        flights = self.client.get("/api/flights?origin=DEL&destination=BOM")
        self.assertEqual(flights.status_code, 200)
        self.assertGreater(len(flights.get_json()), 0)

    def test_common_route_is_available_on_multiple_dates(self):
        flights = self.client.get(
            "/api/flights?origin=DEL&destination=BOM"
        ).get_json()
        dates = {flight["departure"][:10] for flight in flights}
        self.assertGreaterEqual(len(dates), 12)

    def test_all_airport_routes_are_seeded(self):
        flights = self.client.get("/api/flights").get_json()
        routes = {
            (flight["origin"], flight["destination"])
            for flight in flights
        }
        self.assertEqual(len(routes), 30)
        self.assertIn(("MAA", "DEL"), routes)
        self.assertIn(("DEL", "MAA"), routes)

    def test_multiple_flights_per_route_and_date(self):
        route_flights = self.client.get(
            "/api/flights?origin=DEL&destination=BOM"
        ).get_json()
        date = route_flights[0]["departure"][:10]
        flights = self.client.get(
            f"/api/flights?origin=DEL&destination=BOM&date={date}"
        ).get_json()
        self.assertEqual(len(flights), 3)
        airlines = {flight["airline"] for flight in flights}
        self.assertEqual(airlines, {"Air India", "IndiGo", "Vistara"})

    def test_booking_form_defaults_to_earliest_available_date(self):
        self.register_and_login()
        flights = self.client.get("/api/flights").get_json()
        earliest_date = min(flight["departure"][:10] for flight in flights)

        response = self.client.get("/booking")

        expected_date_fields = (
            f'min="{earliest_date}" value="{earliest_date}"'
        ).encode()
        self.assertIn(expected_date_fields, response.data)

    def test_booking_and_cancellation(self):
        self.register_and_login()
        flight = self.client.get("/api/flights?origin=DEL&destination=BOM").get_json()[0]
        before = flight["seats_available"]
        booking = self.client.post("/api/bookings", json={
            "flight_id": flight["id"],
            "passenger_name": "Test Passenger",
            "passenger_email": "test@example.com",
            "seat_count": 2,
            "travel_class": "Economy",
        })
        self.assertEqual(booking.status_code, 201)
        details = booking.get_json()
        self.assertEqual(details["seat_count"], 2)

        updated = self.client.get("/api/flights?origin=DEL&destination=BOM").get_json()[0]
        self.assertEqual(updated["seats_available"], before - 2)

        cancelled = self.client.delete(f"/api/bookings/{details['pnr']}")
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(cancelled.get_json()["status"], "cancelled")

        restored = self.client.get("/api/flights?origin=DEL&destination=BOM").get_json()[0]
        self.assertEqual(restored["seats_available"], before)

    def test_api_requires_login(self):
        response = self.client.post("/api/bookings", json={
            "flight_id": 1,
            "passenger_name": "Test",
            "passenger_email": "test@example.com",
            "seat_count": 1,
        })
        self.assertEqual(response.status_code, 401)

    def test_authenticated_user_is_redirected_from_login(self):
        self.register_and_login()
        response = self.client.get("/login")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/dashboard")

    def test_demo_payment_creates_booking(self):
        self.register_and_login()
        flight = self.client.get("/api/flights?origin=DEL&destination=BOM").get_json()[0]
        booking = self.client.post("/booking", data={
            "origin": "DEL",
            "destination": "BOM",
            "travel_date": flight["departure"][:10],
            "travellers": "2",
            "travel_class": "Economy",
        })
        self.assertEqual(booking.status_code, 302)
        payment = self.client.post(f"/payment/{flight['id']}", data={
            "card_number": "1234 5678 9012 3456",
            "expiry": "12/30",
            "cvv": "123",
        })
        self.assertEqual(payment.status_code, 302)
        self.assertIn("/confirmation/", payment.location)
        pnr = payment.location.rsplit("/", 1)[-1]
        history = self.client.get("/history")
        self.assertIn(pnr.encode(), history.data)

    def test_admin_login_and_panel(self):
        login = self.client.post("/login", data={
            "email": "admin@skybook.com",
            "password": "admin123",
        })
        self.assertEqual(login.status_code, 302)
        panel = self.client.get("/admin")
        self.assertEqual(panel.status_code, 200)
        self.assertIn(b"Manage SkyBook", panel.data)


if __name__ == "__main__":
    unittest.main()
