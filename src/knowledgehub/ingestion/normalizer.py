def normalise_documents(documents):
    for doc in documents:
        lines = doc.page_content.splitlines()
        lines = [" ".join(line.split()) for line in lines]
        doc.page_content = "\n".join(lines).strip()

    return documents
