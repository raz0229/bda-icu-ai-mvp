from app.icu_dashboard.rag.retriever import ClinicalRAGRetriever


def test_rag_retrieves_respiratory_doc():
    retriever = ClinicalRAGRetriever(top_k=2)
    docs = retriever.retrieve("shortness of breath oxygen saturation wheeze asthma")
    assert docs
    assert any("Respiratory" in doc["title"] for doc in docs)
