from pathlib import Path
from typing import Dict, List

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class ClinicalRAGRetriever:
    def __init__(self, knowledge_dir=None, top_k=3):
        self.knowledge_dir = Path(knowledge_dir) if knowledge_dir else Path(__file__).parent / "knowledge"
        self.top_k = top_k
        self.documents = self._load_documents()
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.matrix = self.vectorizer.fit_transform([doc["text"] for doc in self.documents]) if self.documents else None

    def _load_documents(self) -> List[Dict[str, str]]:
        docs = []
        for path in sorted(self.knowledge_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            title = next((line.replace("#", "").strip() for line in text.splitlines() if line.startswith("#")), path.stem)
            docs.append({"id": path.stem, "title": title, "source": str(path.name), "text": text})
        return docs

    def retrieve(self, query: str) -> List[Dict[str, object]]:
        if not self.documents or self.matrix is None:
            return []
        query_vec = self.vectorizer.transform([query])
        scores = cosine_similarity(query_vec, self.matrix)[0]
        ranked = np.argsort(scores)[::-1][: self.top_k]
        results = []
        for idx in ranked:
            score = float(scores[idx])
            if score <= 0:
                continue
            doc = self.documents[int(idx)]
            snippet = self._best_snippet(doc["text"], query)
            results.append({
                "title": doc["title"],
                "source": doc["source"],
                "score": round(score, 4),
                "snippet": snippet,
            })
        return results

    def _best_snippet(self, text: str, query: str, max_chars: int = 650) -> str:
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        query_terms = {term.lower() for term in query.split() if len(term) > 3}
        best = paragraphs[0] if paragraphs else text
        best_score = -1
        for paragraph in paragraphs:
            lower = paragraph.lower()
            score = sum(1 for term in query_terms if term in lower)
            if score > best_score:
                best = paragraph
                best_score = score
        return best[:max_chars].strip()
