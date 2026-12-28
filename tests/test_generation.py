import json
from types import SimpleNamespace

from software_factory.orchestrator.project_generation import ProjectGenerator


def _tool_call(call_id, name, arguments):
    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(
            name=name,
            arguments=json.dumps(arguments),
        ),
    )


def _completion(content=None, tool_calls=None):
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class FakeLLM:
    def __init__(self, completions):
        self.completions = iter(completions)
        self.calls = 0
        self.messages = []

    def complete(self, messages, *, tools=None, temperature=0.2):
        self.calls += 1
        self.messages.append(messages)
        return next(self.completions)


def test_generator_creates_react_project_and_evaluates_inventory(tmp_path):
    llm = FakeLLM(
        [
            _completion(
                tool_calls=[
                    _tool_call(
                        "1",
                        "create_file",
                        {
                            "path": "package.json",
                            "content": '{"scripts":{"dev":"vite"}}',
                        },
                    ),
                    _tool_call(
                        "2",
                        "create_file",
                        {"path": "index.html", "content": "<div id='root'></div>"},
                    ),
                    _tool_call(
                        "3",
                        "create_file",
                        {
                            "path": "src/App.jsx",
                            "content": "export default function App() { return <main>Clinic</main>; }",
                        },
                    ),
                    _tool_call(
                        "4",
                        "create_file",
                        {
                            "path": "src/main.jsx",
                            "content": "import App from './App.jsx';",
                        },
                    ),
                    _tool_call(
                        "5",
                        "create_file",
                        {"path": "src/styles.css", "content": "body { margin: 0; }"},
                    ),
                ]
            ),
            _completion("Created a responsive React project."),
            _completion(
                json.dumps(
                    {
                        "verdict": "complete",
                        "reason": "The requested React entry files are present.",
                        "guidance": "",
                    }
                )
            ),
        ]
    )
    generator = ProjectGenerator(llm)
    workspace = tmp_path / "react-project"
    workspace.mkdir()

    result = generator.generate(
        "Build a clinic React website",
        workspace,
    )

    assert result.evaluation is not None
    assert result.evaluation.verdict == "complete"
    assert "src/App.jsx" in result.files
    assert (workspace / "package.json").is_file()
    assert (workspace / "src" / "App.jsx").is_file()
    assert llm.calls == 3
    assert str(workspace) not in repr(llm.messages)


def test_generator_allows_only_one_evaluator_repair(tmp_path):
    llm = FakeLLM(
        [
            _completion(
                tool_calls=[
                    _tool_call(
                        "1",
                        "create_file",
                        {"path": "index.html", "content": "<main>Site</main>"},
                    )
                ]
            ),
            _completion("Created the initial site."),
            _completion(
                json.dumps(
                    {
                        "verdict": "needs_work",
                        "reason": "The React entry component is missing.",
                        "guidance": "Add src/App.jsx with the requested page.",
                    }
                )
            ),
            _completion(
                tool_calls=[
                    _tool_call(
                        "2",
                        "create_file",
                        {
                            "path": "src/App.jsx",
                            "content": "export default function App() { return <main>Site</main>; }",
                        },
                    )
                ]
            ),
            _completion("Added the missing React component."),
            _completion(
                json.dumps(
                    {
                        "verdict": "complete",
                        "reason": "The missing component is now listed.",
                        "guidance": "",
                    }
                )
            ),
        ]
    )
    workspace = tmp_path / "repair-project"
    workspace.mkdir()

    result = ProjectGenerator(llm).generate("Build a React site", workspace)

    assert result.evaluation is not None
    assert result.evaluation.verdict == "complete"
    assert "src/App.jsx" in result.files
    assert llm.calls == 6
