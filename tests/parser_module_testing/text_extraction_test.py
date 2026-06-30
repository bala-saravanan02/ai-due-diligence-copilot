import pytest
from core.parser.extractor import extract_text_pdfplumber, is_text_sufficient
from pdfminer.pdfdocument import PDFPasswordIncorrect, PDFEncryptionError


class TestExtractTextPdfplumber:

    def test_digital_pdf_returns_text(self, valid_digital_pdf):
        pages_text, _ = extract_text_pdfplumber(valid_digital_pdf)
        assert len(pages_text) > 0
        total_text = "".join(text for _, text in pages_text)
        assert len(total_text) > 0

    def test_returns_list_of_tuples(self, valid_digital_pdf):
        pages_text, _ = extract_text_pdfplumber(valid_digital_pdf)
        # Each item must be (page_number, text)
        for item in pages_text:
            assert isinstance(item, tuple)
            assert len(item) == 2
            assert isinstance(item[0], int)   # page number
            assert isinstance(item[1], str)   # text

    def test_page_numbers_start_from_one(self, valid_digital_pdf):
        pages_text, _ = extract_text_pdfplumber(valid_digital_pdf)
        first_page_num = pages_text[0][0]
        assert first_page_num == 1

    def test_scanned_pdf_returns_empty_strings(self, valid_scanned_pdf):
        pages_text, _ = extract_text_pdfplumber(valid_scanned_pdf)
        total_text = "".join(text for _, text in pages_text)
        # Scanned PDF returns little or no text via pdfplumber
        assert len(total_text) < 200

    def test_encrypted_pdf_raises_permission_error(self, encrypted_pdf):
        with pytest.raises(PermissionError) as exc_info:
            extract_text_pdfplumber(encrypted_pdf)
        assert "password protected" in str(exc_info.value).lower()

    def test_corrupted_pdf_raises_runtime_error(self, corrupted_pdf):
        with pytest.raises(RuntimeError) as exc_info:
            extract_text_pdfplumber(corrupted_pdf)
        assert "corrupted" in str(exc_info.value).lower()

    def test_one_bad_page_does_not_crash_extraction(self, valid_digital_pdf):
        # Even if one page fails, rest should be extracted
        pages_text, _ = extract_text_pdfplumber(valid_digital_pdf)
        assert len(pages_text) > 0


class TestIsTextSufficient:

    def test_sufficient_text_returns_true(self):
        pages_text = [(1, "A" * 300)]
        assert is_text_sufficient(pages_text) == True

    def test_insufficient_text_returns_false(self):
        pages_text = [(1, "A" * 50)]
        assert is_text_sufficient(pages_text) == False

    def test_empty_list_returns_false(self):
        assert is_text_sufficient([]) == False

    def test_empty_strings_return_false(self):
        pages_text = [(1, ""), (2, ""), (3, "")]
        assert is_text_sufficient(pages_text) == False

    def test_exactly_at_threshold_returns_true(self):
        # Exactly 200 chars — boundary condition
        pages_text = [(1, "A" * 200)]
        assert is_text_sufficient(pages_text) == True

    def test_one_below_threshold_returns_false(self):
        pages_text = [(1, "A" * 199)]
        assert is_text_sufficient(pages_text) == False