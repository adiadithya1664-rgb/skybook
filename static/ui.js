const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

document.documentElement.classList.add("js");
requestAnimationFrame(() => document.body.classList.add("is-ready"));

document.querySelectorAll(".page-shell, .auth-page").forEach((page) => {
    page.classList.add("page-enter");
});

const revealTargets = new Set(document.querySelectorAll(
    ".page-shell > *, .page-shell .card, .auth-card, .auth-card > *, .form-card > *"
));
const revealObserver = "IntersectionObserver" in window && !reducedMotion
    ? new IntersectionObserver((entries, observer) => {
        entries.forEach((entry) => {
            if (!entry.isIntersecting) return;
            entry.target.classList.remove("reveal-pending");
            entry.target.classList.add("reveal-visible");
            observer.unobserve(entry.target);
        });
    }, { threshold: 0.12, rootMargin: "0px 0px -36px 0px" })
    : null;

revealTargets.forEach((element, index) => {
    element.style.setProperty("--reveal-delay", `${Math.min(index * 65, 325)}ms`);
    if (revealObserver) {
        element.classList.add("reveal-pending");
        revealObserver.observe(element);
    } else {
        element.classList.add("reveal-visible");
    }
});

const menuToggle = document.querySelector(".menu-toggle");
const navLinks = document.querySelector(".nav-links");
if (menuToggle && navLinks) {
    menuToggle.addEventListener("click", () => {
        const isOpen = menuToggle.getAttribute("aria-expanded") === "true";
        menuToggle.setAttribute("aria-expanded", String(!isOpen));
        menuToggle.setAttribute("aria-label", isOpen ? "Open navigation menu" : "Close navigation menu");
        navLinks.classList.toggle("is-open", !isOpen);
    });

    navLinks.querySelectorAll("a").forEach((link) => {
        const target = new URL(link.href, window.location.href);
        if (target.pathname === window.location.pathname) {
            link.setAttribute("aria-current", "page");
            link.classList.add("is-current");
        }
        link.addEventListener("click", () => {
            navLinks.classList.remove("is-open");
            menuToggle.setAttribute("aria-expanded", "false");
            menuToggle.setAttribute("aria-label", "Open navigation menu");
        });
    });
}

const scrollProgress = document.querySelector(".scroll-progress");
if (scrollProgress) {
    let progressUpdatePending = false;
    const updateScrollProgress = () => {
        const scrollableHeight = document.documentElement.scrollHeight - window.innerHeight;
        const progress = scrollableHeight > 0 ? window.scrollY / scrollableHeight : 0;
        scrollProgress.style.transform = `scaleX(${Math.min(progress, 1)})`;
        progressUpdatePending = false;
    };
    window.addEventListener("scroll", () => {
        if (progressUpdatePending) return;
        progressUpdatePending = true;
        requestAnimationFrame(updateScrollProgress);
    }, { passive: true });
    updateScrollProgress();
}

if (!reducedMotion) {
    const motionArea = document.querySelector(".page-shell, .auth-page");
    if (motionArea) {
        motionArea.addEventListener("pointermove", (event) => {
            const bounds = motionArea.getBoundingClientRect();
            const x = ((event.clientX - bounds.left) / bounds.width - 0.5) * 12;
            const y = ((event.clientY - bounds.top) / bounds.height - 0.5) * 12;
            motionArea.style.setProperty("--pointer-x", `${x}px`);
            motionArea.style.setProperty("--pointer-y", `${y}px`);
        });
        motionArea.addEventListener("pointerleave", () => {
            motionArea.style.setProperty("--pointer-x", "0px");
            motionArea.style.setProperty("--pointer-y", "0px");
        });
    }
}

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
        if (form.id === "search-form") return;
        const button = form.querySelector("button[type='submit']");
        if (!button) return;
        form.setAttribute("aria-busy", "true");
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

document.querySelectorAll('input[type="password"]').forEach((input) => {
    const control = document.createElement("span");
    control.className = "password-control";
    input.parentNode.insertBefore(control, input);
    control.appendChild(input);

    const toggle = document.createElement("button");
    toggle.className = "password-toggle";
    toggle.type = "button";
    toggle.textContent = "Show";
    toggle.setAttribute("aria-label", "Show password");
    toggle.addEventListener("click", () => {
        const shouldShow = input.type === "password";
        input.type = shouldShow ? "text" : "password";
        toggle.textContent = shouldShow ? "Hide" : "Show";
        toggle.setAttribute("aria-label", `${shouldShow ? "Hide" : "Show"} password`);
    });
    control.appendChild(toggle);
});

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
