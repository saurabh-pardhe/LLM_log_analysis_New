import argparse
import logging
import asyncio
import sys
from getpass import getpass

from ollama import AsyncClient

from ollamclient.simple_ollama_client_connection import OllamaClient


""" Your Configuration """
""" These input arguments are hardcoded for the sake of explanation and they should be passed as environment variable instead """

HTTP_BASIC_USER: str = ""
HTTP_BASIC_PASSWORD: str = ""
HOST: str = ""
MODEL: str = "llama3"
PROMPT: str = "How to systematically develop an LLM solution?" # this is an example prompt
STREAM_RESPONSE: bool = False


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Async Ollama client test",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    parser.add_argument(
        "--host",
        default=HOST,
        help="Server host URL.",
    )

    parser.add_argument(
        "--user",
        dest="username",
        default=HTTP_BASIC_USER,
        help="HTTP Basic username.",
    )
    parser.add_argument(
        "--pass",
        dest="password",
        default=HTTP_BASIC_PASSWORD,
        help="HTTP Basic password.",
    )
    parser.add_argument(
        "--model",
        default=MODEL,
        help="Model name to use.",
    )

    parser.add_argument(
        "--prompt",
        dest="prompt",
        default=PROMPT,
        help="Prompt text to send to the model (omit to use --stdin).",
    )
    parser.add_argument(
        "--stdin",
        dest="read_stdin",
        action="store_true",
        help="Read the prompt from stdin instead of an argument.",
    )

    return parser.parse_args()


""" Async entry point """
async def main():
    """
    Runs a simple Ollama client test.
    The Client class should expose:
      - async def test_model(prompt: str) -> dict | Any

    @Client class is a simple Ollama client class that initializes everything we need.
    - see client/simple_connection_example/creat_simple_client.py
    """

    args = parse_args()
    # Prompt handling
    prompt = args.prompt
    if args.read_stdin:
        prompt = sys.stdin.read().strip()

    if not prompt:
        print("Error: no prompt provided. Use argument or --stdin", file=sys.stderr)
        sys.exit(2)

    # Credentials (prompt interactively if not provided)
    username = args.username or input("HTTP Basic username: ")
    password = args.password or getpass("HTTP Basic password: ")

    ollama_client = OllamaClient(
        host=args.host,
        username=username,
        password=password,
        model_name=args.model,
    )

    """You need an authenticated Ollama client. The authentification is done using headers"""

    headers: str = ollama_client.get_headers()
    async_ollama_client: AsyncClient =  ollama_client.initialize_authenticated_ollama_client(headers)

    try:
        response = await ollama_client.run_client(async_ollama_client, args.prompt)
        print(response)
    except KeyboardInterrupt:
        print("\nAborted by user.")
    except Exception as e:
        print(f"\nError: {e}")

if __name__ == "__main__":

    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
