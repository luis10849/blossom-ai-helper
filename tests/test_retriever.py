"""Tests for the retrieval module."""

import pytest
from unittest.mock import MagicMock, patch

from src.retrieval.ingestion import (
    chunk_documents,
    extract_metadata_tags,
    extract_section_heading,
    generate_chunk_id,
    load_documents,
)


class TestMetadataExtraction:
    """Tests for metadata extraction functions."""

    def test_extract_password_tags(self):
        """Test extraction of password-related tags."""
        content = "Password must be 8 characters and contain uppercase letters."
        tags = extract_metadata_tags(content)
        assert "password" in tags

    def test_extract_lockout_tags(self):
        """Test extraction of lockout-related tags."""
        content = "Account is locked after 5 failed attempts. You can unlock it."
        tags = extract_metadata_tags(content)
        assert "lockout" in tags

    def test_extract_mfa_tags(self):
        """Test extraction of MFA-related tags."""
        content = "Enter the verification code from your authenticator app."
        tags = extract_metadata_tags(content)
        assert "mfa" in tags

    def test_extract_multiple_tags(self):
        """Test extraction of multiple tags from content."""
        content = "After lockout, you can reset your password or use MFA to verify."
        tags = extract_metadata_tags(content)
        assert "lockout" in tags
        assert "password" in tags
        assert "mfa" in tags

    def test_no_tags_for_unrelated_content(self):
        """Test that unrelated content returns fewer tags."""
        content = "Thank you for being a valued customer of our bank."
        tags = extract_metadata_tags(content)
        assert len(tags) == 0


class TestSectionHeading:
    """Tests for section heading extraction."""

    def test_extract_markdown_heading(self):
        """Test extraction of markdown heading."""
        content = "## Password Requirements\n\nPasswords must be secure."
        heading = extract_section_heading(content)
        assert heading == "Password Requirements"

    def test_extract_plain_text_heading(self):
        """Test extraction from plain text."""
        content = "Account Lockout Rules\n\nAccounts are locked after failures."
        heading = extract_section_heading(content)
        assert heading == "Account Lockout Rules"

    def test_empty_content(self):
        """Test with empty content."""
        content = ""
        heading = extract_section_heading(content)
        assert heading is None


class TestChunkId:
    """Tests for chunk ID generation."""

    def test_chunk_id_uniqueness(self):
        """Test that different inputs produce different IDs."""
        id1 = generate_chunk_id("content1", "source1", 0)
        id2 = generate_chunk_id("content2", "source1", 0)
        assert id1 != id2

    def test_chunk_id_consistency(self):
        """Test that same inputs produce same ID."""
        id1 = generate_chunk_id("content", "source", 0)
        id2 = generate_chunk_id("content", "source", 0)
        assert id1 == id2

    def test_chunk_id_format(self):
        """Test that chunk ID is a valid hash."""
        chunk_id = generate_chunk_id("content", "source", 0)
        assert len(chunk_id) == 32
        assert chunk_id.isalnum()


class TestDocumentChunking:
    """Tests for document chunking."""

    def test_chunk_documents(self, sample_documents):
        """Test that documents are chunked correctly."""
        chunks = chunk_documents(sample_documents, chunk_size=100, chunk_overlap=20)
        assert len(chunks) >= len(sample_documents)

    def test_chunk_metadata(self, sample_documents):
        """Test that chunks have proper metadata."""
        chunks = chunk_documents(sample_documents, chunk_size=500, chunk_overlap=50)
        for chunk in chunks:
            assert "chunk_id" in chunk.metadata
            assert "chunk_index" in chunk.metadata
            assert "tags" in chunk.metadata


class TestVectorStore:
    """Tests for vector store operations."""

    @pytest.fixture
    def mock_vectorstore(self):
        """Create a mock vector store manager."""
        with patch("src.retrieval.vectorstore.VectorStoreManager") as mock:
            manager = MagicMock()
            manager.similarity_search.return_value = []
            manager.get_collection_stats.return_value = {
                "collection_name": "test",
                "document_count": 0,
            }
            mock.return_value = manager
            yield manager

    def test_similarity_search_returns_documents(self, mock_vectorstore, sample_documents):
        """Test that similarity search returns documents."""
        mock_vectorstore.similarity_search.return_value = sample_documents[:2]

        results = mock_vectorstore.similarity_search("password reset", k=2)

        assert len(results) == 2
        mock_vectorstore.similarity_search.assert_called_once()

    def test_collection_stats(self, mock_vectorstore):
        """Test that collection stats are returned."""
        stats = mock_vectorstore.get_collection_stats()

        assert "collection_name" in stats
        assert "document_count" in stats
