"""CLI entry point — start the gateway server."""

from __future__ import annotations

import uvicorn

from src.app import create_app

app = create_app()


def main() -> None:
    """Run the gateway via uvicorn."""
    uvicorn.run("src.cli:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    main()
