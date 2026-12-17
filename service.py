"""Домен сервиса «Паяльник» v2: записи на занятия + заявки с лендинга (воронка).

Только учебные данные. SQLite, без внешних зависимостей.
"""
import re
import sqlite3
from datetime import datetime, timezone


# Услуги лендинга — единый источник цен (сервер сам подставляет цену).
SERVICES = {
    "diagnostics": {"name": "Диагностика", "price": 900},
    "laptop_clean": {"name": "Чистка ноутбука", "price": 1500},
    "battery": {"name": "Замена батареи", "price": 2200, "note": "За работу"},
}

DEFAULT_SLOTS = [
    ("Пробное занятие · пайка", "2026-12-20 11:00", 2),
    ("Пробное занятие · диагностика", "2026-12-20 13:00", 2),
    ("Пробное занятие · сборка", "2026-12-21 18:00", 2),
]


class ServiceError(Exception):
    """Базовая ошибка домена."""


class ValidationError(ServiceError):
    def __init__(self, message, field=None):
        super().__init__(message)
        self.field = field


class SlotFull(ServiceError):
    pass


class NotFound(ServiceError):
    pass


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path):
    con = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 5000")
    return con


def init_db(con):
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS slots(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            datetime TEXT NOT NULL,
            capacity INTEGER NOT NULL CHECK (capacity > 0)
        );
        CREATE TABLE IF NOT EXISTS bookings(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slot_id INTEGER NOT NULL REFERENCES slots(id),
            name TEXT NOT NULL,
            contact TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS leads(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_id TEXT NOT NULL,
            service_name TEXT NOT NULL,
            price INTEGER NOT NULL,
            name TEXT NOT NULL,
            contact TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )
    if con.execute("SELECT COUNT(*) FROM slots").fetchone()[0] == 0:
        con.executemany("INSERT INTO slots(title, datetime, capacity) VALUES(?,?,?)", DEFAULT_SLOTS)


# --- Проверки полей -------------------------------------------------------

def normalize_name(value):
    if not isinstance(value, str):
        raise ValidationError("Введите имя.", "name")
    name = value.strip()
    if not (2 <= len(name) <= 60):
        raise ValidationError("Имя: от 2 до 60 символов.", "name")
    return name


def normalize_contact(value):
    if not isinstance(value, str):
        raise ValidationError("Введите контакт.", "contact")
    contact = value.strip()
    if not (5 <= len(contact) <= 120):
        raise ValidationError("Контакт: от 5 до 120 символов.", "contact")
    if not re.search(r"@", contact) and sum(ch.isdigit() for ch in contact) < 5:
        raise ValidationError("Контакт: укажите e-mail или телефон.", "contact")
    return contact


def normalize_service(service_id):
    svc = SERVICES.get(service_id)
    if not svc:
        raise ValidationError("Выберите услугу.", "service_id")
    return service_id, svc


# --- Слоты и брони --------------------------------------------------------

def list_slots(con):
    """Один агрегатный запрос вместо COUNT на каждый слот."""
    rows = con.execute(
        """
        SELECT s.id, s.title, s.datetime, s.capacity,
               COUNT(b.id) AS taken,
               MAX(s.capacity - COUNT(b.id), 0) AS left
        FROM slots s
        LEFT JOIN bookings b ON b.slot_id = s.id
        GROUP BY s.id
        ORDER BY s.id
        """
    ).fetchall()
    return [
        {"id": r["id"], "title": r["title"], "datetime": r["datetime"],
         "capacity": r["capacity"], "taken": r["taken"], "left": r["left"]}
        for r in rows
    ]


def list_slot_bookings(con, slot_id):
    rows = con.execute(
        "SELECT id, name, contact, created_at FROM bookings WHERE slot_id=? ORDER BY id",
        (slot_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def list_all_bookings(con):
    """Все записи по всем занятиям (для админки), с названием и временем занятия."""
    rows = con.execute(
        """
        SELECT b.id, b.slot_id, s.title AS slot_title, s.datetime AS slot_datetime,
               b.name, b.contact, b.created_at
        FROM bookings b
        JOIN slots s ON s.id = b.slot_id
        ORDER BY s.id, b.id
        """
    ).fetchall()
    return [dict(r) for r in rows]


def book(con, slot_id, name, contact):
    name = normalize_name(name)
    contact = normalize_contact(contact)
    con.execute("BEGIN IMMEDIATE")
    try:
        slot = con.execute("SELECT capacity FROM slots WHERE id=?", (slot_id,)).fetchone()
        if not slot:
            raise ValidationError("Такого занятия нет. Обновите страницу.", "slot_id")
        taken = con.execute("SELECT COUNT(*) FROM bookings WHERE slot_id=?", (slot_id,)).fetchone()[0]
        if taken >= slot["capacity"]:
            raise SlotFull("На это занятие места закончились.")
        cur = con.execute(
            "INSERT INTO bookings(slot_id, name, contact, created_at) VALUES(?,?,?,?)",
            (slot_id, name, contact, now_iso()),
        )
        con.execute("COMMIT")
        return cur.lastrowid
    except Exception:
        con.execute("ROLLBACK")
        raise


def cancel_booking(con, booking_id):
    con.execute("BEGIN IMMEDIATE")
    try:
        cur = con.execute("DELETE FROM bookings WHERE id=?", (booking_id,))
        if cur.rowcount == 0:
            raise NotFound("Запись не найдена.")
        con.execute("COMMIT")
        return True
    except Exception:
        con.execute("ROLLBACK")
        raise


# --- Заявки с лендинга (воронка) -----------------------------------------

def create_lead(con, service_id, name, contact):
    service_id, svc = normalize_service(service_id)
    name = normalize_name(name)
    contact = normalize_contact(contact)
    cur = con.execute(
        "INSERT INTO leads(service_id, service_name, price, name, contact, created_at) VALUES(?,?,?,?,?,?)",
        (service_id, svc["name"], svc["price"], name, contact, now_iso()),
    )
    return cur.lastrowid


def list_leads(con):
    rows = con.execute(
        "SELECT id, service_id, service_name, price, name, contact, created_at FROM leads ORDER BY id DESC"
    ).fetchall()
    return [dict(r) for r in rows]
