"""Tests for private post-owner messaging and organizer notifications."""

import os
import shutil
import sqlite3
import tempfile
import unittest

from hands_together import create_app
from hands_together.models import database


class PrivateMessagingTests(unittest.TestCase):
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

    def register_admin(self, client):
        return client.post(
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

    def test_private_report_message_reply_and_participant_isolation(self):
        self.assertEqual(self.register(self.owner, "owner").status_code, 201)
        report = self.owner.post(
            "/api/reports",
            json={
                "kind": "lost",
                "title": "Blue umbrella",
                "category": "Other",
                "date": "2026-10-10",
                "location": "Mirpur, Dhaka",
                "description": "Blue umbrella near the library.",
            },
        )
        report_id = report.get_json()["id"]
        self.assertEqual(report.status_code, 201)
        self.assertEqual(self.owner.get("/api/reports").get_json()[0]["contactable"], 0)

        self.assertEqual(self.register(self.other, "finder").status_code, 201)
        public_report = self.other.get("/api/reports").get_json()[0]
        self.assertEqual(public_report["contactable"], 1)
        sent = self.other.post(
            "/api/messages",
            json={"targetType": "report", "targetId": report_id, "body": "I found a similar umbrella."},
        )
        self.assertEqual(sent.status_code, 201)
        message_id = sent.get_json()["id"]
        self.assertEqual(self.owner.get("/api/session").get_json()["unreadMessages"], 1)
        self.assertIn(b"I found a similar umbrella.", self.owner.get("/messages").data)
        self.assertEqual(self.owner.get("/api/session").get_json()["unreadMessages"], 0)

        stranger = self.app.test_client()
        self.assertEqual(self.register(stranger, "stranger").status_code, 201)
        forbidden_reply = stranger.post(
            "/api/messages", json={"replyTo": message_id, "body": "This should not be delivered."}
        )
        self.assertEqual(forbidden_reply.status_code, 404)

        reply = self.owner.post(
            "/api/messages", json={"replyTo": message_id, "body": "Thank you for reaching out."}
        )
        self.assertEqual(reply.status_code, 201)
        self.assertIn(b"Thank you for reaching out.", self.other.get("/messages").data)

    def test_missing_person_reports_cannot_be_privately_messaged(self):
        self.register(self.owner, "guardian")
        report = self.owner.post(
            "/api/reports",
            json={
                "kind": "missing",
                "title": "Missing person",
                "category": "Missing Person",
                "date": "2026-10-10",
                "location": "Mirpur, Dhaka",
                "description": "Private report for review.",
            },
        )
        report_id = report.get_json()["id"]
        with self.app.app_context():
            with database() as db:
                db.execute("UPDATE reports SET status = 'published' WHERE id = ?", (report_id,))

        self.register(self.other, "neighbor")
        public_report = next(
            report for report in self.other.get("/api/reports").get_json() if report["id"] == report_id
        )
        self.assertEqual(public_report["contactable"], 0)
        response = self.other.post(
            "/api/messages",
            json={"targetType": "report", "targetId": report_id, "body": "Can I help?"},
        )
        self.assertEqual(response.status_code, 404)

    def test_self_messages_are_rejected_and_hourly_limit_is_enforced(self):
        self.register(self.owner, "author")
        report = self.owner.post(
            "/api/reports",
            json={
                "kind": "found",
                "title": "Found keys",
                "category": "Keys",
                "date": "2026-10-10",
                "location": "Mirpur, Dhaka",
                "description": "Keys near the library.",
            },
        )
        report_id = report.get_json()["id"]
        self.assertEqual(
            self.owner.post(
                "/api/messages",
                json={"targetType": "report", "targetId": report_id, "body": "Hello"},
            ).status_code,
            400,
        )

        self.register(self.other, "visitor")
        for index in range(20):
            response = self.other.post(
                "/api/messages",
                json={
                    "targetType": "report",
                    "targetId": report_id,
                    "body": f"Message {index}",
                },
            )
            self.assertEqual(response.status_code, 201)
        limited = self.other.post(
            "/api/messages",
            json={"targetType": "report", "targetId": report_id, "body": "One too many"},
        )
        self.assertEqual(limited.status_code, 429)

    def test_support_offer_notifies_requester_and_activity_signup_shares_contact_by_consent(self):
        self.register(self.owner, "organizer")
        request = self.owner.post(
            "/api/donation-requests",
            json={
                "title": "Food parcel support",
                "location": "Mirpur, Dhaka",
                "requestType": "money",
                "targetAmount": 1000,
                "materialsNeeded": "",
                "description": "Help provide food parcels.",
            },
        )
        request_id = request.get_json()["id"]
        admin = self.app.test_client()
        self.register_admin(admin)
        admin.post(f"/api/admin/donation-requests/{request_id}", json={"status": "published"})

        self.register(self.other, "donor")
        self.assertEqual(self.other.get("/api/donation-requests").get_json()[0]["contactable"], 1)
        offer = self.other.post(
            "/api/donations",
            json={"requestId": request_id, "amount": 100, "method": "bKash"},
        )
        self.assertEqual(offer.status_code, 201)
        self.assertIn(b"BDT 100", self.owner.get("/messages").data)

        self.owner.post("/api/logout")
        self.register(self.owner, "activity-host")
        activity = self.owner.post(
            "/api/volunteer-activities",
            json={
                "title": "Park clean-up",
                "org": "Green Neighbours",
                "category": "Environment",
                "location": "Mirpur, Dhaka",
                "date": "2026-12-10",
                "time": "9:00 AM",
                "slots": 4,
                "text": "Clean the local park.",
            },
        )
        activity_id = activity.get_json()["id"]
        admin.post(f"/api/admin/volunteer-activities/{activity_id}", json={"status": "published"})
        owner_activity = self.owner.get("/api/volunteer-activities").get_json()[0]
        self.assertEqual(owner_activity["messaging_available"], 1)
        self.assertEqual(owner_activity["is_owner"], 1)
        self.assertEqual(owner_activity["contactable"], 0)
        other_activity = self.other.get("/api/volunteer-activities").get_json()[0]
        self.assertEqual(other_activity["contactable"], 1)
        self.assertNotIn("user_id", other_activity)

        volunteer = self.app.test_client()
        self.register(volunteer, "volunteer", "Volunteer")
        signup = volunteer.post(
            "/api/volunteer-signups",
            json={
                "activity": "Park clean-up",
                "activityId": activity_id,
                "name": "Volunteer User",
                "contact": "volunteer@example.com",
                "note": "I can bring gloves.",
            },
        )
        self.assertEqual(signup.status_code, 201)
        owner_messages = self.owner.get("/messages").data
        self.assertIn(b"volunteer@example.com", owner_messages)
        self.assertIn(b"I can bring gloves.", owner_messages)

    def test_material_help_request_accepts_offers_and_notifies_requester_privately(self):
        self.register(self.owner, "requester")
        request = self.owner.post(
            "/api/donation-requests",
            json={
                "title": "Wheelchair for a neighbor",
                "location": "Mirpur, Dhaka",
                "category": "wheelchairs",
                "requestType": "materials",
                "materialsNeeded": "One folding wheelchair",
                "description": "A neighbor needs a safe, working wheelchair.",
            },
        )
        self.assertEqual(request.status_code, 201)
        request_id = request.get_json()["id"]

        admin = self.app.test_client()
        self.assertEqual(self.register_admin(admin).status_code, 201)
        self.assertEqual(
            admin.post(
                f"/api/admin/donation-requests/{request_id}",
                json={"status": "published"},
            ).status_code,
            200,
        )

        self.register(self.other, "helper")
        listing = self.other.get("/api/donation-requests").get_json()[0]
        self.assertEqual(listing["category"], "wheelchairs")
        self.assertEqual(listing["contactable"], 1)

        wrong_type = self.other.post(
            "/api/donations",
            json={"requestId": request_id, "amount": 500, "method": "bKash"},
        )
        self.assertEqual(wrong_type.status_code, 400)
        offer = self.other.post(
            "/api/donations",
            json={
                "requestId": request_id,
                "donationType": "materials",
                "materialDescription": "I can offer a folding wheelchair.",
                "method": "Contact requester through admin",
            },
        )
        self.assertEqual(offer.status_code, 201)
        self.assertIn(b"I can offer a folding wheelchair.", self.owner.get("/messages").data)

    def test_existing_database_migrates_activity_owner_and_message_tables(self):
        migration_path = os.path.join(self.temp_dir, "legacy.db")
        connection = sqlite3.connect(migration_path)
        connection.execute(
            "CREATE TABLE volunteer_activities (id INTEGER PRIMARY KEY, title TEXT NOT NULL)"
        )
        connection.commit()
        connection.close()

        migrated_app = create_app(
            {
                "TESTING": True,
                "DATABASE": migration_path,
                "SECRET_KEY": "migration-test-secret",
            }
        )
        with migrated_app.app_context():
            with database() as db:
                activity_columns = {
                    row["name"] for row in db.execute("PRAGMA table_info(volunteer_activities)")
                }
                message_table = db.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'messages'"
                ).fetchone()
        self.assertIn("user_id", activity_columns)
        self.assertIsNotNone(message_table)


if __name__ == "__main__":
    unittest.main()
