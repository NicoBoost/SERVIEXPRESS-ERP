document.addEventListener("click", (event) => {
  const button = event.target.closest(".erp-stock-alert-close");
  if (!button) return;

  const alert = button.closest(".erp-stock-alert");
  if (!alert) return;

  alert.classList.add("is-dismissing");
  alert.addEventListener(
    "transitionend",
    () => {
      alert.hidden = true;
    },
    { once: true },
  );
  window.setTimeout(() => {
    alert.hidden = true;
  }, 250);
});
