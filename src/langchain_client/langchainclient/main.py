
import argparse
import sys
import logging
from getpass import getpass

from langchain_ollama import ChatOllama

from langchainclient.simple_langchain_ollama_connection import LangChainClient

""" Your Configuration """
""" These input arguments are hardcoded for the sake of explanation and they should be passed as environment variable instead """

HTTP_BASIC_USER: str = ""
HTTP_BASIC_PASSWORD: str = ""
HOST: str = ""
MODEL: str = "llama3.2"
PROMPT: str = "How to systematically develop an LLM solution?" # this is an example prompt
STREAM_RESPONSE: bool = False
TEMPERATURE: float = 0.0
STREAM: bool = True

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Test LangChain ↔ Ollama connection",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--host",
        default=HOST,
        help="Ollama base URL.")
    parser.add_argument(
        "--model",
        default=MODEL,
        help="Model name.")
    parser.add_argument(
        "--user",
        dest="username",
        default=HTTP_BASIC_USER,
        help="HTTP Basic username.")
    parser.add_argument(
        "--password",
        dest="password",
        default=HTTP_BASIC_PASSWORD,
        help="HTTP Basic password.")
    parser.add_argument(
        "--stdin",
        dest="read_stdin",
        action="store_true",
        help="Read prompt from STDIN.")

    parser.add_argument(
        "--prompt",
        default=PROMPT,
        help="Prompt to send (ignored if --stdin).")
    parser.add_argument(
        "--stream",
        dest="stream",
        action="store_true",
        default=STREAM,
        help="Stream tokens as they arrive.")
    parser.add_argument(
        "--temperature",
        type=float,
        default=TEMPERATURE,
        help="Sampling temperature.")

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    prompt = sys.stdin.read().strip() if args.read_stdin else args.prompt
    if not prompt:
        print("Error: no prompt provided. Use --prompt or --stdin", file=sys.stderr)
        sys.exit(2)

    # Ask interactively if not provided
    username = args.username or input("HTTP Basic username: ")
    password = args.password or getpass("HTTP Basic password: ")

    langchain_instance = LangChainClient(
        host=args.host,
        username=username,
        password=password,
        model_name=MODEL,
        temperature=args.temperature,

    )

    headers: str = langchain_instance.get_headers()

    chat_ollama: ChatOllama = langchain_instance.initialize_authenticated_chat_ollama_client(headers)

    langchain_instance.run_langchain_client(chat_ollama, args.stream, args.prompt)



if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
