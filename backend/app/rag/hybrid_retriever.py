"""Hybrid RAG layer combining PyMuPDF/pypdf extraction, ChromaDB semantic vectors, BM25 keyword search, and Groq Q&A."""

from pathlib import Path
import re
from typing import Any
from docx import Document as DocxDocument
import numpy as np
from pypdf import PdfReader
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.analytics import Document, DocumentChunk

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

try:
    import chromadb
    from chromadb.utils import embedding_functions
except ImportError:
    chromadb = None
    embedding_functions = None

SUPPORTED_DOC_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


def extract_document_pages(file_path: str | Path, file_type: str) -> list[tuple[int | None, str]]:
    """Extract text content grouped by page from PDF (PyMuPDF/pypdf), DOCX, TXT, or MD."""
    path = Path(file_path)
    ext = f".{file_type.lower().lstrip('.')}"
    if ext == ".pdf":
        pages: list[tuple[int | None, str]] = []
        if fitz is not None:
            with fitz.open(str(path)) as pdf_doc:
                for idx, page in enumerate(pdf_doc, start=1):
                    text = (page.get_text("text") or "").strip()
                    if text:
                        pages.append((idx, text))
            return pages
        reader = PdfReader(str(path))
        for idx, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                pages.append((idx, text))
        return pages

    if ext == ".docx":
        doc = DocxDocument(str(path))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        joined = "\n\n".join(paragraphs)
        return [(None, joined)] if joined else []

    if ext in (".txt", ".md"):
        for enc in ("utf-8", "utf-8-sig", "latin-1"):
            try:
                text = path.read_text(encoding=enc).strip()
                return [(None, text)] if text else []
            except UnicodeDecodeError:
                continue
        raise ValueError("Unable to decode text document.")

    raise ValueError(f"Unsupported document type: {file_type}")


