"""Page and JSON API routes for Hands Together."""

import base64
import binascii
import hashlib
import hmac
import math
import re
import secrets
import sqlite3
from datetime import date, datetime, timedelta

from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, request, session, url_for

from .models import database

web = Blueprint("web", __name__)
MESSAGE_HOURLY_LIMIT = 20
ITEM_DONATION_CATEGORIES = {
    "clothing", "books", "furniture", "mobile_phones", "computers", "food",
    "wheelchairs", "medical_equipment", "educational_materials", "other",
}
HELP_REQUEST_CATEGORIES = {
    "wheelchairs", "clothing", "books", "food", "educational_materials",
    "medical_equipment", "other",
}
CHARITY_CAMPAIGN_CATEGORIES = {
    "food_distribution", "education_support", "disaster_relief",
    "community_development", "environmental_activities", "support_people_in_need",
}
MEDICAL_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MEDICAL_DOCUMENT_TYPES = MEDICAL_IMAGE_TYPES | {"application/pdf"}
MAX_MEDICAL_UPLOAD_BYTES = 3_000_000
MAX_MEDICAL_REQUEST_BYTES = 8_100_000


def now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def json_error(message, status=400):
    return jsonify({"error": message}), status


def valid_medical_upload(data_url, allowed_types):
    if not data_url:
        return True
    if not data_url.startswith("data:") or len(data_url) > MAX_MEDICAL_UPLOAD_BYTES * 4 // 3 + 256:
        return False
    header, separator, encoded = data_url.partition(",")
    if not separator or not header.endswith(";base64"):
        return False
    mime_type = header[5:-7]
    if mime_type not in allowed_types:
        return False
    try:
        content = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        return False
    if not content or len(content) > MAX_MEDICAL_UPLOAD_BYTES:
        return False
    if mime_type == "application/pdf":
        return content.startswith(b"%PDF-")
    if mime_type == "image/jpeg":
        return content.startswith(b"\xff\xd8\xff")
    if mime_type == "image/png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    return len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"


MATCH_STOP_WORDS = {
    "and", "are", "for", "from", "found", "have", "near", "the", "this",
    "was", "with", "you", "lost", "item", "items", "phone", "mobile",
    "wallet", "bag", "keys", "key", "pet", "cat", "dog", "dhaka",
}


def report_match_terms(report):
    category_terms = set(re.findall(r"[^\W_]+", report["category"].lower()))
    location_terms = set(re.findall(r"[^\W_]+", report["location"].lower()))
    terms = set(re.findall(r"[^\W_]+", f'{report["title"]} {report["description"]}'.lower()))
    return {
        term for term in terms
        if len(term) > 2
        and term not in MATCH_STOP_WORDS
        and term not in category_terms
        and term not in location_terms
    }


def reports_share_area(left_location, right_location):
    left_parts = [
        set(re.findall(r"[^\W_]+", part.lower()))
        for part in left_location.split(",")
        if part.strip()
    ]
    right_parts = [
        set(re.findall(r"[^\W_]+", part.lower()))
        for part in right_location.split(",")
        if part.strip()
    ]
    if not left_parts or not right_parts:
        return False
    if len(left_parts) > 1 and len(right_parts) > 1 and not left_parts[-1].intersection(right_parts[-1]):
        return False

    left_area = left_location.split(",", 1)[0].strip().lower()
    right_area = right_location.split(",", 1)[0].strip().lower()
    if re.sub(r"[^\w]+", "", left_area) == re.sub(r"[^\w]+", "", right_area):
        return True
    shared_area_terms = left_parts[0].intersection(right_parts[0])
    return any(not term.isdigit() and term not in {"road", "rd", "sector", "block"} for term in shared_area_terms)


def match_reports(lost_report, found_report):
    def normalize_category(value):
        return re.sub(r"[^\w]+", "", value.lower())

    if normalize_category(lost_report["category"]) != normalize_category(found_report["category"]):
        return None
    if not reports_share_area(lost_report["location"], found_report["location"]):
        return None
    try:
        days_apart = abs(
            (date.fromisoformat(lost_report["report_date"]) - date.fromisoformat(found_report["report_date"])).days
        )
    except ValueError:
        return None
    if days_apart > 14:
        return None

    shared_terms = report_match_terms(lost_report).intersection(report_match_terms(found_report))
    if not shared_terms:
        return None
    return {
        "lost_id": lost_report["id"],
        "found_id": found_report["id"],
        "days_apart": days_apart,
        "shared_terms": sorted(shared_terms),
    }


def admin_api_guard():
    if session.get("account_type") != "Admin":
        return json_error("Administrator access is required.", 403)
    return None


def community_member_guard(action):
    """Require the account type used for public reports and donations."""
    if not session.get("user_id"):
        return json_error(f"Create or sign in with a Community Member account to {action}.", 401)
    if session.get("account_type") != "Community member":
        return json_error(f"A Community Member account is required to {action}.", 403)
    return None


def charity_campaign_guard():
    if not session.get("user_id"):
        return json_error("Sign in with a Community Member or Organization account to manage charity campaigns.", 401)
    if session.get("account_type") not in {"Community member", "Organization"}:
        return json_error("A Community Member or Organization account is required to manage charity campaigns.", 403)
    return None


def charity_support_guard():
    if not session.get("user_id"):
        return json_error("Sign in with a Community Member or Organization account to support campaigns.", 401)
    if session.get("account_type") not in {"Community member", "Organization"}:
        return json_error("A Community Member or Organization account is required to support campaigns.", 403)
    return None


def message_rate_limit_reached(db, sender_id):
    cutoff = (datetime.now().astimezone() - timedelta(hours=1)).isoformat(timespec="seconds")
    count = db.execute(
        "SELECT COUNT(*) FROM messages WHERE sender_id = ? AND created_at >= ?",
        (sender_id, cutoff),
    ).fetchone()[0]
    return count >= MESSAGE_HOURLY_LIMIT


@web.get("/")
@web.get("/home")
@web.get("/index.html")
def home():
    return render_template("index.html")


@web.get("/signup")
@web.get("/signup.html")
def signup_page():
    return render_template(
        "signup.html",
        admin_registration_enabled=bool(current_app.config["ADMIN_REGISTRATION_PASS"]),
    )


@web.get("/login")
@web.get("/login.html")
def login_page():
    return render_template("login.html")


@web.get("/found")
@web.get("/found.html")
def found_page():
    return render_template("found.html")


@web.get("/missing-person")
def missing_person_page():
    return render_template("missing_person.html")


@web.get("/volunteer")
@web.get("/volunteer.html")
def volunteer_page():
    return render_template("volunteer.html")


@web.get("/donate")
def donate_page():
    return render_template("donate.html")


@web.get("/medical-fundraising")
def medical_fundraising_page():
    return render_template("medical_fundraising.html")


@web.get("/charity-campaigns")
def charity_campaigns_page():
    return render_template("charity_campaigns.html")


@web.get("/item-donations")
def item_donations_page():
    return render_template("item_donations.html")


@web.get("/requests")
def donation_requests_page():
    return render_template("donation_requests.html")


@web.get("/contributions")
def contributions_page():
    return render_template("contributions.html")


@web.get("/complaint")
def complaint_page():
    return render_template("complaint.html")


