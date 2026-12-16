"""Busca de chamados semelhantes sem enviar dados a provedores externos."""
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def similar_tickets(target, candidates, limit=5):
    """Ordena candidatos por similaridade textual; não sugere resolução sem evidência."""
    rows = [r for r in candidates if r["id"] != target["id"]]
    if not rows:
        return []
    texts = [target["title"] + " " + target["description"]]
    texts += [r["title"] + " " + r["description"] for r in rows]
    matrix = TfidfVectorizer(strip_accents="unicode", analyzer="char_wb",
                             ngram_range=(3, 5), max_features=20000).fit_transform(texts)
    scores = cosine_similarity(matrix[0:1], matrix[1:]).ravel()
    ranked = sorted(enumerate(scores), key=lambda x: (-x[1], rows[x[0]]["id"]))
    return [{"id": rows[i]["id"], "title": rows[i]["title"],
             "state": rows[i]["state"], "score": round(float(score), 3)}
            for i, score in ranked if score >= 0.18][:limit]
