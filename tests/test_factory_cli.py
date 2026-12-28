from io import StringIO
from types import SimpleNamespace

from software_factory.cli.main import run_cli
from software_factory.models import RunStatus
from software_factory.orchestrator.manager import FactoryManager
from software_factory.storage.sqlite_store import SQLiteStore


def make_manager(tmp_path):
    store = SQLiteStore(tmp_path / "data" / "factory.sqlite3")
    return FactoryManager(store, tmp_path / "projects")


def test_submission_records_project_and_run(tmp_path):
    manager = make_manager(tmp_path)

    project, run = manager.submit_request(
        "Build Hospital Management System using FastAPI, React and PostgreSQL"
    )

    assert project.name == "Hospital Management System"
    assert project.workspace_path.startswith(str(tmp_path / "projects"))
    assert run.goal.startswith("Build Hospital Management System")
    assert run.status.value == "created"
    assert manager.recent_runs() == [run]


def test_empty_request_is_rejected(tmp_path):
    manager = make_manager(tmp_path)

    try:
        manager.submit_request("  ")
    except ValueError as error:
        assert str(error) == "A project request cannot be empty."
    else:
        raise AssertionError("Expected an empty request to be rejected.")


def test_interactive_cli_submits_status_and_quits(tmp_path):
    manager = make_manager(tmp_path)
    input_stream = StringIO(
        "Build Hospital Management System\n/status\n/quit\n"
    )
    output_stream = StringIO()

    run_cli(manager, input_stream, output_stream)

    output = output_stream.getvalue()
    assert "Welcome to Agentic Software Factory" in output
    assert "Request recorded." in output
    assert "Recent runs:" in output
    assert "created" in output
    assert "Goodbye." in output


def test_cli_runs_generator_and_persists_completion(tmp_path):
    manager = make_manager(tmp_path)
    output_stream = StringIO()

    class GeneratorStub:
        def generate(
            self,
            task,
            workspace_path,
            *,
            approval_callback,
            progress_callback,
        ):
            assert task == "Build a React portfolio"
            assert (tmp_path / "projects").as_posix() in workspace_path.replace(
                "\\", "/"
            )
            progress_callback("Generating project files")
            return SimpleNamespace(
                files=["index.html", "src/App.jsx"],
                evaluation=SimpleNamespace(
                    verdict="complete",
                    reason="Requested React files are present.",
                ),
                evaluation_error=None,
            )

    run_cli(
        manager,
        StringIO(""),
        output_stream,
        request="Build a React portfolio",
        generator=GeneratorStub(),
    )

    assert manager.recent_runs()[0].status is RunStatus.COMPLETED
    assert "Generated files: 2" in output_stream.getvalue()
