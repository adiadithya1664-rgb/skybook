# SkyBook Airline Reservation

A cross-platform airline reservation system based on the attached SKYBook
synopsis/report. It uses HTML, CSS, JavaScript, Flask, and SQLite.

## Features

- User registration and login
- Flight search by origin, destination, and date
- Economy and Business travel classes
- Demo payment and booking confirmation
- Unique PNR generation
- Booking history
- Admin flight management
- Admin user and booking overview
- Persistent SQLite storage

## Run on Windows, macOS, or Linux

1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Create a virtual environment:

   ```bash
   python -m venv .venv
   ```

4. Activate it:

   - Windows PowerShell: `.venv\Scripts\Activate.ps1`
   - macOS/Linux: `source .venv/bin/activate`

5. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

6. Start the application:

   ```bash
   python app.py
   ```

7. Open `http://localhost:5000` in a browser.

The database is created automatically as `airline.db`. To use another database
location, set `AIRLINE_DB` before starting the app.

The demo admin account is:

- Email: `admin@skybook.com`
- Password: `admin123`

The payment page is intentionally a demo flow. It does not process real
payments or store card details.

## Test

```bash
python -m unittest discover -s tests -v
```
