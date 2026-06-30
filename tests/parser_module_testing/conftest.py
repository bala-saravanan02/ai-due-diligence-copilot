import pytest
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"


@pytest.fixture
def valid_digital_pdf():
    return str(FIXTURES_DIR / "valid_digital.pdf")


@pytest.fixture
def valid_scanned_pdf():
    return str(FIXTURES_DIR / "valid_scanned.pdf")


@pytest.fixture
def encrypted_pdf():
    return str(FIXTURES_DIR / "encrypted.pdf")


@pytest.fixture
def corrupted_pdf():
    return str(FIXTURES_DIR / "corrupted.pdf")


@pytest.fixture
def empty_pdf():
    return str(FIXTURES_DIR / "empty.pdf")


@pytest.fixture
def large_file_pdf():
    return str(FIXTURES_DIR / "large_file.pdf")


@pytest.fixture
def not_a_pdf():
    return str(FIXTURES_DIR / "not_a_pdf.txt")


@pytest.fixture
def image_only_pdf():
    return str(FIXTURES_DIR / "image_only.pdf")


@pytest.fixture
def large_text_pdf():
    return str(FIXTURES_DIR / "large_text.pdf")