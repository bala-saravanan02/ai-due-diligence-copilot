import os
from config.settings import (MAX_FILE_SIZE_MB, PDF_MAGIC_BYTES)

from core.logger_config import setup_logger
logger = setup_logger("VALIDATOR")

# Checking for the file size limit 
def check_file_size(file_path: str) -> None:

    # Gives the size of the file in MBs
    size_bytes = os.path.getsize(file_path) 
    size_mb = size_bytes / (1024 * 1024)

    logger.debug(f"file size check: {size_mb: .2f} MB for {file_path} ")

    
    if size_mb > MAX_FILE_SIZE_MB:
        msg = (f"file size: {size_mb: .2f} MB exceeds the max file size {MAX_FILE_SIZE_MB} MB limit")
        logger.error(msg)
        raise ValueError(msg)
    logger.info(f"File size check passed: {size_mb: .2f} MB")


# Magic Bytes Validation 
def validate_magic_bytes(file_path: str) -> None:

    logger.debug(f"Magic bytes check for the {file_path}")
    try:
        with open(file_path, "rb") as f:
            header = f.read(4)
    except FileNotFoundError:
        msg = f"File not found at path: {file_path}"
        logger.error(msg)
        raise FileNotFoundError(msg)
    except PermissionError:
        msg = f"Permission denied when accessing file: {file_path}"
        logger.error(msg)
        raise PermissionError(msg)
    except IOError as e:
        msg = f"Failed to read file due to I/O error: {str(e)}"
        logger.error(msg)
        raise IOError(msg)
    if header != PDF_MAGIC_BYTES:
        msg = (f"Invalid file format. Expected file format is to be pdf file")
        logger.error(msg)
        raise ValueError(msg)
logger.info(f"Magic bytes check passed: the file signature is valid")
