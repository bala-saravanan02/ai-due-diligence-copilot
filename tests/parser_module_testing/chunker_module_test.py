from core.parser.chunk import chunk_pages, check_token_count
from core.parser.models import DocumentChunk


class TestChunkPages:

    def test_basic_chunking_works(self):
        pages_text = [(1, "A" * 3000)]
        chunks = chunk_pages(pages_text, "test.pdf", is_ocr=False)
        assert len(chunks) > 1

    def test_chunk_size_respected(self):
        pages_text = [(1, "A" * 3000)]
        chunks = chunk_pages(pages_text, "test.pdf", is_ocr=False)
        for chunk in chunks:
            assert len(chunk.text) <= 1000

    def test_overlap_exists_between_chunks(self):
        text = "ABCDEFGHIJ" * 200   # 2000 chars
        pages_text = [(1, text)]
        chunks = chunk_pages(pages_text, "test.pdf", is_ocr=False)
        # End of chunk N should appear at start of chunk N+1
        if len(chunks) > 1:
            end_of_first = chunks[0].text[-100:]
            start_of_second = chunks[1].text[:100]
            assert end_of_first == start_of_second

    def test_chunk_carries_page_number(self):
        pages_text = [(3, "A" * 1500)]
        chunks = chunk_pages(pages_text, "test.pdf", is_ocr=False)
        for chunk in chunks:
            assert chunk.page_number == 3

    def test_chunk_carries_source_file(self):
        pages_text = [(1, "A" * 1500)]
        chunks = chunk_pages(pages_text, "pitch_deck.pdf", is_ocr=False)
        for chunk in chunks:
            assert chunk.source_file == "pitch_deck.pdf"

    def test_is_ocr_flag_propagated(self):
        pages_text = [(1, "A" * 1500)]
        chunks = chunk_pages(pages_text, "scanned.pdf", is_ocr=True)
        for chunk in chunks:
            assert chunk.is_ocr == True

    def test_chunk_index_is_sequential(self):
        pages_text = [(1, "A" * 5000)]
        chunks = chunk_pages(pages_text, "test.pdf", is_ocr=False)
        for i, chunk in enumerate(chunks):
            assert chunk.chunk_index == i

    def test_empty_pages_skipped(self):
        pages_text = [(1, ""), (2, "   "), (3, "A" * 1500)]
        chunks = chunk_pages(pages_text, "test.pdf", is_ocr=False)
        # Only page 3 has content
        for chunk in chunks:
            assert chunk.page_number == 3

    def test_multi_page_chunking(self):
        pages_text = [(1, "A" * 2000), (2, "B" * 2000)]
        chunks = chunk_pages(pages_text, "test.pdf", is_ocr=False)
        page_numbers = set(c.page_number for c in chunks)
        assert 1 in page_numbers
        assert 2 in page_numbers


class TestCheckTokenCount:

    def test_within_limit_returns_all_chunks(self):
        chunks = [
            DocumentChunk(i, "A" * 100, 1, "test.pdf")
            for i in range(10)
        ]
        result, warning = check_token_count(chunks)
        assert len(result) == 10
        assert warning is None

    def test_exceeds_limit_truncates(self):
        # 100k tokens = 400k chars — create chunks exceeding that
        chunks = [
            DocumentChunk(i, "A" * 1000, 1, "test.pdf")
            for i in range(500)   # 500k chars = 125k tokens
        ]
        result, warning = check_token_count(chunks)
        assert len(result) < 500
        assert warning is not None

    def test_truncation_warning_message(self):
        chunks = [
            DocumentChunk(i, "A" * 1000, 1, "test.pdf")
            for i in range(500)
        ]
        _, warning = check_token_count(chunks)
        assert "truncat" in warning.lower()

    def test_no_warning_when_within_limit(self):
        chunks = [
            DocumentChunk(i, "A" * 100, 1, "test.pdf")
            for i in range(5)
        ]
        _, warning = check_token_count(chunks)
        assert warning is None