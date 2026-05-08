import json
import urllib.request

BASE = "http://localhost:5000"


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=10) as res:
        return json.loads(res.read().decode("utf-8"))


def post(path, payload):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=20) as res:
        return json.loads(res.read().decode("utf-8"))


if __name__ == "__main__":
    print(get("/health"))
    patients = get("/api/patients")
    print(f"patients={len(patients)}")
    if patients:
        pid = patients[0]["patient_id"]
        consult = post(f"/api/patients/{pid}/consult", {"symptoms": "fever, shortness of breath, weakness"})
        print(json.dumps({"patient_id": pid, "status": consult.get("status"), "severity": consult.get("severity")}, indent=2))
