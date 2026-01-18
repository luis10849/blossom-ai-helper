#!/usr/bin/env python3
"""Data ingestion script for the knowledge base."""

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import get_settings
from src.retrieval.ingestion import (
    get_document_stats,
    prepare_documents_for_ingestion,
)
from src.retrieval.vectorstore import VectorStoreManager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> int:
    """Run the ingestion pipeline."""
    settings = get_settings()

    logger.info("Starting document ingestion pipeline")
    logger.info(f"Data directory: {settings.pdfs_dir}")
    logger.info(f"Vector store: {settings.chroma_persist_dir}")

    if not settings.pdfs_dir.exists():
        logger.error(f"Data directory does not exist: {settings.pdfs_dir}")
        return 1

    logger.info("Loading and chunking documents...")
    chunks = prepare_documents_for_ingestion()

    if not chunks:
        logger.error("No documents were processed")
        return 1

    stats = get_document_stats(chunks)
    logger.info(f"Document statistics:")
    logger.info(f"  - Total chunks: {stats['total_chunks']}")
    logger.info(f"  - Unique sources: {stats['unique_sources']}")
    logger.info(f"  - Sources: {', '.join(stats['sources'])}")
    logger.info(f"  - Avg chunk size: {stats['avg_chunk_size']:.0f} chars")
    logger.info(f"  - Tag distribution: {stats['tag_distribution']}")

    logger.info("Initializing vector store...")
    manager = VectorStoreManager()

    existing_stats = manager.get_collection_stats()
    if existing_stats["document_count"] > 0:
        logger.info(
            f"Existing collection has {existing_stats['document_count']} documents"
        )
        logger.info("Resetting collection for fresh ingestion...")
        manager.reset()

    logger.info("Adding documents to vector store...")
    ids = manager.add_documents(chunks)
    logger.info(f"Added {len(ids)} documents to vector store")

    final_stats = manager.get_collection_stats()
    logger.info(f"Final collection stats: {final_stats}")

    logger.info("Testing retrieval...")
    test_query = "How do I reset my password?"
    results = manager.similarity_search(test_query, k=3)
    logger.info(f"Test query: '{test_query}'")
    for i, doc in enumerate(results, 1):
        logger.info(f"  Result {i}: {doc.metadata.get('source', 'unknown')} - {doc.page_content[:100]}...")

    logger.info("Ingestion complete!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
