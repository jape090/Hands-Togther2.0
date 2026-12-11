"""Tests for member-owned missing-person reports and donations."""

import os
import shutil
import tempfile
import unittest

from hands_together import create_app
from hands_together.models import database


class MemberSubmissionTests(unittest.TestCase):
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
        self.member = {
            "name": "Member One",
            "phone": "01700000003",
            "email": "member.one@example.com",
            "accountType": "Community member",
            "password": "correct-password",
        }

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def test_found_page_renders_the_report_board_and_form(self):
        response = self.client.get("/found")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="found-grid"', response.data)
        self.assertIn(b'id="report-dialog"', response.data)
        self.assertIn(b'data-kind="missing"', response.data)
        self.assertIn(b'name="contactEmail"', response.data)
        self.assertIn(b'name="contactPhone"', response.data)
        self.assertIn(b'visible to everyone on your public report', response.data)
        self.assertIn(b'id="potential-matches"', response.data)
        self.assertIn(b'id="match-review-dialog"', response.data)
        self.assertNotIn(b'Black Samsung phone', response.data)

    def test_possible_matches_pair_only_similar_public_lost_and_found_reports(self):
        def submit_report(kind, title, category, location, report_date, description):
            return self.client.post(
                "/api/reports",
                json={
                    "kind": kind, "title": title, "category": category,
                    "date": report_date, "location": location, "description": description,
                },
            )

        lost = submit_report(
            "lost", "Black Samsung Galaxy", "Mobile Phone", "Mirpur-10, Dhaka",
            "2026-11-25", "Black Samsung phone with a cracked blue case near the station.",
        ).get_json()
        found = submit_report(
            "found", "Samsung Galaxy", "Mobile Phone", "Mirpur 10, Dhaka",
            "2026-11-29", "Black Samsung Galaxy phone with blue case found near the station.",
        ).get_json()
        submit_report(
            "found", "Black Samsung Galaxy", "Wallet", "Mirpur-10, Dhaka",
            "2026-11-26", "Black Samsung Galaxy phone with a cracked blue case.",
        )
        submit_report(
            "found", "Black Samsung Galaxy", "Mobile Phone", "Uttara, Dhaka",
            "2026-11-26", "Black Samsung Galaxy phone with a cracked blue case.",
        )
        submit_report(
            "found", "Black Samsung Galaxy", "Mobile Phone", "Mirpur-10, Dhaka",
            "2026-12-25", "Black Samsung Galaxy phone with a cracked blue case.",
        )

        self.client.post("/api/signup", json=self.member)
        missing = submit_report(
            "missing", "Black Samsung Galaxy", "Mobile Phone", "Mirpur-10, Dhaka",
            "2026-11-26", "Black Samsung Galaxy phone with a cracked blue case.",
        ).get_json()
        with self.app.app_context():
            with database() as db:
                db.execute("UPDATE reports SET status='published' WHERE id=?", (missing["id"],))

        response = self.client.get("/api/report-matches")

        self.assertEqual(response.status_code, 200)
        matches = response.get_json()["matches"]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["lost_id"], lost["id"])
        self.assertEqual(matches[0]["found_id"], found["id"])
        self.assertEqual(matches[0]["days_apart"], 4)
        self.assertIn("samsung", matches[0]["shared_terms"])

    def test_missing_person_form_accepts_an_optional_photo(self):
        response = self.client.get("/missing-person")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'name="image" type="file" accept="image/*"', response.data)

    def test_missing_person_reports_appear_after_moderator_publishes_them(self):
        self.client.post("/api/signup", json=self.member)
        image_data = "data:image/png;base64,dGVzdA=="
        submission = self.client.post(
            "/api/reports",
            json={
                "kind": "missing", "title": "Missing person", "category": "Adult",
                "date": "2026-11-25", "location": "Dhaka", "description": "Safe details",
                "imageData": image_data,
                "contactEmail": "should-not-be-public@example.com",
                "contactPhone": "+880 1700-000000",
            },
        )
        report_id = submission.get_json()["id"]
        self.assertNotIn(report_id, [row["id"] for row in self.client.get("/api/reports").get_json()])

        self.client.post("/api/logout")
        self.client.post(
            "/api/signup",
            json={
                "name": "Admin One", "phone": "01700000004", "email": "admin.one@example.com",
                "accountType": "Admin", "password": "correct-password", "adminPass": "test-admin-phrase",
            },
        )
        self.assertIn(f'src="{image_data}"', self.client.get("/admin").get_data(as_text=True))
        review = self.client.post(f"/api/admin/reports/{report_id}", json={"status": "published"})
        self.assertEqual(review.status_code, 200)

        public_report = next(
            row for row in self.client.get("/api/reports").get_json() if row["id"] == report_id
        )
        self.assertEqual(public_report["kind"], "missing")
        self.assertEqual(public_report["image_data"], image_data)
        self.assertEqual(public_report["contact_email"], "")
        self.assertEqual(public_report["contact_phone"], "")

    def test_anonymous_people_cannot_submit_a_donation_or_missing_report(self):
        donation = self.client.post("/api/donations", json={"amount": 500, "method": "bKash"})
        report = self.client.post(
            "/api/reports",
            json={
                "kind": "missing", "title": "Person", "category": "Adult",
                "date": "2026-11-25", "location": "Dhaka", "description": "Test report",
            },
        )

        self.assertEqual(donation.status_code, 401)
        self.assertEqual(report.status_code, 401)

    def test_lost_and_found_report_photos_are_saved_and_returned(self):
        image_data = "data:image/png;base64,dGVzdA=="
        report = self.client.post(
            "/api/reports",
            json={
                "kind": "found", "title": "Phone", "category": "Mobile Phone",
                "date": "2026-11-25", "location": "Dhaka", "description": "Found item",
                "imageData": image_data,
            },
        )

        self.assertEqual(report.status_code, 201)
        saved_reports = self.client.get("/api/reports").get_json()
        self.assertEqual(saved_reports[0]["image_data"], image_data)
        admin_signup = self.client.post(
            "/api/signup",
            json={
                "name": "Admin One", "phone": "01700000004", "email": "admin.one@example.com",
                "accountType": "Admin", "password": "correct-password", "adminPass": "test-admin-phrase",
            },
        )
        self.assertEqual(admin_signup.status_code, 201)
        dashboard = self.client.get("/admin")
        self.assertIn(f'src="{image_data}"', dashboard.get_data(as_text=True))

    def test_lost_and_found_report_can_publish_opted_in_contact_details(self):
        response = self.client.post(
            "/api/reports",
            json={
                "kind": "found", "title": "Keys", "category": "Keys",
                "date": "2026-11-25", "location": "Dhaka", "description": "Found keys",
                "contactEmail": "poster@example.com", "contactPhone": "+880 1700-000000",
            },
        )

        self.assertEqual(response.status_code, 201)
        public_report = self.client.get("/api/reports").get_json()[0]
        self.assertEqual(public_report["contact_email"], "poster@example.com")
        self.assertEqual(public_report["contact_phone"], "+880 1700-000000")

    def test_lost_and_found_report_rejects_invalid_contact_details(self):
        invalid_email = self.client.post(
            "/api/reports",
            json={
                "kind": "lost", "title": "Wallet", "category": "Wallet",
                "date": "2026-11-25", "location": "Dhaka", "description": "Lost wallet",
                "contactEmail": "not-an-email",
            },
        )
        invalid_phone = self.client.post(
            "/api/reports",
            json={
                "kind": "lost", "title": "Wallet", "category": "Wallet",
                "date": "2026-11-25", "location": "Dhaka", "description": "Lost wallet",
                "contactPhone": "call me",
            },
        )

        self.assertEqual(invalid_email.status_code, 400)
        self.assertEqual(invalid_phone.status_code, 400)

    def test_report_rejects_an_oversized_photo(self):
        report = self.client.post(
            "/api/reports",
            json={
                "kind": "found", "title": "Phone", "category": "Mobile Phone",
                "date": "2026-11-25", "location": "Dhaka", "description": "Found item",
                "imageData": "data:image/png;base64," + ("a" * 2_000_000),
            },
        )

        self.assertEqual(report.status_code, 400)
        self.assertIn("Upload a valid image", report.get_json()["error"])

    def test_admin_can_see_the_member_profile_for_a_donation(self):
        self.client.post("/api/signup", json=self.member)
        donation = self.client.post("/api/donations", json={"amount": 500, "method": "bKash"})
        self.assertEqual(donation.status_code, 201)
        self.client.post("/api/logout")
        self.client.post(
            "/api/signup",
            json={
                "name": "Admin One", "phone": "01700000004", "email": "admin.one@example.com",
                "accountType": "Admin", "password": "correct-password", "adminPass": "test-admin-phrase",
            },
        )

        dashboard = self.client.get("/admin")

        self.assertEqual(dashboard.status_code, 200)
        self.assertIn("Member One", dashboard.get_data(as_text=True))
        self.assertIn("01700000003", dashboard.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
