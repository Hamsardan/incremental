from knowledgehub.config.permissions import allowed_levels

def filter_documents(documents, role):
    return [d for d in documents if d.metadata.get("access_level") in allowed_levels(role)]