from pathlib import Path
from langchain_community.document_loaders import PyPDFLoader


def load_documents(folder):
    documents = []
    errors = []

    for path in sorted(Path(folder).rglob("*.pdf")):
        try:
            loader = PyPDFLoader(str(path))
            pages = loader.load()

            if not pages or not any(page.page_content.strip() for page in pages):
                errors.append({"file": path.name, "reason": "Empty document"})
                continue

            for page in pages:
                page.metadata["file_name"] = path.name
                page.metadata["source_group"] = path.parent.name

            documents.extend(pages)

        except Exception as e:
            errors.append({"file": path.name, "reason": str(e)})

    return documents, errors
