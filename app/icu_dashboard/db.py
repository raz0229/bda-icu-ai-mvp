from datetime import datetime, timezone

from flask import current_app
from pymongo import MongoClient, DESCENDING

from .seed import DEMO_PATIENTS


def utcnow():
    return datetime.now(timezone.utc)


def init_db(app):
    client = MongoClient(app.config["MONGO_URI"])
    db = client[app.config["MONGO_DB"]]
    app.mongo_client = client
    app.mongo = db
    ensure_indexes(db)
    seed_demo_patients(db)


def get_db():
    return current_app.mongo


def ensure_indexes(db):
    db.patients.create_index("patient_id", unique=True)
    db.vitals.create_index([("patient_id", 1), ("event_ts", DESCENDING)])
    db.alerts.create_index([("patient_id", 1), ("created_at", DESCENDING)])
    db.ai_consults.create_index([("patient_id", 1), ("created_at", DESCENDING)])
    db.audit_logs.create_index([("patient_id", 1), ("created_at", DESCENDING)])


def seed_demo_patients(db, force=False):
    if force:
        db.patients.delete_many({})
    if db.patients.count_documents({}) == 0:
        records = []
        for patient in DEMO_PATIENTS:
            record = dict(patient)
            record["created_at"] = utcnow()
            record["updated_at"] = utcnow()
            records.append(record)
        db.patients.insert_many(records)
    return db.patients.count_documents({})
