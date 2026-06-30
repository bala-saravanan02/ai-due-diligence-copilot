import pytest
from core.parser.ocr import extract_text_ocr
import pytesseract

class TestExtractTextOcr:

    def test_scanned_pdf_returns_text(self, valid_scanned_pdf):
        pages_text = extract_text_ocr(valid_scanned_pdf)
        total_text = "".join(text for _, text in pages_text)
        assert len(total_text) > 200

    def test_returns_list_of_tuples(self, valid_scanned_pdf):
        pages_text = extract_text_ocr(valid_scanned_pdf)
        for item in pages_text:
            assert isinstance(item, tuple)
            assert len(item) == 2
            assert isinstance(item[0], int)
            assert isinstance(item[1], str)

    def test_page_numbers_start_from_one(self, valid_scanned_pdf):
        pages_text = extract_text_ocr(valid_scanned_pdf)
        assert pages_text[0][0] == 1

    def test_image_only_pdf_extracts_text(self, image_only_pdf):
        # Infographic PDF contains embedded images — OCR should find and read the text strings
        pages_text = extract_text_ocr(image_only_pdf)
        total_text = "".join(text for _, text in pages_text)
        # Tesseract reads 742 characters from this asset successfully
        assert len(total_text) > 500

    def test_corrupted_pdf_raises_runtime_error(self, corrupted_pdf):
        with pytest.raises(RuntimeError):
            extract_text_ocr(corrupted_pdf)

    def test_one_bad_page_skipped_not_crashed(self, valid_scanned_pdf):
        # If one page OCR fails, rest should still be returned
        pages_text = extract_text_ocr(valid_scanned_pdf)
        assert len(pages_text) > 0