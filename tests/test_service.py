import tempfile
import threading
import unittest
from pathlib import Path

import service


def fresh(path):
    con = service.connect(path)
    service.init_db(con)
    return con


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "portal.sqlite3"
        self.con = fresh(self.db)

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def _naive_left(self, slot_id):
        s = self.con.execute("SELECT capacity FROM slots WHERE id=?", (slot_id,)).fetchone()
        n = self.con.execute("SELECT COUNT(*) FROM bookings WHERE slot_id=?", (slot_id,)).fetchone()[0]
        return s["capacity"] - n

    def test_seed_three_slots(self):
        slots = service.list_slots(self.con)
        self.assertEqual(len(slots), 3)
        for s in slots:
            self.assertEqual(s["left"], s["capacity"])

    def test_aggregate_matches_naive(self):
        sid = service.list_slots(self.con)[0]["id"]
        service.book(self.con, sid, "Алексей", "client@example.com")
        service.book(self.con, sid, "Мария", "12345")
        slot = next(s for s in service.list_slots(self.con) if s["id"] == sid)
        self.assertEqual(slot["taken"], 2)
        self.assertEqual(slot["left"], slot["capacity"] - 2)
        self.assertEqual(slot["left"], self._naive_left(sid))

    def test_last_seat_only_once(self):
        self.con.execute("INSERT INTO slots(title,datetime,capacity) VALUES('Один','2026-12-24 10:00',1)")
        sid = self.con.execute("SELECT id FROM slots WHERE title='Один'").fetchone()[0]
        service.book(self.con, sid, "Первый", "12345")
        with self.assertRaises(service.SlotFull):
            service.book(self.con, sid, "Второй", "client2@example.com")

    def test_concurrent_last_seat(self):
        self.con.execute("INSERT INTO slots(title,datetime,capacity) VALUES('Гонка','2026-12-24 11:00',1)")
        sid = self.con.execute("SELECT id FROM slots WHERE title='Гонка'").fetchone()[0]
        results = []
        barrier = threading.Barrier(2)

        def worker(name):
            c = service.connect(self.db)
            try:
                barrier.wait()
                service.book(c, sid, name, "12345")
                results.append("ok")
            except service.SlotFull:
                results.append("full")
            finally:
                c.close()

        ts = [threading.Thread(target=worker, args=("Первый",)), threading.Thread(target=worker, args=("Второй",))]
        for t in ts: t.start()
        for t in ts: t.join()
        self.assertEqual(results.count("ok"), 1)
        self.assertEqual(len(service.list_slot_bookings(self.con, sid)), 1)

    def test_validation(self):
        sid = service.list_slots(self.con)[0]["id"]
        for kw, field in [
            (dict(name="", contact="client@example.com"), "name"),
            (dict(name="А", contact="client@example.com"), "name"),
            (dict(name="Имя", contact="   "), "contact"),
            (dict(name="Имя", contact="abc"), "contact"),
        ]:
            with self.assertRaises(service.ValidationError) as ctx:
                service.book(self.con, sid, kw["name"], kw["contact"])
            self.assertEqual(ctx.exception.field, field)

    def test_persistence_after_reconnect(self):
        sid = service.list_slots(self.con)[0]["id"]
        service.book(self.con, sid, "Мария", "maria@example.com")
        self.con.close()
        self.con = fresh(self.db)
        self.assertEqual(len(service.list_slot_bookings(self.con, sid)), 1)

    def test_cancel_frees_seat(self):
        sid = service.list_slots(self.con)[0]["id"]
        bid = service.book(self.con, sid, "Алексей", "client@example.com")
        before = next(s for s in service.list_slots(self.con) if s["id"] == sid)["left"]
        service.cancel_booking(self.con, bid)
        after = next(s for s in service.list_slots(self.con) if s["id"] == sid)["left"]
        self.assertEqual(after, before + 1)
        with self.assertRaises(service.NotFound):
            service.cancel_booking(self.con, 999999)

    def test_lead_price_from_server(self):
        lid = service.create_lead(self.con, "battery", "Ольга", "olga@example.com")
        self.assertIsInstance(lid, int)
        leads = service.list_leads(self.con)
        self.assertEqual(leads[0]["service_name"], "Замена батареи")
        self.assertEqual(leads[0]["price"], 2200)  # цена берётся на сервере, не из клиента

    def test_lead_validation(self):
        with self.assertRaises(service.ValidationError) as ctx:
            service.create_lead(self.con, "unknown", "Имя", "client@example.com")
        self.assertEqual(ctx.exception.field, "service_id")
        with self.assertRaises(service.ValidationError):
            service.create_lead(self.con, "diagnostics", "Я", "client@example.com")

    def test_list_all_bookings_across_slots(self):
        slots = service.list_slots(self.con)
        service.book(self.con, slots[0]["id"], "Алексей", "12345")
        service.book(self.con, slots[1]["id"], "Мария", "client@example.com")
        allb = service.list_all_bookings(self.con)
        self.assertEqual(len(allb), 2)
        titles = {b["slot_title"] for b in allb}
        self.assertEqual(titles, {slots[0]["title"], slots[1]["title"]})
        self.assertTrue(all(set(["id", "slot_id", "slot_title", "name", "contact", "created_at"]).issubset(b) for b in allb))


if __name__ == "__main__":
    unittest.main()
