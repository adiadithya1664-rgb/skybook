const searchForm = document.querySelector("#search-form");
const results = document.querySelector("#results");
const resultsTitle = document.querySelector("#results-title");
const resultCount = document.querySelector("#result-count");
const bookingDialog = document.querySelector("#booking-dialog");
const bookingForm = document.querySelector("#booking-form");
const toast = document.querySelector("#toast");
const originInput = document.querySelector("#origin");
const destinationInput = document.querySelector("#destination");
const swapButton = document.querySelector("#swap-route");

if (searchForm) {
    const dateInput = document.querySelector("#date");
    initializeDate(dateInput);

    searchForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const button = searchForm.querySelector("button");
        button.disabled = true;
        const origin = originInput.value.trim().toUpperCase();
        const destination = destinationInput.value.trim().toUpperCase();
        const date = dateInput.value;

        try {
            showLoading();
            const flights = await api(
                `/api/flights?origin=${encodeURIComponent(origin)}&destination=${encodeURIComponent(destination)}&date=${encodeURIComponent(date)}`
            );
            resultsTitle.textContent = `${origin} to ${destination}`;
            renderFlights(flights);
            scrollToResults();
        } catch (error) {
            showToast(error.message);
        } finally {
            button.disabled = false;
        }

    });
}

if (swapButton) {
    swapButton.addEventListener("click", () => {
        const origin = originInput.value;
        originInput.value = destinationInput.value;
        destinationInput.value = origin;
        swapButton.classList.remove("spin");
        void swapButton.offsetWidth;
        swapButton.classList.add("spin");
    });
}

document.querySelectorAll("[data-origin][data-destination]").forEach((button) => {
    button.addEventListener("click", () => {
        originInput.value = button.dataset.origin;
        destinationInput.value = button.dataset.destination;
        originInput.closest(".search-panel").classList.add("route-pulse");
        setTimeout(() => {
            originInput.closest(".search-panel").classList.remove("route-pulse");
        }, 500);
        searchForm.requestSubmit();
    });
});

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

function showToast(message) {
    toast.textContent = message;
    toast.classList.add("show");
    setTimeout(() => toast.classList.remove("show"), 3500);
}

function showLoading() {
    resultCount.textContent = "Searching...";
    results.innerHTML = [0, 1, 2].map((item) => `
        <div class="flight-card skeleton-card" style="--delay:${item * 90}ms">
            <div class="skeleton skeleton-title"></div>
            <div class="skeleton skeleton-route"></div>
            <div class="skeleton skeleton-price"></div>
        </div>
    `).join("");
}

function scrollToResults() {
    document.querySelector(".section").scrollIntoView({
        behavior: "smooth",
        block: "start",
    });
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
    results.innerHTML = flights.map((flight, index) => `
        <article class="flight-card reveal-card" style="--card-delay:${index * 90}ms">
            <div>
                <p>${escapeHtml(flight.airline)}</p>
                <h3>${escapeHtml(flight.flight_number)}</h3>
                <p>${flight.seats_available} seats available</p>
            </div>
            <div class="route">
                <div><strong>${escapeHtml(flight.origin)}</strong><p>${formatDate(flight.departure)}</p></div>
                <div class="route-line"><span>${escapeHtml(flight.duration)}</span><i></i><b class="route-plane">✈</b></div>
                <div><strong>${escapeHtml(flight.destination)}</strong><p>${formatDate(flight.arrival)}</p></div>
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

function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, (character) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;",
    })[character]);
}

if (results) {
    results.addEventListener("click", (event) => {
        const button = event.target.closest("[data-flight-id]");
        if (!button) return;
        if (document.body.dataset.authenticated !== "true") {
            showToast("Log in or create an account to book this flight.");
            return;
        }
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
