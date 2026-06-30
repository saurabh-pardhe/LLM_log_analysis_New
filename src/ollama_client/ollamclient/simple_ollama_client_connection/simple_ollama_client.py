import base64
import logging
from typing import Any

from ollama import AsyncClient


class OllamaClient:

    def __init__(self, host: str, username: str, password: str, model_name: str):

        self.host = host
        self.username: str = username
        self.password: str = password
        self.model_name: str = model_name

    def get_headers(self) -> str:
        headers = base64.b64encode(f"{self.username}:{self.password}".encode("utf-8")).decode("ascii")
        return f"Basic {headers}"

    def initialize_authenticated_ollama_client(self, headers: str) -> AsyncClient:
        """Initialize and return an authenticated AsyncClient."""
        async_ollama_client = AsyncClient(host=self.host,
                                         headers={"Authorization": f"{headers}"}
                                         )
        return async_ollama_client

    async def run_client(self, async_ollama_client: AsyncClient, prompt: str) -> dict | Any:

        """Send a test message to the selected model."""

        logging.info(f"Connecting to Ollama model '{self.model_name}' as user '{self.username}'...")
        response = await async_ollama_client.chat(
            model=self.model_name,
            messages=[{"role": "user", "content": prompt}],
        )

        # The Ollama client usually returns a dictionary
        try:
            content = response["message"]["content"]
            logging.info("\nModel response:\n----------------")
            logging.info("%s",content)
        except Exception:
            logging.info("\nModel response:\n----------------")
            logging.info("%s",response)

        return response