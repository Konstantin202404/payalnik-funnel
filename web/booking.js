"use strict";

const $ = (s) => document.querySelector(s);

function clearErrors() {
  ["slot-error", "name-error", "contact-error"].forEach((id) => (document.getElementById(id).textContent = ""));
  ["name", "contact"].forEach((id) => document.getElementById(id).setAttribute("aria-invalid", "false"));
}

async function loadSlots() {
  const res = await fetch("/api/slots", { credentials: "same-origin" });
  const data = await res.json();
  const box = $("#slot-list");
  box.replaceChildren();
  for (const s of data.slots) {
    const label = document.createElement("label");
    label.className = "option" + (s.left === 0 ? " is-full" : "");
    const radio = document.createElement("input");
    radio.type = "radio"; radio.name = "slot"; radio.value = String(s.id);
    radio.disabled = s.left === 0;
    const span = document.createElement("span");
    const strong = document.createElement("strong");
    strong.textContent = s.title;
    const meta = document.createElement("span");
    meta.className = "option-meta";
    meta.textContent = "\n" + s.datetime + " · " + (s.left > 0 ? "свободно: " + s.left : "мест нет");
    span.append(strong, meta);
    label.append(radio, span);
    box.append(label);
  }
}

$("#book-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  clearErrors();
  const result = $("#result"); result.hidden = true; result.className = "result";
  const checked = document.querySelector('input[name="slot"]:checked');
  const slotId = checked ? Number(checked.value) : null;
  const name = $("#name").value.trim();
  const contact = $("#contact").value.trim();

  let bad = false;
  if (!slotId) { document.getElementById("slot-error").textContent = "Выберите занятие."; bad = true; }
  if (name.length < 2 || name.length > 60) { document.getElementById("name-error").textContent = "Имя: от 2 до 60 символов."; $("#name").setAttribute("aria-invalid", "true"); bad = true; }
  const okContact = /@/.test(contact) || contact.replace(/\D/g, "").length >= 5;
  if (contact.length < 5 || contact.length > 120 || !okContact) { document.getElementById("contact-error").textContent = "Контакт: укажите e-mail или телефон (5–120)."; $("#contact").setAttribute("aria-invalid", "true"); bad = true; }
  if (bad) return;

  const btn = $("#submit"); btn.disabled = true;
  try {
    const res = await fetch("/api/bookings", {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slot_id: slotId, name: name, contact: contact }),
    });
    const data = await res.json();
    if (res.status === 201) {
      result.hidden = false; result.classList.add("ok");
      result.textContent = "Вы записаны: " + data.slot.title + " (" + data.slot.datetime + "). Имя: " + name + ".";
      $("#name").value = ""; $("#contact").value = "";
      await loadSlots();
    } else if (res.status === 409) {
      document.getElementById("slot-error").textContent = data.error || "На это занятие места закончились.";
      await loadSlots();
    } else {
      const f = data.field;
      if (f === "name") { document.getElementById("name-error").textContent = data.error; $("#name").setAttribute("aria-invalid", "true"); }
      else if (f === "contact") { document.getElementById("contact-error").textContent = data.error; $("#contact").setAttribute("aria-invalid", "true"); }
      else document.getElementById("slot-error").textContent = data.error || "Проверьте данные.";
    }
  } catch (err) {
    result.hidden = false; result.classList.add("err");
    result.textContent = "Нет связи с сервисом. Проверьте, что сервер запущен, и повторите.";
  } finally { btn.disabled = false; }
});

["name", "contact"].forEach((id) => {
  document.getElementById(id).addEventListener("input", () => {
    document.getElementById(id + "-error").textContent = "";
    document.getElementById(id).setAttribute("aria-invalid", "false");
  });
});

loadSlots().catch(() => {
  const r = $("#result"); r.hidden = false; r.classList.add("err");
  r.textContent = "Нет связи с сервисом. Проверьте, что сервер запущен.";
});
