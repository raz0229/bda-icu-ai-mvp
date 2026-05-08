from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, current_app, jsonify, render_template, request

from .agents.workflow import SupervisorWorkflow
from .db import get_db, seed_demo_patients

bp = Blueprint("main", __name__)


def clean(value):
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat()
    if isinstance(value, list):
        return [clean(item) for item in value]
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    return value


@bp.route("/health")
def health():
    db = get_db()
    db.command("ping")
    return jsonify({"status": "ok", "service": "bda-icu-ai-mvp"})


@bp.route("/")
def dashboard():
    return render_template("dashboard.html")


@bp.route("/patients/<patient_id>")
def patient_detail(patient_id):
    return render_template("patient.html", patient_id=patient_id)


@bp.route("/api/seed", methods=["POST"])
def seed():
    db = get_db()
    count = seed_demo_patients(db, force=True)
    return jsonify({"status": "seeded", "patients": count})


@bp.route("/api/patients")
def api_patients():
    db = get_db()
    patients = list(db.patients.find({}, {"_id": 0}).sort("bed", 1))
    response = []
    for patient in patients:
        latest_vital = db.vitals.find_one({"patient_id": patient["patient_id"]}, sort=[("event_ts", -1)])
        active_alert = db.alerts.find_one({"patient_id": patient["patient_id"], "status": {"$ne": "ACKNOWLEDGED"}}, sort=[("created_at", -1)])
        patient["latest_vital"] = clean(latest_vital) if latest_vital else None
        patient["active_alert"] = clean(active_alert) if active_alert else None
        response.append(patient)
    return jsonify(clean(response))


@bp.route("/api/patients/<patient_id>")
def api_patient(patient_id):
    db = get_db()
    patient = db.patients.find_one({"patient_id": patient_id}, {"_id": 0})
    if not patient:
        return jsonify({"error": "patient_not_found"}), 404
    vitals = list(db.vitals.find({"patient_id": patient_id}).sort("event_ts", -1).limit(50))
    alerts = list(db.alerts.find({"patient_id": patient_id}).sort("created_at", -1).limit(20))
    consults = list(db.ai_consults.find({"patient_id": patient_id}).sort("created_at", -1).limit(10))
    return jsonify(clean({"patient": patient, "vitals": vitals, "alerts": alerts, "consults": consults}))


@bp.route("/api/alerts")
def api_alerts():
    db = get_db()
    alerts = list(db.alerts.find({"status": {"$ne": "ACKNOWLEDGED"}}).sort("created_at", -1).limit(50))
    return jsonify(clean(alerts))


@bp.route("/api/alerts/<alert_id>/ack", methods=["POST"])
def acknowledge_alert(alert_id):
    db = get_db()
    result = db.alerts.update_one({"_id": ObjectId(alert_id)}, {"$set": {"status": "ACKNOWLEDGED", "acknowledged_at": datetime.now(timezone.utc)}})
    if result.matched_count == 0:
        return jsonify({"error": "alert_not_found"}), 404
    return jsonify({"status": "acknowledged"})


@bp.route("/api/patients/<patient_id>/consult", methods=["POST"])
def api_consult(patient_id):
    payload = request.get_json(silent=True) or {}
    symptoms = (payload.get("symptoms") or "").strip()
    if not symptoms:
        return jsonify({"error": "symptoms_required"}), 400
    workflow = SupervisorWorkflow(
        db=get_db(),
        rag_top_k=current_app.config["RAG_TOP_K"],
        review_required_risk_score=current_app.config["AI_REVIEW_REQUIRED_RISK_SCORE"],
    )
    result = workflow.run(patient_id=patient_id, symptoms=symptoms, user_id=payload.get("user_id", "demo-doctor"))
    status = 404 if result.get("error") == "patient_not_found" else 200
    return jsonify(clean(result)), status
