import tempfile
import unittest
from sqlalchemy import create_engine
from app import create_app, Admin, Session


class TripTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = tmp.name
        self.restart()

    def restart(self):
        app = create_app(self.folder)
        app.testing = True
        self.client = app.test_client()
        self.client.get("/")

    def post(self, url, **data):
        with self.client.session_transaction() as s:
            data["token"] = s["token"]
        return self.client.post(url, data=data, follow_redirects=True).text

    def login(self):
        with Session(create_engine("sqlite:///reservations.db")) as db:
            password = db.get(Admin, "admin1").password
        return self.post("/login", username="admin1", password=password)

    def book(self, row=1, col=1, first="Sam"):
        return self.post("/reserve", first=first, last="Lee", row=row, col=col)

    def test_access(self):
        self.assertEqual(self.client.get("/admin").status_code, 302)
        self.assertIn("Admin login", self.post("/delete/1"))
        self.assertIn("Incorrect", self.post("/login", username="admin1", password="bad"))
        self.assertEqual(self.client.post("/delete/1").status_code, 400)
        self.assertIn("$700 in sales", self.login())
        self.post("/logout")
        self.assertEqual(self.client.get("/admin").status_code, 302)

    def test_booking(self):
        import re
        self.assertIn("39 seats available", self.client.get("/reserve").text)
        receipt = self.book()
        code = re.search(r"<h2>([A-F0-9]{12})</h2>", receipt)[1]
        self.assertIn("already reserved", self.book())
        self.restart()
        dashboard = self.login()
        self.assertIn(code, dashboard)
        self.assertIn("$800 in sales", dashboard)
        url = re.search(r'action="(/delete/\d+)"', dashboard)[1]
        updated = self.post(url)
        self.assertNotIn(code, updated)
        self.assertIn("$700 in sales", updated)
        self.assertIn("CONFIRMED", self.book())

    def test_invalid(self):
        self.assertIn("both names", self.book(first=" "))
        for pair in [(0,1),(13,1),(1,5),(1,"abc")]:
            self.assertIn("Choose a row", self.book(*pair))
        self.assertIn("already reserved", self.book(1,3))
        self.assertIn("$700 in sales", self.login())

    def test_capacity(self):
        for row in range(1,13):
            for col in range(1,5):
                self.book(row, col)
        self.assertIn("$3900 in sales", self.login())
        self.assertIn("0 seats available", self.client.get("/reserve").text)


if __name__ == "__main__":
    unittest.main()
