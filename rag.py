"""Retrieve handbook passages, generate a Chinese answer and format PDF references."""
from langchain.chat_models import init_chat_model
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_voyageai import VoyageAIEmbeddings

from common import CFG
from index_store import load_index


def load_retriever():
    """Use the same Voyage model for handbook and question embeddings."""
    model = CFG["embedding_model"]
    db = load_index(VoyageAIEmbeddings(model=model), model)
    return db.as_retriever(search_kwargs={"k": CFG["top_k"]})


def load_chain():
    """Build the question-answering function shared by the CLI and webhook."""
    retriever = load_retriever()
    prompt = ChatPromptTemplate.from_messages([
        ("system", CFG["system_prompt"] + "\n【檢索內容】\n{context}"),
        ("human", "{question}"),
    ])
    chain = prompt | init_chat_model(CFG["llm_model"]) | StrOutputParser()

    def answer(question):
        """Return the generated text and the unique, one-based retrieved pages."""
        docs = retriever.invoke(question)
        context = "\n\n".join(f"[p.{d.metadata['page'] + 1}] {d.page_content}" for d in docs)
        text = chain.invoke({"context": context, "question": question})
        return text, sorted({d.metadata["page"] + 1 for d in docs})

    return answer


def format_reply(text, pages):
    """Append retrieved page numbers when the answer has supporting context."""
    if "找不到相關內容" in text or not pages:
        return text
    return text + "\n\n來源：" + ", ".join(f"p.{page}" for page in pages)
