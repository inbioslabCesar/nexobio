import os
from pathlib import Path

import pytest

from app.service import load_env_file


def test_env_file_sets_values_and_ignores_comments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("NEXOBIO_TEST_URL", "old")
    path = tmp_path / "nexobio.env"
    path.write_text(
        "\ufeff# comment\n\nNEXOBIO_TEST_URL=postgresql://u:p@h/db?a=1\r\n", encoding="utf-8"
    )

    load_env_file(path)

    assert os.environ["NEXOBIO_TEST_URL"] == "postgresql://u:p@h/db?a=1"
