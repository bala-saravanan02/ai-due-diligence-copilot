from typing import Optional
from pydantic import BaseModel, ValidationError, Field
from core.llm_client import call_llm_with_tools
from core.parser.models import ParsedDocument
from config.settings import MAX_CHUNKS_FOR_EXTRACTION,FRONT_CHUNKS_COUNT,BACK_CHUNKS_COUNT
from prompts.prompts import get_extraction_system_prompt, get_extraction_user_prompt

from core.logger_config import setup_logger
logger = setup_logger("FIELD-EXTRACTOR")


class RevenueEntry(BaseModel):
    figure: str = Field(
        description="The revenue figure exactly as stated, e.g. '$80/night', '$200M'"
    )
    type: str = Field(
        description="One of: 'historical' (actual past/current) | 'projected' (future forecast) | 'unknown' (cannot determine)"
    )
    period: Optional[str] = Field(
        default=None,
        description="Time period if mentioned, e.g. '2011', 'Q3 2024', 'current MRR'"
    )
    

# To prevent hallucination , each chunk has citation info 
class CitedClaim(BaseModel):
    text: str
    page_number: Optional[int] =None


class ExtractedFields(BaseModel):
    """
    Structured fields extracted from a startup pitch deck.
    This is the single source of truth — the same schema
    is sent to the LLM (via model_json_schema()) and used
    to validate the LLM's response.
    """
    
    company_name: str = Field(
        description="The name of the startup as stated in the document"
    )
    one_line_description: str = Field(
        description="A one-sentence summary of what the company does"
    )
    sector: str = Field(
        description="The industry or sector the company operates in"
    )
    funding_stage: str = Field(
        description="The funding stage mentioned, e.g. Seed, Series A. Use 'Not specified' if absent."
    )
    business_model: str = Field(
        description="How the company generates or plans to generate revenue"
    )
    revenue_figures: list[RevenueEntry] = Field(
        default_factory=list,
        description="Revenue figures with classification: historical actual vs future projection"
    )
    market_size_claims: list[str] = Field(
        default_factory=list,
        description="TAM/SAM/SOM or market size claims as stated in the document"
    )
    team_details: list[str] = Field(
        default_factory=list,
        description="Founder or key team member names and backgrounds, if mentioned"
    )
    key_claims: list[CitedClaim] = Field(
        default_factory=list,
        description="Notable or bold claims made in the document worth independent verification"
    )
    risks_mentioned: list[CitedClaim] = Field(
        default_factory=list,
        description="Any risks the document itself acknowledges"
    )
    is_ocr_source: bool = Field(
        default=False,
        description="True if this extraction came from an OCR-processed document"
    )
    traction_metrics: list[str] = Field(
        default_factory=list,
        description=(
            "Concrete traction signals: user counts, growth rates, retention, "
            "partnerships, pilot customers, waitlist size, DAU/MAU. "
            "e.g. '500 paying customers', '40% MoM growth', '3 enterprise pilots'"
        )
    )
    founder_background: list[str] = Field(
        default_factory=list,
        description=(
            "Specific founder or team credentials: previous companies, "
            "exits, domain expertise, notable employers. "
            "e.g. 'CEO: ex-Google PM, 10 years fintech', 'CTO: IIT Madras, ex-Flipkart'"
        )
    )


def combine_chunks(parsed_doc: ParsedDocument) -> str:
    """
    Combines text chunks from a ParsedDocument into a structured string.
    Applies window truncation if the document length exceeds safe processing limits.
    """
    chunks = parsed_doc.chunks

    if len(chunks) > MAX_CHUNKS_FOR_EXTRACTION:
        front = chunks[:FRONT_CHUNKS_COUNT]
        back = chunks[-BACK_CHUNKS_COUNT:]

        seen = set()
        selected = []
        for chunk in front + back:
            if chunk.chunk_index not in seen:
                selected.append(chunk)
                seen.add(chunk.chunk_index)

        logger.warning(
            f"Document has {len(chunks)} chunks. "
            f"Sending first {FRONT_CHUNKS_COUNT} + last {BACK_CHUNKS_COUNT} chunks to cover "
            f"overview and team/risk sections."
        )
    else:
        selected = chunks

    parts = []
    last_page = None

    for chunk in selected:
        if chunk.page_number != last_page:
            parts.append(f"\n[Page {chunk.page_number}]\n")
            last_page = chunk.page_number
        parts.append(chunk.text)

    return " ".join(parts)


