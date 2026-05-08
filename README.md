# BDA ICU AI MVP

A single, connected Big Data Analytics MVP for an ICU-style doctor dashboard. It combines the compatible ideas from the open-source research into one runnable project:

- Kafka for live patient-vitals ingestion
- PySpark Structured Streaming for real-time scoring and alert creation
- MongoDB for operational patient, vitals, alert, audit, and AI-consult storage
- Flask for the doctor dashboard and REST API
- Local RAG over bundled clinical reference notes
- Multi-agent workflow for patient history retrieval, symptom triage, guideline retrieval, risk scoring, and human-review routing

This is an educational MVP and must not be used for real clinical decisions without medical validation, governance, audit logs, privacy controls, and clinician approval.

## Repository composition

The MVP is a clean-room integration based on these compatible open-source project patterns:

| Source project | Used for |
|---|---|
| `samarjithd/BIG_DATA-Patient-health-monitoring-kafka-apache-spark-hadoop` | Kafka + Spark/PySpark + MongoDB + Flask patient-monitoring architecture |
| `GabrieleLagani/MedAssistant` | Flask medical assistant + RAG concept |
| `souvikmajumder26/Multi-Agent-Medical-Assistant` | Multi-agent medical workflow and RAG orchestration concept |
| `chencyan21/MedGraphAI` | Supervisor/specialist-agent style routing concept |

No third-party repository code is vendored here. The implementation is a unified MVP scaffold designed to be easy to run and extend.

## What the MVP does

1. `vitals-producer` simulates bedside/clinic devices and sends patient vitals into Kafka.
2. `spark-streaming` consumes Kafka events, calculates risk scores, writes vitals to MongoDB, and creates alerts.
3. `flask-dashboard` displays patients, live vitals, alerts, and AI consultation output.
4. The doctor opens a patient profile, enters symptoms, and the multi-agent workflow produces:
   - symptom triage
   - possible clinical concerns, not a final diagnosis
   - latest vitals and risk context
   - retrieved guideline snippets from local RAG
   - suggested next clinical actions
   - whether human review/escalation is required

## Quick start

```bash
cp .env.example .env
```

Leave credential fields blank for the default local/rule-based MVP. Then run:

```bash
docker compose --env-file .env up --build
```

Open:

```text
http://localhost:5000
```

Within about 30-60 seconds, the producer and Spark job should populate vitals and alerts.

## Useful endpoints

| Endpoint | Purpose |
|---|---|
| `GET /` | Doctor dashboard |
| `GET /patients/<patient_id>` | Patient detail page |
| `GET /api/patients` | Patient list with latest vitals |
| `GET /api/patients/<patient_id>` | Patient profile, vitals, alerts, AI consults |
| `POST /api/patients/<patient_id>/consult` | Run multi-agent RAG workflow for symptoms |
| `GET /api/alerts` | Active alerts |
| `POST /api/seed` | Re-seed demo patients |
| `GET /health` | App health check |

Example consult request:

```bash
curl -X POST http://localhost:5000/api/patients/P001/consult   -H "Content-Type: application/json"   -d '{"symptoms":"chest pain, shortness of breath, sweating"}'
```

## Project structure

```text
bda_icu_ai_mvp/
  app/                 Flask dashboard, API, RAG, and agents
  producer/            Kafka vital-sign simulator
  spark/               PySpark Structured Streaming job
  scripts/             Smoke test and helper commands
  tests/               Unit-level tests for RAG/agent logic
  docker-compose.yml   Full connected stack
  .env.example         Runtime config with blank credential placeholders
```

## Empty credential placeholders

The `.env.example` file intentionally keeps these empty:

```text
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
GEMINI_API_KEY=
AZURE_OPENAI_API_KEY=
AZURE_OPENAI_ENDPOINT=
TAVILY_API_KEY=
```

The MVP still works with blank keys because the agent workflow uses deterministic local logic and local TF-IDF RAG. You can later replace `SuggestionAgent` with OpenAI, Azure OpenAI, Gemini, Anthropic, Ollama, or another model.

## Development without Docker

For Flask-only local development:

```bash
cd app
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export MONGO_URI=mongodb://localhost:27017
export MONGO_DB=icu_mvp
python run.py
```

You still need MongoDB running locally. Kafka and Spark are required for the live streaming path.

## Clinical safety boundaries

The AI output is intentionally labeled as draft support. It should never be shown as an autonomous diagnosis. The workflow stores consults and audit events in MongoDB so a real extension can add reviewer signatures, role-based access, HIPAA/GDPR-style controls, and data-retention policies.
