"""Automated checks for the most important rules of LessonPrep.

Run from the project folder:   python -m unittest discover tests

Every test uses a temporary data folder, so real data is never touched.
"""
import os
import re
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SECRET_KEY", "test-only-secret")

import storage  # noqa: E402
import prep     # noqa: E402
from app import app  # noqa: E402


class LessonPrepTests(unittest.TestCase):

    def setUp(self):
        # Point the storage module at an empty temporary folder.
        self.tmp = tempfile.mkdtemp()
        storage.DATA_DIR = self.tmp
        storage.TUTORS_FILE = os.path.join(self.tmp, "tutors.json")
        storage.TUTOR_DIR = os.path.join(self.tmp, "tutors")
        app.config["TESTING"] = True
        self.client = app.test_client()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    # ---------- helpers ----------

    def register(self, client, email):
        return client.post("/register", data={
            "name": "Tutor", "email": email,
            "password": "password123", "confirm": "password123"})

    def add_student(self, client, name="Marie"):
        client.post("/students", data={
            "name": name, "language": "French", "level": "B1", "goal": "Speak with friends"})
        html = client.get("/dashboard").get_data(as_text=True)
        return re.findall(r'/students/([0-9a-f-]{36})"', html)[-1]

    def add_lesson(self, client, sid, day, difficulties):
        return client.post(f"/students/{sid}/lessons", data={
            "date": day, "topic": "Weekend", "progress": "",
            "difficulties": difficulties, "next_action": "Group conversation"})

    # ---------- authentication ----------

    def test_password_is_hashed(self):
        self.register(self.client, "a@example.com")
        tutor = storage.find_tutor_by_email("a@example.com")
        self.assertNotEqual(tutor["password_hash"], "password123")
        self.assertTrue(tutor["password_hash"].startswith("scrypt:"))

    def test_home_button_depends_on_login(self):
        self.assertIn("Create your free account", self.client.get("/").get_data(as_text=True))
        self.register(self.client, "a@example.com")
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("Go to my dashboard", html)
        self.assertNotIn("Create your free account", html)

    def test_dashboard_requires_login(self):
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    # ---------- per-user isolation ----------

    def test_other_tutor_cannot_read_edit_or_delete_student(self):
        alice = app.test_client()
        bob = app.test_client()
        self.register(alice, "alice@example.com")
        self.register(bob, "bob@example.com")
        sid = self.add_student(alice)

        self.assertEqual(bob.get(f"/students/{sid}").status_code, 404)
        self.assertEqual(bob.get(f"/students/{sid}/prepare").status_code, 404)
        self.assertEqual(bob.post(f"/students/{sid}/edit", data={
            "name": "Hacked", "language": "x", "level": "A1"}).status_code, 404)
        self.assertEqual(bob.post(f"/students/{sid}/delete").status_code, 404)
        self.assertEqual(self.add_lesson(bob, sid, "2026-11-01", "x").status_code, 404)

        # Alice's student is untouched.
        alice_id = storage.find_tutor_by_email("alice@example.com")["id"]
        self.assertEqual(storage.get_student(alice_id, sid)["name"], "Marie")

    # ---------- validation ----------

    def test_invalid_student_is_rejected_on_server(self):
        self.register(self.client, "a@example.com")
        self.client.post("/students", data={"name": "", "language": "", "level": "Z9"})
        tutor = storage.find_tutor_by_email("a@example.com")
        self.assertEqual(storage.list_students(tutor["id"]), [])

    def test_future_lesson_date_is_rejected(self):
        self.register(self.client, "a@example.com")
        sid = self.add_student(self.client)
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        self.add_lesson(self.client, sid, tomorrow, "past tense")
        self.add_lesson(self.client, sid, "not-a-date", "past tense")
        tutor = storage.find_tutor_by_email("a@example.com")
        self.assertEqual(storage.list_lessons(tutor["id"], sid), [])

    def test_missing_fields_do_not_crash(self):
        self.register(self.client, "a@example.com")
        sid = self.add_student(self.client)
        for url in ("/students", f"/students/{sid}/edit", f"/students/{sid}/lessons",
                    f"/students/{sid}/plan", "/profile", "/login", "/register"):
            self.assertLess(self.client.post(url, data={}).status_code, 500, url)
        self.assertEqual(self.client.post(f"/students/{sid}/difficulties", data={}).status_code, 400)

    def test_public_profile_escapes_html(self):
        self.register(self.client, "a@example.com")
        tutor = storage.find_tutor_by_email("a@example.com")
        self.client.post("/profile", data={"languages": "French",
                                           "philosophy": "<script>alert(1)</script>"})
        html = app.test_client().get(f"/tutor/{tutor['id']}").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)

    # ---------- languages and levels on the profile ----------

    def test_each_language_has_its_own_levels(self):
        self.register(self.client, "a@example.com")
        self.client.post("/profile", data={
            "language_1": "French", "levels_1": ["A2", "B1"],
            "language_2": "Spanish", "levels_2": ["C1"],
            "language_3": "", "philosophy": ""})
        tutor = storage.find_tutor_by_email("a@example.com")
        self.assertEqual(tutor["profile"]["teaching"], [
            {"language": "French", "levels": ["A2", "B1"]},
            {"language": "Spanish", "levels": ["C1"]}])
        html = app.test_client().get(f"/tutor/{tutor['id']}").get_data(as_text=True)
        self.assertIn("Elementary to intermediate", html)

    def test_about_me_is_shown_above_teaching_approach(self):
        self.register(self.client, "a@example.com")
        self.client.post("/profile", data={
            "about": "Six years of teaching. <b>bold</b>",
            "philosophy": "Learn by speaking."})
        tutor = storage.find_tutor_by_email("a@example.com")
        self.assertEqual(tutor["profile"]["about"], "Six years of teaching. <b>bold</b>")
        html = app.test_client().get(f"/tutor/{tutor['id']}").get_data(as_text=True)
        self.assertLess(html.index("About me"), html.index("My teaching approach"))
        self.assertIn("&lt;b&gt;bold&lt;/b&gt;", html)  # escaped, not run
        # Too long is refused, the old text stays.
        self.client.post("/profile", data={"about": "x" * 1001})
        tutor = storage.find_tutor_by_email("a@example.com")
        self.assertEqual(tutor["profile"]["about"], "Six years of teaching. <b>bold</b>")

    def test_levels_without_language_are_rejected(self):
        self.register(self.client, "a@example.com")
        self.client.post("/profile", data={"language_1": "", "levels_1": ["B1"]})
        self.client.post("/profile", data={"language_1": "French", "levels_1": ["Z9"]})
        tutor = storage.find_tutor_by_email("a@example.com")
        self.assertEqual(tutor["profile"]["teaching"], [])

    def test_old_profile_format_still_shows(self):
        self.register(self.client, "a@example.com")
        tutor = storage.find_tutor_by_email("a@example.com")
        tutors = storage._load(storage.TUTORS_FILE, [])
        tutors[0]["profile"] = {"languages": "French", "levels": ["B1"], "philosophy": ""}
        storage._save(storage.TUTORS_FILE, tutors)
        html = app.test_client().get(f"/tutor/{tutor['id']}").get_data(as_text=True)
        self.assertIn("French", html)
        self.assertIn("Intermediate", html)

    # ---------- profile photo ----------

    PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100

    def upload(self, client, data, name="me.png"):
        import io
        return client.post("/profile/photo", data={"photo": (io.BytesIO(data), name)},
                           content_type="multipart/form-data")

    def test_photo_upload_shows_on_public_profile(self):
        self.register(self.client, "a@example.com")
        self.upload(self.client, self.PNG)
        tutor = storage.find_tutor_by_email("a@example.com")
        self.assertEqual(tutor["profile"]["photo"], "png")
        html = app.test_client().get(f"/tutor/{tutor['id']}").get_data(as_text=True)
        self.assertIn(f"/photo/{tutor['id']}", html)
        photo = app.test_client().get(f"/photo/{tutor['id']}")
        self.assertEqual(photo.status_code, 200)
        self.assertEqual(photo.mimetype, "image/png")
        self.assertEqual(photo.headers["X-Content-Type-Options"], "nosniff")
        photo.close()
        # Saving the profile text keeps the photo.
        self.client.post("/profile", data={"language_1": "French", "levels_1": ["B1"]})
        tutor = storage.find_tutor_by_email("a@example.com")
        self.assertEqual(tutor["profile"]["photo"], "png")

    def test_fake_or_svg_photo_is_refused(self):
        self.register(self.client, "a@example.com")
        self.upload(self.client, b"<html><script>alert(1)</script></html>", "evil.png")
        self.upload(self.client, b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", "x.svg")
        tutor = storage.find_tutor_by_email("a@example.com")
        self.assertFalse(tutor["profile"].get("photo"))
        self.assertEqual(app.test_client().get(f"/photo/{tutor['id']}").status_code, 404)

    def test_too_large_photo_is_refused(self):
        self.register(self.client, "a@example.com")
        response = self.upload(self.client, self.PNG + b"\x00" * (3 * 1024 * 1024))
        self.assertEqual(response.status_code, 302)
        tutor = storage.find_tutor_by_email("a@example.com")
        self.assertFalse(tutor["profile"].get("photo"))

    def test_photo_can_be_removed(self):
        self.register(self.client, "a@example.com")
        self.upload(self.client, self.PNG)
        self.client.post("/profile/photo", data={"action": "remove"})
        tutor = storage.find_tutor_by_email("a@example.com")
        self.assertFalse(tutor["profile"].get("photo"))
        self.assertEqual(app.test_client().get(f"/photo/{tutor['id']}").status_code, 404)

    # ---------- the preparation rule ----------

    def test_difficulty_recurs_after_two_lessons(self):
        lessons = [{"difficulties": ["past tense"]}]
        self.assertEqual(prep.recurring_difficulties(lessons, []), [])
        lessons.append({"difficulties": ["past tense", "articles"]})
        result = prep.recurring_difficulties(lessons, [])
        self.assertEqual([d["tag"] for d in result], ["past tense"])
        # A resolved difficulty is not highlighted.
        self.assertEqual(prep.recurring_difficulties(lessons, ["past tense"]), [])

    def test_tags_are_normalized(self):
        tags, error = prep.parse_difficulties(" Past  TENSE, past tense ,, articles")
        self.assertIsNone(error)
        self.assertEqual(tags, ["past tense", "articles"])

    def test_full_workflow(self):
        self.register(self.client, "a@example.com")
        sid = self.add_student(self.client)
        self.add_lesson(self.client, sid, "2026-11-10", "past tense")
        self.add_lesson(self.client, sid, "2026-11-17", "Past tense, articles")
        html = self.client.get(f"/students/{sid}/prepare").get_data(as_text=True)
        self.assertIn("in 2 lessons", html)
        self.client.post(f"/students/{sid}/plan", data={
            "focus": "past tense", "activity": "Story game", "ready": "yes"})
        self.assertIn("Plan ready", self.client.get("/dashboard").get_data(as_text=True))
        # The plan shows on the student page and fills the lesson topic.
        page = self.client.get(f"/students/{sid}").get_data(as_text=True)
        self.assertIn("Story game", page)
        self.assertIn('value="past tense"', page)
        # Recording the lesson clears the plan.
        self.add_lesson(self.client, sid, "2026-11-24", "past tense")
        tutor = storage.find_tutor_by_email("a@example.com")
        self.assertIsNone(storage.get_plan(tutor["id"], sid))
        # Deleting the student also deletes the lessons and the plan.
        self.client.post(f"/students/{sid}/delete")
        tutor = storage.find_tutor_by_email("a@example.com")
        self.assertEqual(storage.list_all_lessons(tutor["id"]), [])
        self.assertEqual(storage.list_plans(tutor["id"]), [])


if __name__ == "__main__":
    unittest.main()