@web.get("/admin")
def admin_dashboard():
    if not session.get("user_id"):
        return redirect(url_for("web.login_page"))
    if session.get("account_type") != "Admin":
        abort(403)
    with database() as db:
        counts = {
            "reports": db.execute("SELECT COUNT(*) FROM reports WHERE status = 'pending_review'").fetchone()[0],
            "lost_found": db.execute("SELECT COUNT(*) FROM reports WHERE kind IN ('lost', 'found')").fetchone()[0],
            "donations": db.execute("SELECT COUNT(*) FROM donations WHERE status = 'pending'").fetchone()[0],
            "complaints": db.execute("SELECT COUNT(*) FROM complaints WHERE status = 'open'").fetchone()[0],
            "volunteers": db.execute("SELECT COUNT(*) FROM users WHERE account_type = 'Volunteer'").fetchone()[0],
            "requests": db.execute("SELECT COUNT(*) FROM donation_requests WHERE status = 'pending'").fetchone()[0],
            "item_donations": db.execute(
                "SELECT COUNT(*) FROM item_donations WHERE status = 'pending'"
            ).fetchone()[0],
            "flags": db.execute("SELECT COUNT(*) FROM community_flags WHERE status = 'pending'").fetchone()[0],
            "volunteer_activities": db.execute(
                "SELECT COUNT(*) FROM volunteer_activities WHERE status = 'pending'"
            ).fetchone()[0],
        }
        missing_reports = db.execute(
            "SELECT reports.*, users.full_name AS member_name, users.email AS member_email, users.phone AS member_phone "
            "FROM reports LEFT JOIN users ON users.id = reports.user_id "
            "WHERE reports.kind = 'missing' ORDER BY reports.id DESC LIMIT 100"
        ).fetchall()
        lost_found_reports = db.execute(
            "SELECT reports.*, users.full_name AS member_name, users.email AS member_email, users.phone AS member_phone "
            "FROM reports LEFT JOIN users ON users.id = reports.user_id "
            "WHERE reports.kind IN ('lost', 'found') ORDER BY reports.id DESC LIMIT 100"
        ).fetchall()
        donations = db.execute(
            "SELECT donations.*, users.full_name AS member_name, users.email AS member_email, users.phone AS member_phone "
            "FROM donations LEFT JOIN users ON users.id = donations.user_id "
            "WHERE donations.status = 'pending' ORDER BY donations.id DESC LIMIT 20"
        ).fetchall()
        complaints = db.execute("SELECT * FROM complaints WHERE status = 'open' ORDER BY id DESC LIMIT 20").fetchall()
        donation_requests = db.execute(
            "SELECT donation_requests.*, users.full_name AS member_name, users.email AS member_email "
            "FROM donation_requests JOIN users ON users.id = donation_requests.user_id "
            "WHERE donation_requests.status = 'pending' ORDER BY donation_requests.id DESC LIMIT 20"
        ).fetchall()
        volunteer_activities = db.execute(
            "SELECT * FROM volunteer_activities WHERE status = 'pending' ORDER BY id DESC LIMIT 50"
        ).fetchall()
        item_donations = db.execute(
            "SELECT item_donations.*, users.full_name AS donor_name FROM item_donations "
            "JOIN users ON users.id = item_donations.user_id "
            "WHERE item_donations.status = 'pending' ORDER BY item_donations.id DESC LIMIT 50"
        ).fetchall()
        community_flags = db.execute(
            "SELECT community_flags.*, users.full_name AS reporter_name, "
            "COALESCE(donation_requests.title, volunteer_activities.title, item_donations.title) AS target_title, "
            "COALESCE(donation_requests.location, volunteer_activities.location, item_donations.location) AS target_location "
            "FROM community_flags JOIN users ON users.id = community_flags.user_id "
            "LEFT JOIN donation_requests ON community_flags.target_type = 'donation-request' "
            "AND donation_requests.id = community_flags.target_id "
            "LEFT JOIN volunteer_activities ON community_flags.target_type = 'volunteer-activity' "
            "AND volunteer_activities.id = community_flags.target_id "
            "LEFT JOIN item_donations ON community_flags.target_type = 'item-donation' "
            "AND item_donations.id = community_flags.target_id "
            "WHERE community_flags.status = 'pending' ORDER BY community_flags.id DESC LIMIT 50"
        ).fetchall()
    return render_template(
        "admin_dashboard.html", counts=counts, missing_reports=missing_reports, lost_found_reports=lost_found_reports, donations=donations,
        complaints=complaints, donation_requests=donation_requests, volunteer_activities=volunteer_activities,
        item_donations=item_donations, community_flags=community_flags
    )


@web.get("/admin/campaigns")
def admin_campaigns():
    if not session.get("user_id"):
        return redirect(url_for("web.login_page"))
    if session.get("account_type") != "Admin":
        abort(403)
    with database() as db:
        medical_campaigns = db.execute(
            "SELECT medical_campaigns.*, users.full_name AS member_name "
            "FROM medical_campaigns JOIN users ON users.id = medical_campaigns.user_id "
            "WHERE medical_campaigns.status = 'pending' ORDER BY medical_campaigns.id DESC LIMIT 50"
        ).fetchall()
        charity_campaigns = db.execute(
            "SELECT charity_campaigns.*, users.full_name AS member_name, users.account_type "
            "FROM charity_campaigns JOIN users ON users.id = charity_campaigns.user_id "
            "WHERE charity_campaigns.status = 'pending' ORDER BY charity_campaigns.id DESC LIMIT 50"
        ).fetchall()
    return render_template(
        "admin_campaigns.html",
        medical_campaigns=medical_campaigns,
        charity_campaigns=charity_campaigns,
    )


@web.get("/organizations/<int:organization_id>")
def public_organization_profile(organization_id):
    with database() as db:
        organization = db.execute(
            "SELECT id, full_name, profile_description, created_at FROM users "
            "WHERE id = ? AND account_type = 'Organization'",
            (organization_id,),
        ).fetchone()
        if not organization:
            abort(404)
        campaigns = db.execute(
            "SELECT id, title, category, required_amount, raised_amount, created_at "
            "FROM charity_campaigns WHERE user_id = ? AND status = 'published' "
            "ORDER BY created_at DESC, id DESC",
            (organization_id,),
        ).fetchall()
        activities = db.execute(
            "SELECT title, category, location, activity_date, description "
            "FROM volunteer_activities WHERE user_id = ? AND status = 'published' "
            "ORDER BY activity_date ASC, id DESC",
            (organization_id,),
        ).fetchall()
    return render_template(
        "organization_profile.html",
        organization=organization,
        campaigns=campaigns,
        activities=activities,
    )


@web.get("/account")
def member_account():
    """Show a member or organization their profile and submitted activity."""
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("web.login_page"))
    account_type = session.get("account_type")
    if account_type not in {"Community member", "Organization"}:
        abort(403)
    with database() as db:
        member = db.execute(
            "SELECT full_name, email, phone, profile_description, created_at "
            "FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        campaigns = db.execute(
            "SELECT id, title, category, required_amount, raised_amount, status, created_at "
            "FROM charity_campaigns WHERE user_id = ? ORDER BY id DESC",
            (user_id,),
        ).fetchall()
        donations = []
        donation_requests = []
        if account_type == "Community member":
            donations = db.execute(
                "SELECT donations.id, donations.request_id, donations.amount, donations.method, "
                "donations.donation_type, donations.material_description, donations.status, donations.created_at, "
                "donation_requests.title AS request_title FROM donations "
                "LEFT JOIN donation_requests ON donation_requests.id = donations.request_id "
                "WHERE donations.user_id = ? ORDER BY donations.id DESC",
                (user_id,),
            ).fetchall()
            donation_requests = db.execute(
                "SELECT id, title, location, category, request_type, target_amount, materials_needed, status, created_at "
                "FROM donation_requests WHERE user_id = ? ORDER BY id DESC",
                (user_id,),
            ).fetchall()
    return render_template(
        "member_account.html", member=member, account_type=account_type,
        donations=donations, donation_requests=donation_requests, campaigns=campaigns
    )


