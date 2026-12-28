const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

document.documentElement.classList.add("js");
requestAnimationFrame(() => document.body.classList.add("is-ready"));

document.querySelectorAll(".page-shell, .auth-page").forEach((page) => {
    page.classList.add("page-enter");
});

document.querySelectorAll(
    ".card, .action-card, .table-card, .flight-card, "
    + ".booking-card, .confirmation, .auth-card, .form-card"
).forEach((element, index) => {
    element.style.setProperty("--reveal-delay", `${Math.min(index * 70, 420)}ms`);
    element.classList.add("reveal");
});

document.querySelectorAll("tbody tr").forEach((row, index) => {
    row.style.setProperty("--row-delay", `${index * 55}ms`);
    row.classList.add("table-row-reveal");
});

document.querySelectorAll("a[href]").forEach((link) => {
    const href = link.getAttribute("href");
    if (!href || href.startsWith("#") || href.startsWith("http") || link.hasAttribute("download")) {
        return;
    }
    link.addEventListener("click", (event) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        if (reducedMotion) return;
        event.preventDefault();
        document.body.classList.add("page-leaving");
        setTimeout(() => {
            window.location.href = href;
        }, 180);
    });
});

document.querySelectorAll("form").forEach((form) => {
    form.addEventListener("submit", () => {
        const button = form.querySelector("button[type='submit']");
        if (!button || button.disabled) return;
        button.disabled = true;
        button.dataset.originalText = button.textContent;
        button.classList.add("loading-button");
        button.textContent = "Please wait...";
    });
});

const loginEmail = document.querySelector('.auth-card input[name="email"]');
if (loginEmail) {
    const savedEmail = localStorage.getItem("skybook.email");
    if (!loginEmail.value && savedEmail) {
        loginEmail.value = savedEmail;
    }
    loginEmail.closest("form").addEventListener("submit", () => {
        localStorage.setItem("skybook.email", loginEmail.value.trim());
    });
}

document.querySelectorAll("button").forEach((button) => {
    button.addEventListener("pointerdown", (event) => {
        if (reducedMotion) return;
        const rect = button.getBoundingClientRect();
        const ripple = document.createElement("span");
        ripple.className = "button-ripple";
        ripple.style.left = `${event.clientX - rect.left}px`;
        ripple.style.top = `${event.clientY - rect.top}px`;
        button.appendChild(ripple);
        ripple.addEventListener("animationend", () => ripple.remove());
    });
});
