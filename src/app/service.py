"""Runs NexoBio as an installed program: settings from a file, logs to disk, no console."""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path


def load_env_file(path: Path) -> None:
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name, separator, value = line.strip().partition("=")
        if separator and name and not name.startswith("#"):
            os.environ[name.strip()] = value.strip()


def configure_logging(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        folder / "nexobio.log", maxBytes=5_000_000, backupCount=5, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])


def main() -> None:
    env_file = Path(sys.argv[1])
    load_env_file(env_file)
    configure_logging(Path(os.getenv("NEXOBIO_LOG_DIR") or env_file.parent / "logs"))

    # Imported after the settings are loaded: the application reads them on import.
    try:
        import uvicorn

        from app.main import app

        uvicorn.run(
            app,
            host="127.0.0.1",
            port=int(os.getenv("NEXOBIO_API_PORT", "8000")),
            log_config=None,
            access_log=False,
        )
    except BaseException:
        logging.getLogger("app.service").exception("NexoBio stopped")
        raise


if __name__ == "__main__":
    main()
