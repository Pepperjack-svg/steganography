document.addEventListener("DOMContentLoaded", () => {
  // Simple fade/slide animation
  gsap.from("#main", {
    y: 30,
    opacity: 0,
    duration: 0.8,
    ease: "power2.out",
  });

  // Buttons hover pop
  const buttons = document.querySelectorAll("button");
  buttons.forEach((btn) => {
    btn.addEventListener("mouseenter", () =>
      gsap.to(btn, { scale: 1.05, duration: 0.2 })
    );
    btn.addEventListener("mouseleave", () =>
      gsap.to(btn, { scale: 1.0, duration: 0.2 })
    );
  });
});
