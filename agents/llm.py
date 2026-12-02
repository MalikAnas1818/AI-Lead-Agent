"""
LLM configuration - identical to the Colab notebook:

    groq_llm = LLM(model="groq/openai/gpt-oss-120b", api_key=..., temperature=0.2, is_litellm=True)

The only change: the API key comes from .env instead of being hard-coded.
"""
import os

import config

_llm = None


def get_llm():
    global _llm
    if _llm is None:
        from crewai import LLM

        os.environ["GROQ_API_KEY"] = config.GROQ_API_KEY
        _llm = LLM(
            model=config.LLM_MODEL,            # default: "groq/openai/gpt-oss-120b"
            api_key=config.GROQ_API_KEY,
            temperature=config.LLM_TEMPERATURE,  # default: 0.2
            is_litellm=True,  # CrewAI ko litellm use karne par majboor karta hai
        )
    return _llm
