"use strict";

const $ = (s) => document.querySelector(s);
let services = [];

function money(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " "); }

function setError(id, msg) {
  const el = document.getElementById(id);
  el.textContent = msg || "";
  const input = el.previousElementSibling;
  return input;
}

function clearFieldErrors() {
  ["name", "contact"].forEach((id) => {
    document.getElementById(id + "-error").textContent = "";
    document.getElementById(id).setAttribute("aria-invalid", "false");
  });
  document.getElementById("service-error").textContent = "";
}

function selectedService() {
  const c = document.querySelector('input[name="service"]:checked');
  return c ? services.find((s) => s.id === c.value) : null;
}

function priceLabel(s) {
  const base = money(s.price) + " ₽";
  return s.note ? base + " (" + s.note + ")" : base;
}

async function loadServices() {
  const res = await fetch("/api/services", { credentials: "same-origin" });
  const data = await res.json();
  services = data.services;
  const box = $("#service-list");
  box.replaceChildren();
  for (const s of services) {
    const label = document.createElement("label");
    label.className = "option";
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "service";
    radio.value = s.id;
    const span = document.createElement("span");
    span.innerHTML = "";
    const strong = document.createElement("strong");
    strong.textContent = s.name;
    const meta = document.createElement("span");
    meta.className = "option-meta";
    meta.textContent = " · " + priceLabel(s);
    span.append(strong, meta);
    label.append(radio, span);
    box.append(label);
  }
  box.addEventListener("change", () => {
    const s = selectedService();
    $("#current-price").textContent = s ? "Цена: " + priceLabel(s) : "Услуга не выбрана";
    document.getElementById("service-error").textContent = "";
  });
}

$("#lead-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  clearFieldErrors();
  const result = $("#result");
  result.hidden = true; result.className = "result";
  const s = selectedService();
  let bad = false;
  if (!s) { document.getElementById("service-error").textContent = "Выберите услугу."; bad = true; }
  const name = $("#name").value.trim();
  if (name.length < 2 || name.length > 60) {
    document.getElementById("name-error").textContent = "Имя: от 2 до 60 символов.";
    $("#name").setAttribute("aria-invalid", "true"); bad = true;
  }
  const contact = $("#contact").value.trim();
  const looksOk = /@/.test(contact) || (contact.replace(/\D/g, "").length >= 5);
  if (contact.length < 5 || contact.length > 120 || !looksOk) {
    document.getElementById("contact-error").textContent = "Контакт: укажите e-mail или телефон (5–120 символов).";
    $("#contact").setAttribute("aria-invalid", "true"); bad = true;
  }
  if (bad) return;

  const btn = $("#submit"); btn.disabled = true;
  try {
    const res = await fetch("/api/leads", {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ service_id: s.id, name: name, contact: contact }),
    });
    const data = await res.json();
    if (res.status === 201) {
      result.hidden = false; result.classList.add("ok");
      result.textContent = "Заявка отправлена: " + s.name + " — " + priceLabel(s) + ". Имя: " + name + ".";
      $("#name").value = ""; $("#contact").value = "";
    } else {
      if (data.field === "name") { document.getElementById("name-error").textContent = data.error; $("#name").setAttribute("aria-invalid", "true"); }
      else if (data.field === "contact") { document.getElementById("contact-error").textContent = data.error; $("#contact").setAttribute("aria-invalid", "true"); }
      else document.getElementById("service-error").textContent = data.error || "Проверьте данные.";
      $("#" + (data.field || "service") + "-error").focus && $("#" + (data.field || "service") + "-error").focus();
    }
  } catch (err) {
    result.hidden = false; result.classList.add("err");
    result.textContent = "Нет связи с сервисом. Проверьте, что сервер запущен, и повторите.";
  } finally {
    btn.disabled = false;
  }
});

["name", "contact"].forEach((id) => {
  document.getElementById(id).addEventListener("input", () => {
    document.getElementById(id + "-error").textContent = "";
    document.getElementById(id).setAttribute("aria-invalid", "false");
  });
});

loadServices().catch(() => {
  const r = $("#result"); r.hidden = false; r.classList.add("err");
  r.textContent = "Нет связи с сервисом. Проверьте, что сервер запущен.";
});
