"""ASGI entrypoint: uvicorn api.main:app"""

from recoverbench.api.app import app, configure

configure(__import__("pathlib").Path(__import__("os").environ.get("RECOVERBENCH_RESULTS_DIR", "results")))

__all__ = ["app", "configure"]
