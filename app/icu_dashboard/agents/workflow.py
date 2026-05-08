from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List

from ..rag.retriever import ClinicalRAGRetriever


def now_utc():
    return datetime.now(timezone.utc)


def latest_record(db, collection: str, patient_id: str):
    return db[collection].find_one({"patient_id": patient_id}, sort=[("event_ts", -1), ("created_at", -1)])


@dataclass
class AgentResult:
    name: str
    output: Dict[str, Any]


class HistoryRetrievalAgent:
    name = "history_retrieval_agent"

    def run(self, db, patient_id: str) -> AgentResult:
        patient = db.patients.find_one({"patient_id": patient_id}, {"_id": 0})
        if not patient:
            return AgentResult(self.name, {"error": "patient_not_found"})
        vitals = list(db.vitals.find({"patient_id": patient_id}).sort("event_ts", -1).limit(10))
        alerts = list(db.alerts.find({"patient_id": patient_id}).sort("created_at", -1).limit(5))
        return AgentResult(self.name, {"patient": patient, "recent_vitals": vitals, "recent_alerts": alerts})


class SymptomTriageAgent:
    name = "symptom_triage_agent"

    emergency_keywords = {
        "chest pain": "possible acute coronary syndrome or pulmonary embolism",
        "shortness of breath": "respiratory distress or cardiac decompensation",
        "severe headache": "neurologic emergency requiring assessment",
        "confusion": "delirium, sepsis, hypoxia, or metabolic issue",
        "unconscious": "medical emergency",
        "seizure": "neurologic emergency",
        "blue lips": "critical hypoxia",
        "severe bleeding": "hemorrhage risk",
    }
    common_patterns = {
        "fever": "infection, inflammatory process, or drug fever",
        "cough": "respiratory infection, asthma/COPD flare, or pneumonia",
        "wheeze": "asthma/COPD exacerbation",
        "vomiting": "gastrointestinal illness, medication effect, metabolic issue",
        "abdominal pain": "gastrointestinal, urinary, or surgical cause",
        "dizziness": "hypotension, arrhythmia, hypoglycemia, or dehydration",
        "sweating": "pain response, hypoglycemia, or cardiac concern",
        "weakness": "infection, anemia, electrolyte issue, neurologic issue, or deconditioning",
    }

    def run(self, symptoms: str) -> AgentResult:
        text = symptoms.lower()
        matched_emergency = [reason for keyword, reason in self.emergency_keywords.items() if keyword in text]
        matched_common = [reason for keyword, reason in self.common_patterns.items() if keyword in text]
        severity = "HIGH" if matched_emergency else "MODERATE" if len(matched_common) >= 2 else "LOW"
        red_flags = list(self.emergency_keywords.keys())
        output = {
            "symptoms": symptoms,
            "severity": severity,
            "possible_clinical_concerns": matched_emergency + matched_common or ["non-specific symptoms requiring clinician assessment"],
            "red_flags_checked": red_flags,
        }
        return AgentResult(self.name, output)


class RiskScoringAgent:
    name = "risk_scoring_agent"

    def run(self, history_output: Dict[str, Any]) -> AgentResult:
        vitals = history_output.get("recent_vitals") or []
        if not vitals:
            return AgentResult(self.name, {"risk_score": 0, "risk_band": "UNKNOWN", "signals": ["No vitals available yet"]})
        latest = vitals[0]
        score = int(latest.get("risk_score", 0) or 0)
        signals = []
        checks = [
            (latest.get("heart_rate"), "heart rate", lambda v: v < 45 or v > 130),
            (latest.get("spo2"), "oxygen saturation", lambda v: v < 92),
            (latest.get("temperature_c"), "temperature", lambda v: v < 35.5 or v > 39),
            (latest.get("systolic_bp"), "systolic blood pressure", lambda v: v < 90 or v > 180),
            (latest.get("respiratory_rate"), "respiratory rate", lambda v: v < 8 or v > 30),
            (latest.get("glucose_mg_dl"), "glucose", lambda v: v < 70 or v > 250),
        ]
        for value, label, is_abnormal in checks:
            if value is not None and is_abnormal(float(value)):
                signals.append(f"Abnormal {label}: {value}")
        band = "CRITICAL" if score >= 6 else "WATCH" if score >= 3 else "STABLE"
        return AgentResult(self.name, {"risk_score": score, "risk_band": band, "signals": signals, "latest_vitals": latest})


class GuidelineRAGAgent:
    name = "guideline_rag_agent"

    def __init__(self, top_k=3):
        self.retriever = ClinicalRAGRetriever(top_k=top_k)

    def run(self, query: str) -> AgentResult:
        docs = self.retriever.retrieve(query)
        return AgentResult(self.name, {"retrieved_sources": docs})


