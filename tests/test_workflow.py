from datetime import datetime, timezone

from app.icu_dashboard.agents.workflow import SupervisorWorkflow
from app.icu_dashboard.seed import DEMO_PATIENTS


class InsertResult:
    inserted_id = "fake-id"


class FakeCollection:
    def __init__(self, rows=None):
        self.rows = rows or []

    def find_one(self, query, projection=None, sort=None):
        for row in self.rows:
            if all(row.get(k) == v for k, v in query.items()):
                return dict(row)
        return None

    def find(self, query):
        matched = [dict(row) for row in self.rows if all(row.get(k) == v for k, v in query.items())]
        return FakeCursor(matched)

    def insert_one(self, doc):
        self.rows.append(doc)
        return InsertResult()


class FakeCursor:
    def __init__(self, rows):
        self.rows = rows

    def sort(self, *args, **kwargs):
        return self

    def limit(self, n):
        self.rows = self.rows[:n]
        return self

    def __iter__(self):
        return iter(self.rows)


class FakeDB:
    def __init__(self):
        self.patients = FakeCollection([DEMO_PATIENTS[0]])
        self.vitals = FakeCollection([{"patient_id": "P001", "event_ts": datetime.now(timezone.utc), "heart_rate": 135, "spo2": 89, "systolic_bp": 88, "diastolic_bp": 60, "temperature_c": 39.2, "respiratory_rate": 32, "glucose_mg_dl": 260, "risk_score": 10, "status": "CRITICAL"}])
        self.alerts = FakeCollection([])
        self.ai_consults = FakeCollection([])
        self.audit_logs = FakeCollection([])

    def __getitem__(self, name):
        return getattr(self, name)


def test_workflow_requires_review_for_high_risk():
    result = SupervisorWorkflow(FakeDB()).run("P001", "shortness of breath and chest pain")
    assert result["review_required"] is True
    assert result["severity"] == "HIGH"
    assert result["result"]["suggested_actions"]
