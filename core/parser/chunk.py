from config.settings import (CHUNK_SIZE,CHUNK_OVERLAP,MAX_TOKENS_ALLOWED)
from core.parser.models import DocumentChunk,ParsedDocument
from loguru import logger 
from typing import Optional

from core.logger_config import setup_logger
logger = setup_logger("CHUNKER")

#Chunking with Page Metadata
def chunk_pages(pages_text: list[tuple[int,str]], file_name: str, is_ocr: bool) -> list[DocumentChunk]:
    chunks=[]
    chunk_index=0

    for page_num, text in pages_text:
        if not text.strip():
            continue

        start = 0
        while start < len(text):
            end = start + CHUNK_SIZE
            chunk_text = text[start:end].strip()

            if chunk_text:
                chunks.append(DocumentChunk(chunk_index = chunk_index,
                                            text=chunk_text,
                                            page_number = page_num,
                                            source_file = file_name,
                                            is_ocr = is_ocr))
                chunk_index +=1
                logger.debug(f"Chunk {chunk_index} created:"
                             f"page {page_num}, {len(chunk_text)} chars.")
                
                start +=(CHUNK_SIZE - CHUNK_OVERLAP)
    logger.info(f"Chunking complete. Total chunks created: {len(chunks)}" )
    return chunks

#This ensures the tokens used is within the limit
def check_token_count(chunks: list[DocumentChunk]) -> tuple[list[DocumentChunk], Optional[str]]:

    total_chars = sum(len(c.text) for c in chunks)
    estimated_tokens = total_chars // 4

    logger.debug(f"Estimated token count: {estimated_tokens}")
    warning = None 

    if estimated_tokens > MAX_TOKENS_ALLOWED:
        warning = (f"Document is very large consuming  {estimated_tokens} truncating some info to maintain the context window")
        logger.warning(warning)

        truncated = []
        running_tokens = 0
        for chunk in chunks:
            chunk_tokens = len(chunk.text)
            if running_tokens + chunk_tokens > MAX_TOKENS_ALLOWED:
                break
            truncated.append(chunk)
            running_tokens +=chunk_tokens
        return truncated, warning
    return chunks, warning