def _allow_claim_aliases_in_tool_schema(schema: dict) -> dict:
    """Allow common LLM naming variants, then normalize them before validation."""
    definitions = schema.get("$defs", {})
    for field_name in ("key_claims", "risks_mentioned"):
        items = schema.get("properties", {}).get(field_name, {}).get("items", {})
        ref = items.get("$ref", "")
        definition_name = ref.rsplit("/", 1)[-1] if ref.startswith("#/$defs/") else None
        item_schema = definitions.get(definition_name, items) if definition_name else items
        properties = item_schema.get("properties", {})
        properties.setdefault("claim", {
            "type": "string",
            "description": "Alias for text; the application normalizes this to text.",
        })
        item_schema["required"] = [
            name for name in item_schema.get("required", []) if name != "text"
        ]
    return schema


def _normalize_cited_claim_fields(raw_result: dict) -> dict:
    """Map the model's `claim` key to the application's canonical `text` key."""
    for field_name in ("key_claims", "risks_mentioned"):
        for claim in raw_result.get(field_name, []):
            if isinstance(claim, dict) and "text" not in claim and "claim" in claim:
                claim["text"] = claim.pop("claim")
    return raw_result


def extract_fields(parsed_doc: ParsedDocument) -> ExtractedFields:
    """
    Extract structured business fields from a parsed pitch deck.

    Args:
        parsed_doc: ParsedDocument from core/parser

    Returns:
        ExtractedFields — validated structured data

    Raises:
        ValueError    — document has no usable chunks
        RuntimeError  — LLM call failed after retries (propagated from llm_client)
        ValueError    — LLM response failed Pydantic validation
    """
    logger.info(f"{'='*50}")
    logger.info(f"Field extraction started for: '{parsed_doc.file_name}'")
    logger.info(f"{'='*50}")

    if not parsed_doc.chunks:
        msg = "ParsedDocument has no chunks. Cannot extract fields from empty document."
        logger.error(msg)
        raise ValueError(msg)

    document_text = combine_chunks(parsed_doc)
    system_prompt = get_extraction_system_prompt(parsed_doc.is_ocr)
    user_prompt = get_extraction_user_prompt(document_text)
    tool_schema = _allow_claim_aliases_in_tool_schema(
        ExtractedFields.model_json_schema()
    )

    logger.info("Calling LLM for structured field extraction...")

    raw_result = call_llm_with_tools(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        tool_schema=tool_schema,
        tool_name="extract_pitch_deck_fields"
    )
    raw_result = _normalize_cited_claim_fields(raw_result)

    try:
        extracted = ExtractedFields(**raw_result)
    except ValidationError as validation_error:
        logger.error(
            f"LLM response failed schema validation. "
            f"Raw response: {raw_result}. "
            f"Error: {validation_error}"
        )
        raise ValueError(
            f"The extracted data did not match the expected structure: {validation_error}"
        ) from validation_error

    # Apply metadata updates safely using model_copy
    final_extracted = extracted.model_copy(update={"is_ocr_source": parsed_doc.is_ocr})

    logger.info(
        f"Field extraction complete. "
        f"Company: '{final_extracted.company_name}' | "
        f"Sector: '{final_extracted.sector}' | "
        f"Revenue figures found: {len(final_extracted.revenue_figures)} | "
        f"Risks mentioned: {len(final_extracted.risks_mentioned)}"
    )
    logger.info(f"{'='*50}")
    
    return final_extracted