@web.post("/api/profile")
def update_profile():
    user_id = session.get("user_id")
    if not user_id:
        return json_error("Sign in to update your profile.", 401)
    account_type = session.get("account_type")
    if account_type not in {"Community member", "Organization"}:
        return json_error("A Community Member or Organization account is required to update this profile.", 403)
    data = request.get_json(silent=True) or {}
    name = str(data.get("fullName", "")).strip()
    phone = str(data.get("phone", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    profile_description = str(data.get("profileDescription", "")).strip()
    phone_digits = "".join(character for character in phone if character.isdigit())
    if not name or len(name) > 120:
        return json_error("Enter a name of up to 120 characters.")
    if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", email) or len(email) > 254:
        return json_error("Enter a valid email address.")
    if (
        len(phone) > 30 or not re.fullmatch(r"\+?[0-9(). -]+", phone)
        or not 7 <= len(phone_digits) <= 15
    ):
        return json_error("Enter a valid phone number.")
    if len(profile_description) > 1000:
        return json_error("Keep your profile description to 1,000 characters or fewer.")
    try:
        with database() as db:
            db.execute(
                "UPDATE users SET full_name = ?, phone = ?, email = ?, profile_description = ? WHERE id = ?",
                (name, phone, email, profile_description, user_id),
            )
    except sqlite3.IntegrityError:
        return json_error("That email or phone number is already registered.", 409)
    session["user_name"] = name
    return jsonify({"message": "Your profile was updated.", "name": name})


@web.get("/messages")
def message_inbox():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("web.login_page"))
    with database() as db:
        db.execute(
            "UPDATE messages SET read_at = ? WHERE recipient_id = ? AND read_at IS NULL",
            (now_iso(), user_id),
        )
        messages = db.execute(
            "SELECT messages.*, sender.full_name AS sender_name, recipient.full_name AS recipient_name "
            "FROM messages JOIN users AS sender ON sender.id = messages.sender_id "
            "JOIN users AS recipient ON recipient.id = messages.recipient_id "
            "WHERE messages.sender_id = ? OR messages.recipient_id = ? "
            "ORDER BY messages.id DESC LIMIT 100",
            (user_id, user_id),
        ).fetchall()
    return render_template("messages.html", messages=messages, user_id=user_id)


@web.get("/volunteer/profile")
def volunteer_profile():
    """Show a volunteer's account details and saved activity registrations."""
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("web.login_page"))
    if session.get("account_type") != "Volunteer":
        abort(403)
    with database() as db:
        volunteer = db.execute(
            "SELECT full_name, email, phone, created_at FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        signups = db.execute(
            "SELECT activity, contact, note, created_at FROM volunteer_signups "
            "WHERE user_id = ? ORDER BY id DESC",
            (user_id,),
        ).fetchall()
    return render_template("volunteer_profile.html", volunteer=volunteer, signups=signups)


@web.post("/api/signup")
def signup():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    phone = str(data.get("phone", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    account_type = str(data.get("accountType", "Community member")).strip()
    password = str(data.get("password", ""))
    if not name or not phone or not email or len(password) < 8:
        return json_error("Enter your name, phone, email, and a password with at least 8 characters.")
    if account_type not in {"Community member", "Volunteer", "Organization", "Admin"}:
        account_type = "Community member"
    if account_type == "Admin":
        provided_pass = str(data.get("adminPass", ""))
        expected_pass = str(current_app.config["ADMIN_REGISTRATION_PASS"])
        if not expected_pass:
            return json_error("Administrator registration is disabled until an access phrase is configured.", 403)
        if not hmac.compare_digest(provided_pass, expected_pass):
            return json_error("The administrator access phrase is incorrect.", 403)
    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    try:
        with database() as db:
            db.execute(
                "INSERT INTO users(full_name,phone,email,account_type,password_hash,password_salt,created_at) VALUES(?,?,?,?,?,?,?)",
                (name, phone, email, account_type, password_hash.hex(), salt.hex(), now_iso()),
            )
            user_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    except sqlite3.IntegrityError:
        return json_error("That email or phone number is already registered.", 409)
    session.clear()
    session["user_id"] = user_id
    session["user_name"] = name
    session["account_type"] = account_type
    return jsonify({"message": "Your account was created.", "name": name, "accountType": account_type}), 201


@web.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    identity = str(data.get("identity", "")).strip()
    password = str(data.get("password", ""))
    with database() as db:
        user = db.execute(
            "SELECT * FROM users WHERE email = ? COLLATE NOCASE OR phone = ?", (identity, identity)
        ).fetchone()
    if not user:
        return json_error("Email, phone number, or password is incorrect.", 401)
    candidate = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(user["password_salt"]), 310_000
    ).hex()
    if not hmac.compare_digest(candidate, user["password_hash"]):
        return json_error("Email, phone number, or password is incorrect.", 401)
    session.clear()
    session["user_id"] = user["id"]
    session["user_name"] = user["full_name"]
    session["account_type"] = user["account_type"]
    return jsonify({"message": "You are signed in.", "name": user["full_name"], "accountType": user["account_type"]})


@web.post("/api/logout")
def logout():
    session.clear()
    return jsonify({"message": "You are signed out."})


@web.get("/api/session")
def current_session():
    """Return the small amount of session data needed by the site header."""
    if not session.get("user_id"):
        return jsonify({"authenticated": False})
    user_id = session["user_id"]
    with database() as db:
        unread_messages = db.execute(
            "SELECT COUNT(*) FROM messages WHERE recipient_id = ? AND read_at IS NULL",
            (user_id,),
        ).fetchone()[0]
    return jsonify(
        {
            "authenticated": True,
            "name": session.get("user_name", "Member"),
            "accountType": session.get("account_type", "Community member"),
            "unreadMessages": unread_messages,
        }
    )


@web.post("/api/messages")
def create_message():
    user_id = session.get("user_id")
    if not user_id:
        return json_error("Sign in to send a private message.", 401)
    data = request.get_json(silent=True) or {}
    body = str(data.get("body", "")).strip()
    if not body or len(body) > 2000:
        return json_error("Write a message of 1 to 2,000 characters.")

    with database() as db:
        if message_rate_limit_reached(db, user_id):
            return json_error("You have sent the hourly message limit. Please try again later.", 429)

        reply_to = data.get("replyTo")
        if reply_to not in (None, ""):
            try:
                reply_id = int(reply_to)
            except (TypeError, ValueError):
                return json_error("Choose a valid message to reply to.")
            previous = db.execute(
                "SELECT sender_id, recipient_id, target_type, target_id, target_title FROM messages "
                "WHERE id = ? AND (sender_id = ? OR recipient_id = ?)",
                (reply_id, user_id, user_id),
            ).fetchone()
            if not previous:
                return json_error("That message is not available to reply to.", 404)
            recipient_id = (
                previous["sender_id"] if previous["recipient_id"] == user_id else previous["recipient_id"]
            )
            target_type = previous["target_type"]
            target_id = previous["target_id"]
            target_title = previous["target_title"]
        else:
            target_type = str(data.get("targetType", "")).strip()
            try:
                target_id = int(data.get("targetId", 0))
            except (TypeError, ValueError):
                return json_error("Choose a valid post to contact.")
            if target_id <= 0:
                return json_error("Choose a valid post to contact.")
            target_queries = {
                "report": (
                    "SELECT user_id, title FROM reports WHERE id = ? AND kind IN ('lost','found') "
                    "AND status = 'published'"
                ),
                "donation-request": (
                    "SELECT user_id, title FROM donation_requests WHERE id = ? AND status = 'published'"
                ),
                "volunteer-activity": (
                    "SELECT user_id, title FROM volunteer_activities WHERE id = ? AND status = 'published'"
                ),
                "item-donation": (
                    "SELECT user_id, title FROM item_donations WHERE id = ? AND status = 'published'"
                ),
            }
            query = target_queries.get(target_type)
            if not query:
                return json_error("Choose a supported post type.")
            target = db.execute(query, (target_id,)).fetchone()
            if not target:
                return json_error("That post is no longer available.", 404)
            recipient_id = target["user_id"]
            target_title = target["title"]
            if not recipient_id:
                return json_error("This post has no account owner for private messages.", 409)
            if recipient_id == user_id:
                return json_error("You cannot message yourself.")

        if recipient_id == user_id:
            return json_error("You cannot message yourself.")
        cur = db.execute(
            "INSERT INTO messages(sender_id,recipient_id,target_type,target_id,target_title,body,created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (user_id, recipient_id, target_type, target_id, target_title, body, now_iso()),
        )
    return jsonify({"id": cur.lastrowid, "message": "Your private message was sent."}), 201


@web.get("/api/reports")
def list_reports():
    user_id = session.get("user_id")
    with database() as db:
        rows = db.execute(
            "SELECT id,kind,title,category,report_date AS date,location,description AS text,image_data,"
            "contact_email,contact_phone,CASE WHEN kind IN ('lost','found') AND user_id IS NOT NULL "
            "AND user_id != ? AND ? IS NOT NULL THEN 1 ELSE 0 END AS contactable "
            "FROM reports WHERE status='published' ORDER BY id DESC LIMIT 100",
            (user_id, user_id),
        ).fetchall()
    return jsonify([dict(row) for row in rows])


@web.get("/api/report-matches")
def list_report_matches():
    with database() as db:
        rows = db.execute(
            "SELECT id,kind,title,category,report_date,location,description "
            "FROM reports WHERE status='published' AND kind IN ('lost','found') "
            "ORDER BY id DESC LIMIT 100"
        ).fetchall()
    lost_reports = [dict(row) for row in rows if row["kind"] == "lost"]
    found_reports = [dict(row) for row in rows if row["kind"] == "found"]
    matches = []
    for lost_report in lost_reports:
        for found_report in found_reports:
            match = match_reports(lost_report, found_report)
            if match is not None:
                matches.append(match)
    matches.sort(key=lambda match: (len(match["shared_terms"]), -match["days_apart"]), reverse=True)
    return jsonify({"matches": matches[:10]})


@web.post("/api/reports")
def create_report():
    data = request.get_json(silent=True) or {}
    kind = str(data.get("kind", "")).strip().lower()
    title = str(data.get("title", "")).strip()
    category = str(data.get("category", "")).strip()
    location = str(data.get("location", "")).strip()
    description = str(data.get("description", "")).strip()
    report_date = str(data.get("date", "")).strip()
    image_data = str(data.get("imageData", ""))
    contact_email = str(data.get("contactEmail", "")).strip()
    contact_phone = str(data.get("contactPhone", "")).strip()
    if kind not in {"lost", "found", "missing"}:
        return json_error("Choose lost, found, or missing person report type.")
    if kind == "missing":
        contact_email = ""
        contact_phone = ""
    else:
        if contact_email and (
            len(contact_email) > 254
            or not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", contact_email)
        ):
            return json_error("Enter a valid contact email address.")
        phone_digits = "".join(character for character in contact_phone if character.isdigit())
        if contact_phone and (
            len(contact_phone) > 30
            or not re.fullmatch(r"\+?[0-9(). -]+", contact_phone)
            or not 7 <= len(phone_digits) <= 15
        ):
            return json_error("Enter a valid contact phone number.")
    user_id = session.get("user_id")
    if kind == "missing":
        guard = community_member_guard("report a missing person")
        if guard:
            return guard
        user_id = session["user_id"]
    if not all((title, category, location, description, report_date)):
        return json_error("Complete all required report fields.")
    try:
        date.fromisoformat(report_date)
    except ValueError:
        return json_error("Enter a valid report date.")
    if image_data and (not image_data.startswith("data:image/") or len(image_data) > 2_000_000):
        return json_error("Upload a valid image smaller than 1.5 MB.")
    status = "pending_review" if kind == "missing" else "published"
    with database() as db:
        cur = db.execute(
            "INSERT INTO reports(user_id,kind,title,category,report_date,location,description,image_data,contact_email,contact_phone,status,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                user_id, kind, title, category, report_date, location, description, image_data,
                contact_email, contact_phone, status, now_iso(),
            ),
        )
        report_id = cur.lastrowid
    return jsonify({"id": report_id, "status": status, "message": "Saved to the local database."}), 201


