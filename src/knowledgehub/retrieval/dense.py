from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from knowledgehub.ingestion.indexer import get_store

def dense_retrieve(query, k):
    store=get_store()
    return store.similarity_search(query, k=k)
