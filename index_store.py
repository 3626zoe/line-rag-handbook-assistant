"""Store a locally built FAISS index and JSON passages together, without pickle."""
import json
import os
import tempfile
from pathlib import Path
from zipfile import ZipFile

import faiss
from langchain_community.docstore.in_memory import InMemoryDocstore
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
import numpy as np

from common import INDEX_DIR

ARCHIVE = INDEX_DIR / "handbook.zip"


def save_index(db, model):
    """Publish a complete checkpoint only after both archive members are written."""
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    passages = []
    for position in range(db.index.ntotal):
        doc = db.docstore.search(db.index_to_docstore_id[position])
        passages.append({"page": doc.metadata["page"], "text": doc.page_content})

    with tempfile.NamedTemporaryFile(dir=INDEX_DIR, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        with ZipFile(path, "w") as archive:
            archive.writestr("index.faiss", faiss.serialize_index(db.index).tobytes())
            data = {"embedding_model": model, "passages": passages}
            archive.writestr("passages.json", json.dumps(data, ensure_ascii=False))
        os.replace(path, ARCHIVE)
    finally:
        path.unlink(missing_ok=True)


def load_index(embeddings, model):
    """Load an archive built by ingest.py on this machine."""
    if not ARCHIVE.is_file():
        raise FileNotFoundError("Build the local index with python ingest.py first.")
    with ZipFile(ARCHIVE) as archive:
        data = json.loads(archive.read("passages.json"))
        if data["embedding_model"] != model:
            raise ValueError("Embedding model changed. Rebuild the index.")
        buffer = np.frombuffer(archive.read("index.faiss"), dtype=np.uint8)
        index = faiss.deserialize_index(buffer)
    docs = {str(i): Document(page_content=row["text"], metadata={"page": row["page"]})
            for i, row in enumerate(data["passages"])}
    if len(docs) != index.ntotal:
        raise ValueError("Index and passage counts differ. Rebuild the index.")
    mapping = {i: str(i) for i in range(index.ntotal)}
    return FAISS(embeddings, index, InMemoryDocstore(docs), mapping)
