/* ================================
   PAGE LOAD ANIMATION (BOTTOM → TOP)
   Behaviour Detection System
================================ */

/**
 * Animate elements from bottom to top
 * Uses inline JS animation (no CSS changes required)
 */

document.addEventListener("DOMContentLoaded", () => {
  const animatedElements = document.querySelectorAll(
    ".content, .login-box, .register-box"
  );

  animatedElements.forEach((el, index) => {
    // initial state
    el.style.opacity = "0";
    el.style.transform = "translateY(60px)";
    el.style.transition = "opacity 0.8s ease, transform 0.8s ease";

    // stagger animation
    setTimeout(() => {
      el.style.opacity = "1";
      el.style.transform = "translateY(0)";
    }, index * 200 + 200);
  });
});
/* ================================
   PARTICLE / BUBBLE BACKGROUND
================================ */

document.addEventListener("DOMContentLoaded", () => {
  const particles = document.querySelector(".particles");
  if (!particles) return;

  setInterval(() => {
    const s = document.createElement("span");
    s.style.left = Math.random() * 100 + "vw";
    s.style.animationDuration = 15 + Math.random() * 25 + "s";

    const size = Math.random() * 11 + 8;
    s.style.width = s.style.height = size + "px";

    particles.appendChild(s);
    setTimeout(() => s.remove(), 35000);
  }, 100);
});
/* ================= TEAM CARD ENTRANCE ================= */
document.addEventListener("DOMContentLoaded", () => {
  const cards = document.querySelectorAll(".team-card");

  cards.forEach((card, index) => {
    setTimeout(() => {
      card.style.opacity = "1";
      card.style.transform = "translateY(0) scale(1)";
      card.style.transition =
        "opacity 0.8s ease, transform 0.8s cubic-bezier(0.22, 1, 0.36, 1)";
    }, index * 180); // stagger delay
  });
});
