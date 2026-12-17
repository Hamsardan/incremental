from knowledgehub.retrieval.dense import dense_retrieve
from knowledgehub.retrieval.lexical import bm25_retrieve

def hybrid_retrieve(query, documents, k):
    dense = dense_retrieve(query, k)
    bm25 = bm25_retrieve(query, documents, k)

    scores = {}
    chunks = {}

    for results in [dense, bm25]:
        for rank, doc in enumerate(results, 1):
            key = (doc.metadata["document_id"], doc.page_content)

            scores[key] = scores.get(key, 0) + 1 / (60 + rank)
            chunks[key] = doc

    ranked = sorted(scores, key=scores.get, reverse=True)

    return [chunks[key] for key in ranked[:k]]
