# tests/test_llm_client.py

import json
import pytest
from unittest.mock import Mock, patch
from groq import AuthenticationError, APITimeoutError, RateLimitError, APIConnectionError

from core.llm_client import call_llm_with_tools, _get_groq_client


SAMPLE_SCHEMA = {
    "type": "object",
    "properties": {
        "sentiment": {"type": "string"},
        "reason": {"type": "string"}
    },
    "required": ["sentiment", "reason"]
}


def make_mock_response(tool_arguments: dict):
    """Helper to build a fake Groq response with a tool call."""
    mock_tool_call = Mock()
    mock_tool_call.function.arguments = json.dumps(tool_arguments)

    mock_message = Mock()
    mock_message.tool_calls = [mock_tool_call]

    mock_choice = Mock()
    mock_choice.message = mock_message

    mock_response = Mock()
    mock_response.choices = [mock_choice]

    return mock_response


class TestGetGroqClient:

    def test_missing_api_key_raises_value_error(self, monkeypatch):
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        with pytest.raises(ValueError) as exc_info:
            _get_groq_client()
        assert "GROQ_API_KEY" in str(exc_info.value)

    def test_valid_api_key_creates_client(self, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "fake-key-for-test")
        client = _get_groq_client()
        assert client is not None


class TestCallLlmWithTools:

    @patch("core.llm_client._get_groq_client")
    def test_successful_call_returns_dict(self, mock_get_client):
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = make_mock_response(
            {"sentiment": "positive", "reason": "Great product"}
        )
        mock_get_client.return_value = mock_client

        result = call_llm_with_tools(
            system_prompt="You are a sentiment analyzer.",
            user_prompt="I love this!",
            tool_schema=SAMPLE_SCHEMA,
            tool_name="analyze_sentiment"
        )

        assert result["sentiment"] == "positive"
        assert result["reason"] == "Great product"

    @patch("core.llm_client._get_groq_client")
    def test_no_tool_call_raises_value_error(self, mock_get_client):
        mock_message = Mock()
        mock_message.tool_calls = None

        mock_choice = Mock()
        mock_choice.message = mock_message

        mock_response = Mock()
        mock_response.choices = [mock_choice]

        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_get_client.return_value = mock_client

        with pytest.raises(ValueError) as exc_info:
            call_llm_with_tools(
                system_prompt="test",
                user_prompt="test",
                tool_schema=SAMPLE_SCHEMA,
                tool_name="analyze_sentiment"
            )
        assert "did not return a tool call" in str(exc_info.value).lower()

    @patch("core.llm_client._get_groq_client")
    def test_malformed_json_raises_value_error(self, mock_get_client):
        mock_tool_call = Mock()
        mock_tool_call.function.arguments = "{not valid json"

        mock_message = Mock()
        mock_message.tool_calls = [mock_tool_call]

        mock_choice = Mock()
        mock_choice.message = mock_message

        mock_response = Mock()
        mock_response.choices = [mock_choice]

        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_get_client.return_value = mock_client

        with pytest.raises(ValueError) as exc_info:
            call_llm_with_tools(
                system_prompt="test",
                user_prompt="test",
                tool_schema=SAMPLE_SCHEMA,
                tool_name="analyze_sentiment"
            )
        assert "malformed json" in str(exc_info.value).lower()

    @patch("core.llm_client._get_groq_client")
    def test_authentication_error_fails_fast_no_retry(self, mock_get_client):
        mock_client = Mock()
        mock_client.chat.completions.create.side_effect = AuthenticationError(
            "Invalid API key", response=Mock(), body=None
        )
        mock_get_client.return_value = mock_client

        with pytest.raises(AuthenticationError):
            call_llm_with_tools(
                system_prompt="test",
                user_prompt="test",
                tool_schema=SAMPLE_SCHEMA,
                tool_name="analyze_sentiment"
            )

        # Should only be called ONCE — no retries on auth failure
        assert mock_client.chat.completions.create.call_count == 1

    @patch("core.llm_client.time.sleep", return_value=None)  # skip real waiting
    @patch("core.llm_client._get_groq_client")
    def test_timeout_retries_then_succeeds(self, mock_get_client, mock_sleep):
        mock_client = Mock()
        mock_client.chat.completions.create.side_effect = [
            APITimeoutError(request=Mock()),
            APITimeoutError(request=Mock()),
            make_mock_response({"sentiment": "neutral", "reason": "ok"})
        ]
        mock_get_client.return_value = mock_client

        result = call_llm_with_tools(
            system_prompt="test",
            user_prompt="test",
            tool_schema=SAMPLE_SCHEMA,
            tool_name="analyze_sentiment"
        )

        assert result["sentiment"] == "neutral"
        assert mock_client.chat.completions.create.call_count == 3

    @patch("core.llm_client.time.sleep", return_value=None)
    @patch("core.llm_client._get_groq_client")
    def test_all_retries_exhausted_raises_runtime_error(self, mock_get_client, mock_sleep):
        mock_client = Mock()
        mock_client.chat.completions.create.side_effect = APITimeoutError(request=Mock())
        mock_get_client.return_value = mock_client

        with pytest.raises(RuntimeError) as exc_info:
            call_llm_with_tools(
                system_prompt="test",
                user_prompt="test",
                tool_schema=SAMPLE_SCHEMA,
                tool_name="analyze_sentiment"
            )

        assert "failed after" in str(exc_info.value).lower()
        # Should attempt exactly LLM_MAX_RETRIES times (3)
        assert mock_client.chat.completions.create.call_count == 3

    @patch("core.llm_client.time.sleep", return_value=None)
    @patch("core.llm_client._get_groq_client")
    def test_rate_limit_retries(self, mock_get_client, mock_sleep):
        mock_client = Mock()
        mock_client.chat.completions.create.side_effect = [
            RateLimitError("Rate limited", response=Mock(), body=None),
            make_mock_response({"sentiment": "positive", "reason": "recovered"})
        ]
        mock_get_client.return_value = mock_client

        result = call_llm_with_tools(
            system_prompt="test",
            user_prompt="test",
            tool_schema=SAMPLE_SCHEMA,
            tool_name="analyze_sentiment"
        )

        assert result["sentiment"] == "positive"

    @patch("core.llm_client._get_groq_client")
    def test_unsupported_provider_raises_not_implemented(self, mock_get_client, monkeypatch):
        monkeypatch.setattr("core.llm_client.LLM_PROVIDER", "openai")

        with pytest.raises(NotImplementedError):
            call_llm_with_tools(
                system_prompt="test",
                user_prompt="test",
                tool_schema=SAMPLE_SCHEMA,
                tool_name="analyze_sentiment"
            )


# ─────────────────────────────────────────
# REAL API integration test — run manually only
# Mark with @pytest.mark.integration and skip by default
# ─────────────────────────────────────────

@pytest.mark.integration
class TestRealGroqIntegration:

    def test_real_api_call_returns_valid_structure(self):
        """
        This test makes a REAL call to Groq.
        Run manually with: uv run pytest tests/test_llm_client.py -m integration -v
        Requires valid GROQ_API_KEY in .env
        """
        result = call_llm_with_tools(
            system_prompt="You are a sentiment analyzer.",
            user_prompt="This product completely changed how I work. Love it!",
            tool_schema=SAMPLE_SCHEMA,
            tool_name="analyze_sentiment"
        )

        assert "sentiment" in result
        assert "reason" in result
        assert result["sentiment"] in ["positive", "negative", "neutral"]