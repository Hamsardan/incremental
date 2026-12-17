from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from collections import Counter
from knowledgehub.config.settings import settings

embeddings = GoogleGenerativeAIEmbeddings(
        model="gemini-embedding-001"
    )

def get_store():
    store = Chroma(
        collection_name="knowledgehub_claims",
        embedding_function=embeddings,
        persist_directory=settings.chroma_directory
    )
    return store

def index_documents(chunks):
    counts = {}
    ids = []

    for chunk in chunks:
        doc_id = chunk.metadata["document_id"]
        i = counts.get(doc_id, 0)

        ids.append(f"{doc_id}-chunk-{i}")
        counts[doc_id] = i + 1
        
    store=get_store()
    store.add_documents(chunks, ids=ids)

    return store

def get_ingestion_report():
    store = get_store()
    data = store.get(include=["metadatas"])

    return {
        "total_chunks": len(data["ids"]),
        "source_counts": dict(Counter(
            m["source_type"] for m in data["metadatas"]
        ))
    }