@web.post("/api/donations")
def create_donation():
    guard = community_member_guard("submit a donation")
    if guard:
        return guard
    data = request.get_json(silent=True) or {}
    method = str(data.get("method", "")).strip()
    note = str(data.get("note", "")).strip()
    donation_type = str(data.get("donationType", "money")).strip().lower()
    material_description = str(data.get("materialDescription", "")).strip()
    image_data = str(data.get("imageData", ""))
    try:
        request_id = int(data.get("requestId")) if data.get("requestId") else None
    except (TypeError, ValueError):
        return json_error("Choose a valid support request.")
    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        amount = 0
    if donation_type not in {"money", "materials"}:
        return json_error("Choose money or materials.")
    if method not in {"bKash", "Nagad", "Bank transfer", "Cash collection", "Contact requester through admin"}:
        return json_error("Choose a supported contact or payment method.")
    if donation_type == "money" and (
        not math.isfinite(amount) or amount <= 0 or not amount.is_integer() or amount > 100_000_000
    ):
        return json_error("Enter a whole-number donation amount between ৳1 and ৳100,000,000.")
    if len(note) > 1000:
        return json_error("The donation note must be 1,000 characters or fewer.")
    if donation_type == "materials" and not material_description:
        return json_error("Describe the materials you can donate.")
    if image_data and (not image_data.startswith("data:image/") or len(image_data) > 2_000_000):
        return json_error("Upload a valid image smaller than 1.5 MB.")
    with database() as db:
        member = db.execute(
            "SELECT full_name, email FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()
        if request_id:
            support_request = db.execute(
                "SELECT donation_requests.user_id AS owner_id, donation_requests.title, "
                "donation_requests.request_type, "
                "donation_requests.target_amount, COALESCE(SUM(CASE WHEN donations.status = 'accepted' "
                "AND donations.donation_type = 'money' THEN donations.amount ELSE 0 END), 0) AS raised "
                "FROM donation_requests LEFT JOIN donations ON donations.request_id = donation_requests.id "
                "WHERE donation_requests.id = ? AND donation_requests.status = 'published' GROUP BY donation_requests.id",
                (request_id,),
            ).fetchone()
            if not support_request:
                return json_error("That support request is no longer available.", 404)
            if (
                support_request["request_type"] == "materials"
                and donation_type != "materials"
            ) or (
                support_request["request_type"] == "money"
                and donation_type != "money"
            ):
                return json_error("Choose an offer type this request accepts.")
            if support_request["target_amount"] and support_request["raised"] >= support_request["target_amount"]:
                return json_error("This request has already reached its donation goal.", 409)
        else:
            support_request = None
        if (
            support_request
            and support_request["owner_id"] != session["user_id"]
            and message_rate_limit_reached(db, session["user_id"])
        ):
            return json_error("You have sent the hourly message limit. Please try again later.", 429)
        cur = db.execute(
            "INSERT INTO donations(user_id,request_id,donor_name,email,amount,method,donation_type,material_description,image_data,note,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (session["user_id"], request_id, member["full_name"], member["email"], amount if donation_type == "money" else 0.01, method, donation_type, material_description, image_data, note, now_iso()),
        )
        if support_request and support_request["owner_id"] != session["user_id"]:
            offer_details = (
                f"BDT {int(amount)}"
                if donation_type == "money"
                else f"Materials: {material_description[:1000]}"
            )
            db.execute(
                "INSERT INTO messages(sender_id,recipient_id,target_type,target_id,target_title,body,created_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (
                    session["user_id"], support_request["owner_id"], "donation-request", request_id,
                    support_request["title"], f"I submitted a support offer for your request. Offer: {offer_details}",
                    now_iso(),
                ),
            )
    return jsonify(
        {"id": cur.lastrowid, "message": "Your offer was submitted; the requester was notified privately."}
    ), 201


@web.get("/api/medical-campaigns")
def list_medical_campaigns():
    user_id = session.get("user_id")
    with database() as db:
        rows = db.execute(
            "SELECT id,patient_name,treatment_info,hospital_info,required_amount,raised_amount,"
            "description,medical_document,supporting_image,created_at,"
            "CASE WHEN user_id = ? AND ? IS NOT NULL THEN 1 ELSE 0 END AS is_owner "
            "FROM medical_campaigns WHERE status = 'published' "
            "ORDER BY created_at DESC, id DESC LIMIT 100",
            (user_id, user_id),
        ).fetchall()
    campaigns = []
    for row in rows:
        campaign = dict(row)
        campaign["patient_display_name"] = campaign.pop("patient_name").split()[0]
        campaigns.append(campaign)
    return jsonify(campaigns)


