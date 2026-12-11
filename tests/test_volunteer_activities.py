"""Tests for public volunteer activity suggestions and admin moderation."""

import os
import shutil
import tempfile
import unittest

from hands_together import create_app


class VolunteerActivityTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE": os.path.join(self.temp_dir, "test.db"),
                "SECRET_KEY": "test-secret-key",
                "ADMIN_REGISTRATION_PASS": "test-admin-phrase",
            }
        )
        self.client = self.app.test_client()
        self.activity = {
            "title": "Community garden day",
            "org": "Green Neighbours",
            "category": "Environment",
            "location": "Mirpur, Dhaka",
            "date": "2026-12-10",
            "time": "9:00 AM - 12:00 PM",
            "slots": 12,
            "text": "Help prepare the community garden for planting.",
        }

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def test_suggested_activity_requires_admin_approval_before_listing(self):
        page = self.client.get("/volunteer")
        self.assertIn(b'id="add-activity-form"', page.data)
        self.assertIn(b'href="#add-activity">Add a volunteer activity', page.data)

        submission = self.client.post("/api/volunteer-activities", json=self.activity)
        self.assertEqual(submission.status_code, 201)
        activity_id = submission.get_json()["id"]
        self.assertEqual(self.client.get("/api/volunteer-activities").get_json(), [])

        self.client.post(
            "/api/signup",
            json={
                "name": "Admin One",
                "phone": "01700000004",
                "email": "admin.one@example.com",
                "accountType": "Admin",
                "password": "correct-password",
                "adminPass": "test-admin-phrase",
            },
        )
        dashboard = self.client.get("/admin")
        dashboard_html = dashboard.get_data(as_text=True)
        self.assertIn(self.activity["title"], dashboard_html)
        self.assertIn('data-admin-action="volunteer-activities"', dashboard_html)

        review = self.client.post(
            f"/api/admin/volunteer-activities/{activity_id}", json={"status": "published"}
        )
        self.assertEqual(review.status_code, 200)
        published = self.client.get("/api/volunteer-activities").get_json()
        self.assertEqual(len(published), 1)
        self.assertEqual(published[0]["title"], self.activity["title"])
        self.assertEqual(published[0]["org"], self.activity["org"])
        self.assertEqual(published[0]["slots"], self.activity["slots"])

        rejected_submission = self.client.post(
            "/api/volunteer-activities", json=dict(self.activity, title="Park clean-up")
        )
        rejected_id = rejected_submission.get_json()["id"]
        rejected_review = self.client.post(
            f"/api/admin/volunteer-activities/{rejected_id}", json={"status": "rejected"}
        )
        self.assertEqual(rejected_review.status_code, 200)
        self.assertEqual(len(self.client.get("/api/volunteer-activities").get_json()), 1)

    def test_activity_submission_validates_date_and_available_places(self):
        invalid_date = dict(self.activity, date="not-a-date")
        invalid_places = dict(self.activity, slots=0)

        self.assertEqual(
            self.client.post("/api/volunteer-activities", json=invalid_date).status_code, 400
        )
        self.assertEqual(
            self.client.post("/api/volunteer-activities", json=invalid_places).status_code, 400
        )


if __name__ == "__main__":
    unittest.main()
