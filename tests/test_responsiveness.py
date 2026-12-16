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
    import json

    with patch("src.comparison.GeminiService") as client:
        generate = client.return_value.generate
        generate.return_value = "report"
        assert compare_documents("A" * 15001, "B" * 15002, "a.pdf", "b.pdf") == "report"
        generate.assert_called_once()
        docs = json.loads(generate.call_args.args[0].splitlines()[-1])
        for label in ("A", "B"):
            assert docs[label] == {"filename": label.lower() + ".pdf", "excerpt": label * 15000}


@pytest.mark.parametrize("a,b", [("", "text"), ("text", "  ")])
def test_empty_comparison(a, b):
    with patch("src.comparison.GeminiService") as client:
        with pytest.raises(ValueError, match="No text"):
            compare_documents(a, b)
        client.assert_not_called()


def test_source_comparison():
    with patch("src.comparison.GeminiService") as client:
        client.return_value.generate.side_effect = RuntimeError("private detail")
        report = compare_documents("Study\nMethod: randomized", "Study\nMethod: observational")
        assert "Source comparison only" in report and "private detail" not in report
        assert "| Same | Study | Study |" in report
        assert "| Changed |" in report and "randomized" in report and "observational" in report