@web.post("/api/medical-campaigns")
def create_medical_campaign():
    guard = community_member_guard("create a medical fundraising campaign")
    if guard:
        return guard
    if request.content_length is not None and request.content_length > MAX_MEDICAL_REQUEST_BYTES:
        return json_error("The campaign submission is too large.", 413)
    data = request.get_json(silent=True) or {}
    patient_name = str(data.get("patientName") or "").strip()
    treatment_info = str(data.get("treatmentInfo") or "").strip()
    hospital_info = str(data.get("hospitalInfo") or "").strip()
    description = str(data.get("description") or "").strip()
    medical_document = data.get("medicalDocument") or ""
    supporting_image = data.get("supportingImage") or ""
    raw_amount = data.get("requiredAmount")
    try:
        required_amount = int(raw_amount)
    except (TypeError, ValueError, OverflowError):
        return json_error("Enter a whole-number fundraising goal.")
    if (
        isinstance(raw_amount, bool)
        or (isinstance(raw_amount, float) and not raw_amount.is_integer())
        or (isinstance(raw_amount, str) and not re.fullmatch(r"\d+", raw_amount.strip()))
    ):
        return json_error("Enter a whole-number fundraising goal.")
    if not 1 <= required_amount <= 100_000_000:
        return json_error("The fundraising goal must be between ৳1 and ৳100,000,000.")
    if not patient_name or len(patient_name) > 120:
        return json_error("Enter the patient's name (up to 120 characters).")
    if not treatment_info or len(treatment_info) > 240:
        return json_error("Enter treatment information of up to 240 characters.")
    if not hospital_info or len(hospital_info) > 240:
        return json_error("Enter hospital information of up to 240 characters.")
    if not description or len(description) > 2000:
        return json_error("Enter a campaign description of up to 2,000 characters.")
    if data.get("publicConsent") is not True:
        return json_error("Confirm that the patient or guardian consents to public sharing after review.")
    if not isinstance(medical_document, str) or not valid_medical_upload(
        medical_document, MEDICAL_DOCUMENT_TYPES
    ):
        return json_error("Medical documents must be valid PDF, JPEG, PNG, or WebP files up to 3 MB.")
    if not isinstance(supporting_image, str) or not valid_medical_upload(
        supporting_image, MEDICAL_IMAGE_TYPES
    ):
        return json_error("Supporting images must be valid JPEG, PNG, or WebP files up to 3 MB.")
    with database() as db:
        cur = db.execute(
            "INSERT INTO medical_campaigns(user_id,patient_name,treatment_info,hospital_info,"
            "required_amount,description,medical_document,supporting_image,public_consent_at,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                session["user_id"], patient_name, treatment_info, hospital_info, required_amount,
                description, medical_document, supporting_image, now_iso(), now_iso(),
            ),
        )
    return jsonify(
        {"id": cur.lastrowid, "message": "Your campaign was sent to administrators for review."}
    ), 201


@web.post("/api/medical-campaigns/<int:campaign_id>/contributions")
def create_medical_contribution(campaign_id):
    guard = community_member_guard("simulate a campaign contribution")
    if guard:
        return guard
    data = request.get_json(silent=True) or {}
    raw_amount = data.get("amount")
    try:
        amount = int(raw_amount)
    except (TypeError, ValueError, OverflowError):
        return json_error("Enter a whole-number simulated contribution.")
    if (
        isinstance(raw_amount, bool)
        or (isinstance(raw_amount, float) and not raw_amount.is_integer())
        or (isinstance(raw_amount, str) and not re.fullmatch(r"\d+", raw_amount.strip()))
    ):
        return json_error("Enter a whole-number simulated contribution.")
    if not 1 <= amount <= 100_000_000:
        return json_error("A simulated contribution must be between ৳1 and ৳100,000,000.")
    user_id = session["user_id"]
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        campaign = db.execute(
            "SELECT user_id,status,required_amount,raised_amount FROM medical_campaigns WHERE id = ?",
            (campaign_id,),
        ).fetchone()
        if not campaign or campaign["status"] != "published":
            return json_error("That campaign is not available.", 404)
        if campaign["user_id"] == user_id:
            return json_error("You cannot contribute to your own campaign.", 403)
        updated = db.execute(
            "UPDATE medical_campaigns SET raised_amount = raised_amount + ? "
            "WHERE id = ? AND status = 'published' AND user_id != ? "
            "AND raised_amount + ? <= required_amount",
            (amount, campaign_id, user_id, amount),
        )
        if not updated.rowcount:
            return json_error("This simulated contribution exceeds the remaining campaign goal.", 409)
        cur = db.execute(
            "INSERT INTO medical_contributions(campaign_id,user_id,amount,created_at) VALUES(?,?,?,?)",
            (campaign_id, user_id, amount, now_iso()),
        )
    return jsonify(
        {
            "id": cur.lastrowid,
            "message": "Simulated contribution recorded. No payment was made.",
        }
    ), 201


@web.get("/api/admin/medical-campaigns")
def list_pending_medical_campaigns():
    guard = admin_api_guard()
    if guard:
        return guard
    with database() as db:
        rows = db.execute(
            "SELECT medical_campaigns.*, users.full_name AS member_name, users.email AS member_email "
            "FROM medical_campaigns JOIN users ON users.id = medical_campaigns.user_id "
            "WHERE medical_campaigns.status = 'pending' "
            "ORDER BY medical_campaigns.id DESC LIMIT 50"
        ).fetchall()
    return jsonify([dict(row) for row in rows])


@web.get("/api/charity-campaigns")
def list_charity_campaigns():
    user_id = session.get("user_id")
    with database() as db:
        rows = db.execute(
            "SELECT charity_campaigns.id, charity_campaigns.title, charity_campaigns.category, "
            "charity_campaigns.required_amount, charity_campaigns.raised_amount, "
            "charity_campaigns.description, charity_campaigns.image_data, charity_campaigns.created_at, "
            "users.id AS organizer_id, users.full_name AS organizer, users.account_type, "
            "users.profile_description AS organizer_description, "
            "CASE WHEN charity_campaigns.user_id = ? AND ? IS NOT NULL THEN 1 ELSE 0 END AS is_owner "
            "FROM charity_campaigns JOIN users ON users.id = charity_campaigns.user_id "
            "WHERE charity_campaigns.status = 'published' "
            "ORDER BY charity_campaigns.created_at DESC, charity_campaigns.id DESC LIMIT 100",
            (user_id, user_id),
        ).fetchall()
    return jsonify([dict(row) for row in rows])


@web.post("/api/charity-campaigns")
def create_charity_campaign():
    guard = charity_campaign_guard()
    if guard:
        return guard
    if request.content_length is not None and request.content_length > MAX_MEDICAL_REQUEST_BYTES:
        return json_error("The campaign submission is too large.", 413)
    data = request.get_json(silent=True) or {}
    title = str(data.get("title") or "").strip()
    category = str(data.get("category") or "").strip()
    description = str(data.get("description") or "").strip()
    image_data = data.get("imageData") or ""
    raw_amount = data.get("requiredAmount")
    try:
        required_amount = int(raw_amount)
    except (TypeError, ValueError, OverflowError):
        return json_error("Enter a whole-number campaign goal.")
    if (
        isinstance(raw_amount, bool)
        or (isinstance(raw_amount, float) and not raw_amount.is_integer())
        or (isinstance(raw_amount, str) and not re.fullmatch(r"\d+", raw_amount.strip()))
    ):
        return json_error("Enter a whole-number campaign goal.")
    if not 1 <= required_amount <= 100_000_000:
        return json_error("The campaign goal must be between ৳1 and ৳100,000,000.")
    if not title or len(title) > 120:
        return json_error("Enter a campaign title of up to 120 characters.")
    if category not in CHARITY_CAMPAIGN_CATEGORIES:
        return json_error("Choose a supported charity campaign category.")
    if not description or len(description) > 2000:
        return json_error("Enter a campaign description of up to 2,000 characters.")
    if not isinstance(image_data, str) or not valid_medical_upload(image_data, MEDICAL_IMAGE_TYPES):
        return json_error("Campaign images must be valid JPEG, PNG, or WebP files up to 3 MB.")
    with database() as db:
        cur = db.execute(
            "INSERT INTO charity_campaigns(user_id,title,category,required_amount,description,image_data,created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (
                session["user_id"], title, category, required_amount, description,
                image_data, now_iso(),
            ),
        )
    return jsonify(
        {"id": cur.lastrowid, "status": "pending", "message": "Your campaign was sent to administrators for review."}
    ), 201


