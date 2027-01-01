import os

MAX_FILE_SIZE_MB = 10
PDF_MAGIC_BYTES = b"%PDF"
MIN_TEXT_THRESHOLD = 200
MIN_TEXT_PER_PAGE = 50
MAX_TOKENS_ALLOWED = 100000
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 100
CHARS_PER_TOKEN = 4

LLM_PROVIDER = "groq"

GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GROQ_MODEL_HEAVY = os.getenv("GROQ_MODEL_HEAVY", GROQ_MODEL)
GROQ_MODEL_LIGHT = os.getenv("GROQ_MODEL_LIGHT", "openai/gpt-oss-20b")
GROQ_MAX_TOKENS = 4096
GROQ_TEMPERATURE = 0.2

CLAUDE_MODEL = "claude-sonnet-4-6"
CLAUDE_MAX_TOKENS = 4096
CLAUDE_TEMPERATURE = 0.2

LLM_MAX_RETRIES = 3
LLM_RETRY_DELAY_SECONDS = 2
LLM_TIMEOUT_SECONDS = 60

MAX_AGENT_ITERATIONS = 10
AGENT_TIMEOUT_SECONDS = 120

MAX_SEARCH_RESULTS = 3
TAVILY_MAX_RETRIES = 3
TAVILY_RETRY_DELAY_SECONDS = 2
MAX_CHUNKS_FOR_EXTRACTION = 15
FRONT_CHUNKS_COUNT = 10          
BACK_CHUNKS_COUNT  = 5


EARLY_STAGE_KEYWORDS = {
    "pre-seed", "seed", "angel", "angel round",
    "pre-revenue", "not specified", "idea stage",
    "bootstrap", "bootstrapped", "friends and family"
}

GROWTH_STAGE_KEYWORDS = {
    "series a", "series b", "series c",
    "growth", "late stage", "pre-ipo"
}

from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
TEMP_DIR = BASE_DIR / "temp_file_storage"
OUTPUT_DIR= BASE_DIR / "outputs"
LOG_DIR = BASE_DIR / "logs"

LOG_DIR.mkdir(exist_ok=True)
TEMP_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

PIPELINE_LOG = LOG_DIR / "pipeline.log"

LOG_ROTATION  = "5 MB"
LOG_RETENTION = "10 days"
LOG_LEVEL     = "DEBUG"
LOG_FORMAT    = "{time:YYYY-MM-DD HH:mm:ss} | {level:<8} | {extra[module]:<12} | {message}"
