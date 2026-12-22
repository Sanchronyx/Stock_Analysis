"""
LLM Factory

Creates LLM instances based on configuration.
Supports: Gemini, OpenAI, Anthropic
"""

import logging
import os

logger = logging.getLogger(__name__)


class LLMFactory:
    """Factory for creating LLM instances"""

    @staticmethod
    def create(config):
        """
        Create LLM based on config.

        Args:
            config: ModularRAGConfig instance

        Returns:
            LLM wrapper instance
        """
        # Handle both dict and object config
        if hasattr(config, 'llm'):
            llm_config = config.llm
        elif isinstance(config, dict) and 'llm' in config:
            llm_config = config['llm']
        else:
            logger.warning(f"Config doesn't have llm attribute, using defaults")
            llm_config = {
                "provider": "gemini",
                "model": "gemini-2.5-flash-lite",
                "temperature": 0.1
            }

        provider = llm_config.get("provider", "gemini")
        model = llm_config.get("model", "gemini-2.5-flash-lite")
        temperature = llm_config.get("temperature", 0.1)

        logger.info(f"Creating LLM: {provider} - {model}")

        if provider == "gemini":
            return GeminiLLM(model=model, temperature=temperature)

        elif provider == "openai":
            return OpenAILLM(model=model, temperature=temperature)

        elif provider == "anthropic":
            return AnthropicLLM(model=model, temperature=temperature)

        else:
            raise ValueError(f"Unsupported LLM provider: {provider}")


class GeminiLLM:
    """Gemini LLM wrapper"""

    def __init__(self, model: str, temperature: float):
        self.model_name = model
        self.temperature = temperature

        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            api_key = os.getenv('GEMINI_API_KEY')
            self.llm = ChatGoogleGenerativeAI(
                google_api_key=api_key,
                model=model,
                temperature=temperature
            )
            logger.info(f"Initialized Gemini LLM: {model}")

        except ImportError:
            logger.error("Gemini LLM not available")
            raise

    def generate(self, prompt: str) -> str:
        """Generate response"""
        response = self.llm.invoke(prompt)
        return response.content if hasattr(response, 'content') else str(response)

    def warm_up(self):
        """Warm up model"""
        pass


class OpenAILLM:
    """OpenAI LLM wrapper"""

    def __init__(self, model: str, temperature: float):
        self.model_name = model
        self.temperature = temperature

        try:
            from langchain_openai import ChatOpenAI

            self.llm = ChatOpenAI(
                model=model,
                temperature=temperature
            )
            logger.info(f"Initialized OpenAI LLM: {model}")

        except ImportError:
            logger.error("OpenAI LLM not available")
            raise

    def generate(self, prompt: str) -> str:
        """Generate response"""
        response = self.llm.invoke(prompt)
        return response.content if hasattr(response, 'content') else str(response)

    def warm_up(self):
        """Warm up model"""
        pass


class AnthropicLLM:
    """Anthropic LLM wrapper"""

    def __init__(self, model: str, temperature: float):
        self.model_name = model
        self.temperature = temperature

        try:
            from langchain_anthropic import ChatAnthropic

            self.llm = ChatAnthropic(
                model=model,
                temperature=temperature
            )
            logger.info(f"Initialized Anthropic LLM: {model}")

        except ImportError:
            logger.error("Anthropic LLM not available")
            raise

    def generate(self, prompt: str) -> str:
        """Generate response"""
        response = self.llm.invoke(prompt)
        return response.content if hasattr(response, 'content') else str(response)

    def warm_up(self):
        """Warm up model"""
        pass
