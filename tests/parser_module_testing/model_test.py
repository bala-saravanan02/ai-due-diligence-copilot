from core.parser.models import DocumentChunk, ParsedDocument


class TestDocumentChunk:

    def test_chunk_creation_with_all_fields(self):
        chunk = DocumentChunk(
            chunk_index=0,
            text="Sample text from pitch deck.",
            page_number=1,
            source_file="pitch_deck.pdf",
            is_ocr=False
        )
        assert chunk.chunk_index == 0
        assert chunk.text == "Sample text from pitch deck."
        assert chunk.page_number == 1
        assert chunk.source_file == "pitch_deck.pdf"
        assert chunk.is_ocr == False

    def test_chunk_default_is_ocr_false(self):
        # is_ocr defaults to False — digital PDF assumption
        chunk = DocumentChunk(
            chunk_index=0,
            text="text",
            page_number=1,
            source_file="file.pdf"
        )
        assert chunk.is_ocr == False

    def test_chunk_ocr_flag_true(self):
        chunk = DocumentChunk(
            chunk_index=1,
            text="OCR extracted text",
            page_number=2,
            source_file="scanned.pdf",
            is_ocr=True
        )
        assert chunk.is_ocr == True


class TestParsedDocument:

    def test_parsed_document_creation(self):
        chunks = [
            DocumentChunk(0, "chunk one", 1, "file.pdf"),
            DocumentChunk(1, "chunk two", 1, "file.pdf"),
        ]
        doc = ParsedDocument(
            file_name="file.pdf",
            total_pages=5,
            total_chunks=2,
            is_ocr=False,
            chunks=chunks,
            warnings=[]
        )
        assert doc.file_name == "file.pdf"
        assert doc.total_pages == 5
        assert doc.total_chunks == 2
        assert doc.is_ocr == False
        assert len(doc.chunks) == 2
        assert len(doc.warnings) == 0

    def test_parsed_document_default_empty_lists(self):
        # chunks and warnings default to empty list
        doc = ParsedDocument(
            file_name="file.pdf",
            total_pages=0,
            total_chunks=0,
            is_ocr=False
        )
        assert doc.chunks == []
        assert doc.warnings == []

    def test_parsed_document_with_warnings(self):
        doc = ParsedDocument(
            file_name="scanned.pdf",
            total_pages=3,
            total_chunks=10,
            is_ocr=True,
            warnings=["OCR used. Accuracy may vary."]
        )
        assert len(doc.warnings) == 1
        assert doc.is_ocr == True