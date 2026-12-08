import argparse
import os

import uvicorn

from app.core.config import Settings
from app.core.logging import logging_config


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the TRACE web service.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=os.environ.get("PORT", "8000"))
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()
    uvicorn.run(
        "app.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        access_log=False,
        log_config=logging_config(Settings().log_level),
    )


if __name__ == "__main__":
    main()
