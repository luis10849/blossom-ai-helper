"""PDF and Markdown ingestion pipeline for the knowledge base."""

from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path
from typing import Any, List, Optional

from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

from src.config import get_settings

logger = logging.getLogger(__name__)


def extract_metadata_tags(content: str) -> list[str]:
    """Extract relevant metadata tags from content based on keywords."""
    tags = []
    content_lower = content.lower()

    keyword_tags = {
        "password": ["password", "credential", "reset password"],
        "lockout": ["locked", "lockout", "unlock", "failed attempts"],
        "mfa": ["mfa", "multi-factor", "verification code", "authenticator", "2fa"],
        "device": ["device", "remember this device", "trusted device", "fingerprint"],
        "enrollment": ["enroll", "sign up", "register", "create account"],
        "security": ["security", "fraud", "suspicious", "breach"],
        "phone_banking": ["phone banking", "pin", "touch-tone", "ivr"],
        "back_office": ["magic", "staff", "admin", "back office", "unlock account"],
        "session": ["session", "timeout", "logged out", "expire"],
        "username": ["username", "user id", "login name"],
    }

    for tag, keywords in keyword_tags.items():
        if any(kw in content_lower for kw in keywords):
            tags.append(tag)

    return tags


def extract_section_heading(content: str) -> str | None:
    """Extract the main section heading from content."""
    lines = content.strip().split("\n")
    for line in lines[:5]:
        if line.startswith("#"):
            return line.lstrip("#").strip()
        if line.strip() and not line.startswith("-") and not line.startswith("|"):
            return line.strip()[:100]
    return None


def generate_chunk_id(content: str, source: str, index: int) -> str:
    """Generate a unique ID for a chunk."""
    hash_input = f"{source}:{index}:{content[:100]}"
    return hashlib.md5(hash_input.encode()).hexdigest()


def load_markdown_file(file_path: Path) -> Document:
    """Load a markdown file as a LangChain Document."""
    content = file_path.read_text(encoding="utf-8")
    return Document(
        page_content=content,
        metadata={
            "source": file_path.name,
            "source_path": str(file_path),
            "file_type": "markdown",
        },
    )


def load_pdf_file(file_path: Path) -> list[Document]:
    """Load a PDF file as LangChain Documents (one per page)."""
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(file_path))
        documents = []

        for page_num, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                documents.append(
                    Document(
                        page_content=text,
                        metadata={
                            "source": file_path.name,
                            "source_path": str(file_path),
                            "file_type": "pdf",
                            "page_number": page_num,
                        },
                    )
                )

        return documents
    except Exception as e:
        logger.error(f"Error loading PDF {file_path}: {e}")
        return []


def load_documents(data_dir: Path | None = None) -> list[Document]:
    """Load all documents from the data directory."""
    settings = get_settings()
    data_dir = data_dir or settings.pdfs_dir

    if not data_dir.exists():
        logger.warning(f"Data directory does not exist: {data_dir}")
        return []

    documents = []

    for file_path in data_dir.iterdir():
        if file_path.suffix == ".md":
            logger.info(f"Loading markdown: {file_path.name}")
            documents.append(load_markdown_file(file_path))
        elif file_path.suffix == ".pdf":
            logger.info(f"Loading PDF: {file_path.name}")
            documents.extend(load_pdf_file(file_path))

    logger.info(f"Loaded {len(documents)} documents from {data_dir}")
    return documents


def chunk_documents(
    documents: list[Document],
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[Document]:
    """Split documents into chunks with metadata."""
    settings = get_settings()
    chunk_size = chunk_size or settings.chunk_size
    chunk_overlap = chunk_overlap or settings.chunk_overlap

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=[
            "\n## ",
            "\n### ",
            "\n#### ",
            "\n\n",
            "\n",
            ". ",
            " ",
            "",
        ],
    )

    chunked_documents = []

    for doc in documents:
        chunks = text_splitter.split_documents([doc])

        for idx, chunk in enumerate(chunks):
            chunk_id = generate_chunk_id(
                chunk.page_content, chunk.metadata.get("source", "unknown"), idx
            )

            tags = extract_metadata_tags(chunk.page_content)
            heading = extract_section_heading(chunk.page_content)

            chunk.metadata.update(
                {
                    "chunk_id": chunk_id,
                    "chunk_index": idx,
                    "total_chunks": len(chunks),
                    "tags": ",".join(tags) if tags else "",
                    "section_heading": heading or "",
                    "char_count": len(chunk.page_content),
                }
            )

            chunked_documents.append(chunk)

    logger.info(
        f"Created {len(chunked_documents)} chunks from {len(documents)} documents"
    )
    return chunked_documents


def prepare_documents_for_ingestion(data_dir: Path | None = None) -> list[Document]:
    """Load and chunk all documents for ingestion into the vector store."""
    documents = load_documents(data_dir)
    if not documents:
        logger.warning("No documents found to process")
        return []

    chunks = chunk_documents(documents)
    return chunks


def get_document_stats(chunks: list[Document]) -> dict[str, Any]:
    """Get statistics about the chunked documents."""
    if not chunks:
        return {"total_chunks": 0}

    sources = set()
    all_tags = []
    char_counts = []

    for chunk in chunks:
        sources.add(chunk.metadata.get("source", "unknown"))
        all_tags.extend(chunk.metadata.get("tags", []))
        char_counts.append(chunk.metadata.get("char_count", 0))

    tag_counts = {}
    for tag in all_tags:
        tag_counts[tag] = tag_counts.get(tag, 0) + 1

    return {
        "total_chunks": len(chunks),
        "unique_sources": len(sources),
        "sources": list(sources),
        "avg_chunk_size": sum(char_counts) / len(char_counts) if char_counts else 0,
        "min_chunk_size": min(char_counts) if char_counts else 0,
        "max_chunk_size": max(char_counts) if char_counts else 0,
        "tag_distribution": tag_counts,
    }