@web.post("/api/charity-campaigns/<int:campaign_id>/contributions")
def create_charity_contribution(campaign_id):
    guard = charity_support_guard()
    if guard:
        return guard
    data = request.get_json(silent=True) or {}
    raw_amount = data.get("amount")
    try:
        amount = int(raw_amount)
    except (TypeError, ValueError, OverflowError):
        return json_error("Enter a whole-number simulated contribution.")
    if (
        isinstance(raw_amount, bool)
        or (isinstance(raw_amount, float) and not raw_amount.is_integer())
        or (isinstance(raw_amount, str) and not re.fullmatch(r"\d+", raw_amount.strip()))
    ):
        return json_error("Enter a whole-number simulated contribution.")
    if not 1 <= amount <= 100_000_000:
        return json_error("A simulated contribution must be between ৳1 and ৳100,000,000.")
    user_id = session["user_id"]
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        campaign = db.execute(
            "SELECT user_id,status,required_amount,raised_amount FROM charity_campaigns WHERE id = ?",
            (campaign_id,),
        ).fetchone()
        if not campaign or campaign["status"] != "published":
            return json_error("That campaign is not available.", 404)
        if campaign["user_id"] == user_id:
            return json_error("You cannot contribute to your own campaign.", 403)
        updated = db.execute(
            "UPDATE charity_campaigns SET raised_amount = raised_amount + ? "
            "WHERE id = ? AND status = 'published' AND user_id != ? "
            "AND raised_amount + ? <= required_amount",
            (amount, campaign_id, user_id, amount),
        )
        if not updated.rowcount:
            return json_error("This simulated contribution exceeds the remaining campaign goal.", 409)
        cur = db.execute(
            "INSERT INTO charity_contributions(campaign_id,user_id,amount,created_at) VALUES(?,?,?,?)",
            (campaign_id, user_id, amount, now_iso()),
        )
    return jsonify(
        {"id": cur.lastrowid, "message": "Simulated contribution recorded. No payment was made."}
    ), 201


@web.get("/api/admin/charity-campaigns")
def list_pending_charity_campaigns():
    guard = admin_api_guard()
    if guard:
        return guard
    with database() as db:
        rows = db.execute(
            "SELECT charity_campaigns.*, users.full_name AS member_name, users.account_type "
            "FROM charity_campaigns JOIN users ON users.id = charity_campaigns.user_id "
            "WHERE charity_campaigns.status = 'pending' "
            "ORDER BY charity_campaigns.id DESC LIMIT 50"
        ).fetchall()
    return jsonify([dict(row) for row in rows])


@web.post("/api/admin/charity-campaigns/<int:campaign_id>")
def review_charity_campaign(campaign_id):
    guard = admin_api_guard()
    if guard:
        return guard
    status = str((request.get_json(silent=True) or {}).get("status", ""))
    if status not in {"published", "rejected"}:
        return json_error("Choose publish or reject.")
    with database() as db:
        cur = db.execute(
            "UPDATE charity_campaigns SET status = ?, reviewed_at = ?, reviewed_by = ? "
            "WHERE id = ? AND status = 'pending'",
            (status, now_iso(), session["user_id"], campaign_id),
        )
    if not cur.rowcount:
        return json_error("Pending charity campaign not found.", 404)
    return jsonify({"message": "Charity campaign review saved."})


@web.get("/api/item-donations")
def list_item_donations():
    user_id = session.get("user_id")
    with database() as db:
        rows = db.execute(
            "SELECT id,title,category,item_condition,quantity,location,description,image_data,created_at,"
            "CASE WHEN user_id IS NOT NULL THEN 1 ELSE 0 END AS messaging_available,"
            "CASE WHEN user_id = ? AND ? IS NOT NULL THEN 1 ELSE 0 END AS is_owner,"
            "CASE WHEN user_id != ? AND ? IS NOT NULL THEN 1 ELSE 0 END AS contactable "
            "FROM item_donations WHERE status = 'published' "
            "ORDER BY created_at DESC, id DESC LIMIT 100",
            (user_id, user_id, user_id, user_id),
        ).fetchall()
    return jsonify([dict(row) for row in rows])


@web.post("/api/item-donations")
def create_item_donation():
    guard = community_member_guard("donate an item")
    if guard:
        return guard
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    category = str(data.get("category", "")).strip().lower()
    item_condition = str(data.get("condition", "")).strip()
    location = str(data.get("location", "")).strip()
    description = str(data.get("description", "")).strip()
    image_data = str(data.get("imageData", ""))
    raw_quantity = data.get("quantity", 1)
    try:
        quantity = int(raw_quantity)
    except (TypeError, ValueError):
        return json_error("Enter a valid item quantity.")
    if (
        isinstance(raw_quantity, bool)
        or (isinstance(raw_quantity, float) and not raw_quantity.is_integer())
        or (
            isinstance(raw_quantity, str)
            and not re.fullmatch(r"\d+", raw_quantity.strip())
        )
    ):
        return json_error("Enter a whole-number item quantity.")
    if not title or len(title) > 120:
        return json_error("Enter an item name of at most 120 characters.")
    if category not in ITEM_DONATION_CATEGORIES:
        return json_error("Choose a supported item category.")
    if not item_condition or len(item_condition) > 60:
        return json_error("Describe the item's condition in 1 to 60 characters.")
    if not location or len(location) > 160:
        return json_error("Enter a pickup location of at most 160 characters.")
    if not description or len(description) > 2000:
        return json_error("Enter item details of at most 2,000 characters.")
    if not 1 <= quantity <= 500:
        return json_error("Quantity must be between 1 and 500.")
    if image_data and (not image_data.startswith("data:image/") or len(image_data) > 2_000_000):
        return json_error("Upload a valid image smaller than 1.5 MB.")
    with database() as db:
        cur = db.execute(
            "INSERT INTO item_donations(user_id,title,category,item_condition,quantity,location,description,image_data,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (
                session["user_id"], title, category, item_condition, quantity, location,
                description, image_data, now_iso(),
            ),
        )
    return jsonify(
        {"id": cur.lastrowid, "message": "Your item was sent for administrator review."}
    ), 201


@web.post("/api/item-donations/<int:item_id>/claim")
def claim_item_donation(item_id):
    user_id = session.get("user_id")
    if not user_id:
        return json_error("Sign in to update your item listing.", 401)
    if session.get("account_type") != "Community member":
        return json_error("A Community Member account is required to update an item listing.", 403)
    with database() as db:
        cur = db.execute(
            "UPDATE item_donations SET status = 'claimed', claimed_at = ? "
            "WHERE id = ? AND user_id = ? AND status = 'published'",
            (now_iso(), item_id, user_id),
        )
        if not cur.rowcount:
            return json_error("This item listing is unavailable or no longer active.", 409)
    return jsonify({"message": "Your item was marked as given."})


@web.get("/api/donation-requests")
def list_donation_requests():
    user_id = session.get("user_id")
    with database() as db:
        rows = db.execute(
            "SELECT donation_requests.id, donation_requests.title, donation_requests.location, donation_requests.category, donation_requests.request_type, "
            "donation_requests.target_amount, donation_requests.materials_needed, donation_requests.description, "
            "donation_requests.image_data, donation_requests.created_at, "
            "CASE WHEN donation_requests.user_id != ? AND ? IS NOT NULL THEN 1 ELSE 0 END AS contactable, "
            "COALESCE(SUM(CASE WHEN donations.status = 'accepted' AND donations.donation_type = 'money' "
            "THEN donations.amount ELSE 0 END), 0) AS raised_amount, users.full_name AS requester_name "
            "FROM donation_requests JOIN users ON users.id = donation_requests.user_id "
            "LEFT JOIN donations ON donations.request_id = donation_requests.id WHERE donation_requests.status = 'published' "
            "GROUP BY donation_requests.id HAVING donation_requests.target_amount IS NULL OR raised_amount < donation_requests.target_amount "
            "ORDER BY donation_requests.id DESC LIMIT 100",
            (user_id, user_id),
        ).fetchall()
    return jsonify([dict(row) for row in rows])


