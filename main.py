"""Convenience launcher.

    python main.py            # start the FastAPI trigger server on :5000
    python main.py pipeline   # forward remaining args to the CLI pipeline

For the full CLI, prefer:  python -m app.pipeline --help
"""

from __future__ import annotations

import sys


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "pipeline":
        from app.pipeline import main as pipeline_main

        pipeline_main(sys.argv[2:])
        return

    import uvicorn

    uvicorn.run("app.api:app", host="127.0.0.1", port=5000)


if __name__ == "__main__":
    main()
