import json
from pathlib import Path
from datetime import date

from langchain_core.documents import Document

REQUIRED = (
    "document_id",
    "source_type",
    "title",
    "version",
    "department",
    "access_level",
)

SOURCE_TYPES = ("policy", "sop", "historical_claim")
ACCESS_LEVELS = ("shared", "claims_officer", "claims_reviewer")

def check_metadata(meta):
    if meta is None:
        return "Metadata not found"

    for field in REQUIRED:
        if not meta.get(field):
            return f"Missing {field}"

    if meta["source_type"] not in SOURCE_TYPES:
        return "Invalid source_type"

    if meta["access_level"] not in ACCESS_LEVELS:
        return "Invalid access_level"

    if meta["source_type"] == "historical_claim":
        date_field = "created_date"
    else:
        date_field = "effective_date"

    if meta.get(date_field):
        try:
            date.fromisoformat(meta[date_field])
        except (ValueError, TypeError):
            return f"Invalid {date_field}"
    return None


def validate_metadata(documents, metadata_path):
    with open(metadata_path, encoding="utf-8") as f:
        records = json.load(f)

    metadata_map = {
        Path(record["file_pdf"]).name: record
        for record in records
    }

    valid = []
    rejected = []
    used_ids = {}

    for doc in documents:
        filename = doc.metadata["file_name"]
        meta = metadata_map.get(filename)

        reason = check_metadata(meta)

        if reason is None:
            document_id = meta["document_id"]

            if document_id in used_ids and used_ids[document_id] != filename:
                reason = "Duplicate document_id"

        if reason:
            if {"file": filename, "reason": reason} not in rejected:
                rejected.append({"file": filename, "reason": reason})
            continue

        used_ids[document_id] = filename

        doc.metadata.update({
            key: value
            for key, value in meta.items()
            if value is not None
        })

        valid.append(doc)

    return valid, rejected
