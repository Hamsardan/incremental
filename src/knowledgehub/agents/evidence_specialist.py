from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from knowledgehub.config.settings import settings

llm = ChatGoogleGenerativeAI(model=settings.chat_model)

prompt = ChatPromptTemplate.from_template("""
You are a motor insurance Evidence Specialist.

Analyze the claim's available evidence and retrieved SOP passages.

Rules:
- Identify required, available and missing evidence.
- Recommend the next process step.
- Cite SOP document IDs and page numbers.
- Use only supplied claim facts and SOP passages.
- Do not decide policy coverage.
- Do not approve or reject claims.

Claim:
{claim}

SOP Documents:
{documents}
""")

chain = prompt | llm | StrOutputParser()


def evidence_specialist(state):
    documents = [
        doc for doc in state["retrieved_evidence"]
        if doc["source_type"] == "sop"
    ]

    result = chain.invoke({
        "claim": state["claim"],
        "documents": documents
    })

    return {"evidence_findings": result}