import os
from pathlib import Path
from core.parser.validator import check_file_size, validate_magic_bytes
from core.parser.extractor import extract_text_pdfplumber, is_text_sufficient
from core.parser.ocr import extract_text_ocr
from core.parser.chunk import chunk_pages,check_token_count
from core.parser.models import ParsedDocument



from core.logger_config import setup_logger
logger = setup_logger("PDF-PARSER")


def parse_pdf(file_path: str) -> ParsedDocument:

    file_name = Path(file_path).name
    warnings = []
    is_ocr = False

    # File path validation is done at the entry of the file itself
    logger.info(f"----------------PDF parser started for------------: {file_path}")
    if not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
        msg = "No readable content found in the document"
        logger.error(msg)
        raise ValueError(msg)
    
    
    # Prevention of submitting a large file in GBs prevented by proper validation.
    check_file_size(file_path)

    
    # Ensuring that the uploaded file is a valid pdf file format with the help of the magic bytes 
    validate_magic_bytes(file_path)

    # Dealing of scanned and unscanned documents with proper message handling  
    try:
        pages_text, _ = extract_text_pdfplumber(file_path)
        logger.info("pdfplumber extraction completed")
    except PermissionError:
        raise
    except RuntimeError as e:
        logger.warning(f"pdfplumber extraction failed: {e}"
                       f"Treating as empty - routing directly to ocr fallback")
        pages_text = []


    # Routing to the ocr model , in case of the file is a scanned one 
    if not is_text_sufficient(pages_text):
        logger.warning("Extracted text is below threshold . Routing to OCR engine")
        try:
            pages_text = extract_text_ocr(file_path)
            is_ocr = True
            ocr_warning = ("Scanned PDF detected , Using the ocr model for the extraction of text")
            warnings.append(ocr_warning)
            logger.warning(ocr_warning)
        except RuntimeError as ocr_error:
            msg=(f"Both pdfplumber and ocr extraction is failed | "
                 f"The document is corrupted | "
                 f"error: {ocr_error}")
            logger.error(msg)
            raise RuntimeError(msg)
    

    # If ocr extraction returns empty., means that it  is an empty document 
    if not is_text_sufficient(pages_text):
        msg = "No readable content found in the document"
        logger.error(msg)
        raise ValueError(msg)

    # Chunking process begins after the successful extraction of text from the pitch deck 
    chunks = chunk_pages(pages_text,file_name, is_ocr)

    # Ensuring the token usage is within the limit, which is based on the model choosen 
    chunks, token_warning = check_token_count(chunks)
    if token_warning:
        warnings.append(token_warning)
    
    # Successful storage of the chunks after created under the parseddocument class 
    parsed_doc = ParsedDocument(file_name=file_name,total_pages=len(pages_text),
                                total_chunks=len(chunks),is_ocr=is_ocr,chunks=chunks,warnings=warnings)
    logger.info(f"PDF parsing is completed successfully"
                f"Pages: {len(pages_text)} | "
                f"Chunks: {len(chunks)} | "
                f"OCR used: {is_ocr} | "
                f"warnings: {len(warnings)}"
    )

    logger.info(f"{'='*50}")
    return parsed_doc



