"""Tests for organization profiles and reviewed charity campaigns."""

from concurrent.futures import ThreadPoolExecutor
import os
import shutil
import sqlite3
import tempfile
import unittest

from hands_together import create_app
from hands_together.models import database


class CharityCampaignTests(unittest.TestCase):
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
        self.organization = self.app.test_client()
        self.member = self.app.test_client()
        self.volunteer = self.app.test_client()
        self.admin = self.app.test_client()
        self.user_counter = 0

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def register(self, client, prefix, account_type):
        self.user_counter += 1
        return client.post(
            "/api/signup",
            json={
                "name": f"{prefix} Account",
                "phone": f"017{self.user_counter:08d}",
                "email": f"{prefix.lower()}@example.com",
                "accountType": account_type,
                "password": "correct-password",
            },
        )

    def register_admin(self):
        return self.admin.post(
            "/api/signup",
            json={
                "name": "Review Admin",
                "phone": "01700000999",
                "email": "review-admin@example.com",
                "accountType": "Admin",
                "password": "correct-password",
                "adminPass": "test-admin-phrase",
            },
        )

    @staticmethod
    def campaign_payload(**overrides):
        payload = {
            "title": "Community food distribution",
            "category": "food_distribution",
            "requiredAmount": 1000,
            "description": "Provide food packages to families in the neighborhood.",
            "imageData": "",
        }
        payload.update(overrides)
        return payload

    def test_organization_can_edit_its_profile_without_changing_its_role(self):
        signup = self.register(self.organization, "organization", "Organization")

        self.assertEqual(signup.status_code, 201)
        self.assertEqual(signup.get_json()["accountType"], "Organization")
        self.assertEqual(self.organization.get("/account").status_code, 200)
        updated = self.organization.post(
            "/api/profile",
            json={
                "fullName": "Community Food Network",
                "email": "contact@example.com",
                "phone": "+880 1700-000001",
                "profileDescription": "A local organization supporting families.",
                "accountType": "Admin",
            },
        )

        self.assertEqual(updated.status_code, 200)
        self.assertEqual(self.organization.get("/api/session").get_json()["accountType"], "Organization")
        profile = self.organization.get("/account").get_data(as_text=True)
        self.assertIn("Community Food Network", profile)
        self.assertIn("A local organization supporting families.", profile)
        self.assertIn("ORGANIZATION PROFILE", profile)
        with self.app.app_context():
            with database() as db:
                organization_id = db.execute(
                    "SELECT id FROM users WHERE email = ?",
                    ("contact@example.com",),
                ).fetchone()["id"]
        public_profile = self.organization.get(f"/organizations/{organization_id}")
        self.assertEqual(public_profile.status_code, 200)
        self.assertIn("A local organization supporting families.", public_profile.get_data(as_text=True))

    def test_campaign_is_private_until_admin_approval_and_support_is_capped(self):
        self.assertEqual(
            self.organization.post("/api/charity-campaigns", json=self.campaign_payload()).status_code,
            401,
        )
        self.assertEqual(self.register(self.organization, "organization", "Organization").status_code, 201)
        created = self.organization.post(
            "/api/charity-campaigns",
            json=self.campaign_payload(),
        )

        self.assertEqual(created.status_code, 201)
        campaign_id = created.get_json()["id"]
        self.assertEqual(created.get_json()["status"], "pending")
        self.assertEqual(self.organization.get("/api/charity-campaigns").get_json(), [])
        self.assertEqual(self.organization.get("/admin/campaigns").status_code, 403)

        self.assertEqual(self.register_admin().status_code, 201)
        pending = self.admin.get("/api/admin/charity-campaigns").get_json()
        self.assertEqual(pending[0]["id"], campaign_id)
        self.assertEqual(
            self.admin.post(
                f"/api/admin/charity-campaigns/{campaign_id}",
                json={"status": "published"},
            ).status_code,
            200,
        )
        self.assertEqual(self.admin.get("/admin/campaigns").status_code, 200)
        public = self.organization.get("/api/charity-campaigns").get_json()
        self.assertEqual(public[0]["organizer"], "organization Account")
        self.assertEqual(public[0]["is_owner"], 1)

        self.assertEqual(
            self.organization.post(
                f"/api/charity-campaigns/{campaign_id}/contributions",
                json={"amount": 100},
            ).status_code,
            403,
        )
        self.assertEqual(self.register(self.member, "member", "Community member").status_code, 201)
        self.assertEqual(
            self.member.post(
                f"/api/charity-campaigns/{campaign_id}/contributions",
                json={"amount": 900},
            ).status_code,
            201,
        )
        self.assertEqual(
            self.member.post(
                f"/api/charity-campaigns/{campaign_id}/contributions",
                json={"amount": 101},
            ).status_code,
            409,
        )
        self.assertEqual(
            self.member.post(
                f"/api/charity-campaigns/{campaign_id}/contributions",
                json={"amount": 100},
            ).status_code,
            201,
        )
        self.assertEqual(
            self.member.post(
                f"/api/charity-campaigns/{campaign_id}/contributions",
                json={"amount": 1},
            ).status_code,
            409,
        )
        self.assertEqual(
            self.organization.get("/api/charity-campaigns").get_json()[0]["raised_amount"],
            1000,
        )
        with self.app.app_context():
            with database() as db:
                statuses = db.execute(
                    "SELECT payment_status, amount FROM charity_contributions "
                    "WHERE campaign_id = ? ORDER BY id",
                    (campaign_id,),
                ).fetchall()
        self.assertEqual([(row["payment_status"], row["amount"]) for row in statuses],
                         [("simulated", 900), ("simulated", 100)])

    def test_concurrent_charity_contributions_cannot_exceed_campaign_goal(self):
        self.assertEqual(self.register(self.organization, "organization", "Organization").status_code, 201)
        campaign_id = self.organization.post(
            "/api/charity-campaigns",
            json=self.campaign_payload(),
        ).get_json()["id"]
        self.register_admin()
        self.assertEqual(
            self.admin.post(
                f"/api/admin/charity-campaigns/{campaign_id}",
                json={"status": "published"},
            ).status_code,
            200,
        )
        self.assertEqual(self.register(self.member, "member", "Community member").status_code, 201)
        second_member = self.app.test_client()
        self.assertEqual(self.register(second_member, "second", "Community member").status_code, 201)
        self.assertEqual(
            self.member.post(
                f"/api/charity-campaigns/{campaign_id}/contributions",
                json={"amount": 900},
            ).status_code,
            201,
        )

        def contribute(client):
            return client.post(
                f"/api/charity-campaigns/{campaign_id}/contributions",
                json={"amount": 100},
            ).status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = list(executor.map(contribute, [self.member, second_member]))

        self.assertCountEqual(statuses, [201, 409])
        self.assertEqual(
            self.organization.get("/api/charity-campaigns").get_json()[0]["raised_amount"],
            1000,
        )

    def test_volunteers_cannot_create_charity_campaigns(self):
        self.assertEqual(self.register(self.volunteer, "volunteer", "Volunteer").status_code, 201)

        response = self.volunteer.post(
            "/api/charity-campaigns",
            json=self.campaign_payload(),
        )

        self.assertEqual(response.status_code, 403)

    def test_charity_campaign_page_has_a_distinct_submission_form_and_section(self):
        response = self.member.get("/charity-campaigns")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('id="charity-campaign-section"', html)
        self.assertIn('id="charity-campaign-form"', html)
        self.assertEqual(html.count('id="charity-campaign-form"'), 1)

    def test_campaign_input_validation_rejects_invalid_category_and_goal(self):
        self.assertEqual(self.register(self.organization, "organization", "Organization").status_code, 201)

        invalid_category = self.organization.post(
            "/api/charity-campaigns",
            json=self.campaign_payload(category="unlisted"),
        )
        invalid_goal = self.organization.post(
            "/api/charity-campaigns",
            json=self.campaign_payload(requiredAmount=100.5),
        )

        self.assertEqual(invalid_category.status_code, 400)
        self.assertEqual(invalid_goal.status_code, 400)

    def test_existing_users_table_is_migrated_without_losing_accounts(self):
        database_path = os.path.join(self.temp_dir, "legacy.db")
        legacy_db = sqlite3.connect(database_path)
        try:
            db = legacy_db
            db.execute(
                "CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, full_name TEXT NOT NULL, "
                "phone TEXT NOT NULL UNIQUE, email TEXT NOT NULL UNIQUE COLLATE NOCASE, "
                "account_type TEXT NOT NULL DEFAULT 'Community member', password_hash TEXT NOT NULL, "
                "password_salt TEXT NOT NULL, created_at TEXT NOT NULL)"
            )
            db.execute(
                "INSERT INTO users(full_name,phone,email,account_type,password_hash,password_salt,created_at) "
                "VALUES(?,?,?,?,?,?,?)",
                ("Existing Organization", "01700000001", "existing@example.com", "Organization", "hash", "salt", "2026-01-01"),
            )
            legacy_db.commit()
        finally:
            legacy_db.close()

        legacy_app = create_app(
            {
                "TESTING": True,
                "DATABASE": database_path,
                "SECRET_KEY": "test-secret-key",
            }
        )
        with legacy_app.app_context():
            with database() as db:
                user = db.execute(
                    "SELECT full_name, account_type, profile_description FROM users WHERE id = 1"
                ).fetchone()

        self.assertEqual(user["full_name"], "Existing Organization")
        self.assertEqual(user["account_type"], "Organization")
        self.assertEqual(user["profile_description"], "")


if __name__ == "__main__":
    unittest.main()
