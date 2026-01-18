"""Tests for the API layer."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from fastapi.testclient import TestClient


@pytest.fixture
def mock_agent():
    """Mock the agent for API testing."""
    with patch("src.api.routes.run_agent", new_callable=AsyncMock) as mock:
        mock.return_value = {
            "answer": "You can unlock your account by waiting 30 minutes or contacting support.",
            "citations": [
                {
                    "source": "login_security_items.md",
                    "content": "Account lockout duration is 30 minutes.",
                    "page_number": None,
                    "section": "Lockout Rules",
                }
            ],
            "tool_calls": [],
            "intent": "account_lockout",
            "is_in_scope": True,
            "error": None,
        }
        yield mock


@pytest.fixture
def mock_vectorstore():
    """Mock the vector store for API testing."""
    with patch("src.api.routes.VectorStoreManager") as mock:
        manager = MagicMock()
        manager.get_collection_stats.return_value = {
            "collection_name": "test",
            "document_count": 100,
            "persist_dir": "./test_db",
        }
        mock.return_value = manager
        yield manager


@pytest.fixture
def client(mock_vectorstore):
    """Create a test client."""
    from src.api.main import app

    with TestClient(app) as client:
        yield client


class TestHealthEndpoint:
    """Tests for the health endpoint."""

    def test_health_check(self, client, mock_vectorstore):
        """Test health check returns 200."""
        response = client.get("/api/v1/health")

        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "version" in data
        assert "components" in data

    def test_health_check_includes_components(self, client, mock_vectorstore):
        """Test health check includes component statuses."""
        response = client.get("/api/v1/health")
        data = response.json()

        assert "vectorstore" in data["components"]


class TestChatEndpoint:
    """Tests for the chat endpoint."""

    def test_chat_success(self, client, mock_agent):
        """Test successful chat request."""
        response = client.post(
            "/api/v1/chat",
            json={
                "message": "I got locked out of my account",
                "session_id": None,
                "user_type": "member",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert "answer" in data
        assert "citations" in data
        assert "timing_ms" in data
        assert data["intent"] == "account_lockout"

    def test_chat_with_session_id(self, client, mock_agent):
        """Test chat with session ID."""
        response = client.post(
            "/api/v1/chat",
            json={
                "message": "How do I reset my password?",
                "session_id": "test-session-123",
                "user_type": "member",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == "test-session-123"

    def test_chat_empty_message(self, client):
        """Test chat with empty message returns validation error."""
        response = client.post(
            "/api/v1/chat",
            json={
                "message": "",
                "session_id": None,
                "user_type": "member",
            },
        )

        assert response.status_code == 422

    def test_chat_too_long_message(self, client):
        """Test chat with message exceeding max length."""
        response = client.post(
            "/api/v1/chat",
            json={
                "message": "x" * 2001,
                "session_id": None,
                "user_type": "member",
            },
        )

        assert response.status_code == 422

    def test_chat_includes_timing(self, client, mock_agent):
        """Test that chat response includes timing information."""
        response = client.post(
            "/api/v1/chat",
            json={
                "message": "What are the password rules?",
            },
        )

        data = response.json()
        assert "timing_ms" in data
        assert isinstance(data["timing_ms"], int)
        assert data["timing_ms"] >= 0


class TestStatsEndpoint:
    """Tests for the stats endpoint."""

    def test_get_stats(self, client, mock_vectorstore):
        """Test getting vector store stats."""
        response = client.get("/api/v1/stats")

        assert response.status_code == 200
        data = response.json()
        assert "collection_name" in data
        assert "document_count" in data


class TestAPIModels:
    """Tests for API request/response models."""

    def test_chat_request_validation(self):
        """Test ChatRequest model validation."""
        from src.api.models import ChatRequest

        request = ChatRequest(message="Test message")
        assert request.message == "Test message"
        assert request.session_id is None
        assert request.user_type == "member"

    def test_chat_request_user_type(self):
        """Test ChatRequest user type validation."""
        from src.api.models import ChatRequest

        request = ChatRequest(message="Test", user_type="staff")
        assert request.user_type == "staff"

    def test_chat_response_model(self):
        """Test ChatResponse model."""
        from src.api.models import ChatResponse

        response = ChatResponse(
            answer="Test answer",
            citations=[],
            tool_calls=[],
            intent="general_security",
            is_in_scope=True,
            timing_ms=150,
        )

        assert response.answer == "Test answer"
        assert response.timing_ms == 150

    def test_citation_model(self):
        """Test Citation model."""
        from src.api.models import Citation

        citation = Citation(
            source="test.md",
            content="Test content",
            page_number=1,
            section="Test Section",
        )

        assert citation.source == "test.md"
        assert citation.page_number == 1
