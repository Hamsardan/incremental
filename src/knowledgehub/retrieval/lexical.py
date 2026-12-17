from langchain_community.retrievers import BM25Retriever

def bm25_retrieve(query, documents, k=8):
    retriever = BM25Retriever.from_documents(documents, k=k)
    return retriever.invoke(query)
