"""SQLite persistence helpers and schema for Hands Together."""

import sqlite3
from contextlib import contextmanager

from flask import current_app


def connect_db():
    """Open a SQLite connection configured for this application."""
    db = sqlite3.connect(current_app.config["DATABASE"])
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


@contextmanager
def database():
    """Provide a transaction that is committed or rolled back safely."""
    db = connect_db()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db():
    """Create the local database tables when they do not already exist."""
    with database() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                phone TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                account_type TEXT NOT NULL DEFAULT 'Community member',
                profile_description TEXT NOT NULL DEFAULT '',
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id),
                kind TEXT NOT NULL CHECK(kind IN ('lost','found','missing')),
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                report_date TEXT NOT NULL,
                location TEXT NOT NULL,
                description TEXT NOT NULL,
                image_data TEXT NOT NULL DEFAULT '',
                contact_email TEXT NOT NULL DEFAULT '',
                contact_phone TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'published',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS volunteer_signups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id),
                activity TEXT NOT NULL,
                full_name TEXT NOT NULL,
                contact TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS volunteer_activities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id),
                title TEXT NOT NULL,
                organization TEXT NOT NULL,
                category TEXT NOT NULL,
                location TEXT NOT NULL,
                activity_date TEXT NOT NULL,
                time TEXT NOT NULL,
                slots INTEGER NOT NULL CHECK(slots > 0),
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','published','rejected')),
                created_at TEXT NOT NULL,
                reviewed_at TEXT,
                reviewed_by INTEGER REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS donations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id),
                request_id INTEGER REFERENCES donation_requests(id),
                donor_name TEXT NOT NULL,
                email TEXT NOT NULL,
                amount REAL NOT NULL CHECK(amount > 0),
                method TEXT NOT NULL,
                donation_type TEXT NOT NULL DEFAULT 'money',
                material_description TEXT NOT NULL DEFAULT '',
                image_data TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','accepted','rejected')),
                created_at TEXT NOT NULL,
                reviewed_at TEXT,
                reviewed_by INTEGER REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS donation_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                title TEXT NOT NULL,
                location TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL DEFAULT 'other' CHECK(category IN (
                    'wheelchairs','clothing','books','food','educational_materials',
                    'medical_equipment','other'
                )),
                request_type TEXT NOT NULL CHECK(request_type IN ('money','materials','both')),
                target_amount REAL,
                materials_needed TEXT NOT NULL DEFAULT '',
                description TEXT NOT NULL,
                image_data TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','published','rejected')),
                created_at TEXT NOT NULL,
                reviewed_at TEXT,
                reviewed_by INTEGER REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS medical_campaigns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                patient_name TEXT NOT NULL,
                treatment_info TEXT NOT NULL,
                hospital_info TEXT NOT NULL,
                required_amount INTEGER NOT NULL CHECK(required_amount BETWEEN 1 AND 100000000),
                raised_amount INTEGER NOT NULL DEFAULT 0 CHECK(raised_amount >= 0),
                description TEXT NOT NULL,
                medical_document TEXT NOT NULL DEFAULT '',
                supporting_image TEXT NOT NULL DEFAULT '',
                public_consent_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','published','rejected')),
                created_at TEXT NOT NULL,
                reviewed_at TEXT,
                reviewed_by INTEGER REFERENCES users(id)
            );
            CREATE INDEX IF NOT EXISTS idx_medical_campaigns_status_created
                ON medical_campaigns(status, created_at DESC);
            CREATE TABLE IF NOT EXISTS medical_contributions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                campaign_id INTEGER NOT NULL REFERENCES medical_campaigns(id),
                user_id INTEGER NOT NULL REFERENCES users(id),
                amount INTEGER NOT NULL CHECK(amount BETWEEN 1 AND 100000000),
                payment_status TEXT NOT NULL DEFAULT 'simulated' CHECK(payment_status = 'simulated'),
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_medical_contributions_campaign
                ON medical_contributions(campaign_id, id DESC);
            CREATE TABLE IF NOT EXISTS charity_campaigns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                title TEXT NOT NULL,
                category TEXT NOT NULL CHECK(category IN (
                    'food_distribution','education_support','disaster_relief',
                    'community_development','environmental_activities','support_people_in_need'
                )),
                required_amount INTEGER NOT NULL CHECK(required_amount BETWEEN 1 AND 100000000),
                raised_amount INTEGER NOT NULL DEFAULT 0 CHECK(raised_amount >= 0),
                description TEXT NOT NULL,
                image_data TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','published','rejected')),
                created_at TEXT NOT NULL,
                reviewed_at TEXT,
                reviewed_by INTEGER REFERENCES users(id)
            );
            CREATE INDEX IF NOT EXISTS idx_charity_campaigns_status_created
                ON charity_campaigns(status, created_at DESC);
            CREATE TABLE IF NOT EXISTS charity_contributions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                campaign_id INTEGER NOT NULL REFERENCES charity_campaigns(id),
                user_id INTEGER NOT NULL REFERENCES users(id),
                amount INTEGER NOT NULL CHECK(amount BETWEEN 1 AND 100000000),
                payment_status TEXT NOT NULL DEFAULT 'simulated' CHECK(payment_status = 'simulated'),
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_charity_contributions_campaign
                ON charity_contributions(campaign_id, id DESC);
            CREATE TABLE IF NOT EXISTS complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL,
                subject TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','resolved','rejected')),
                created_at TEXT NOT NULL,
                reviewed_at TEXT,
                reviewed_by INTEGER REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS community_flags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                target_type TEXT NOT NULL CHECK(target_type IN ('donation-request','volunteer-activity','item-donation')),
                target_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                details TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','resolved','dismissed')),
                created_at TEXT NOT NULL,
                reviewed_at TEXT,
                reviewed_by INTEGER REFERENCES users(id),
                UNIQUE(user_id, target_type, target_id)
            );
            CREATE TABLE IF NOT EXISTS item_donations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                title TEXT NOT NULL,
                category TEXT NOT NULL CHECK(category IN (
                    'clothing','books','furniture','mobile_phones','computers','food',
                    'wheelchairs','medical_equipment','educational_materials','other'
                )),
                item_condition TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1 CHECK(quantity BETWEEN 1 AND 500),
                location TEXT NOT NULL,
                description TEXT NOT NULL,
                image_data TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','published','claimed','rejected')),
                created_at TEXT NOT NULL,
                reviewed_at TEXT,
                reviewed_by INTEGER REFERENCES users(id),
                claimed_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_item_donations_status_created
                ON item_donations(status, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_item_donations_user_id
                ON item_donations(user_id, id DESC);
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_id INTEGER NOT NULL REFERENCES users(id),
                recipient_id INTEGER NOT NULL REFERENCES users(id),
                target_type TEXT NOT NULL CHECK(target_type IN ('report','donation-request','volunteer-activity','item-donation')),
                target_id INTEGER NOT NULL,
                target_title TEXT NOT NULL,
                body TEXT NOT NULL CHECK(length(body) BETWEEN 1 AND 2000),
                created_at TEXT NOT NULL,
                read_at TEXT,
                CHECK(sender_id != recipient_id)
            );
            CREATE INDEX IF NOT EXISTS idx_messages_recipient_id ON messages(recipient_id, id DESC);
            CREATE INDEX IF NOT EXISTS idx_messages_sender_id ON messages(sender_id, id DESC);
            """
        )
        message_schema = db.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'messages'"
        ).fetchone()["sql"]
        if "item-donation" not in message_schema:
            db.execute("ALTER TABLE messages RENAME TO messages_legacy")
            db.execute(
                "CREATE TABLE messages ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "sender_id INTEGER NOT NULL REFERENCES users(id),"
                "recipient_id INTEGER NOT NULL REFERENCES users(id),"
                "target_type TEXT NOT NULL CHECK(target_type IN "
                "('report','donation-request','volunteer-activity','item-donation')),"
                "target_id INTEGER NOT NULL,target_title TEXT NOT NULL,"
                "body TEXT NOT NULL CHECK(length(body) BETWEEN 1 AND 2000),"
                "created_at TEXT NOT NULL,read_at TEXT,CHECK(sender_id != recipient_id))"
            )
            db.execute(
                "INSERT INTO messages(id,sender_id,recipient_id,target_type,target_id,target_title,body,created_at,read_at) "
                "SELECT id,sender_id,recipient_id,target_type,target_id,target_title,body,created_at,read_at "
                "FROM messages_legacy"
            )
            db.execute("DROP TABLE messages_legacy")
            db.execute("CREATE INDEX IF NOT EXISTS idx_messages_recipient_id ON messages(recipient_id, id DESC)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_messages_sender_id ON messages(sender_id, id DESC)")
        flag_schema = db.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'community_flags'"
        ).fetchone()["sql"]
        if "item-donation" not in flag_schema:
            db.execute("ALTER TABLE community_flags RENAME TO community_flags_legacy")
            db.execute(
                "CREATE TABLE community_flags ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL REFERENCES users(id),"
                "target_type TEXT NOT NULL CHECK(target_type IN "
                "('donation-request','volunteer-activity','item-donation')),"
                "target_id INTEGER NOT NULL,reason TEXT NOT NULL,details TEXT NOT NULL DEFAULT '',"
                "status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','resolved','dismissed')),"
                "created_at TEXT NOT NULL,reviewed_at TEXT,reviewed_by INTEGER REFERENCES users(id),"
                "UNIQUE(user_id,target_type,target_id))"
            )
            db.execute(
                "INSERT INTO community_flags(id,user_id,target_type,target_id,reason,details,status,created_at,reviewed_at,reviewed_by) "
                "SELECT id,user_id,target_type,target_id,reason,details,status,created_at,reviewed_at,reviewed_by "
                "FROM community_flags_legacy"
            )
            db.execute("DROP TABLE community_flags_legacy")
        columns = {row["name"] for row in db.execute("PRAGMA table_info(volunteer_signups)")}
        if "user_id" not in columns:
            db.execute("ALTER TABLE volunteer_signups ADD COLUMN user_id INTEGER REFERENCES users(id)")
        report_columns = {row["name"] for row in db.execute("PRAGMA table_info(reports)")}
        if "user_id" not in report_columns:
            db.execute("ALTER TABLE reports ADD COLUMN user_id INTEGER REFERENCES users(id)")
        if "image_data" not in report_columns:
            db.execute("ALTER TABLE reports ADD COLUMN image_data TEXT NOT NULL DEFAULT ''")
        if "contact_email" not in report_columns:
            db.execute("ALTER TABLE reports ADD COLUMN contact_email TEXT NOT NULL DEFAULT ''")
        if "contact_phone" not in report_columns:
            db.execute("ALTER TABLE reports ADD COLUMN contact_phone TEXT NOT NULL DEFAULT ''")
        donation_columns = {row["name"] for row in db.execute("PRAGMA table_info(donations)")}
        if "user_id" not in donation_columns:
            db.execute("ALTER TABLE donations ADD COLUMN user_id INTEGER REFERENCES users(id)")
        for column, definition in {
            "request_id": "INTEGER REFERENCES donation_requests(id)",
            "donation_type": "TEXT NOT NULL DEFAULT 'money'",
            "material_description": "TEXT NOT NULL DEFAULT ''",
            "image_data": "TEXT NOT NULL DEFAULT ''",
        }.items():
            if column not in donation_columns:
                db.execute(f"ALTER TABLE donations ADD COLUMN {column} {definition}")
        request_columns = {row["name"] for row in db.execute("PRAGMA table_info(donation_requests)")}
        if "location" not in request_columns:
            db.execute("ALTER TABLE donation_requests ADD COLUMN location TEXT NOT NULL DEFAULT ''")
        if "category" not in request_columns:
            db.execute(
                "ALTER TABLE donation_requests ADD COLUMN category TEXT NOT NULL DEFAULT 'other' "
                "CHECK(category IN ('wheelchairs','clothing','books','food','educational_materials',"
                "'medical_equipment','other'))"
            )
        activity_columns = {row["name"] for row in db.execute("PRAGMA table_info(volunteer_activities)")}
        if "user_id" not in activity_columns:
            db.execute("ALTER TABLE volunteer_activities ADD COLUMN user_id INTEGER REFERENCES users(id)")
        user_columns = {row["name"] for row in db.execute("PRAGMA table_info(users)")}
        if "profile_description" not in user_columns:
            db.execute("ALTER TABLE users ADD COLUMN profile_description TEXT NOT NULL DEFAULT ''")
