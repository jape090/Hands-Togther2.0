"""Tests for reviewed medical campaigns and simulated contributions."""

import base64
from concurrent.futures import ThreadPoolExecutor
import os
import shutil
import tempfile
import unittest

from hands_together import create_app
from hands_together.models import database


class MedicalFundraisingTests(unittest.TestCase):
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
        self.owner = self.app.test_client()
        self.donor = self.app.test_client()
        self.other_donor = self.app.test_client()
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

    def campaign_payload(self, **overrides):
        data = {
            "patientName": "Ada Example",
            "treatmentInfo": "Treatment for a heart condition",
            "hospitalInfo": "City Community Hospital",
            "requiredAmount": 1000,
            "description": "Support is needed for treatment and recovery.",
            "medicalDocument": "",
            "supportingImage": "",
            "publicConsent": True,
        }
        data.update(overrides)
        return data

    def submit_campaign(self, client=None, **overrides):
        return (client or self.owner).post(
            "/api/medical-campaigns", json=self.campaign_payload(**overrides)
        )

    def publish_campaign(self, campaign_id):
        self.register_admin()
        return self.admin.post(
            f"/api/admin/medical-campaigns/{campaign_id}",
            json={"status": "published"},
        )

    @staticmethod
    def data_url(mime_type, content):
        encoded = base64.b64encode(content).decode("ascii")
        return f"data:{mime_type};base64,{encoded}"

    def test_campaign_requires_consent_and_is_private_until_approved(self):
        self.assertEqual(self.owner.get("/medical-fundraising").status_code, 200)
        self.assertEqual(self.owner.post("/api/medical-campaigns", json={}).status_code, 401)
        self.assertEqual(self.register(self.owner, "owner").status_code, 201)

        no_consent = self.submit_campaign(publicConsent=False)
        self.assertEqual(no_consent.status_code, 400)
        invalid_document = self.submit_campaign(
            medicalDocument=self.data_url("application/pdf", b"<html>not a PDF</html>")
        )
        self.assertEqual(invalid_document.status_code, 400)
        oversized_document = self.submit_campaign(
            medicalDocument=self.data_url("application/pdf", b"%PDF-" + b"x" * 3_000_000)
        )
        self.assertEqual(oversized_document.status_code, 400)

        document = self.data_url("application/pdf", b"%PDF-1.4\nmedical summary")
        image = self.data_url("image/png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 8)
        submitted = self.submit_campaign(
            medicalDocument=document,
            supportingImage=image,
        )
        self.assertEqual(submitted.status_code, 201)
        campaign_id = submitted.get_json()["id"]
        self.assertEqual(self.owner.get("/api/medical-campaigns").get_json(), [])
        self.assertEqual(self.owner.get("/api/admin/medical-campaigns").status_code, 403)

        self.assertEqual(self.register_admin().status_code, 201)
        pending = self.admin.get("/api/admin/medical-campaigns").get_json()
        self.assertEqual(pending[0]["patient_name"], "Ada Example")
        self.assertEqual(pending[0]["medical_document"], document)
        self.assertEqual(pending[0]["supporting_image"], image)

        review = self.admin.post(
            f"/api/admin/medical-campaigns/{campaign_id}",
            json={"status": "published"},
        )
        self.assertEqual(review.status_code, 200)
        public = self.owner.get("/api/medical-campaigns").get_json()[0]
        self.assertEqual(public["patient_display_name"], "Ada")
        self.assertNotIn("patient_name", public)
        self.assertNotIn("member_email", public)
        self.assertEqual(public["medical_document"], document)
        self.assertEqual(public["supporting_image"], image)
        self.assertEqual(public["is_owner"], 1)
        self.assertEqual(self.admin.get("/api/admin/medical-campaigns").get_json(), [])

    def test_simulated_contributions_are_authorized_and_capped_at_goal(self):
        self.assertEqual(self.register(self.owner, "owner").status_code, 201)
        submitted = self.submit_campaign()
        campaign_id = submitted.get_json()["id"]
        self.publish_campaign(campaign_id)

        anonymous = self.app.test_client()
        self.assertEqual(
            anonymous.post(
                f"/api/medical-campaigns/{campaign_id}/contributions",
                json={"amount": 100},
            ).status_code,
            401,
        )
        self.assertEqual(
            self.owner.post(
                f"/api/medical-campaigns/{campaign_id}/contributions",
                json={"amount": 100},
            ).status_code,
            403,
        )
        self.assertEqual(self.register(self.donor, "donor").status_code, 201)
        self.assertEqual(
            self.donor.post(
                f"/api/medical-campaigns/{campaign_id}/contributions",
                json={"amount": 10.5},
            ).status_code,
            400,
        )
        recorded = self.donor.post(
            f"/api/medical-campaigns/{campaign_id}/contributions",
            json={"amount": 900},
        )
        self.assertEqual(recorded.status_code, 201)
        self.assertIn("No payment was made", recorded.get_json()["message"])

        self.assertEqual(self.register(self.other_donor, "otherdonor").status_code, 201)
        over_goal = self.other_donor.post(
            f"/api/medical-campaigns/{campaign_id}/contributions",
            json={"amount": 101},
        )
        self.assertEqual(over_goal.status_code, 409)
        final_amount = self.other_donor.post(
            f"/api/medical-campaigns/{campaign_id}/contributions",
            json={"amount": 100},
        )
        self.assertEqual(final_amount.status_code, 201)
        self.assertEqual(
            self.other_donor.post(
                f"/api/medical-campaigns/{campaign_id}/contributions",
                json={"amount": 1},
            ).status_code,
            409,
        )

        campaign = self.owner.get("/api/medical-campaigns").get_json()[0]
        self.assertEqual(campaign["raised_amount"], 1000)
        with self.app.app_context():
            with database() as db:
                contributions = db.execute(
                    "SELECT amount,payment_status FROM medical_contributions "
                    "WHERE campaign_id = ? ORDER BY id",
                    (campaign_id,),
                ).fetchall()
        self.assertEqual([(row["amount"], row["payment_status"]) for row in contributions],
                         [(900, "simulated"), (100, "simulated")])

    def test_concurrent_contributions_cannot_exceed_campaign_goal(self):
        self.assertEqual(self.register(self.owner, "owner").status_code, 201)
        campaign_id = self.submit_campaign().get_json()["id"]
        self.publish_campaign(campaign_id)
        self.assertEqual(self.register(self.donor, "donor").status_code, 201)
        self.assertEqual(self.register(self.other_donor, "otherdonor").status_code, 201)
        self.assertEqual(
            self.donor.post(
                f"/api/medical-campaigns/{campaign_id}/contributions",
                json={"amount": 900},
            ).status_code,
            201,
        )

        def contribute(client):
            return client.post(
                f"/api/medical-campaigns/{campaign_id}/contributions",
                json={"amount": 100},
            ).status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = list(executor.map(contribute, [self.donor, self.other_donor]))

        self.assertCountEqual(statuses, [201, 409])
        self.assertEqual(
            self.owner.get("/api/medical-campaigns").get_json()[0]["raised_amount"],
            1000,
        )

    def test_rejected_campaign_never_appears_publicly(self):
        self.assertEqual(self.register(self.owner, "owner").status_code, 201)
        campaign_id = self.submit_campaign().get_json()["id"]
        self.assertEqual(self.register_admin().status_code, 201)
        rejected = self.admin.post(
            f"/api/admin/medical-campaigns/{campaign_id}",
            json={"status": "rejected"},
        )
        self.assertEqual(rejected.status_code, 200)
        self.assertEqual(self.owner.get("/api/medical-campaigns").get_json(), [])
        self.assertEqual(
            self.admin.post(
                f"/api/admin/medical-campaigns/{campaign_id}",
                json={"status": "published"},
            ).status_code,
            404,
        )
