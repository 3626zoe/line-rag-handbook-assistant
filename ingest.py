"""Build a local retrieval index from the configured handbook PDF."""
import time

from langchain_community.document_loaders import PyPDFLoader
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_voyageai import VoyageAIEmbeddings
from voyageai.error import RateLimitError

from common import CFG, ROOT
from index_store import save_index


def embed_with_retry(operation):
    """Retry a rate-limited batch up to ten total attempts."""
    for attempt in range(1, 11):
        try:
            return operation()
        except RateLimitError:
            if attempt == 10:
                raise
            print("Voyage rate limit reached. Retrying in 65 seconds.", flush=True)
            time.sleep(65)


def main():
    """Embed page-preserving chunks in batches and checkpoint every ten batches."""
    pages = PyPDFLoader(str(ROOT / CFG["pdf_path"])).load()
    splitter = RecursiveCharacterTextSplitter(chunk_size=CFG["chunk_size"],
                                              chunk_overlap=CFG["chunk_overlap"])
    chunks = splitter.split_documents(pages)
    if not chunks:
        raise ValueError("The PDF contains no extractable text.")
    size = CFG["ingest_batch_size"]
    model = CFG["embedding_model"]
    embeddings = VoyageAIEmbeddings(model=model, batch_size=size)
    print(f"Loaded {len(pages)} pages and {len(chunks)} passages.")
    db = None
    for number, start in enumerate(range(0, len(chunks), size), 1):
        batch = chunks[start:start + size]
        if db is None:
            db = embed_with_retry(lambda: FAISS.from_documents(batch, embeddings))
        else:
            embed_with_retry(lambda: db.add_documents(batch))
        print(f"Batch {number}: {db.index.ntotal} passages indexed.", flush=True)
        if number % 10 == 0 or start + size >= len(chunks):
            save_index(db, model)
    print("Index complete.")


if __name__ == "__main__":
    main()
