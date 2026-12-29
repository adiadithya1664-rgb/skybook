import os
import secrets
import sqlite3
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DATABASE = BASE_DIR / "airline.db"


class APIError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE=os.environ.get("AIRLINE_DB", str(DEFAULT_DATABASE)),
        SECRET_KEY=os.environ.get("SECRET_KEY", "development-only-change-this"),
        JSON_SORT_KEYS=False,
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if config:
        app.config.update(config)

    def get_db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"], timeout=10)
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def initialize_database():
        db = get_db()
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                mobile TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                is_admin INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS flights (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                flight_number TEXT NOT NULL UNIQUE,
                airline TEXT NOT NULL,
                origin TEXT NOT NULL,
                destination TEXT NOT NULL,
                departure TEXT NOT NULL,
                arrival TEXT NOT NULL,
                duration TEXT NOT NULL,
                price REAL NOT NULL,
                seats_available INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pnr TEXT NOT NULL UNIQUE,
                user_id INTEGER NOT NULL,
                passenger_name TEXT NOT NULL,
                passenger_email TEXT NOT NULL,
                flight_id INTEGER NOT NULL,
                seat_count INTEGER NOT NULL,
                travel_class TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (flight_id) REFERENCES flights(id)
            );

            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                booking_id INTEGER NOT NULL UNIQUE,
                amount REAL NOT NULL,
                payment_method TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (booking_id) REFERENCES bookings(id) ON DELETE CASCADE
            );
            """
        )

        if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            db.execute(
                """
                INSERT INTO users (
                    name, email, mobile, password_hash, is_admin, created_at
                ) VALUES (?, ?, ?, ?, 1, ?)
                """,
                (
                    "Administrator",
                    "admin@skybook.com",
                    "0000000000",
                    generate_password_hash("admin123"),
                    datetime.now().isoformat(),
                ),
            )

        flight_count = db.execute("SELECT COUNT(*) FROM flights").fetchone()[0]
        if flight_count < 1080:
            db.execute("DELETE FROM payments")
            db.execute("DELETE FROM bookings")
            db.execute("DELETE FROM flights")
            seed_flights(db)
        db.commit()

    def seed_flights(db):
        now = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        airports = ["DEL", "BOM", "BLR", "GOI", "HYD", "MAA"]
        airlines = [
            ("AI", "Air India"),
            ("6E", "IndiGo"),
            ("UK", "Vistara"),
        ]
        routes = []
        route_index = 0
        for origin in airports:
            for destination in airports:
                if origin == destination:
                    continue
                code, airline = airlines[route_index % len(airlines)]
                duration_hours = 2 + (route_index % 7)
                price = 4500 + (route_index * 180)
                routes.append(
                    (
                        f"{code}{101 + route_index}",
                        airline,
                        origin,
                        destination,
                        duration_hours,
                        price,
                    )
                )
                route_index += 1

        slot_airlines = [
            ("AI", "Air India"),
            ("6E", "IndiGo"),
            ("UK", "Vistara"),
        ]
        for day in range(1, 13):
            for route_index, (
                number,
                primary_airline,
                origin,
                destination,
                duration_hours,
                price,
            ) in enumerate(routes):
                for slot in range(3):
                    primary_code = number[:2]
                    other_airlines = [
                        item for item in slot_airlines
                        if item[0] != primary_code
                    ]
                    slot_options = [
                        (primary_code, primary_airline),
                        *other_airlines,
                    ]
                    slot_code, slot_airline = slot_options[slot]
                    if slot == 0:
                        base_number = number
                    else:
                        base_number = f"{slot_code}{101 + route_index}-{slot}"
                    flight_number = f"{base_number}-D{day}"
                    departure = now + timedelta(
                        days=day,
                        hours=8 + (slot * 3),
                    )
                    slot_duration = duration_hours + (slot % 2)
                    arrival = departure + timedelta(hours=slot_duration)
                    db.execute(
                        """
                        INSERT INTO flights (
                            flight_number, airline, origin, destination, departure,
                            arrival, duration, price, seats_available
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            flight_number,
                            slot_airline,
                            origin,
                            destination,
                            departure.isoformat(),
                            arrival.isoformat(),
                            f"{slot_duration}h",
                            price + (slot * 600),
                            24,
                        ),
                    )

    def current_user():
        user_id = session.get("user_id")
        if user_id is None:
            return None
        return get_db().execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if current_user() is None:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Please log in to continue."}), 401
                return redirect(url_for("login", next=request.path))
            return view(*args, **kwargs)
        return wrapped

    def admin_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if user is None:
                return redirect(url_for("login", next=request.path))
            if not user["is_admin"]:
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)
        return wrapped

    def validate_date(value):
        if not value:
            return None
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError as error:
            raise APIError("Date must use YYYY-MM-DD format.") from error
        return value

    def search_flights(origin="", destination="", date=""):
        query = "SELECT * FROM flights WHERE seats_available > 0"
        params = []
        if origin:
            query += " AND origin = ?"
            params.append(origin.upper())
        if destination:
            query += " AND destination = ?"
            params.append(destination.upper())
        if date:
            query += " AND substr(departure, 1, 10) = ?"
            params.append(date)
        query += " ORDER BY departure"
        return get_db().execute(query, params).fetchall()

    def row_to_flight(row):
        return {
            "id": row["id"],
            "flight_number": row["flight_number"],
            "airline": row["airline"],
            "origin": row["origin"],
            "destination": row["destination"],
            "departure": row["departure"],
            "arrival": row["arrival"],
            "duration": row["duration"],
            "price": row["price"],
            "seats_available": row["seats_available"],
        }

    def generate_pnr(db):
        for _ in range(10):
            pnr = "".join(
                secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789")
                for _ in range(6)
            )
            if db.execute(
                "SELECT 1 FROM bookings WHERE pnr = ?",
                (pnr,),
            ).fetchone() is None:
                return pnr
        raise APIError("Could not generate a booking reference.", 500)

    def create_booking_record(db, user_id, name, email, flight_id, seat_count, travel_class):
        flight = db.execute(
            "SELECT * FROM flights WHERE id = ?",
            (flight_id,),
        ).fetchone()
        if flight is None:
            raise APIError("The selected flight does not exist.", 404)
        if flight["seats_available"] < seat_count:
            raise APIError("Not enough seats are available.", 409)

        pnr = generate_pnr(db)
        cursor = db.execute(
            """
            INSERT INTO bookings (
                pnr, user_id, passenger_name, passenger_email, flight_id,
                seat_count, travel_class, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?)
            """,
            (
                pnr,
                user_id,
                name,
                email,
                flight_id,
                seat_count,
                travel_class,
                datetime.now().isoformat(),
            ),
        )
        db.execute(
            "UPDATE flights SET seats_available = seats_available - ? WHERE id = ?",
            (seat_count, flight_id),
        )
        return pnr, cursor.lastrowid

    def get_booking_details(pnr):
        row = get_db().execute(
            """
            SELECT b.*, f.flight_number, f.airline, f.origin, f.destination,
                   f.departure, f.arrival, f.duration, f.price,
                   p.amount, p.payment_method, p.status AS payment_status
            FROM bookings b
            JOIN flights f ON f.id = b.flight_id
            LEFT JOIN payments p ON p.booking_id = b.id
            WHERE b.pnr = ?
            """,
            (pnr,),
        ).fetchone()
        if row is None:
            return None
        return {
            "pnr": row["pnr"],
            "user_id": row["user_id"],
            "passenger_name": row["passenger_name"],
            "passenger_email": row["passenger_email"],
            "seat_count": row["seat_count"],
            "travel_class": row["travel_class"],
            "status": row["status"],
            "created_at": row["created_at"],
            "payment": {
                "amount": row["amount"],
                "method": row["payment_method"],
                "status": row["payment_status"],
            },
            "flight": {
                "flight_number": row["flight_number"],
                "airline": row["airline"],
                "origin": row["origin"],
                "destination": row["destination"],
                "departure": row["departure"],
                "arrival": row["arrival"],
                "duration": row["duration"],
                "price": row["price"],
            },
        }

    def can_access_booking(details):
        user = current_user()
        return user is not None and (
            user["is_admin"] or details["user_id"] == user["id"]
        )

    @app.errorhandler(APIError)
    def handle_api_error(error):
        return jsonify({"error": error.message}), error.status

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if current_user() is not None:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            mobile = request.form.get("mobile", "").strip()
            password = request.form.get("password", "")
            if len(name) < 2:
                return render_template("register.html", error="Enter your full name.")
            if "@" not in email or "." not in email:
                return render_template("register.html", error="Enter a valid email.")
            if len(mobile) < 10:
                return render_template("register.html", error="Enter a valid mobile number.")
            if len(password) < 6:
                return render_template("register.html", error="Password must be at least 6 characters.")

            db = get_db()
            if db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
                return render_template("register.html", error="Email is already registered.")
            db.execute(
                """
                INSERT INTO users (
                    name, email, mobile, password_hash, is_admin, created_at
                ) VALUES (?, ?, ?, ?, 0, ?)
                """,
                (
                    name,
                    email,
                    mobile,
                    generate_password_hash(password),
                    datetime.now().isoformat(),
                ),
            )
            db.commit()
            return redirect(url_for("login", registered=1))
        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET" and current_user() is not None:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = get_db().execute(
                "SELECT * FROM users WHERE email = ?",
                (email,),
            ).fetchone()
            if user is None or not check_password_hash(user["password_hash"], password):
                return render_template("login.html", error="Invalid email or password.")
            session.clear()
            session.permanent = True
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["is_admin"] = bool(user["is_admin"])
            next_page = request.args.get("next")
            return redirect(next_page or url_for("dashboard"))
        return render_template("login.html", registered=request.args.get("registered"))

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("index"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        user = current_user()
        bookings = get_db().execute(
            """
            SELECT b.pnr, b.status, b.seat_count, b.travel_class,
                   b.passenger_name, b.passenger_email, b.created_at,
                   f.flight_number, f.airline, f.origin, f.destination,
                   f.departure
            FROM bookings b
            JOIN flights f ON f.id = b.flight_id
            WHERE b.user_id = ?
            ORDER BY b.created_at DESC
            LIMIT 5
            """,
            (user["id"],),
        ).fetchall()
        return render_template("dashboard.html", user=user, bookings=bookings)

    @app.route("/booking", methods=["GET", "POST"])
    @login_required
    def booking():
        earliest_date = get_db().execute(
            """
            SELECT MIN(substr(departure, 1, 10))
            FROM flights
            WHERE seats_available > 0
            """
        ).fetchone()[0]
        if request.method == "POST":
            origin = request.form.get("origin", "").strip().upper()
            destination = request.form.get("destination", "").strip().upper()
            travel_date = request.form.get("travel_date", "").strip()
            travellers = request.form.get("travellers", "1")
            travel_class = request.form.get("travel_class", "Economy")
            try:
                travellers = int(travellers)
            except ValueError:
                travellers = 0
            if len(origin) != 3 or len(destination) != 3 or origin == destination:
                return render_template(
                    "booking.html",
                    error="Enter two different airport codes.",
                    earliest_date=earliest_date,
                )
            if not 1 <= travellers <= 9:
                return render_template(
                    "booking.html",
                    error="Travellers must be from 1 to 9.",
                    earliest_date=earliest_date,
                )
            try:
                validate_date(travel_date)
            except APIError as error:
                return render_template(
                    "booking.html",
                    error=error.message,
                    earliest_date=earliest_date,
                )
            session["booking"] = {
                "origin": origin,
                "destination": destination,
                "travel_date": travel_date,
                "travellers": travellers,
                "travel_class": travel_class,
            }
            return redirect(url_for("flights"))
        return render_template("booking.html", earliest_date=earliest_date)

    @app.route("/flights")
    @login_required
    def flights():
        criteria = session.get("booking")
        if criteria is None:
            return redirect(url_for("booking"))
        results = search_flights(
            criteria["origin"],
            criteria["destination"],
            criteria["travel_date"],
        )
        return render_template("flights.html", criteria=criteria, flights=results)

    @app.route("/payment/<int:flight_id>", methods=["GET", "POST"])
    @login_required
    def payment(flight_id):
        criteria = session.get("booking")
        if criteria is None:
            return redirect(url_for("booking"))
        flight = get_db().execute(
            "SELECT * FROM flights WHERE id = ?",
            (flight_id,),
        ).fetchone()
        if flight is None:
            return redirect(url_for("flights"))

        multiplier = 1.5 if criteria["travel_class"] == "Business" else 1
        amount = round(flight["price"] * criteria["travellers"] * multiplier, 2)
        if request.method == "POST":
            card_number = request.form.get("card_number", "").replace(" ", "")
            expiry = request.form.get("expiry", "").strip()
            cvv = request.form.get("cvv", "").strip()
            if not card_number.isdigit() or len(card_number) != 16:
                return render_template(
                    "payment.html",
                    flight=flight,
                    amount=amount,
                    criteria=criteria,
                    error="Enter a 16-digit demo card number.",
                )
            if not expiry or len(expiry) != 5 or expiry[2] != "/":
                return render_template(
                    "payment.html",
                    flight=flight,
                    amount=amount,
                    criteria=criteria,
                    error="Enter expiry as MM/YY.",
                )
            if not cvv.isdigit() or len(cvv) != 3:
                return render_template(
                    "payment.html",
                    flight=flight,
                    amount=amount,
                    criteria=criteria,
                    error="Enter a 3-digit CVV.",
                )

            user = current_user()
            db = get_db()
            db.execute("BEGIN IMMEDIATE")
            try:
                pnr, booking_id = create_booking_record(
                    db,
                    user["id"],
                    user["name"],
                    user["email"],
                    flight_id,
                    criteria["travellers"],
                    criteria["travel_class"],
                )
                db.execute(
                    """
                    INSERT INTO payments (
                        booking_id, amount, payment_method, status, created_at
                    ) VALUES (?, ?, 'Demo Card', 'paid', ?)
                    """,
                    (booking_id, amount, datetime.now().isoformat()),
                )
                db.commit()
            except (APIError, sqlite3.Error):
                db.rollback()
                raise
            session.pop("booking", None)
            return redirect(url_for("confirmation", pnr=pnr))

        return render_template(
            "payment.html",
            flight=flight,
            amount=amount,
            criteria=criteria,
        )

    @app.route("/confirmation/<pnr>")
    @login_required
    def confirmation(pnr):
        details = get_booking_details(pnr.upper())
        if details is None or not can_access_booking(details):
            return redirect(url_for("dashboard"))
        return render_template("confirmation.html", booking=details)

    @app.route("/history")
    @login_required
    def history():
        user = current_user()
        rows = get_db().execute(
            """
            SELECT b.pnr, b.status, b.seat_count, b.travel_class,
                   b.passenger_name, b.passenger_email, b.created_at,
                   f.flight_number, f.airline, f.origin, f.destination,
                   f.departure, f.arrival,
                   p.amount
            FROM bookings b
            JOIN flights f ON f.id = b.flight_id
            LEFT JOIN payments p ON p.booking_id = b.id
            WHERE b.user_id = ?
            ORDER BY b.created_at DESC
            """,
            (user["id"],),
        ).fetchall()
        return render_template("history.html", bookings=rows)

    @app.route("/admin")
    @admin_required
    def admin():
        flights_rows = get_db().execute(
            "SELECT * FROM flights ORDER BY departure"
        ).fetchall()
        bookings_rows = get_db().execute(
            """
            SELECT b.pnr, b.status, b.seat_count, u.name AS passenger,
                   f.flight_number, f.origin, f.destination
            FROM bookings b
            JOIN users u ON u.id = b.user_id
            JOIN flights f ON f.id = b.flight_id
            ORDER BY b.created_at DESC
            """
        ).fetchall()
        users = get_db().execute(
            "SELECT id, name, email, mobile, is_admin FROM users ORDER BY id"
        ).fetchall()
        return render_template(
            "admin.html",
            flights=flights_rows,
            bookings=bookings_rows,
            users=users,
        )

    @app.route("/admin/flights", methods=["POST"])
    @admin_required
    def add_flight():
        try:
            departure = datetime.fromisoformat(request.form.get("departure", ""))
            arrival = datetime.fromisoformat(request.form.get("arrival", ""))
            price = float(request.form.get("price", ""))
            seats = int(request.form.get("seats", ""))
        except (ValueError, TypeError):
            return redirect(url_for("admin"))
        if arrival <= departure or price <= 0 or seats <= 0:
            return redirect(url_for("admin"))
        duration = arrival - departure
        hours = int(duration.total_seconds() // 3600)
        db = get_db()
        db.execute(
            """
            INSERT INTO flights (
                flight_number, airline, origin, destination, departure,
                arrival, duration, price, seats_available
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                request.form.get("flight_number", "").strip().upper(),
                request.form.get("airline", "").strip(),
                request.form.get("origin", "").strip().upper(),
                request.form.get("destination", "").strip().upper(),
                departure.isoformat(),
                arrival.isoformat(),
                f"{hours}h",
                price,
                seats,
            ),
        )
        db.commit()
        return redirect(url_for("admin"))

    @app.route("/admin/flights/<int:flight_id>/delete", methods=["POST"])
    @admin_required
    def delete_flight(flight_id):
        db = get_db()
        try:
            db.execute("DELETE FROM flights WHERE id = ?", (flight_id,))
            db.commit()
        except sqlite3.IntegrityError:
            db.rollback()
        return redirect(url_for("admin"))

    @app.route("/admin/users/<int:user_id>/delete", methods=["POST"])
    @admin_required
    def delete_user(user_id):
        if user_id == session["user_id"]:
            return redirect(url_for("admin"))
        db = get_db()
        db.execute("DELETE FROM users WHERE id = ?", (user_id,))
        db.commit()
        return redirect(url_for("admin"))

    @app.route("/api/health")
    def health():
        return jsonify({"status": "ok"})

    @app.route("/api/flights")
    def api_flights():
        origin = request.args.get("origin", "").strip()
        destination = request.args.get("destination", "").strip()
        date = validate_date(request.args.get("date", "").strip())
        rows = search_flights(origin, destination, date or "")
        return jsonify([row_to_flight(row) for row in rows])

    @app.route("/api/bookings", methods=["POST"])
    @login_required
    def api_create_booking():
        data = request.get_json(silent=True) or {}
        flight_id = data.get("flight_id")
        name = str(data.get("passenger_name", "")).strip()
        email = str(data.get("passenger_email", "")).strip()
        seat_count = data.get("seat_count", 1)
        travel_class = str(data.get("travel_class", "Economy"))
        if not isinstance(flight_id, int) or flight_id <= 0:
            raise APIError("A valid flight is required.")
        if len(name) < 2:
            raise APIError("Passenger name is required.")
        if "@" not in email or "." not in email:
            raise APIError("A valid passenger email is required.")
        if (
            isinstance(seat_count, bool)
            or not isinstance(seat_count, int)
            or not 1 <= seat_count <= 9
        ):
            raise APIError("Seat count must be a whole number from 1 to 9.")
        if travel_class not in {"Economy", "Business"}:
            raise APIError("Travel class must be Economy or Business.")

        user = current_user()
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        try:
            pnr, _booking_id = create_booking_record(
                db,
                user["id"],
                name,
                email,
                flight_id,
                seat_count,
                travel_class,
            )
            db.commit()
        except (APIError, sqlite3.Error):
            db.rollback()
            raise
        return jsonify(get_booking_details(pnr)), 201

    @app.route("/api/bookings/<pnr>")
    @login_required
    def api_booking_details(pnr):
        details = get_booking_details(pnr.upper())
        if details is None:
            raise APIError("Booking not found.", 404)
        if not can_access_booking(details):
            raise APIError("You cannot access this booking.", 403)
        return jsonify(details)

    @app.route("/api/bookings/<pnr>", methods=["DELETE"])
    @login_required
    def api_cancel_booking(pnr):
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        booking = db.execute(
            "SELECT * FROM bookings WHERE pnr = ?",
            (pnr.upper(),),
        ).fetchone()
        if booking is None:
            db.rollback()
            raise APIError("Booking not found.", 404)
        details = get_booking_details(pnr.upper())
        if not can_access_booking(details):
            db.rollback()
            raise APIError("You cannot cancel this booking.", 403)
        if booking["status"] == "cancelled":
            db.rollback()
            raise APIError("This booking is already cancelled.", 409)
        db.execute(
            "UPDATE bookings SET status = 'cancelled' WHERE pnr = ?",
            (pnr.upper(),),
        )
        db.execute(
            "UPDATE flights SET seats_available = seats_available + ? WHERE id = ?",
            (booking["seat_count"], booking["flight_id"]),
        )
        db.commit()
        return jsonify(get_booking_details(pnr.upper()))

    with app.app_context():
        initialize_database()

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=5000, debug=True)
