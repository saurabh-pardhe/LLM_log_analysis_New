
import base64
import logging
import sys

from langchain_ollama import ChatOllama


class LangChainClient:
    def __init__(self, host: str, username: str, password: str, model_name: str, temperature: float) -> None:

        self.host = host
        self.username = username
        self.password = password
        self.model_name = model_name
        self.temperature = temperature

    def get_headers(self) -> str:
        headers = base64.b64encode(f"{self.username}:{self.password}".encode("utf-8")).decode("ascii")
        return f"Basic {headers}"


    def initialize_authenticated_chat_ollama_client(self, headers: str) -> ChatOllama:

        chat_ollama = ChatOllama(base_url = self.host,
                         model=self.model_name,
                         temperature=self.temperature,
                         client_kwargs={"headers": {"Authorization": f"{headers}"}}
                         )
        return chat_ollama

    def run_langchain_client(self, chat_ollama: ChatOllama, stream: bool, prompt: str) -> None:

        """Send a test message to the selected model, which is either a stream or a single-shot."""
        try:
            if stream:
                # Stream token chunks
                logging.info(f"→ Streaming from {self.model_name} @ {self.host}\n")
                for chunk in chat_ollama.stream(prompt):

                    text = getattr(chunk, "content", None)
                    if text:
                        print(text, end="", flush=True)
            else:
                # One-shot call
                logging.info(f"→ Invoking {self.model_name} @ {self.host}\n")
                response = chat_ollama.invoke(prompt)
                logging.info(response.content if hasattr(response, "content") else response)

        except Exception as e:

            """Helpful diagnostics for any possible auth/URL issues."""

            logging.info("\nRequest failed.")
            logging.info(f"- Host: {self.host}")
            logging.info(f"- Model: {self.model_name}")
            logging.info("Troubleshooting tips:")
            logging.info(" • Check that base_url is reachable and correct.")
            logging.info(" • Verify your HTTP Basic credentials.")
            logging.info(" • Ensure the model is pulled/available on the server (e.g., `ollama run llama3`).")
            logging.info(f"\nError details: {e}")
            sys.exit(1)
