import json
import os
import random
import time
from datetime import datetime, timezone

from kafka import KafkaProducer
from pymongo import MongoClient

from seed import DEMO_PATIENTS

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "patient-vitals-raw")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "icu_mvp")
INTERVAL_SECONDS = float(os.getenv("PRODUCER_INTERVAL_SECONDS", "2"))
PATIENT_COUNT = int(os.getenv("PRODUCER_PATIENT_COUNT", "6"))


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def wait_for_kafka():
    while True:
        try:
            producer = KafkaProducer(
                bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
                value_serializer=lambda value: json.dumps(value).encode("utf-8"),
                key_serializer=lambda value: value.encode("utf-8"),
                retries=5,
                linger_ms=100,
            )
            return producer
        except Exception as exc:
            print(f"Kafka not ready yet: {exc}", flush=True)
            time.sleep(5)


def seed_patients():
    db = MongoClient(MONGO_URI)[MONGO_DB]
    for patient in DEMO_PATIENTS[:PATIENT_COUNT]:
        db.patients.update_one(
            {"patient_id": patient["patient_id"]},
            {"$setOnInsert": {**patient, "created_at": datetime.now(timezone.utc)}, "$set": {"updated_at": datetime.now(timezone.utc)}},
            upsert=True,
        )


def clamp(value, low, high):
    return max(low, min(high, value))


def generate_vitals(patient):
    pid = patient["patient_id"]
    condition = patient.get("primary_condition", "").lower()
    history = " ".join(patient.get("medical_history", [])).lower()

    hr = random.randint(65, 105)
    spo2 = random.randint(94, 99)
    sys = random.randint(105, 145)
    dia = random.randint(65, 90)
    temp = round(random.uniform(36.4, 37.6), 1)
    rr = random.randint(12, 20)
    glucose = random.randint(85, 170)

    if "chest" in condition and random.random() < 0.25:
        hr = random.randint(110, 145)
        sys = random.randint(85, 105)
    if "asthma" in condition or "copd" in history or random.random() < 0.08:
        spo2 = random.randint(86, 94)
        rr = random.randint(22, 34)
    if "pneumonia" in condition or "sepsis" in condition or random.random() < 0.08:
        temp = round(random.uniform(38.2, 40.0), 1)
        hr = random.randint(105, 140)
        rr = random.randint(22, 32)
    if "diabetes" in history and random.random() < 0.15:
        glucose = random.choice([random.randint(45, 68), random.randint(230, 340)])

    return {
        "patient_id": pid,
        "timestamp": now_iso(),
        "heart_rate": clamp(hr, 35, 180),
        "spo2": clamp(spo2, 70, 100),
        "systolic_bp": clamp(sys, 60, 220),
        "diastolic_bp": clamp(dia, 35, 130),
        "temperature_c": temp,
        "respiratory_rate": clamp(rr, 6, 45),
        "glucose_mg_dl": clamp(glucose, 35, 450),
        "source": "simulated-bedside-monitor",
    }


def main():
    seed_patients()
    producer = wait_for_kafka()
    patients = DEMO_PATIENTS[:PATIENT_COUNT]
    print(f"Publishing simulated vitals to {KAFKA_TOPIC} via {KAFKA_BOOTSTRAP_SERVERS}", flush=True)
    while True:
        patient = random.choice(patients)
        event = generate_vitals(patient)
        producer.send(KAFKA_TOPIC, key=event["patient_id"], value=event)
        producer.flush(timeout=3)
        print(f"sent {event['patient_id']} HR={event['heart_rate']} SpO2={event['spo2']} Temp={event['temperature_c']}", flush=True)
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
