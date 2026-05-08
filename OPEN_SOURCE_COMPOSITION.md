# Open-source composition notes

This project merges the compatible architectural ideas identified in the GitHub research into a single BDA MVP.

## Compatibility decision

The complete target stack did not exist as one repository, so the safest build strategy is modular composition:

1. Use the Kafka + PySpark + MongoDB + Flask dashboard pattern as the live monitoring backbone.
2. Add a Flask-native RAG assistant pattern for knowledge retrieval and patient-facing dialogue logic.
3. Add a multi-agent supervisor pattern to keep clinical reasoning modular, auditable, and reviewable.

## What was intentionally not copied

No repository code was copied directly into this project. That avoids license-contamination risk and keeps the MVP small enough for assignment/demo use.

## How each concept maps into this MVP

| Requirement | This MVP implementation |
|---|---|
| Kafka | `producer/vitals_producer.py` publishes patient vital events to `patient-vitals-raw`. |
| PySpark | `spark/stream_vitals.py` consumes Kafka, computes risk, and writes MongoDB records. |
| Flask dashboard | `app/icu_dashboard/routes.py`, templates, and static JS render the doctor dashboard. |
| RAG | `app/icu_dashboard/rag/retriever.py` indexes bundled clinical notes using TF-IDF. |
| Multi-agent workflow | `app/icu_dashboard/agents/workflow.py` orchestrates history, triage, RAG, risk, suggestions, and audit logging. |
| ICU-style doctor view | `/`, `/patients/<id>`, and API endpoints show live vitals, alerts, and consult history. |
| Empty credentials | `.env.example` contains blank LLM/API-key placeholders. |

## Recommended next extensions

- Replace simulated vitals with HL7/FHIR-compatible ingest.
- Replace TF-IDF with FAISS, Chroma, Qdrant, or Elasticsearch.
- Add auth, user roles, audit signing, and protected health information controls.
- Add model-provider adapters with strict prompt templates and source citations.
- Add alert acknowledgment and clinician review workflow.
- Add unit/integration tests for Kafka, Spark, and Mongo pipeline.