@web.get("/api/contributions")
def list_contributions():
    with database() as db:
        donations = db.execute(
            "SELECT donations.donation_type, donations.amount, donations.material_description, donations.image_data, donations.created_at, "
            "users.full_name AS member_name FROM donations JOIN users ON users.id = donations.user_id "
            "WHERE donations.status = 'accepted' ORDER BY donations.id DESC LIMIT 50"
        ).fetchall()
        fulfilled_requests = db.execute(
            "SELECT donation_requests.title, donation_requests.target_amount, donation_requests.image_data, users.full_name AS requester_name "
            "FROM donation_requests JOIN users ON users.id = donation_requests.user_id "
            "LEFT JOIN donations ON donations.request_id = donation_requests.id AND donations.status = 'accepted' "
            "AND donations.donation_type = 'money' "
            "WHERE donation_requests.status = 'published' AND donation_requests.target_amount IS NOT NULL "
            "GROUP BY donation_requests.id HAVING COALESCE(SUM(donations.amount), 0) >= donation_requests.target_amount "
            "ORDER BY donation_requests.id DESC LIMIT 50"
        ).fetchall()
        found_reports = db.execute(
            "SELECT title, category, location, description, created_at FROM reports "
            "WHERE kind = 'found' AND status = 'published' ORDER BY id DESC LIMIT 50"
        ).fetchall()
        item_donations = db.execute(
            "SELECT title, category, quantity, location, claimed_at FROM item_donations "
            "WHERE status = 'claimed' ORDER BY claimed_at DESC, id DESC LIMIT 50"
        ).fetchall()
    return jsonify(
        {
            "donations": [dict(row) for row in donations],
            "fulfilledRequests": [dict(row) for row in fulfilled_requests],
            "foundReports": [dict(row) for row in found_reports],
            "items": [dict(row) for row in item_donations],
        }
    )


@web.post("/api/donation-requests")
def create_donation_request():
    guard = community_member_guard("request donations")
    if guard:
        return guard
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    location = str(data.get("location", "")).strip()
    category = str(data.get("category", "other")).strip().lower()
    request_type = str(data.get("requestType", "")).strip().lower()
    materials_needed = str(data.get("materialsNeeded", "")).strip()
    description = str(data.get("description", "")).strip()
    image_data = str(data.get("imageData", ""))
    try:
        target_amount = float(data.get("targetAmount", 0)) or None
    except (TypeError, ValueError):
        target_amount = None
    if request_type == "materials":
        target_amount = None
    if (
        not title or not location or not description
        or request_type not in {"money", "materials", "both"}
    ):
        return json_error("Enter a title, location, request type, and description.")
    if category not in HELP_REQUEST_CATEGORIES:
        return json_error("Choose a supported help category.")
    if len(title) > 200 or len(location) > 160 or len(description) > 2000 or len(materials_needed) > 1000:
        return json_error("Keep the title, location, description, and materials within the stated length limits.")
    if request_type in {"money", "both"} and (
        target_amount is None or not math.isfinite(target_amount) or target_amount <= 0
        or not target_amount.is_integer() or target_amount > 100_000_000
    ):
        return json_error("Enter a target amount for money support.")
    if request_type in {"materials", "both"} and not materials_needed:
        return json_error("Describe the materials needed.")
    if image_data and (not image_data.startswith("data:image/") or len(image_data) > 2_000_000):
        return json_error("Upload a valid image smaller than 1.5 MB.")
    with database() as db:
        cur = db.execute(
            "INSERT INTO donation_requests(user_id,title,location,category,request_type,target_amount,materials_needed,description,image_data,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                session["user_id"], title, location, category, request_type, target_amount,
                materials_needed, description, image_data, now_iso(),
            ),
        )
    return jsonify({"id": cur.lastrowid, "message": "Your request was sent for administrator review."}), 201


@web.post("/api/content-flags")
def create_content_flag():
    user_id = session.get("user_id")
    if not user_id:
        return json_error("Sign in to report community content.", 401)
    data = request.get_json(silent=True) or {}
    target_type = str(data.get("targetType", "")).strip()
    reason = str(data.get("reason", "")).strip()
    details = str(data.get("details", "")).strip()
    try:
        target_id = int(data.get("targetId"))
    except (TypeError, ValueError):
        return json_error("Choose a valid post to report.")
    if target_type not in {"donation-request", "volunteer-activity", "item-donation"}:
        return json_error("Choose a supported post type.")
    if reason not in {"misleading", "inappropriate", "safety", "other"}:
        return json_error("Choose a reason for reporting this post.")
    if len(details) > 1000:
        return json_error("Additional details must be 1,000 characters or fewer.")
    table = {
        "donation-request": "donation_requests",
        "volunteer-activity": "volunteer_activities",
        "item-donation": "item_donations",
    }[target_type]
    with database() as db:
        target = db.execute(
            f"SELECT id FROM {table} WHERE id = ? AND status = 'published'", (target_id,)
        ).fetchone()
    if not target:
        return json_error("That post is no longer available.", 404)
    try:
        with database() as db:
            cur = db.execute(
                "INSERT INTO community_flags(user_id,target_type,target_id,reason,details,created_at) "
                "VALUES(?,?,?,?,?,?)",
                (user_id, target_type, target_id, reason, details, now_iso()),
            )
    except sqlite3.IntegrityError:
        return json_error("You have already reported this post.", 409)
    return jsonify({"id": cur.lastrowid, "message": "Your report was sent to the moderation team."}), 201


@web.post("/api/complaints")
def create_complaint():
    data = request.get_json(silent=True) or {}
    full_name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    subject = str(data.get("subject", "")).strip()
    message = str(data.get("message", "")).strip()
    if not all((full_name, email, subject, message)):
        return json_error("Enter your name, email, subject, and complaint details.")
    with database() as db:
        cur = db.execute(
            "INSERT INTO complaints(full_name,email,subject,message,created_at) VALUES(?,?,?,?,?)",
            (full_name, email, subject, message, now_iso()),
        )
    return jsonify({"id": cur.lastrowid, "message": "Your complaint has been sent for review."}), 201


@web.post("/api/admin/reports/<int:report_id>")
def review_report(report_id):
    guard = admin_api_guard()
    if guard:
        return guard
    status = str((request.get_json(silent=True) or {}).get("status", ""))
    if status not in {"published", "rejected"}:
        return json_error("Choose publish or reject.")
    with database() as db:
        cur = db.execute("UPDATE reports SET status = ? WHERE id = ?", (status, report_id))
    if not cur.rowcount:
        return json_error("Report not found.", 404)
    return jsonify({"message": "Report review saved."})


@web.post("/api/admin/donations/<int:donation_id>")
def review_donation(donation_id):
    guard = admin_api_guard()
    if guard:
        return guard
    status = str((request.get_json(silent=True) or {}).get("status", ""))
    if status not in {"accepted", "rejected"}:
        return json_error("Choose accept or reject.")
    with database() as db:
        cur = db.execute(
            "UPDATE donations SET status = ?, reviewed_at = ?, reviewed_by = ? WHERE id = ?",
            (status, now_iso(), session["user_id"], donation_id),
        )
    if not cur.rowcount:
        return json_error("Donation not found.", 404)
    return jsonify({"message": "Donation review saved."})


@web.post("/api/admin/donation-requests/<int:request_id>")
def review_donation_request(request_id):
    guard = admin_api_guard()
    if guard:
        return guard
    status = str((request.get_json(silent=True) or {}).get("status", ""))
    if status not in {"published", "rejected"}:
        return json_error("Choose publish or reject.")
    with database() as db:
        cur = db.execute(
            "UPDATE donation_requests SET status = ?, reviewed_at = ?, reviewed_by = ? WHERE id = ?",
            (status, now_iso(), session["user_id"], request_id),
        )
    if not cur.rowcount:
        return json_error("Donation request not found.", 404)
    return jsonify({"message": "Donation request review saved."})


@web.post("/api/admin/item-donations/<int:item_id>")
def review_item_donation(item_id):
    guard = admin_api_guard()
    if guard:
        return guard
    status = str((request.get_json(silent=True) or {}).get("status", ""))
    if status not in {"published", "rejected"}:
        return json_error("Choose publish or reject.")
    with database() as db:
        cur = db.execute(
            "UPDATE item_donations SET status = ?, reviewed_at = ?, reviewed_by = ? "
            "WHERE id = ? AND status = 'pending'",
            (status, now_iso(), session["user_id"], item_id),
        )
    if not cur.rowcount:
        return json_error("Pending item donation not found.", 404)
    return jsonify({"message": "Item donation review saved."})


