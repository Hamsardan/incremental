from langchain_core.documents import Document
from knowledgehub.ingestion.indexer import get_store
from knowledgehub.retrieval.fusion import hybrid_retrieve
from knowledgehub.retrieval.filters import filter_documents
from knowledgehub.rag.query_rewriter import rewrite_query
from knowledgehub.rag.chain import rag_query
from knowledgehub.memory.conversation import get_history, save_message, check_session
from knowledgehub.config.permissions import PERMISSIONS


data = get_store().get(include=["documents", "metadatas"])
documents = [Document(page_content=text, metadata=meta) for text, meta in zip(data["documents"], data["metadatas"])]

def answer_question(question, session_id, role, user_id):
    if role not in PERMISSIONS:
        return {"answer": "Access denied.", "citations": [], "abstained": True}

    if not check_session(user_id, session_id):
        return {
            "answer": "Invalid session.",
            "citations": [],
            "abstained": True
        }
    history= get_history(session_id)
    rewritten = rewrite_query(question,history)

    document = hybrid_retrieve(rewritten, documents, k=8)
    document = filter_documents(document, role)

    result = rag_query(question, document,history)

    save_message(session_id, "user", question)
    save_message(session_id, "assistant", result["answer"])

    return {
        "answer": result["answer"],
        "citations": result["citations"],
        "abstained": result["abstained"],
        "rewritten_query": rewritten,
        "applied_filters": {"role": role}
    }