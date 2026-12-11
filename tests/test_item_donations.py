"""Tests for reviewed item donation listings and private donor contact."""

import os
import shutil
import sqlite3
import tempfile
import unittest

from hands_together import create_app
from hands_together.models import database


class ItemDonationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.database_path = os.path.join(self.temp_dir, "test.db")
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE": self.database_path,
                "SECRET_KEY": "test-secret-key",
                "ADMIN_REGISTRATION_PASS": "test-admin-phrase",
            }
        )
        self.owner = self.app.test_client()
        self.other = self.app.test_client()
        self.admin = self.app.test_client()
        self.user_counter = 0

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def register(self, client, prefix, account_type="Community member"):
        self.user_counter += 1
        return client.post(
            "/api/signup",
            json={
                "name": f"{prefix} User",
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

    def submit_item(self, client, **overrides):
        data = {
            "title": "Children's story books",
            "category": "books",
            "condition": "Good condition",
            "quantity": 4,
            "location": "Mirpur, Dhaka",
            "description": "A set of children's books for a local family.",
        }
        data.update(overrides)
        return client.post("/api/item-donations", json=data)

    def test_review_contact_and_mark_as_given_flow(self):
        self.assertEqual(self.owner.post("/api/item-donations", json={}).status_code, 401)
        self.assertEqual(self.register(self.owner, "owner").status_code, 201)
        invalid = self.submit_item(self.owner, category="cash")
        self.assertEqual(invalid.status_code, 400)
        fractional_quantity = self.submit_item(self.owner, quantity=2.5)
        self.assertEqual(fractional_quantity.status_code, 400)

        submitted = self.submit_item(self.owner)
        self.assertEqual(submitted.status_code, 201)
        item_id = submitted.get_json()["id"]
        self.assertEqual(self.owner.get("/api/item-donations").get_json(), [])

        self.assertEqual(self.register_admin().status_code, 201)
        review = self.admin.post(
            f"/api/admin/item-donations/{item_id}", json={"status": "published"}
        )
        self.assertEqual(review.status_code, 200)

        owner_listing = self.owner.get("/api/item-donations").get_json()[0]
        self.assertEqual(owner_listing["is_owner"], 1)
        self.assertEqual(owner_listing["contactable"], 0)
        self.assertNotIn("user_id", owner_listing)

        self.assertEqual(self.register(self.other, "interested").status_code, 201)
        public_listing = self.other.get("/api/item-donations").get_json()[0]
        self.assertEqual(public_listing["contactable"], 1)
        self.assertNotIn("user_id", public_listing)
        message = self.other.post(
            "/api/messages",
            json={
                "targetType": "item-donation",
                "targetId": item_id,
                "body": "Are these books still available?",
            },
        )
        self.assertEqual(message.status_code, 201)
        self.assertIn(b"Are these books still available?", self.owner.get("/messages").data)

        self.assertEqual(
            self.other.post(f"/api/item-donations/{item_id}/claim").status_code, 409
        )
        claim = self.owner.post(f"/api/item-donations/{item_id}/claim")
        self.assertEqual(claim.status_code, 200)
        self.assertEqual(self.owner.get("/api/item-donations").get_json(), [])
        contributions = self.owner.get("/api/contributions").get_json()
        self.assertEqual(contributions["items"][0]["title"], "Children's story books")
        self.assertEqual(contributions["items"][0]["quantity"], 4)

    def test_reported_item_can_be_removed_by_admin(self):
        self.register(self.owner, "owner")
        item_id = self.submit_item(self.owner).get_json()["id"]
        self.register_admin()
        self.admin.post(f"/api/admin/item-donations/{item_id}", json={"status": "published"})
        self.register(self.other, "reporter")
        report = self.other.post(
            "/api/content-flags",
            json={
                "targetType": "item-donation",
                "targetId": item_id,
                "reason": "safety",
                "details": "Please review this listing.",
            },
        )
        self.assertEqual(report.status_code, 201)
        flag_id = report.get_json()["id"]
        self.assertIn(b"Children&#39;s story books", self.admin.get("/admin").data)
        removed = self.admin.post(
            f"/api/admin/content-flags/{flag_id}", json={"action": "remove"}
        )
        self.assertEqual(removed.status_code, 200)
        self.assertEqual(self.other.get("/api/item-donations").get_json(), [])

    def test_legacy_message_and_report_tables_keep_rows_and_accept_item_targets(self):
        legacy_path = os.path.join(self.temp_dir, "legacy.db")
        connection = sqlite3.connect(legacy_path)
        connection.executescript(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                phone TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                account_type TEXT NOT NULL DEFAULT 'Community member',
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            INSERT INTO users VALUES
                (1, 'Sender', '01700000001', 'sender@example.com', 'Community member', 'hash', 'salt', '2026-01-01'),
                (2, 'Recipient', '01700000002', 'recipient@example.com', 'Community member', 'hash', 'salt', '2026-01-01');
            CREATE TABLE messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_id INTEGER NOT NULL REFERENCES users(id),
                recipient_id INTEGER NOT NULL REFERENCES users(id),
                target_type TEXT NOT NULL CHECK(target_type IN ('report','donation-request','volunteer-activity')),
                target_id INTEGER NOT NULL,
                target_title TEXT NOT NULL,
                body TEXT NOT NULL CHECK(length(body) BETWEEN 1 AND 2000),
                created_at TEXT NOT NULL,
                read_at TEXT,
                CHECK(sender_id != recipient_id)
            );
            INSERT INTO messages VALUES (1, 1, 2, 'report', 8, 'Old post', 'Old message', '2026-01-01', NULL);
            CREATE TABLE community_flags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                target_type TEXT NOT NULL CHECK(target_type IN ('donation-request','volunteer-activity')),
                target_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                details TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','resolved','dismissed')),
                created_at TEXT NOT NULL,
                reviewed_at TEXT,
                reviewed_by INTEGER REFERENCES users(id),
                UNIQUE(user_id, target_type, target_id)
            );
            INSERT INTO community_flags VALUES (1, 2, 'donation-request', 7, 'safety', '', 'pending', '2026-01-01', NULL, NULL);
            """
        )
        connection.commit()
        connection.close()

        migrated_app = create_app(
            {
                "TESTING": True,
                "DATABASE": legacy_path,
                "SECRET_KEY": "legacy-test-secret",
            }
        )
        with migrated_app.app_context():
            with database() as db:
                old_message = db.execute("SELECT body FROM messages WHERE id = 1").fetchone()
                old_flag = db.execute("SELECT reason FROM community_flags WHERE id = 1").fetchone()
                db.execute(
                    "INSERT INTO messages(sender_id,recipient_id,target_type,target_id,target_title,body,created_at) "
                    "VALUES(1,2,'item-donation',3,'Books','Question','2026-01-02')"
                )
                db.execute(
                    "INSERT INTO community_flags(user_id,target_type,target_id,reason,created_at) "
                    "VALUES(2,'item-donation',3,'safety','2026-01-02')"
                )
        self.assertEqual(old_message["body"], "Old message")
        self.assertEqual(old_flag["reason"], "safety")


if __name__ == "__main__":
    unittest.main()
