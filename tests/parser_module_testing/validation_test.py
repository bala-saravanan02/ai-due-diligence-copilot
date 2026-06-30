import os
import pytest
from unittest.mock import patch
from core.parser.validator import check_file_size, validate_magic_bytes

class TestCheckFileSize:

    def test_file_within_limit_passes(self, valid_digital_pdf):
        # Should not raise anything
        check_file_size(valid_digital_pdf)

    def test_file_exceeds_limit_raises(self, large_file_pdf):
        with pytest.raises(ValueError) as exc_info:
            check_file_size(large_file_pdf)
        assert "exceeds" in str(exc_info.value).lower()

    def test_error_message_contains_size_info(self, large_file_pdf):
        with pytest.raises(ValueError) as exc_info:
            check_file_size(large_file_pdf)
        # Message should tell user what the limit is
        assert "MB" in str(exc_info.value)

    def test_file_exactly_at_limit_passes(self, tmp_path):
        fake_pdf = tmp_path / "exact_limit.pdf"
        fake_pdf.write_bytes(b"%PDF" + b"0" * (10 * 1024 * 1024 - 4))
        check_file_size(str(fake_pdf))  # should not raise

    def test_file_one_byte_over_limit_raises(self, tmp_path):
        fake_pdf = tmp_path / "one_over.pdf"
        fake_pdf.write_bytes(b"%PDF" + b"0" * (10 * 1024 * 1024))
        with pytest.raises(ValueError):
            check_file_size(str(fake_pdf))


class TestValidateMagicBytes:

    def test_valid_pdf_passes(self, valid_digital_pdf):
        # Should not raise anything
        validate_magic_bytes(valid_digital_pdf)

    def test_non_pdf_file_raises(self, not_a_pdf):
        with pytest.raises(ValueError) as exc_info:
            validate_magic_bytes(not_a_pdf)
        assert "invalid file format" in str(exc_info.value).lower()

    def test_error_message_is_user_friendly(self, not_a_pdf):
        with pytest.raises(ValueError) as exc_info:
            validate_magic_bytes(not_a_pdf)
        assert "PDF" in str(exc_info.value).upper()

    def test_fake_pdf_extension_rejected(self, tmp_path):
        # .exe renamed as .pdf
        fake = tmp_path / "malware.pdf"
        fake.write_bytes(b"MZ\x90\x00")  # Windows EXE magic bytes
        with pytest.raises(ValueError):
            validate_magic_bytes(str(fake))

    def test_scanned_pdf_passes_magic_bytes(self, valid_scanned_pdf):
        # Scanned PDF is still a valid PDF container
        # Magic bytes check must pass even for scanned docs
        validate_magic_bytes(valid_scanned_pdf)