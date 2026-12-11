"""Tests for member donation tracking, request discovery, and moderation reports."""

import os
import sqlite3
import shutil
import tempfile
import unittest

from hands_together import create_app


class CommunityFeatureTests(unittest.TestCase):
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
            "phone": "01700000011",
            "email": "member.one@example.com",
            "accountType": "Community member",
            "password": "correct-password",
        }
        self.admin = {
            "name": "Admin One",
            "phone": "01700000012",
            "email": "admin.one@example.com",
            "accountType": "Admin",
            "password": "correct-password",
            "adminPass": "test-admin-phrase",
        }

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def signup_member(self, member=None):
        return self.client.post("/api/signup", json=member or self.member)

    def signup_admin(self):
        self.client.post("/api/logout")
        login = self.client.post(
            "/api/login",
            json={"identity": self.admin["email"], "password": self.admin["password"]},
        )
        if login.status_code == 200:
            return login
        return self.client.post("/api/signup", json=self.admin)

    def create_request(self, **overrides):
        data = {
            "title": "Food parcel support",
            "location": "Mirpur, Dhaka",
            "requestType": "money",
            "targetAmount": 1000,
            "materialsNeeded": "",
            "description": "Help provide food parcels to families.",
        }
        data.update(overrides)
        return self.client.post("/api/donation-requests", json=data)

    def publish_request(self, request_id):
        self.signup_admin()
        return self.client.post(
            f"/api/admin/donation-requests/{request_id}", json={"status": "published"}
        )

    def test_member_account_tracks_own_offers_and_request_status(self):
        self.signup_member()
        donation = self.client.post(
            "/api/donations", json={"amount": 500, "method": "bKash"}
        )
        request = self.create_request()

        self.assertEqual(donation.status_code, 201)
        self.assertEqual(request.status_code, 201)
        response = self.client.get("/account")
        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("COMMUNITY MEMBER PROFILE", html)
        self.assertIn("Member One", html)
        self.assertIn("member.one@example.com", html)
        self.assertIn("01700000011", html)
        self.assertIn("Support offers", html)
        self.assertIn("Support requests", html)
        self.assertIn("Reference HT-000001", html)
        self.assertIn("Pending", html)
        self.assertIn("Mirpur, Dhaka", html)
        self.assertIn("does not process payments", self.client.get("/donate").get_data(as_text=True))

    def test_member_account_does_not_expose_another_members_submissions(self):
        self.signup_member()
        self.client.post("/api/donations", json={"amount": 500, "method": "bKash"})
        second_member = {
            "name": "Member Two",
            "phone": "01700000013",
            "email": "member.two@example.com",
            "accountType": "Community member",
            "password": "correct-password",
        }
        self.signup_member(second_member)

        response = self.client.get("/account")

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Reference HT-000001", response.get_data(as_text=True))

    def test_existing_database_gains_request_location_and_category_columns(self):
        database_path = os.path.join(self.temp_dir, "legacy.db")
        connection = sqlite3.connect(database_path)
        connection.execute(
            "CREATE TABLE donation_requests ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id), "
            "title TEXT NOT NULL, request_type TEXT NOT NULL, target_amount REAL, "
            "materials_needed TEXT NOT NULL DEFAULT '', description TEXT NOT NULL, "
            "image_data TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending', "
            "created_at TEXT NOT NULL, reviewed_at TEXT, reviewed_by INTEGER REFERENCES users(id))"
        )
        connection.commit()
        connection.close()

        create_app(
            {
                "TESTING": True,
                "DATABASE": database_path,
                "SECRET_KEY": "migration-test-secret",
            }
        )
        migrated = sqlite3.connect(database_path)
        try:
            columns = {
                row[1] for row in migrated.execute("PRAGMA table_info(donation_requests)")
            }
        finally:
            migrated.close()

        self.assertIn("location", columns)
        self.assertIn("category", columns)

    def test_money_offers_require_a_whole_amount_and_supported_method(self):
        self.signup_member()
        decimal_offer = self.client.post(
            "/api/donations", json={"amount": 10.5, "method": "bKash"}
        )
        unknown_method = self.client.post(
            "/api/donations", json={"amount": 10, "method": "unknown"}
        )

        self.assertEqual(decimal_offer.status_code, 400)
        self.assertEqual(unknown_method.status_code, 400)

    def test_request_listing_includes_location_and_only_counts_money_offers(self):
        self.signup_member()
        request = self.create_request(
            targetAmount=1000,
            category="food",
            requestType="both",
            materialsNeeded="Rice and pantry staples",
        )
        request_id = request.get_json()["id"]
        self.publish_request(request_id)
        self.client.post("/api/logout")
        second_member = {
            "name": "Donor Two",
            "phone": "01700000014",
            "email": "donor.two@example.com",
            "accountType": "Community member",
            "password": "correct-password",
        }
        self.signup_member(second_member)
        money_offer = self.client.post(
            "/api/donations",
            json={"amount": 300, "method": "bKash", "requestId": request_id},
        )
        material_offer = self.client.post(
            "/api/donations",
            json={
                "donationType": "materials",
                "materialDescription": "Rice and lentils",
                "method": "Cash collection",
                "requestId": request_id,
            },
        )
        self.assertEqual(money_offer.status_code, 201)
        self.assertEqual(material_offer.status_code, 201)
        self.signup_admin()
        self.client.post(
            f"/api/admin/donations/{money_offer.get_json()['id']}",
            json={"status": "accepted"},
        )
        self.client.post(
            f"/api/admin/donations/{material_offer.get_json()['id']}",
            json={"status": "accepted"},
        )
        rows = self.client.get("/api/donation-requests").get_json()

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["location"], "Mirpur, Dhaka")
        self.assertEqual(rows[0]["category"], "food")
        self.assertEqual(rows[0]["raised_amount"], 300)

    def test_help_request_page_offers_item_categories_and_rejects_unknown_categories(self):
        response = self.client.get("/requests")
        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn('id="request-category-filter"', html)
        self.assertIn('name="category"', html)
        self.assertIn("Wheelchairs", html)
        self.assertIn("Educational materials", html)

        self.signup_member()
        invalid = self.create_request(category="electronics")
        self.assertEqual(invalid.status_code, 400)

    def test_content_report_can_be_removed_by_admin_and_duplicate_is_rejected(self):
        self.signup_member()
        request = self.create_request()
        request_id = request.get_json()["id"]
        self.publish_request(request_id)
        self.client.post("/api/logout")
        self.signup_member(
            {
                "name": "Reporter",
                "phone": "01700000015",
                "email": "reporter@example.com",
                "accountType": "Community member",
                "password": "correct-password",
            }
        )
        payload = {
            "targetType": "donation-request",
            "targetId": request_id,
            "reason": "misleading",
            "details": "The details do not match the listed need.",
        }
        report = self.client.post("/api/content-flags", json=payload)

        self.assertEqual(report.status_code, 201)
        self.assertEqual(self.client.post("/api/content-flags", json=payload).status_code, 409)
        self.signup_admin()
        dashboard = self.client.get("/admin")
        self.assertIn("The details do not match", dashboard.get_data(as_text=True))
        review = self.client.post(
            f"/api/admin/content-flags/{report.get_json()['id']}", json={"action": "remove"}
        )

        self.assertEqual(review.status_code, 200)
        self.assertEqual(self.client.get("/api/donation-requests").get_json(), [])
        self.assertEqual(
            self.client.post(
                f"/api/admin/content-flags/{report.get_json()['id']}",
                json={"action": "dismiss"},
            ).status_code,
            409,
        )

    def test_content_report_requires_login_and_a_published_post(self):
        anonymous = self.client.post(
            "/api/content-flags",
            json={"targetType": "donation-request", "targetId": 1, "reason": "safety"},
        )
        self.assertEqual(anonymous.status_code, 401)
        self.signup_member()
        missing = self.client.post(
            "/api/content-flags",
            json={"targetType": "donation-request", "targetId": 999, "reason": "safety"},
        )

        self.assertEqual(missing.status_code, 404)


if __name__ == "__main__":
    unittest.main()
