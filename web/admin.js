"use strict";

const $ = (s) => document.querySelector(s);
let slots = [];

function money(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " "); }

function showMsg(kind, text) {
  const m = $("#msg"); m.hidden = false; m.className = "result " + kind; m.textContent = text;
}

function showLogin() { $("#login-view").hidden = false; $("#panel-view").hidden = true; }
function showPanel() { $("#login-view").hidden = true; $("#panel-view").hidden = false; }

async function api(path, opts = {}) {
  const res = await fetch(path, { credentials: "same-origin", ...opts });
  let data = null;
  try { data = await res.json(); } catch (e) { data = null; }
  return { status: res.status, data };
}

async function tryPanel() {
  const { status } = await api("/api/leads");
  if (status === 401) { showLogin(); return; }
  showPanel(); await loadLeads(); await loadSlots();
}

$("#login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const err = $("#login-error"); err.textContent = "";
  const pwd = $("#password").value;
  if (!pwd) { err.textContent = "Введите пароль."; $("#password").setAttribute("aria-invalid", "true"); return; }
  const { status } = await api("/api/admin/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ password: pwd }) });
  if (status === 200) { $("#password").value = ""; showPanel(); await loadLeads(); await loadSlots(); }
  else { err.textContent = "Неверный пароль."; $("#password").setAttribute("aria-invalid", "true"); }
});
$("#password").addEventListener("input", () => { $("#login-error").textContent = ""; $("#password").setAttribute("aria-invalid", "false"); });

$("#logout").addEventListener("click", async () => {
  await api("/api/admin/logout", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
  showLogin();
});

// tabs
$("#tab-leads").addEventListener("click", () => selectTab("leads"));
$("#tab-bookings").addEventListener("click", () => selectTab("bookings"));
function selectTab(which) {
  const isLeads = which === "leads";
  $("#tab-leads").setAttribute("aria-selected", String(isLeads));
  $("#tab-bookings").setAttribute("aria-selected", String(!isLeads));
  $("#leads-view").hidden = !isLeads;
  $("#bookings-view").hidden = isLeads;
}

async function loadLeads() {
  const { status, data } = await api("/api/leads");
  if (status === 401) { showLogin(); return; }
  const rows = $("#leads-rows"); rows.replaceChildren();
  for (const l of (data.leads || [])) {
    const tr = document.createElement("tr");
    [l.id, l.service_name, money(l.price) + " ₽", l.name, l.contact, l.created_at.replace("T", " ").replace("+00:00", " UTC")].forEach((v) => {
      const td = document.createElement("td"); td.textContent = v; tr.append(td);
    });
    rows.append(tr);
  }
  $("#leads-empty").hidden = (data.leads || []).length > 0;
}

async function loadSlots() {
  const { data } = await api("/api/slots");
  slots = data.slots || [];
  const sel = $("#slot-select"); const prev = sel.value; sel.replaceChildren();
  const allOpt = document.createElement("option");
  allOpt.value = "all"; allOpt.textContent = "Все занятия";
  sel.append(allOpt);
  for (const s of slots) {
    const o = document.createElement("option"); o.value = String(s.id);
    o.textContent = s.title + " · " + s.datetime; sel.append(o);
  }
  if (prev && (prev === "all" || slots.some((s) => String(s.id) === prev))) sel.value = prev;
  else sel.value = "all";
  await loadBookings();
}

function bookingRow(id, slotTitle, name, contact, createdAt) {
  const tr = document.createElement("tr");
  [id, slotTitle, name, contact, createdAt.replace("T", " ").replace("+00:00", " UTC")].forEach((v) => {
    const td = document.createElement("td"); td.textContent = v; tr.append(td);
  });
  const td = document.createElement("td");
  const btn = document.createElement("button");
  btn.type = "button"; btn.className = "ghost"; btn.textContent = "Отменить";
  btn.addEventListener("click", async () => {
    const r = await api("/api/bookings/" + id + "/cancel", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    if (r.status === 200) { showMsg("ok", "Запись отменена."); await loadSlots(); }
    else { showMsg("err", (r.data && r.data.error) || "Не удалось отменить."); }
  });
  td.append(btn); tr.append(td);
  return tr;
}

async function loadBookings() {
  const id = $("#slot-select").value;
  if (!id) return;
  const rows = $("#bookings-rows"); rows.replaceChildren();
  let bookings = [];
  if (id === "all") {
    const { status, data } = await api("/api/bookings");
    if (status === 401) { showLogin(); return; }
    bookings = data.bookings || [];
    const slotsCount = slots.length;
    $("#slot-info").textContent = "Все записи по всем занятиям: " + bookings.length + " (занятий: " + slotsCount + ")";
    for (const b of bookings) rows.append(bookingRow(b.id, b.slot_title, b.name, b.contact, b.created_at));
  } else {
    const slot = slots.find((s) => String(s.id) === id);
    $("#slot-info").textContent = slot ? "Мест: занято " + slot.taken + " из " + slot.capacity + " · свободно " + slot.left : "";
    const { status, data } = await api("/api/slots/" + id + "/bookings");
    if (status === 401) { showLogin(); return; }
    bookings = data.bookings || [];
    for (const b of bookings) rows.append(bookingRow(b.id, slot ? slot.title : "", b.name, b.contact, b.created_at));
  }
  $("#bookings-empty").hidden = bookings.length > 0;
}

$("#slot-select").addEventListener("change", loadBookings);
$("#refresh").addEventListener("click", loadSlots);

tryPanel().catch(() => showMsg("err", "Нет связи с сервисом. Проверьте, что сервер запущен."));
