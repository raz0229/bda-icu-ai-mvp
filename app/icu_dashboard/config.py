import os


class Config:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-only-change-me")
    MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    MONGO_DB = os.getenv("MONGO_DB", "icu_mvp")
    RAG_TOP_K = int(os.getenv("RAG_TOP_K", "3"))
    AI_REVIEW_REQUIRED_RISK_SCORE = int(os.getenv("AI_REVIEW_REQUIRED_RISK_SCORE", "6"))
    AI_MAX_CONTEXT_CHARS = int(os.getenv("AI_MAX_CONTEXT_CHARS", "4000"))
