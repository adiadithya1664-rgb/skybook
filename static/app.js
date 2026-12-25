const searchForm = document.querySelector("#search-form");
const results = document.querySelector("#results");
const resultsTitle = document.querySelector("#results-title");
const resultCount = document.querySelector("#result-count");
const bookingDialog = document.querySelector("#booking-dialog");
const bookingForm = document.querySelector("#booking-form");
const toast = document.querySelector("#toast");

if (searchForm) {
    const dateInput = document.querySelector("#date");
    initializeDate(dateInput);

    searchForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const button = searchForm.querySelector("button");
        button.disabled = true;
        const origin = document.querySelector("#origin").value.trim().toUpperCase();
        const destination = document.querySelector("#destination").value.trim().toUpperCase();
        const date = dateInput.value;

        try {
            const flights = await api(
                `/api/flights?origin=${encodeURIComponent(origin)}&destination=${encodeURIComponent(destination)}&date=${encodeURIComponent(date)}`
            );
            resultsTitle.textContent = `${origin} to ${destination}`;
            renderFlights(flights);
        } catch (error) {
            showToast(error.message);
        } finally {
            button.disabled = false;
        }

        async function initializeDate(dateInput) {
            try {
                const flights = await api("/api/flights");
                if (!flights.length) return;
                const earliestDate = flights
                    .map((flight) => flight.departure.slice(0, 10))
                    .sort()[0];
                dateInput.min = earliestDate;
                dateInput.value = earliestDate;
            } catch (error) {
                const now = new Date();
                const localDate = [
                    now.getFullYear(),
                    String(now.getMonth() + 1).padStart(2, "0"),
                    String(now.getDate()).padStart(2, "0"),
                ].join("-");
                dateInput.min = localDate;
                dateInput.value = localDate;
                showToast(error.message);
            }
        }
    });
}

function showToast(message) {
    toast.textContent = message;
    toast.classList.add("show");
    setTimeout(() => toast.classList.remove("show"), 3500);
}

async function api(path, options = {}) {
    const response = await fetch(path, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {}),
        },
    });
    const data = await response.json();
    if (response.status === 401) {
        window.location.href = "/login";
        return;
    }
    if (!response.ok) {
        throw new Error(data.error || "Something went wrong.");
    }
    return data;
}

function formatDate(value) {
    return new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
    }).format(new Date(value));
}

function formatMoney(value) {
    return new Intl.NumberFormat(undefined, {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 0,
    }).format(value);
}

function renderFlights(flights) {
    resultCount.textContent = `${flights.length} flight${flights.length === 1 ? "" : "s"}`;
    if (!flights.length) {
        results.innerHTML = '<div class="empty-state">No flights match this route and date.</div>';
        return;
    }
    results.innerHTML = flights.map((flight) => `
        <article class="flight-card">
            <div>
                <p>${flight.airline}</p>
                <h3>${flight.flight_number}</h3>
                <p>${flight.seats_available} seats available</p>
            </div>
            <div class="route">
                <div><strong>${flight.origin}</strong><p>${formatDate(flight.departure)}</p></div>
                <div class="route-line">${flight.duration}<br>────────</div>
                <div><strong>${flight.destination}</strong><p>${formatDate(flight.arrival)}</p></div>
            </div>
            <div class="price">
                <strong>${formatMoney(flight.price)}</strong>
                <p>per passenger</p>
                <button type="button" data-flight-id="${flight.id}" data-flight="${encodeURIComponent(JSON.stringify(flight))}">
                    Select flight
                </button>
            </div>
        </article>
    `).join("");
}

if (results) {
    results.addEventListener("click", (event) => {
        const button = event.target.closest("[data-flight-id]");
        if (!button) return;
        const flight = JSON.parse(decodeURIComponent(button.dataset.flight));
        document.querySelector("#flight-id").value = flight.id;
        document.querySelector("#booking-flight-title").textContent =
            `${flight.origin} → ${flight.destination} · ${flight.flight_number}`;
        document.querySelector("#booking-summary").textContent =
            `${formatDate(flight.departure)} · ${formatMoney(flight.price)} per passenger`;
        bookingDialog.showModal();
    });
}

if (bookingForm) {
    bookingForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const button = document.querySelector("#confirm-booking");
        button.disabled = true;
        try {
            const booking = await api("/api/bookings", {
                method: "POST",
                body: JSON.stringify({
                    flight_id: Number(document.querySelector("#flight-id").value),
                    passenger_name: document.querySelector("#passenger-name").value,
                    passenger_email: document.querySelector("#passenger-email").value,
                    seat_count: Number(document.querySelector("#seat-count").value),
                    travel_class: "Economy",
                }),
            });
            bookingDialog.close();
            bookingForm.reset();
            showToast(`Booking confirmed. PNR: ${booking.pnr}`);
        } catch (error) {
            showToast(error.message);
        } finally {
            button.disabled = false;
        }
    });
}

document.querySelectorAll(".close-button").forEach((button) => {
    button.addEventListener("click", () => button.closest("dialog").close());
});
