import sys
from pathlib import Path

from upscaling_app import paths


def test_runtime_root_uses_pyinstaller_resource_directory(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)

    assert paths._runtime_root() == tmp_path.resolve()


def test_runtime_root_falls_back_to_executable_directory(monkeypatch, tmp_path: Path) -> None:
    executable = tmp_path / "UpscalingApp.exe"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    monkeypatch.setattr(sys, "executable", str(executable))

    assert paths._runtime_root() == tmp_path.resolve()
