
import sys
import json
import logging
import requests
from requests.auth import HTTPBasicAuth


class HTTPClient:

    """Stream tokens from the Ollama API and print as they arrive."""
    def __init__(self, host: str, username: str, password: str, model: str):

        self.host = host.rstrip("/")
        self.username = username
        self.password = password
        self.model = model

        self.auth = None
        self.payload = None
        self.url = f"{self.host}/api/generate"

    def authenticate_prepare_payload(self, prompt: str):
        self.auth = HTTPBasicAuth(self.username, self.password)
        self.payload = self.payload = {"model": self.model, "prompt": prompt, "stream": True}

    def send_request_stream_response(self, json_output: bool = False):
        """Stream tokens from the Ollama API and print as they arrive."""

        print(f"Connecting to Ollama model '{self.model}' as user '{self.username}'...")
        with requests.post(self.url, json=self.payload, auth=self.auth, stream=True, timeout=None) as r:
            try:
                r.raise_for_status()
            except requests.HTTPError:
                logging.info(f"[Error {r.status_code}] {r.text}")
                sys.exit(1)

            for line in r.iter_lines(decode_unicode=True):
                if not line:
                    continue
                event = json.loads(line)
                if json_output:
                    logging.info(json.dumps(event, ensure_ascii=False))
                else:
                    chunk = event.get("response")
                    if chunk:
                        logging.info(chunk)
                    if event.get("done"):
                        logging.info("stream is done")
                        break

    def generate_once(self, json_output: bool = False):
        """Send a single request and print the full response."""

        print(f"Connecting to Ollama model '{self.model}' as user '{self.username}'...")
        try:
            # Check if the server sends more than one JSON object!
            self.payload["stream"] = False
            r = requests.post(self.url, json=self.payload, auth=self.auth, timeout=600)
            r.raise_for_status()

        except requests.RequestException as e:
            logging.info(f"Request failed: {e}")
            sys.exit(1)

        # Single JSON object
        try:
            data = r.json()
        except requests.exceptions.JSONDecodeError:
            logging.info("Server returned non-JSON or multiple JSON chunks:\n%s", r.text)
            sys.exit(1)

        if json_output:
            logging.info(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            logging.info(data.get("response", ""))