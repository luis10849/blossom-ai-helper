"""Pytest configuration and fixtures."""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault("CHROMA_PERSIST_DIR", "./test_chroma_db")
os.environ.setdefault("CHROMA_COLLECTION_NAME", "test_collection")


@pytest.fixture
def sample_documents():
    """Sample documents for testing."""
    from langchain_core.documents import Document

    return [
        Document(
            page_content="Password must be 8-20 characters with uppercase, lowercase, number, and special character.",
            metadata={
                "source": "login_security_items.md",
                "chunk_id": "test-1",
                "tags": ["password", "security"],
            },
        ),
        Document(
            page_content="Account is locked after 5 failed login attempts. Lockout duration is 30 minutes.",
            metadata={
                "source": "login_security_items.md",
                "chunk_id": "test-2",
                "tags": ["lockout", "security"],
            },
        ),
        Document(
            page_content="MFA verification codes expire after 10 minutes. Maximum 3 attempts allowed.",
            metadata={
                "source": "personal_banking_training.md",
                "chunk_id": "test-3",
                "tags": ["mfa", "security"],
            },
        ),
    ]


@pytest.fixture
def sample_query():
    """Sample user query for testing."""
    return "I got locked out after entering the wrong password. Can I unlock myself?"


@pytest.fixture
def mock_settings(monkeypatch):
    """Mock settings for testing."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-api-key")
    monkeypatch.setenv("CHROMA_PERSIST_DIR", "./test_chroma_db")
    monkeypatch.setenv("CHROMA_COLLECTION_NAME", "test_collection")
