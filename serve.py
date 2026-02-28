import logging

import click
import uvicorn

from rag.config import settings
from rag.logging_config import setup_logging


@click.command()
@click.option("--host", default=None, help="Bind host")
@click.option("--port", default=None, type=int, help="Bind port")
@click.option("--verbose", is_flag=True, help="Enable debug logging")
@click.option("--json-logs/--no-json-logs", default=True, help="JSON structured logging")
def main(host, port, verbose, json_logs):
    setup_logging(
        json_format=json_logs,
        level=logging.DEBUG if verbose else logging.INFO,
    )
    uvicorn.run(
        "rag.server:app",
        host=host or settings.server_host,
        port=port or settings.server_port,
        reload=False,
        timeout_graceful_shutdown=30,
    )


if __name__ == "__main__":
    main()
