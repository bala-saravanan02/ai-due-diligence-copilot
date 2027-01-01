import time
import json
from typing import Any, Optional
from dotenv import load_dotenv

from groq import Groq, APITimeoutError, APIConnectionError, RateLimitError , AuthenticationError, APIStatusError
from dotenv import load_dotenv
import logging
from config.settings import(LLM_MAX_RETRIES,LLM_PROVIDER,LLM_RETRY_DELAY_SECONDS,LLM_TIMEOUT_SECONDS,GROQ_MAX_TOKENS,GROQ_MODEL,GROQ_TEMPERATURE)
load_dotenv()
import os
from core.logger_config import setup_logger
logger = setup_logger("LLM-CLIENT")

# Creates a secure connection pipeline to the groq
def _get_groq_client() -> Groq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        msg = ("GROQ_API_KEY is not found in the environment")
        logger.error(msg)
        raise ValueError(msg)
    return Groq(api_key=api_key, timeout=LLM_TIMEOUT_SECONDS)

def call_llm_with_tools(system_prompt: str,
                        user_prompt: str,
                        tool_schema: dict,
                        tool_name: str,
                        model_override: Optional[str] = None) -> dict[str,Any]:
    
    if LLM_PROVIDER !="groq":
        msg = f"LLM provider {LLM_PROVIDER} is not yet implemented."
        logger.error(msg)
        raise NotImplementedError(msg)
    client = _get_groq_client()
    tools = [{
        "type": "function", "function": {"name": tool_name, "description": f"Extract structured data: {tool_name}",
                                         "parameters":tool_schema}
    }]
    last_error: Optional[Exception] = None
    
    for attempt in range(1,LLM_MAX_RETRIES+1):
        try:
            logger.info(f"LLM call attempt {attempt / LLM_MAX_RETRIES} - tool: {tool_name}")
            response = client.chat.completions.create(model=model_override or GROQ_MODEL,temperature=GROQ_TEMPERATURE,max_tokens=GROQ_MAX_TOKENS,
                                                      messages=[{"role": "system", "content": system_prompt},
                                                                {"role": "user", "content": user_prompt}],
                                                                tools=tools,tool_choice = {"type": "function","function": {"name": tool_name}}
                                                    )
            message = response.choices[0].message
            # if tool call returned nothing means: throw this faliure error instead of retry
            if not message.tool_calls:
                msg = (f"LLM did not return a tool call for '{tool_name}")
                logger.error(msg)
                raise ValueError(msg)
            
            tool_call = message.tool_calls[0]
            try:
                arguments = json.loads(tool_call.function.arguments)
            except json.JSONDecodeError as parse_error:
                msg = (f"LLM returned malformed JSON in tool call: {parse_error}")
                logger.error(msg)
                raise ValueError(msg)
            logger.info(f"LLM calls succeeded on attempt {attempt}. Tool: {tool_name}")
            return arguments
        
        except AuthenticationError as auth_error:
                logger.error(
                     f"Groq authentication failed. Check API key. ERROR: {auth_error}"
                )
                raise
        except ValueError:
            raise
        except (APITimeoutError,APIConnectionError,RateLimitError,APIStatusError) as transient_error:
            last_error = transient_error
            wait_time = LLM_RETRY_DELAY_SECONDS * attempt
            logger.warning(f"transient error on attempt {attempt}/{LLM_MAX_RETRIES} : {transient_error}.")
            if attempt <LLM_MAX_RETRIES:
                time.sleep(wait_time)
            continue
    msg = (f"LLM call failed after {LLM_MAX_RETRIES} attempts."
           f"Last error: {last_error}")

    logger.error(msg)
    raise RuntimeError(msg)
