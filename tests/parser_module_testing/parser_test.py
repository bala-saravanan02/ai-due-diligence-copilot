# tests/parser/test_parser.py

import pytest
from core.parser.pdf_parser import parse_pdf
from core.parser.models import ParsedDocument
from unittest.mock import patch

class TestParsePdf:

    def test_valid_digital_pdf_returns_parsed_document(self, valid_digital_pdf):
        result = parse_pdf(valid_digital_pdf)
        assert isinstance(result, ParsedDocument)

    def test_digital_pdf_has_chunks(self, valid_digital_pdf):
        result = parse_pdf(valid_digital_pdf)
        assert result.total_chunks > 0
        assert len(result.chunks) > 0

    def test_digital_pdf_is_not_ocr(self, valid_digital_pdf):
        result = parse_pdf(valid_digital_pdf)
        assert result.is_ocr == False

    def test_digital_pdf_has_no_warnings(self, valid_digital_pdf):
        result = parse_pdf(valid_digital_pdf)
        assert len(result.warnings) == 0

    def test_scanned_pdf_uses_ocr(self, valid_scanned_pdf):
        result = parse_pdf(valid_scanned_pdf)
        assert result.is_ocr == True

    def test_scanned_pdf_still_returns_chunks(self, valid_scanned_pdf):
        result = parse_pdf(valid_scanned_pdf)
        assert result.total_chunks > 0

    def test_encrypted_pdf_raises_permission_error(self, encrypted_pdf):
        with pytest.raises(PermissionError) as exc_info:
            parse_pdf(encrypted_pdf)
        assert "password protected" in str(exc_info.value).lower()

    def test_corrupted_pdf_raises_runtime_error(self, corrupted_pdf):
        with pytest.raises(RuntimeError):
            parse_pdf(corrupted_pdf)

    def test_oversized_file_raises_value_error(self, large_file_pdf):
        with pytest.raises(ValueError) as exc_info:
            parse_pdf(large_file_pdf)
        assert "exceeds" in str(exc_info.value).lower()


    def test_large_text_pdf_has_truncation_warning(self, large_text_pdf):
        result = parse_pdf(large_text_pdf)
        assert any("truncat" in w.lower() for w in result.warnings)

    def test_file_name_in_result(self, valid_digital_pdf):
        result = parse_pdf(valid_digital_pdf)
        assert result.file_name == "valid_digital.pdf"

    def test_total_pages_is_positive(self, valid_digital_pdf):
        result = parse_pdf(valid_digital_pdf)
        assert result.total_pages > 0

    def test_chunk_metadata_correct(self, valid_digital_pdf):
        result = parse_pdf(valid_digital_pdf)
        for chunk in result.chunks:
            assert chunk.source_file == "valid_digital.pdf"
            assert chunk.page_number >= 1
            assert chunk.chunk_index >= 0
            assert len(chunk.text) > 0
    def test_image_only_pdf_extracts_text(self, image_only_pdf):
        # Update this test since Tesseract successfully extracts text from image_only_pdf now!
        parsed_doc = parse_pdf(image_only_pdf)
        assert parsed_doc.is_ocr is True
        assert len(parsed_doc.chunks) > 0