def chunk_document_pages(
    pages: list[tuple[int | None, str]],
    chunk_size: int = 850,
    overlap: int = 140,
) -> list[dict[str, Any]]:
    """Split extracted pages into overlapping, sentence-friendly chunks with page metadata."""
    chunks: list[dict[str, Any]] = []
    chunk_idx = 0
    for page_num, text in pages:
        cleaned = re.sub(r"\s+", " ", text).strip()
        if not cleaned:
            continue
        start = 0
        while start < len(cleaned):
            end = min(len(cleaned), start + chunk_size)
            if end < len(cleaned):
                # Prefer breaking on a sentence boundary near the end of the window
                boundary = max(cleaned.rfind(". ", start + chunk_size // 2, end), cleaned.rfind(" ", start + chunk_size // 2, end))
                if boundary > start:
                    end = boundary + 1
            slice_text = cleaned[start:end].strip()
            if slice_text:
                chunks.append(
                    {
                        "chunk_index": chunk_idx,
                        "page_number": page_num,
                        "content": slice_text,
                    }
                )
                chunk_idx += 1
            if end >= len(cleaned):
                break
            start = max(end - overlap, start + 1)
    return chunks


def _tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9_]+", text.lower()) if len(t) > 1]


class HybridRAGRetriever:
    """Combines ChromaDB dense vector search and BM25Okapi keyword search via Reciprocal Rank Fusion."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._chroma_client = None
        self._embed_fn = None

    def _get_chroma_collection(self, user_id: int, project_id: int):
        if chromadb is None:
            return None
        if self._chroma_client is None:
            persist_dir = Path(self.settings.chroma_persist_directory)
            if not persist_dir.is_absolute():
                persist_dir = (Path(__file__).resolve().parents[2] / persist_dir).resolve()
            persist_dir.mkdir(parents=True, exist_ok=True)
            self._chroma_client = chromadb.PersistentClient(path=str(persist_dir))
        if self._embed_fn is None and embedding_functions is not None:
            try:
                self._embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
                    model_name=self.settings.hf_embedding_model
                )
            except Exception:
                # Built-in ONNX all-MiniLM-L6-v2 fallback when sentence-transformers isn't installed
                self._embed_fn = embedding_functions.DefaultEmbeddingFunction()

        col_name = f"insightflow_u{user_id}_p{project_id}"
        return self._chroma_client.get_or_create_collection(
            name=col_name,
            embedding_function=self._embed_fn,
            metadata={"hnsw:space": "cosine"},
        )

    def get_configuration(self) -> dict[str, Any]:
        return {
            "embedding_model": self.settings.hf_embedding_model,
            "vector_store": "chromadb" if chromadb is not None else "unavailable",
            "keyword_engine": "bm25-okapi",
            "fusion": "reciprocal-rank-fusion",
            "pdf_extractor": "pymupdf" if fitz is not None else "pypdf",
            "persist_directory": self.settings.chroma_persist_directory,
        }

    def index_document_chunks(
        self,
        user_id: int,
        project_id: int,
        document: Document,
        chunks: list[DocumentChunk],
    ) -> None:
        """Store chunk embeddings and metadata in the project-isolated ChromaDB collection."""
        if not chunks:
            return
        collection = self._get_chroma_collection(user_id, project_id)
        if collection is None:
            return
        ids = [f"doc_{document.id}_chunk_{c.chunk_index}" for c in chunks]
        documents = [c.content for c in chunks]
        metadatas = [
            {
                "user_id": int(user_id),
                "project_id": int(project_id),
                "document_id": int(document.id),
                "document_name": document.name,
                "chunk_index": int(c.chunk_index),
                "page_number": int(c.page_number) if c.page_number is not None else -1,
            }
            for c in chunks
        ]
        # Upsert in batches of 100
        for i in range(0, len(ids), 100):
            collection.upsert(
                ids=ids[i : i + 100],
                documents=documents[i : i + 100],
                metadatas=metadatas[i : i + 100],
            )

    def delete_document_vectors(self, user_id: int, project_id: int, document_id: int) -> None:
        """Remove a deleted document's vectors from ChromaDB."""
        try:
            collection = self._get_chroma_collection(user_id, project_id)
            if collection is not None:
                collection.delete(where={"document_id": int(document_id)})
        except Exception:
            pass

    def search_project_documents(
        self,
        db: Session,
        user_id: int,
        project_id: int,
        query: str,
        top_k: int = 5,
        document_ids: list[int] | None = None,
    ) -> list[dict[str, Any]]:
        """Execute Semantic (ChromaDB) + Keyword (BM25Okapi) search and fuse with RRF."""
        if not query or not query.strip():
            return []

        q_obj = (
            db.query(DocumentChunk, Document)
            .join(Document, DocumentChunk.document_id == Document.id)
            .filter(
                DocumentChunk.user_id == user_id,
                DocumentChunk.project_id == project_id,
            )
        )
        if document_ids:
            q_obj = q_obj.filter(Document.id.in_(document_ids))
        rows = q_obj.all()
        if not rows:
            return []

        chunk_lookup: dict[str, tuple[DocumentChunk, Document]] = {
            f"doc_{doc.id}_chunk_{chunk.chunk_index}": (chunk, doc) for chunk, doc in rows
        }

        # ------------------------------------------------------------------
        # A. BM25 Keyword Search
        # ------------------------------------------------------------------
        tokenized_corpus = [_tokenize(chunk.content) for chunk, _ in rows]
        query_tokens = _tokenize(query)
        bm25_ranks: dict[str, int] = {}
        bm25_scores_map: dict[str, float] = {}

        if query_tokens and any(tokenized_corpus):
            bm25 = BM25Okapi(tokenized_corpus)
            raw_scores = bm25.get_scores(query_tokens)
            # BM25Okapi IDF can be <= 0 on tiny 1-2 chunk documents; fall back to token overlap in that case
            if float(np.max(raw_scores)) <= 0:
                q_set = set(query_tokens)
                raw_scores = np.array(
                    [float(len(q_set & set(toks))) for toks in tokenized_corpus],
                    dtype=float,
                )
            max_bm25 = float(np.max(raw_scores)) if len(raw_scores) and np.max(raw_scores) > 0 else 1.0
            ordered_idx = np.argsort(raw_scores)[::-1]
            rank = 1
            for idx in ordered_idx:
                sc = float(raw_scores[int(idx)])
                if sc <= 0:
                    continue
                chunk, doc = rows[int(idx)]
                key = f"doc_{doc.id}_chunk_{chunk.chunk_index}"
                bm25_ranks[key] = rank
                bm25_scores_map[key] = round(sc / max_bm25, 4)
                rank += 1
                if rank > top_k * 3:
                    break

        # ------------------------------------------------------------------
        # B. Semantic Search via ChromaDB (with TF-IDF cosine fallback if offline)
        # ------------------------------------------------------------------
        semantic_ranks: dict[str, int] = {}
        semantic_scores_map: dict[str, float] = {}
        try:
            collection = self._get_chroma_collection(user_id, project_id)
            if collection is not None and collection.count() > 0:
                where_filter = {"document_id": {"$in": [int(d) for d in document_ids]}} if document_ids else None
                n_res = min(max(top_k * 3, 10), collection.count())
                res = collection.query(
                    query_texts=[query],
                    n_results=n_res,
                    where=where_filter,
                    include=["distances"],
                )
                ids_list = (res.get("ids") or [[]])[0]
                dists_list = (res.get("distances") or [[]])[0]
                for r_idx, (cid, dist) in enumerate(zip(ids_list, dists_list), start=1):
                    if cid not in chunk_lookup:
                        continue
                    sim = max(0.0, min(1.0, 1.0 - float(dist)))
                    semantic_ranks[cid] = r_idx
                    semantic_scores_map[cid] = round(sim, 4)
        except Exception:
            pass

        if not semantic_ranks:
            try:
                corpus_texts = [chunk.content for chunk, _ in rows]
                vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
                mat = vec.fit_transform(corpus_texts + [query])
                sims = cosine_similarity(mat[:-1], mat[-1]).flatten()
                ordered_sem = np.argsort(sims)[::-1]
                s_rank = 1
                for idx in ordered_sem:
                    sim = float(sims[int(idx)])
                    if sim <= 0.01:
                        continue
                    chunk, doc = rows[int(idx)]
                    key = f"doc_{doc.id}_chunk_{chunk.chunk_index}"
                    semantic_ranks[key] = s_rank
                    semantic_scores_map[key] = round(sim, 4)
                    s_rank += 1
                    if s_rank > top_k * 3:
                        break
            except ValueError:
                pass

        # ------------------------------------------------------------------
        # C. Reciprocal Rank Fusion (RRF)
        # ------------------------------------------------------------------
        rrf_k = 60
        candidate_keys = set(bm25_ranks.keys()) | set(semantic_ranks.keys())
        if not candidate_keys:
            return []

        fused: list[tuple[float, str]] = []
        for key in candidate_keys:
            rrf_score = 0.0
            if key in semantic_ranks:
                rrf_score += 1.0 / (rrf_k + semantic_ranks[key])
            if key in bm25_ranks:
                rrf_score += 1.0 / (rrf_k + bm25_ranks[key])
            fused.append((rrf_score, key))

        fused.sort(key=lambda x: x[0], reverse=True)
        max_rrf = fused[0][0] if fused and fused[0][0] > 0 else 1.0

        results: list[dict[str, Any]] = []
        for rrf_val, key in fused[:top_k]:
            chunk, doc = chunk_lookup[key]
            in_sem = key in semantic_ranks
            in_bm25 = key in bm25_ranks
            method = "both" if (in_sem and in_bm25) else ("semantic" if in_sem else "bm25")
            matched = [
                tok for tok in set(query_tokens) if re.search(rf"\b{re.escape(tok)}\b", chunk.content.lower())
            ]
            results.append(
                {
                    "document_id": doc.id,
                    "document_name": doc.name,
                    "file_type": doc.file_type,
                    "chunk_index": chunk.chunk_index,
                    "page_number": chunk.page_number,
                    "score": round(rrf_val / max_rrf, 4),
                    "semantic_score": semantic_scores_map.get(key, 0.0),
                    "bm25_score": bm25_scores_map.get(key, 0.0),
                    "retrieval_method": method,
                    "matched_terms": matched,
                    "excerpt": chunk.content[:600] + ("..." if len(chunk.content) > 600 else ""),
                }
            )
        return results
