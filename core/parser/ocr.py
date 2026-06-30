import fitz
from dotenv import load_dotenv
import pytesseract
import os
from PIL import Image
from core.logger_config import setup_logger
logger = setup_logger("OCR")

load_dotenv()

tesseract_cmd = os.getenv("TESSERACT_CMD")

if not tesseract_cmd:
    raise RuntimeError("TESSERACT_CMD not found in environment variables")

pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

#Fourth Validation:  OCR fallback via pymupdf + pytesseract
def extract_text_ocr(file_path: str) -> list[tuple[int, str]]:

    pages_text = []
    logger.info(f"Initiating OCR fallback for {file_path}")
    try:
        doc = fitz.open(file_path)
        total_pages = len(doc)

        for page_num in range(total_pages):
            try:
                page = doc[page_num]

                mat = fitz.Matrix(300 / 72, 300 / 72)
                pix = page.get_pixmap(matrix = mat)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

                text = pytesseract.image_to_string(img)
                pages_text.append((page_num + 1, text.strip()))
                logger.debug(f"OCR Page {page_num + 1} / {total_pages}:"
                             f"extracted {len(text)} characters")
            except Exception as page_error:
                logger.warning(f"OCR failed on page {page_num +1}: {page_error}"
                               f"skipping page.")
                pages_text.append((page_num + 1, ""))
        doc.close()
    except Exception as ocr_error:
        msg = f"OCR engine failed entirely: {ocr_error}"
        logger.error(msg)
        raise RuntimeError(msg)
    return pages_text