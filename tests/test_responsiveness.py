from unittest.mock import MagicMock, patch

import pytest
import app
from src.gemini_service import GeminiService
from src.comparison import compare_documents


def test_summary_reuse_and_document_change():
    with patch.object(app, "st") as ui, patch.object(app, "extract_text_from_pdf", return_value=("study", 1)), patch.object(app, "summarize_text", return_value="summary") as summarize, patch.object(app, "answer_question", return_value="answer") as answer:
        ui.session_state = {}
        ui.columns.return_value = (MagicMock(), MagicMock())
        upload = ui.file_uploader.return_value
        upload.getvalue.return_value = b"first"
        ui.text_input.return_value = "How many?"
        ui.button.side_effect = [True, False, True, False, False]
        app.render_single_document_section()
        app.render_single_document_section()
        summarize.assert_called_once_with("study")
        answer.assert_called_once_with("study", "How many?")
        upload.getvalue.return_value = b"second"
        app.render_single_document_section()
        assert "summary" not in ui.session_state


def test_timeout(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture")
    with patch("src.gemini_service.genai.Client") as client:
        service = GeminiService()
        assert client.call_args.kwargs["http_options"].timeout == 30000
        request = service.client.models.generate_content
        request.side_effect = TimeoutError()
        with pytest.raises(RuntimeError, match="timed out"):
            service.generate("test")
        assert request.call_count == 1


def test_comparison():
    with patch.object(GeminiService, "__init__", return_value=None), patch.object(GeminiService, "generate", side_effect=["first snapshot", "second snapshot", "report"]) as generate:
        assert compare_documents("a", "b") == "report"
        for snapshot in ("first snapshot", "second snapshot"):
            assert snapshot in generate.call_args.args[0]

