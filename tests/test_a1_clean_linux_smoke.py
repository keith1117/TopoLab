"""Keep the disposable Compose check on the selected project's loopback port."""

import runpy
import subprocess
import sys
import urllib.request
from pathlib import Path
from unittest.mock import Mock

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "a1_clean_linux_smoke.py"


class FirstRead(Exception):
    """Stop before the smoke check could send a request."""


@pytest.mark.parametrize(
    ("published", "expected", "target"),
    [
        ("127.0.0.1:8080", None, "http://127.0.0.1:8080/"),
        ("127.0.0.1:8188", None, "http://127.0.0.1:8188/"),
        ("127.0.0.1:8188", "http://127.0.0.1:8188", "http://127.0.0.1:8188/"),
        ("127.0.0.1:8188", "http://127.0.0.1:8080/", None),
        ("0.0.0.0:8080", None, None),
        ("", None, None),
    ],
)
def test_select_web_port(
    monkeypatch: pytest.MonkeyPatch, published: str, expected: str | None, target: str | None
) -> None:
    argv = [str(SCRIPT), "--project", "test-stack"]
    if expected:
        argv.extend(["--base-url", expected])
    compose = Mock(return_value=subprocess.CompletedProcess([], 0, stdout=published + "\n"))
    read = Mock(side_effect=FirstRead)
    monkeypatch.setattr(sys, "argv", argv)
    monkeypatch.setattr(subprocess, "run", compose)
    monkeypatch.setattr(urllib.request, "urlopen", read)

    if target:
        with pytest.raises(FirstRead):
            runpy.run_path(str(SCRIPT), run_name="__main__")
        read.assert_called_once()
        assert read.call_args.args[0].full_url == target
    else:
        with pytest.raises(SystemExit) as exit_info:
            runpy.run_path(str(SCRIPT), run_name="__main__")
        assert exit_info.value.code == 2
        read.assert_not_called()

    compose.assert_called_once()
    assert compose.call_args.args[0] == [
        "docker", "compose", "-p", "test-stack", "port", "web", "8080"
    ]
