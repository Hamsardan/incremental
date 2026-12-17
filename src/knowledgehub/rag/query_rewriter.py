from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from knowledgehub.config.settings import settings

model = ChatGoogleGenerativeAI(model=settings.chat_model)

prompt = ChatPromptTemplate.from_template("""
Rewrite the follow-up question as a standalone search query using the conversation.
Keep it short. Do not answer it. If it is already standalone, return it unchanged.

Conversation:
{history}

Follow-up question: {question}

Standalone query:
""")

chain = prompt | model | StrOutputParser()


def rewrite_query(question, history):
    if not history:
        return question

    recent = history[-settings.history_window:]
    text = "\n".join(f"{role}: {content}" for role, content in recent)

    return chain.invoke({"history": text, "question": question}).strip()
