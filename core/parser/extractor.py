
import pdfplumber
from config.settings import(MIN_TEXT_THRESHOLD)
from pdfminer.pdfdocument import PDFPasswordIncorrect,PDFEncryptionError
from pdfminer.pdfparser import PDFSyntaxError
from pdfminer.pdfexceptions import PDFException
from pdfplumber.utils.exceptions import PdfminerException

from core.logger_config import setup_logger
logger = setup_logger("EXTRACTOR")

# The extraction of the text from the pdf takes place in this module
def extract_text_pdfplumber(file_path: str) -> tuple[list[tuple[int, str]],bool]:

    pages_text = []
    is_encrypted = False

    logger.info(f"Starting pdfplumber extraction for {file_path}")
    try:
        with pdfplumber.open(file_path) as pdf:
            if pdf.pages is None or len(pdf.pages) == 0:
                logger.warning("PDF opened but no pages are found")
                return pages_text, is_encrypted
            total_pages = len(pdf.pages)
            logger.info(f"Pdf opened successfully . Total pafges: {total_pages}")

            for page_num, page in enumerate(pdf.pages,start=1):
                try:
                    text = page.extract_text()
                    if text is None:
                        text = ""
                    pages_text.append((page_num, text.strip()))
                    logger.debug(f"Page {page_num} / {total_pages}:"
                                 f"extracted {len(text)} characters")
                except Exception as page_error:
                    logger.warning(f"Page {page_num} extraction failed: {page_error}."
                                   f"skipping page")
                    pages_text.append((page_num,""))

    except (PDFPasswordIncorrect, PDFEncryptionError) as auth_error:
        is_encrypted = True
        msg = (
        "This PDF is password protected. "
        "It cannot be opened due to security policy."
        )
        logger.error(msg)
        raise PermissionError(msg)

    except PdfminerException as e:
        exception_repr = repr(e)

        if "PDFPasswordIncorrect" in exception_repr:
            raise PermissionError(
            "This PDF is password protected."
        )

        msg = (
        f"Failed to open the PDF file. "
        f"The document might be corrupted. "
        f"Error: {exception_repr}"
        )

        logger.error(msg)
        raise RuntimeError(msg)

    except (PDFSyntaxError, PDFException) as structure_error:
        msg = (
        f"Failed to open the PDF file. "
        f"The document might be corrupted. Error: {structure_error}"
        )
        logger.error(msg)
        raise RuntimeError(msg)

    except FileNotFoundError:
        logger.error(f"File not found: {file_path}")
        raise

    except Exception as file_error:
        msg = (
        f"Failed to open the PDF file. "
        f"The document might be corrupted. Error: {repr(file_error)}"
        )
        logger.error(msg)
        raise RuntimeError(msg)
    return pages_text, is_encrypted

#Check for some text to be present inside the document
def is_text_sufficient(pages_text: list[tuple[int, str]]) -> bool:
    total_chars = sum(len(text) for _,text in pages_text)
    logger.debug(f"total extracted characters: {total_chars}")
    return total_chars >= MIN_TEXT_THRESHOLD