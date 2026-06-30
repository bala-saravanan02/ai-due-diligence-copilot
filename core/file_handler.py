# core/file_handler.py
import os
import uuid
from pathlib import Path
from config.settings import TEMP_DIR


from core.logger_config import setup_logger
logger = setup_logger("FILE-HANDLER")

def save_uploaded_file(uploaded_file) -> str:
    """
    # Save Streamlit uploaded file to temp directory.
    Returns temp file path.
    """
    temp_filename = f"{uuid.uuid4()}.pdf"
    temp_path = TEMP_DIR / temp_filename

    with open(temp_path, "wb") as f:
        f.write(uploaded_file.getbuffer())

    logger.info(f"Temp file saved: {temp_path}")
    return str(temp_path)


def delete_temp_file(temp_path: str) -> None:
    """
    Delete temp file from disk.
    Called in finally block — always runs.
    """
    try:
        if os.path.exists(temp_path):
            os.remove(temp_path)
            logger.info(f"Temp file deleted: {temp_path}")
    except Exception as e:
        logger.warning(f"Failed to delete temp file {temp_path}: {e}")