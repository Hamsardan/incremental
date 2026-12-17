from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

def rag_query(question,documents,history):
    
    context = "\n\n".join(
        f"Document: {doc.metadata['document_id']}, "
        f"Page: {doc.metadata.get('page_label', 'N/A')}, "
        f"Type: {doc.metadata['source_type']}\n"
        f"{doc.page_content}"
        for doc in documents
    )

    prompt = ChatPromptTemplate.from_template("""
    You are KnowledgeHub, a helpful insurance claims assistant.

    Rules:
    - Respond naturally to greetings, introductions and casual conversation.
    - Use conversation history to remember details shared by the user.
    - For insurance policy, claims and procedure questions, answer only from the supplied context.
    - Cite document ID and page for factual claims.
    - Distinguish policies, SOPs and historical claims.
    - Historical claims are examples, not policy rules.
    - Never invent claim details.
    - If an insurance question cannot be answered from the context, respond:
    INSUFFICIENT_INFORMATION

    Conversation History: {history}

    Context: {context}

    Question: {question}""")

    model = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite"
    )
    chain=prompt|model|StrOutputParser()
    answer = chain.invoke({
        "history": history,
        "context": context,
        "question": question
    })

    return {
        "answer": answer,
        "citations": [doc.metadata["document_id"] for doc in documents],
        "retrieved_chunks": documents,
        "abstained": "INSUFFICIENT_INFORMATION" in answer
    }
