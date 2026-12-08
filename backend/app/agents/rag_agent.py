"""RAG Agent: retrieves relevant document chunks and citations scoped to the active project."""

import time
from typing import Any
from sqlalchemy.orm import Session

from app.rag.hybrid_retriever import HybridRAGRetriever


class RAGAgent:
    """Executes hybrid lexical + TF-IDF search over project documents."""

    def __init__(self) -> None:
        self.retriever = HybridRAGRetriever()

    def run(
        self,
        question: str,
        db: Session,
        user_id: int,
        project_id: int,
        top_k: int = 5,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        citations = self.retriever.search_project_documents(
            db=db,
            user_id=user_id,
            project_id=project_id,
            query=question,
            top_k=top_k,
        )
        duration_ms = int((time.perf_counter() - started) * 1000)
        return {
            "agent": "RAGAgent",
            "executed_tools": [
                {
                    "tool": "hybrid_document_search",
                    "args": {"query": question[:120], "top_k": top_k},
                    "status": "success",
                    "duration_ms": duration_ms,
                }
            ],
            "citations": citations,
            "duration_ms": duration_ms,
        }
