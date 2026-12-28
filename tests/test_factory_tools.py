import pytest

from software_factory.tools.filesystem import Workspace
from software_factory.tools.python_runner import run_python_file, run_tests


def test_workspace_file_operations_are_scoped_and_bounded(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    workspace = Workspace(root)

    created = workspace.create("src/app.py", "print('hello')\n")
    assert created == "src/app.py"
    assert workspace.read("src/app.py") == "print('hello')\n"

    edited = workspace.replace_once("src/app.py", "hello", "world")
    assert edited == "src/app.py"
    assert workspace.read("src/app.py") == "print('world')\n"
    assert workspace.search("world", "*.py") == [
        "src/app.py:1: print('world')"
    ]

    with pytest.raises(ValueError, match="Parent-directory traversal"):
        workspace.read("../outside.txt")
    with pytest.raises(ValueError, match="environment files"):
        workspace.read(".env")
    with pytest.raises(FileExistsError):
        workspace.create("src/app.py", "overwrite")


def test_workspace_listing_and_search_skip_private_or_cache_paths(tmp_path):
    root = tmp_path / "workspace"
    (root / "src").mkdir(parents=True)
    (root / ".venv").mkdir()
    (root / ".env").write_text("API_KEY=not-for-tools", encoding="utf-8")
    (root / ".venv" / "secret.py").write_text("private", encoding="utf-8")
    (root / "src" / "main.py").write_text("visible", encoding="utf-8")
    workspace = Workspace(root)

    assert workspace.inspect() == ["src/", "src/main.py"]
    assert workspace.search("visible") == ["src/main.py:1: visible"]


def test_python_execution_requires_approval_and_runs_in_workspace(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "sample.py").write_text(
        "import os\nprint(os.getcwd())\n", encoding="utf-8"
    )
    workspace = Workspace(root)
    prompts = []

    denied = run_python_file(
        workspace, "sample.py", approval_callback=None
    )
    assert denied.status == "denied"
    assert "not sandboxed" not in denied.detail

    result = run_python_file(
        workspace,
        "sample.py",
        approval_callback=lambda prompt: prompts.append(prompt) or True,
    )
    assert result.status == "succeeded"
    assert result.stdout.strip() == str(root)
    assert "not sandboxed" in prompts[0]


def test_test_runner_requires_approval(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    workspace = Workspace(root)

    result = run_tests(workspace, approval_callback=lambda _prompt: False)

    assert result.status == "cancelled"
    assert result.return_code is None


def test_workspace_rejects_symlink_escape(tmp_path):
    root = tmp_path / "workspace"
    outside = tmp_path / "outside.txt"
    root.mkdir()
    outside.write_text("outside", encoding="utf-8")
    try:
        (root / "linked.txt").symlink_to(outside)
    except OSError as error:
        pytest.skip(f"Symlink creation is unavailable: {error}")

    with pytest.raises(ValueError, match="Symlink paths"):
        Workspace(root).read("linked.txt")
