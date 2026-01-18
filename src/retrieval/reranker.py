"""Reranking module to improve retrieval quality."""

from __future__ import annotations

import logging
from typing import List, Tuple

from langchain_core.documents import Document
from langchain_openai import ChatOpenAI

from src.config import get_settings

logger = logging.getLogger(__name__)


async def rerank_documents(
    query: str,
    documents: List[Document],
    top_k: int = 3,
) -> List[Document]:
    """Rerank documents using LLM to improve relevance.

    This is a simple LLM-based reranker. For production,
    consider using Cohere Rerank or a cross-encoder model.

    Args:
        query: The user's question
        documents: Retrieved documents to rerank
        top_k: Number of documents to return after reranking

    Returns:
        Reranked list of documents
    """
    if len(documents) <= top_k:
        return documents

    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.openai_api_key,
        temperature=0,
    )

    # Build prompt for reranking
    doc_texts = []
    for i, doc in enumerate(documents):
        preview = doc.page_content[:300].replace("\n", " ")
        doc_texts.append(f"[{i}] {preview}")

    prompt = f"""Given the question and documents below, return the indices of the {top_k} most relevant documents.
Return ONLY the indices as comma-separated numbers, e.g., "2,0,4"

Question: {query}

Documents:
{chr(10).join(doc_texts)}

Most relevant document indices (most relevant first):"""

    try:
        response = await llm.ainvoke(prompt)
        indices_str = response.content.strip()

        # Parse indices
        indices = []
        for idx in indices_str.split(","):
            idx = idx.strip()
            if idx.isdigit() and int(idx) < len(documents):
                indices.append(int(idx))

        # Return reranked documents
        if indices:
            reranked = [documents[i] for i in indices[:top_k]]
            logger.info(f"Reranked {len(documents)} docs to top {len(reranked)}")
            return reranked

    except Exception as e:
        logger.warning(f"Reranking failed, using original order: {e}")

    return documents[:top_k]


def simple_keyword_boost(
    query: str,
    documents: List[Document],
) -> List[Document]:
    """Simple keyword-based boosting without LLM.

    Boosts documents that contain exact query terms.
    """
    query_terms = set(query.lower().split())

    def score(doc: Document) -> int:
        content_lower = doc.page_content.lower()
        return sum(1 for term in query_terms if term in content_lower)

    scored = [(doc, score(doc)) for doc in documents]
    scored.sort(key=lambda x: x[1], reverse=True)

    return [doc for doc, _ in scored]
