(() => {
  const shell = document.querySelector(".portal-shell");
  const form = document.querySelector("#booking-form");
  if (!shell || !form) return;

  const steps = [...form.querySelectorAll(".booking-step")];
  const progress = [...document.querySelectorAll("[data-progress]")];
  const isRegistered = shell.dataset.registeredClient === "true";
  const dateInput = form.querySelector("#booking-date");
  const startInput = form.querySelector('[name="inicio"]');
  const slotList = form.querySelector("#slot-list");
  const availabilityMessage = form.querySelector("#availability-message");
  let activeStep = 1;
  let requestController;

  if (isRegistered) {
    const contactProgress = progress.find((item) => item.dataset.progress === "4");
    if (contactProgress) contactProgress.hidden = true;
  }

  function showStep(number) {
    activeStep = number;
    steps.forEach((step) => {
      const active = Number(step.dataset.step) === number;
      step.hidden = !active;
      step.classList.toggle("is-active", active);
    });
    progress.forEach((item) => {
      const index = Number(item.dataset.progress);
      item.classList.toggle("is-current", index === number);
      item.classList.toggle("is-complete", index < number);
      if (index === number) item.setAttribute("aria-current", "step");
      else item.removeAttribute("aria-current");
      if (number === 5 && index === 4 && isRegistered) {
        item.classList.remove("is-current");
      }
    });
    const current = steps.find((step) => Number(step.dataset.step) === number);
    if (current) current.querySelector("h2")?.focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: "smooth" });
    if (number === 3) loadSlots();
    if (number === 5) updateSummary();
  }

  function selectedService() {
    return form.querySelector('input[name="servicio"]:checked');
  }

  function selectedVehicle() {
    const select = form.querySelector('[name="vehiculo"]');
    return select?.selectedOptions?.[0] || null;
  }

  function selectedPlate() {
    const plate = form.querySelector('[name="patente"]');
    return plate ? plate.value.replace(/[\s-]+/g, "").toUpperCase() : "";
  }

  function clearSlots(message) {
    slotList.replaceChildren();
    startInput.value = "";
    availabilityMessage.textContent = message;
  }

  async function loadSlots() {
    const service = selectedService();
    if (!service || !dateInput.value) {
      clearSlots("Selecciona un servicio y una fecha para consultar los horarios.");
      return;
    }
    if (isRegistered && !selectedVehicle()?.value) {
      clearSlots("Selecciona primero un vehículo registrado.");
      return;
    }
    if (!isRegistered && selectedPlate().length < 4) {
      clearSlots("Completa la patente del vehículo antes de consultar horarios.");
      return;
    }

    if (requestController) requestController.abort();
    requestController = new AbortController();
    const body = new URLSearchParams({
      servicio: service.value,
      fecha: dateInput.value,
    });
    if (isRegistered) body.set("vehiculo", selectedVehicle().value);
    else body.set("patente", selectedPlate());

    slotList.setAttribute("aria-busy", "true");
    clearSlots("Consultando disponibilidad…");
    try {
      const response = await fetch(shell.dataset.availabilityUrl, {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/x-www-form-urlencoded",
          "X-CSRFToken": document.querySelector('meta[name="csrf-token"]').content,
        },
        body,
        signal: requestController.signal,
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "No se pudo consultar la disponibilidad.");
      if (!payload.slots.length) {
        availabilityMessage.textContent = "No hay horas disponibles para esta fecha. Prueba otro día.";
        return;
      }
      availabilityMessage.textContent = "Elige una hora disponible:";
      payload.slots.forEach((slot) => {
        const label = document.createElement("label");
        label.className = "slot-option";
        const radio = document.createElement("input");
        radio.type = "radio";
        radio.name = "slot_visible";
        radio.value = slot.value;
        radio.checked = startInput.value === slot.value;
        radio.addEventListener("change", () => {
          startInput.value = slot.value;
          updateSummary();
        });
        const text = document.createElement("span");
        text.textContent = slot.label;
        label.append(radio, text);
        slotList.append(label);
      });
    } catch (error) {
      if (error.name !== "AbortError") {
        availabilityMessage.textContent = error.message || "No se pudo consultar la disponibilidad.";
      }
    } finally {
      slotList.removeAttribute("aria-busy");
    }
  }

  function validateStep(number) {
    if (number === 1 && !selectedService()) {
      const radio = form.querySelector('input[name="servicio"]');
      radio?.focus();
      radio?.reportValidity();
      return false;
    }
    if (number === 2) {
      if (isRegistered && !selectedVehicle()?.value) {
        availabilityMessage.textContent = "Selecciona uno de tus vehículos registrados.";
        return false;
      }
      if (!isRegistered) {
        const required = ["patente", "marca", "modelo", "anio"];
        for (const name of required) {
          const field = form.querySelector(`[name="${name}"]`);
          if (!field || !field.value.trim()) {
            field?.focus();
            field?.reportValidity();
            return false;
          }
        }
      }
    }
    if (number === 3 && !startInput.value) {
      availabilityMessage.textContent = "Selecciona una de las horas disponibles.";
      return false;
    }
    if (number === 4) {
      for (const name of ["nombre", "apellido", "correo", "telefono"]) {
        const field = form.querySelector(`[name="${name}"]`);
        if (!field || !field.value.trim() || !field.checkValidity()) {
          field?.focus();
          field?.reportValidity();
          return false;
        }
      }
    }
    return true;
  }

  function updateSummary() {
    const summary = form.querySelector("#review-summary");
    if (!summary) return;
    const service = selectedService();
    const serviceLabel = service?.closest(".service-option")?.querySelector("strong")?.textContent || "";
    const vehicle = isRegistered
      ? selectedVehicle()?.textContent.trim() || ""
      : `${selectedPlate()} · ${form.querySelector('[name="marca"]')?.value || ""} ${form.querySelector('[name="modelo"]')?.value || ""}`;
    const dateTime = startInput.value
      ? `${new Intl.DateTimeFormat("es-CL", {
          dateStyle: "long",
          timeZone: "UTC",
        }).format(new Date(`${startInput.value.slice(0, 10)}T00:00:00Z`))} · ${startInput.value.slice(11)}`
      : "";
    const contact = isRegistered
      ? "Datos asociados a tu cuenta"
      : `${form.querySelector('[name="nombre"]')?.value || ""} ${form.querySelector('[name="apellido"]')?.value || ""} · ${form.querySelector('[name="correo"]')?.value || ""}`;
    const rows = [
      ["Servicio", serviceLabel],
      ["Vehículo", vehicle],
      ["Fecha y hora", dateTime],
      ["Contacto", contact],
    ];
    summary.replaceChildren();
    rows.forEach(([label, value]) => {
      const term = document.createElement("dt");
      const detail = document.createElement("dd");
      term.textContent = label;
      detail.textContent = value;
      summary.append(term, detail);
    });
  }

  form.querySelectorAll(".step-next").forEach((button) => {
    button.addEventListener("click", () => {
      if (!validateStep(activeStep)) return;
      const next = activeStep === 3 && isRegistered ? 5 : activeStep + 1;
      showStep(next);
    });
  });
  form.querySelectorAll(".step-back").forEach((button) => {
    button.addEventListener("click", () => {
      const previous = activeStep === 5 && isRegistered ? 3 : activeStep - 1;
      showStep(previous);
    });
  });
  dateInput.addEventListener("change", loadSlots);
  form.querySelectorAll('[name="servicio"], [name="vehiculo"], [name="patente"]').forEach((field) => {
    field.addEventListener("change", () => {
      startInput.value = "";
      if (activeStep === 3) loadSlots();
    });
    field.addEventListener("input", () => {
      if (field.name === "patente" && activeStep === 3) loadSlots();
    });
  });
  form.querySelectorAll("[name]").forEach((field) => {
    field.addEventListener("input", updateSummary);
  });
  form.addEventListener("submit", (event) => {
    if (!validateStep(1) || !validateStep(2) || !validateStep(3) || (!isRegistered && !validateStep(4))) {
      event.preventDefault();
      return;
    }
    const button = form.querySelector(".submit-booking");
    button.disabled = true;
    button.textContent = "Enviando…";
    form.querySelector("#submit-status").textContent = "Estamos enviando tu solicitud.";
  });

  const firstError = form.querySelector(".field-error, .form-errors");
  const firstErrorStep = firstError?.closest("[data-step]");
  if (startInput.value) dateInput.value = startInput.value.slice(0, 10);
  if (firstErrorStep) showStep(Number(firstErrorStep.dataset.step));
})();
