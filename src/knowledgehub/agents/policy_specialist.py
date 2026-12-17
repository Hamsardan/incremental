from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from knowledgehub.config.settings import settings

llm = ChatGoogleGenerativeAI(model=settings.chat_model)

prompt = ChatPromptTemplate.from_template("""
You are a motor insurance Policy Specialist.

Analyze the claim, deterministic coverage result and retrieved policy passages.

Rules:
- Use only the provided information.
- Identify applicable clauses, exclusions and conflicts.
- Cite document IDs and page numbers.
- Never change the coverage tool's result.
- Do not calculate repair estimates.
- Do not approve or reject claims.
- If evidence is insufficient, state what is missing.

Claim:
{claim}

Coverage Result:
{coverage}

Policy Documents:
{documents}
""")

chain = prompt | llm | StrOutputParser()


def policy_specialist(state):
    documents = [
        doc for doc in state["retrieved_evidence"]
        if doc["source_type"] == "policy"
    ]

    result = chain.invoke({
        "claim": state["claim"],
        "coverage": state["policy_result"],
        "documents": documents
    })

    return {"policy_findings": result}