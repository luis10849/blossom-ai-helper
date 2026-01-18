"""ChromaDB vector store wrapper for document storage and retrieval."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

import chromadb
from chromadb.config import Settings as ChromaSettings
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings

from src.config import get_settings

logger = logging.getLogger(__name__)


class VectorStoreManager:
    """Manages ChromaDB vector store operations."""

    def __init__(self, persist_dir: Optional[str] = None, collection_name: Optional[str] = None):
        """Initialize the vector store manager."""
        settings = get_settings()
        self.persist_dir = persist_dir or settings.chroma_persist_dir
        self.collection_name = collection_name or settings.chroma_collection_name
        self._vectorstore: Optional[Chroma] = None
        self._embeddings: Optional[OpenAIEmbeddings] = None

    @property
    def embeddings(self) -> OpenAIEmbeddings:
        """Get the embeddings model (lazy initialization)."""
        if self._embeddings is None:
            settings = get_settings()
            self._embeddings = OpenAIEmbeddings(
                model=settings.embedding_model,
                openai_api_key=settings.openai_api_key,
            )
        return self._embeddings

    @property
    def vectorstore(self) -> Chroma:
        """Get the vector store (lazy initialization)."""
        if self._vectorstore is None:
            self._vectorstore = self._load_or_create_vectorstore()
        return self._vectorstore

    def _load_or_create_vectorstore(self) -> Chroma:
        """Load existing vector store or create a new one."""
        persist_path = Path(self.persist_dir)
        persist_path.mkdir(parents=True, exist_ok=True)

        logger.info(f"Initializing ChromaDB at {persist_path}")

        client = chromadb.PersistentClient(
            path=str(persist_path),
            settings=ChromaSettings(anonymized_telemetry=False),
        )

        vectorstore = Chroma(
            client=client,
            collection_name=self.collection_name,
            embedding_function=self.embeddings,
        )

        return vectorstore

    def add_documents(self, documents: list) -> list:
        """Add documents to the vector store."""
        if not documents:
            logger.warning("No documents to add")
            return []

        ids = [doc.metadata.get("chunk_id", str(i)) for i, doc in enumerate(documents)]

        logger.info(f"Adding {len(documents)} documents to vector store")
        self.vectorstore.add_documents(documents=documents, ids=ids)
        logger.info(f"Successfully added {len(documents)} documents")

        return ids

    def similarity_search(
        self,
        query: str,
        k: Optional[int] = None,
        filter_dict: Optional[dict] = None,
    ) -> list:
        """Search for similar documents."""
        settings = get_settings()
        k = k or settings.retrieval_top_k

        logger.debug(f"Searching for: '{query[:50]}...' with k={k}")

        if filter_dict:
            results = self.vectorstore.similarity_search(
                query=query,
                k=k,
                filter=filter_dict,
            )
        else:
            results = self.vectorstore.similarity_search(
                query=query,
                k=k,
            )

        logger.debug(f"Found {len(results)} results")
        return results

    def similarity_search_with_score(
        self,
        query: str,
        k: Optional[int] = None,
        filter_dict: Optional[dict] = None,
    ) -> list:
        """Search for similar documents with relevance scores."""
        settings = get_settings()
        k = k or settings.retrieval_top_k

        logger.debug(f"Searching with scores for: '{query[:50]}...'")

        if filter_dict:
            results = self.vectorstore.similarity_search_with_score(
                query=query,
                k=k,
                filter=filter_dict,
            )
        else:
            results = self.vectorstore.similarity_search_with_score(
                query=query,
                k=k,
            )

        return results

    def search_by_tags(
        self,
        query: str,
        tags: list,
        k: Optional[int] = None,
    ) -> list:
        """Search with tag filtering."""
        filter_dict = {"tags": {"$in": tags}} if tags else None
        return self.similarity_search(query=query, k=k, filter_dict=filter_dict)

    def get_collection_stats(self) -> dict:
        """Get statistics about the collection."""
        collection = self.vectorstore._collection
        count = collection.count()

        return {
            "collection_name": self.collection_name,
            "document_count": count,
            "persist_dir": self.persist_dir,
        }

    def delete_collection(self) -> None:
        """Delete the entire collection."""
        logger.warning(f"Deleting collection: {self.collection_name}")
        try:
            client = chromadb.PersistentClient(path=self.persist_dir)
            client.delete_collection(self.collection_name)
            self._vectorstore = None
            logger.info("Collection deleted successfully")
        except Exception as e:
            logger.error(f"Error deleting collection: {e}")
            raise

    def reset(self) -> None:
        """Reset the vector store (delete and recreate)."""
        self.delete_collection()
        self._vectorstore = self._load_or_create_vectorstore()


def get_retriever(
    search_type: str = "similarity",
    search_kwargs: Optional[dict] = None,
):
    """Get a LangChain retriever from the vector store."""
    manager = VectorStoreManager()
    search_kwargs = search_kwargs or {"k": get_settings().retrieval_top_k}

    return manager.vectorstore.as_retriever(
        search_type=search_type,
        search_kwargs=search_kwargs,
    )
