"""Prints the API's description, from which the web app's types are made: `make types`."""

import json

from .main import app


def describe() -> str:
    return json.dumps(app.openapi(), indent=2) + "\n"


if __name__ == "__main__":
    print(describe(), end="")
