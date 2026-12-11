import pytest

from metascope import __version__
from metascope.cli import main
from metascope.scanner import scan_project


def test_cli_version(capsys):
    with pytest.raises(SystemExit) as error:
        main(["--version"])
    assert error.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_ignored_directories_and_symbolic_links_are_not_scanned(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    outside = tmp_path / "Secret.cls"
    outside.write_text("public class Secret {}")
    ignored = root / "node_modules"
    ignored.mkdir()
    (ignored / "Ignored.cls").write_text("public class Ignored {}")
    (root / "Visible.cls").write_text("public class Visible {}")
    try:
        (root / "Secret.cls").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks unavailable")
    graph = scan_project(root)
    assert set(graph.nodes) == {"Visible.cls"}


def test_strict_scan_rejects_oversized_metadata(tmp_path, capsys):
    path = tmp_path / "Large.cls"
    path.write_bytes(b"x" * 2_000_001)
    assert not scan_project(tmp_path).nodes
    with pytest.raises(ValueError, match="unsupported metadata"):
        scan_project(tmp_path, strict=True)
    assert main(["impact", str(tmp_path), "--changed", "Large.cls", "--strict-scan"]) == 2
    assert "unsupported metadata" in capsys.readouterr().err


def test_strict_scan_rejects_invalid_utf8(tmp_path):
    (tmp_path / "Bad.cls").write_bytes(b"\xff")
    with pytest.raises(UnicodeDecodeError):
        scan_project(tmp_path, strict=True)
