from langchain_text_splitters import RecursiveCharacterTextSplitter

def chunk_documents(documents, chunk_size, overlap):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=overlap
    )
    return splitter.split_documents(documents)