@web.post("/api/admin/medical-campaigns/<int:campaign_id>")
def review_medical_campaign(campaign_id):
    guard = admin_api_guard()
    if guard:
        return guard
    status = str((request.get_json(silent=True) or {}).get("status", ""))
    if status not in {"published", "rejected"}:
        return json_error("Choose publish or reject.")
    with database() as db:
        cur = db.execute(
            "UPDATE medical_campaigns SET status = ?, reviewed_at = ?, reviewed_by = ? "
            "WHERE id = ? AND status = 'pending'",
            (status, now_iso(), session["user_id"], campaign_id),
        )
    if not cur.rowcount:
        return json_error("Pending medical campaign not found.", 404)
    return jsonify({"message": "Medical fundraising campaign review saved."})


@web.post("/api/admin/content-flags/<int:flag_id>")
def review_content_flag(flag_id):
    guard = admin_api_guard()
    if guard:
        return guard
    action = str((request.get_json(silent=True) or {}).get("action", ""))
    if action not in {"dismiss", "remove"}:
        return json_error("Choose dismiss or remove.")
    with database() as db:
        flag = db.execute(
            "SELECT target_type, target_id, status FROM community_flags WHERE id = ?", (flag_id,)
        ).fetchone()
        if not flag:
            return json_error("Content report not found.", 404)
        if flag["status"] != "pending":
            return json_error("This content report has already been reviewed.", 409)
        status = "dismissed"
        if action == "remove":
            table = {
                "donation-request": "donation_requests",
                "volunteer-activity": "volunteer_activities",
                "item-donation": "item_donations",
            }[flag["target_type"]]
            target = db.execute(
                f"UPDATE {table} SET status = 'rejected' WHERE id = ? AND status = 'published'",
                (flag["target_id"],),
            )
            if not target.rowcount:
                return json_error("The reported post is no longer available.", 409)
            status = "resolved"
        db.execute(
            "UPDATE community_flags SET status = ?, reviewed_at = ?, reviewed_by = ? WHERE id = ?",
            (status, now_iso(), session["user_id"], flag_id),
        )
    return jsonify({"message": "Content report reviewed."})


@web.post("/api/admin/complaints/<int:complaint_id>")
def review_complaint(complaint_id):
    guard = admin_api_guard()
    if guard:
        return guard
    status = str((request.get_json(silent=True) or {}).get("status", ""))
    if status not in {"resolved", "rejected"}:
        return json_error("Choose resolve or reject.")
    with database() as db:
        cur = db.execute(
            "UPDATE complaints SET status = ?, reviewed_at = ?, reviewed_by = ? WHERE id = ?",
            (status, now_iso(), session["user_id"], complaint_id),
        )
    if not cur.rowcount:
        return json_error("Complaint not found.", 404)
    return jsonify({"message": "Complaint review saved."})


@web.get("/api/volunteer-activities")
def list_volunteer_activities():
    user_id = session.get("user_id")
    with database() as db:
        rows = db.execute(
            "SELECT id,title,organization AS org,category,location,activity_date AS date,time,slots,"
            "description AS text,CASE WHEN user_id IS NOT NULL THEN 1 ELSE 0 END AS messaging_available,"
            "CASE WHEN user_id = ? AND ? IS NOT NULL THEN 1 ELSE 0 END AS is_owner,"
            "CASE WHEN user_id IS NOT NULL AND user_id != ? AND ? IS NOT NULL "
            "THEN 1 ELSE 0 END AS contactable FROM volunteer_activities "
            "WHERE status = 'published' ORDER BY activity_date ASC, id DESC LIMIT 100",
            (user_id, user_id, user_id, user_id),
        ).fetchall()
    return jsonify([dict(row) for row in rows])


@web.post("/api/volunteer-activities")
def create_volunteer_activity():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    organization = str(data.get("org", "")).strip()
    category = str(data.get("category", "")).strip()
    location = str(data.get("location", "")).strip()
    activity_date = str(data.get("date", "")).strip()
    activity_time = str(data.get("time", "")).strip()
    description = str(data.get("text", "")).strip()
    try:
        slots = int(data.get("slots", 0))
    except (TypeError, ValueError):
        return json_error("Enter a valid number of available places.")
    if not all((title, organization, category, location, activity_date, activity_time, description)):
        return json_error("Complete all required activity fields.")
    try:
        date.fromisoformat(activity_date)
    except ValueError:
        return json_error("Enter a valid activity date.")
    if not 1 <= slots <= 500:
        return json_error("Available places must be between 1 and 500.")
    with database() as db:
        cur = db.execute(
            "INSERT INTO volunteer_activities(user_id,title,organization,category,location,activity_date,time,slots,description,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                session.get("user_id"), title, organization, category, location, activity_date,
                activity_time, slots, description, now_iso(),
            ),
        )
    return jsonify(
        {"id": cur.lastrowid, "message": "Activity submitted for review; it will appear after admin approval."}
    ), 201


@web.post("/api/admin/volunteer-activities/<int:activity_id>")
def review_volunteer_activity(activity_id):
    guard = admin_api_guard()
    if guard:
        return guard
    status = str((request.get_json(silent=True) or {}).get("status", ""))
    if status not in {"published", "rejected"}:
        return json_error("Choose publish or reject.")
    with database() as db:
        cur = db.execute(
            "UPDATE volunteer_activities SET status = ?, reviewed_at = ?, reviewed_by = ? WHERE id = ?",
            (status, now_iso(), session["user_id"], activity_id),
        )
    if not cur.rowcount:
        return json_error("Volunteer activity not found.", 404)
    return jsonify({"message": "Volunteer activity review saved."})


@web.post("/api/volunteer-signups")
def volunteer_signup():
    user_id = session.get("user_id")
    if not user_id or session.get("account_type") != "Volunteer":
        return json_error("Please sign in with a Volunteer account to join an activity.", 403)
    data = request.get_json(silent=True) or {}
    activity = str(data.get("activity", "")).strip()
    full_name = str(data.get("name", "")).strip()
    contact = str(data.get("contact", "")).strip()
    note = str(data.get("note", "")).strip()
    try:
        activity_id = int(data.get("activityId")) if data.get("activityId") else None
    except (TypeError, ValueError):
        return json_error("Choose a valid volunteer activity.")
    if not all((activity, full_name, contact)):
        return json_error("Activity, name, and contact are required.")
    if len(full_name) > 120 or len(contact) > 254 or len(note) > 1000:
        return json_error("Check the length of your name, contact, and note.")
    with database() as db:
        organizer_id = None
        if activity_id:
            activity_row = db.execute(
                "SELECT title, user_id FROM volunteer_activities WHERE id = ? AND status = 'published'",
                (activity_id,),
            ).fetchone()
            if not activity_row:
                return json_error("That volunteer activity is no longer available.", 404)
            activity = activity_row["title"]
            organizer_id = activity_row["user_id"]
        if organizer_id and organizer_id != user_id and message_rate_limit_reached(db, user_id):
            return json_error("You have sent the hourly message limit. Please try again later.", 429)
        cur = db.execute(
            "INSERT INTO volunteer_signups(user_id,activity,full_name,contact,note,created_at) VALUES(?,?,?,?,?,?)",
            (user_id, activity, full_name, contact, note, now_iso()),
        )
        if organizer_id and organizer_id != user_id:
            signup_message = (
                f"{full_name} registered for your volunteer activity.\n"
                f"Contact: {contact}\n"
                f"Note: {note or 'No note provided.'}"
            )
            db.execute(
                "INSERT INTO messages(sender_id,recipient_id,target_type,target_id,target_title,body,created_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (
                    user_id, organizer_id, "volunteer-activity", activity_id, activity,
                    signup_message[:2000], now_iso(),
                ),
            )
    message = (
        "Your registration was saved and the organizer received your contact details privately."
        if organizer_id and organizer_id != user_id
        else "Your interest was saved to your Volunteer profile."
    )
    return jsonify({"id": cur.lastrowid, "message": message}), 201