class SuggestionAgent:
    name = "suggestion_agent"

    def run(self, triage: Dict[str, Any], risk: Dict[str, Any], history: Dict[str, Any], rag: Dict[str, Any]) -> AgentResult:
        patient = history.get("patient", {})
        suggestions = []
        if triage.get("severity") == "HIGH" or risk.get("risk_band") == "CRITICAL":
            suggestions.extend([
                "Escalate to responsible clinician immediately and follow local emergency protocol.",
                "Repeat full set of vitals and verify monitor/probe accuracy.",
                "Assess airway, breathing, circulation, mental status, pain score, and medication history.",
            ])
        elif triage.get("severity") == "MODERATE" or risk.get("risk_band") == "WATCH":
            suggestions.extend([
                "Arrange clinician review soon and monitor trend changes closely.",
                "Check relevant labs/imaging based on symptoms and current condition.",
                "Compare current symptoms with recent vitals, medications, allergies, and primary condition.",
            ])
        else:
            suggestions.extend([
                "Continue routine monitoring and document symptom progression.",
                "Review medications, allergies, and recent clinical notes before changing treatment.",
            ])
        if "diabetes" in " ".join(patient.get("medical_history", [])).lower():
            suggestions.append("Because diabetes is documented, consider bedside glucose review when symptoms include weakness, sweating, confusion, or dizziness.")
        if "copd" in " ".join(patient.get("medical_history", [])).lower() or "asthma" in " ".join(patient.get("medical_history", [])).lower():
            suggestions.append("Because respiratory disease is documented, correlate symptoms with oxygen saturation, respiratory rate, wheeze, and work of breathing.")
        sources = rag.get("retrieved_sources", [])
        answer = {
            "summary": "AI draft support generated from symptoms, recent vitals, patient history, and retrieved local reference notes.",
            "suggested_actions": suggestions,
            "evidence_sources": sources,
            "safety_note": "This is not a final diagnosis. A licensed clinician must review and decide care.",
        }
        return AgentResult(self.name, answer)


class SupervisorWorkflow:
    def __init__(self, db, rag_top_k=3, review_required_risk_score=6):
        self.db = db
        self.history_agent = HistoryRetrievalAgent()
        self.triage_agent = SymptomTriageAgent()
        self.risk_agent = RiskScoringAgent()
        self.rag_agent = GuidelineRAGAgent(top_k=rag_top_k)
        self.suggestion_agent = SuggestionAgent()
        self.review_required_risk_score = review_required_risk_score

    def run(self, patient_id: str, symptoms: str, user_id: str = "demo-doctor") -> Dict[str, Any]:
        trace: List[Dict[str, Any]] = []
        history = self.history_agent.run(self.db, patient_id)
        trace.append({"agent": history.name, "output": history.output})
        if history.output.get("error"):
            return {"error": history.output["error"], "trace": trace}

        triage = self.triage_agent.run(symptoms)
        trace.append({"agent": triage.name, "output": triage.output})

        risk = self.risk_agent.run(history.output)
        trace.append({"agent": risk.name, "output": risk.output})

        patient = history.output.get("patient", {})
        query = " ".join([
            symptoms,
            patient.get("primary_condition", ""),
            " ".join(patient.get("medical_history", [])),
            " ".join(triage.output.get("possible_clinical_concerns", [])),
        ])
        rag = self.rag_agent.run(query)
        trace.append({"agent": rag.name, "output": rag.output})

        suggestions = self.suggestion_agent.run(triage.output, risk.output, history.output, rag.output)
        trace.append({"agent": suggestions.name, "output": suggestions.output})

        review_required = triage.output.get("severity") == "HIGH" or int(risk.output.get("risk_score", 0) or 0) >= self.review_required_risk_score
        consult = {
            "patient_id": patient_id,
            "symptoms": symptoms,
            "severity": triage.output.get("severity"),
            "risk_band": risk.output.get("risk_band"),
            "risk_score": risk.output.get("risk_score"),
            "review_required": review_required,
            "status": "REQUIRES_REVIEW" if review_required else "DRAFT",
            "result": suggestions.output,
            "agent_trace": trace,
            "created_by": user_id,
            "created_at": now_utc(),
        }
        inserted = self.db.ai_consults.insert_one(consult)
        self.db.audit_logs.insert_one({
            "patient_id": patient_id,
            "event_type": "AI_CONSULT_CREATED",
            "created_by": user_id,
            "consult_id": str(inserted.inserted_id),
            "review_required": review_required,
            "created_at": now_utc(),
        })
        consult["_id"] = inserted.inserted_id
        return consult
