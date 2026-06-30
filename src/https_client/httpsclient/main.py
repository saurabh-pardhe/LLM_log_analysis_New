import logging
import sys
import argparse
from getpass import getpass
from httpsclient.simple_https_client_connection import HTTPClient



""" Your Configuration"""
""" These input arguments are hardcoded for the sake of explanation and they should be passed as environment variable instead """

HTTP_BASIC_USER: str = ""
HTTP_BASIC_PASSWORD: str = ""
HOST: str = ""
MODEL: str = "llama3"
PROMPT: str = "How to systematically develop an LLM solution?" # this is an example prompt
STREAM_RESPONSE: bool = False

def parse_args():
    """Parse command-line arguments for the HTTPS client."""
    parser = argparse.ArgumentParser(
        description="A simple HTTPS client for testing the models on the ollama server.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    parser.add_argument(
        "--host",
        default=HOST,
        help="Server host URL.",
    )
    parser.add_argument(
        "--model",
        default=MODEL,
        help="Model name to use.",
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
        "--stream",
        action="store_true",
        default=STREAM_RESPONSE,
        help="Disable streaming.",
    )
    parser.add_argument(
        "--json",
        dest="json_output",
        default=True,
        action="store_true",
        help="Print raw JSON output.",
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


def main():

    """Main entry point for the HTTPS client API."""
    args = parse_args()

    # Handle prompt from input if you wish!

    prompt = args.prompt
    if args.read_stdin:
        print("What is your question?")
        prompt = sys.stdin.readline().strip()

    if not prompt:
        print("Error: no prompt provided. Use argument or --stdin", file=sys.stderr)
        sys.exit(2)

    # Prompt for credentials if missing
    username = args.username or input("HTTP Basic username: ")
    password = args.password or getpass("HTTP Basic password: ")

    # Initialize client

    client = HTTPClient(args.host, username, password, args.model)
    client.authenticate_prepare_payload(prompt)

    # Run client logic
    if args.stream:
        client.send_request_stream_response(args.json_output)
    else:
        client.generate_once(args.json_output)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
