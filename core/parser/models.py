from dataclasses import dataclass, field

@dataclass
class DocumentChunk:
    chunk_index: int
    text: str
    page_number: int
    source_file: str
    is_ocr: bool = False

@dataclass
class ParsedDocument:
    file_name: str
    total_pages: int
    total_chunks: int
    is_ocr: bool
    chunks: list[DocumentChunk] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
