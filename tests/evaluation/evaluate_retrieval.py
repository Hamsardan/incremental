import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "src"))

from langchain_core.documents import Document
from knowledgehub.ingestion.indexer import get_store
from knowledgehub.retrieval.dense import dense_retrieve
from knowledgehub.retrieval.lexical import bm25_retrieve
from knowledgehub.retrieval.fusion import hybrid_retrieve
from knowledgehub.rag.chain import generate_answer, model

SUBSET = ["Q03", "Q04", "Q07", "Q11", "Q18", "Q19", "Q20"]

# Load questions
questions = json.load(open(ROOT / "data/evaluation/rag_golden_questions.json", encoding="utf-8"))
questions = [q for q in questions if q["id"] in SUBSET]

# Load all chunks once (needed for BM25)
data = get_store().get(include=["documents", "metadatas"])
chunks = [Document(page_content=t, metadata=m) for t, m in zip(data["documents"], data["metadatas"])]


def retrieve(method, question):
    if method == "dense":
        return dense_retrieve(question, 8)
    if method == "bm25":
        return bm25_retrieve(question, chunks, 8)
    return hybrid_retrieve(question, chunks, 8)


def ids(docs):
    return [d.metadata["document_id"] for d in docs]


def faithful(answer, docs):
    context = "\n".join(d.page_content for d in docs)
    reply = model.invoke(
        f"Context:\n{context}\n\nAnswer:\n{answer}\n\n"
        "Is every fact in the answer supported by the context? Reply YES or NO."
    ).content
    return "YES" in reply.upper()


def avg(values):
    return round(sum(values) / len(values), 2) if values else 0


report = {}

for method in ["dense", "bm25", "hybrid"]:
    recall, mrr, citation, faith, abstain = [], [], [], [], []

    for q in questions:
        docs = retrieve(method, q["question"])
        retrieved = ids(docs)
        expected = q["expected_sources"]
        answerable = not q.get("unanswerable", False)

        # Retrieval metrics
        if answerable:
            top5 = set(retrieved[:5])
            recall.append(len(top5 & set(expected)) / len(expected))

            rr = 0
            for rank, doc_id in enumerate(retrieved, 1):
                if doc_id in expected:
                    rr = 1 / rank
                    break
            mrr.append(rr)

        # Answer metrics
        result = generate_answer(q["question"], docs)
        abstain.append(result["abstained"] != answerable)

        if answerable and not result["abstained"]:
            citation.append(len(result["citations"]) > 0 and set(result["citations"]) <= set(retrieved))
            faith.append(faithful(result["answer"], docs))

    report[method] = {
        "recall@5": avg(recall),
        "mrr": avg(mrr),
        "citation_validity": avg(citation),
        "faithfulness": avg(faith),
        "abstention_accuracy": avg(abstain)
    }
    print(method, report[method])

json.dump(report, open(ROOT / "data/evaluation/rag_eval_report.json", "w"), indent=2)