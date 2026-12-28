import os
from fnmatch import fnmatch
from pathlib import Path, PureWindowsPath

IGNORED_DIRECTORIES = frozenset(
    {
        ".git",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".venv",
        "__pycache__",
        "memory",
        "venv",
    }
)
MAX_FILE_BYTES = 200_000
MAX_READ_BYTES = 50_000
MAX_SEARCH_RESULTS = 50
MAX_PROJECT_ENTRIES = 300


class Workspace:
    """Provide bounded file operations within one generated-project directory."""

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise NotADirectoryError(f"Workspace directory does not exist: {self.root}")

    def _resolve(self, relative_path: str) -> Path:
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise ValueError("A non-empty workspace-relative path is required.")
        if "\x00" in relative_path:
            raise ValueError("Workspace paths cannot contain null characters.")
        if Path(relative_path).is_absolute() or PureWindowsPath(
            relative_path
        ).is_absolute():
            raise ValueError("Use a workspace-relative path.")

        supplied_parts = Path(relative_path).parts
        if ".." in supplied_parts:
            raise ValueError("Parent-directory traversal is not allowed.")

        candidate = self.root / relative_path
        resolved = candidate.resolve()
        try:
            relative = resolved.relative_to(self.root)
        except ValueError as error:
            raise ValueError("Path must stay inside the project workspace.") from error

        if any(part.casefold() in IGNORED_DIRECTORIES for part in relative.parts):
            raise ValueError("Access to internal, virtual-environment, or cache paths is denied.")
        if any(
            part.casefold() == ".env" or part.casefold().startswith(".env.")
            for part in relative.parts
        ):
            raise ValueError("Access to environment files is denied.")
        if resolved.suffix.casefold() in {".pem", ".p12", ".pfx", ".key"}:
            raise ValueError("Access to private-key files is denied.")
        if _contains_symlink(candidate, self.root):
            raise ValueError("Symlink paths are not available to workspace tools.")
        return resolved

    def inspect(self) -> list[str]:
        """Return a bounded listing of visible workspace paths."""
        entries: list[str] = []
        for current, directories, files in os.walk(
            self.root, topdown=True, followlinks=False
        ):
            current_path = Path(current)
            directories[:] = [
                name
                for name in directories
                if name.casefold() not in IGNORED_DIRECTORIES
                and not name.casefold().startswith(".env")
                and not (current_path / name).is_symlink()
            ]
            for name in [*directories, *files]:
                path = current_path / name
                try:
                    relative = path.relative_to(self.root)
                    self._resolve(relative.as_posix())
                except (ValueError, OSError):
                    continue
                entries.append(relative.as_posix() + ("/" if path.is_dir() else ""))
                if len(entries) >= MAX_PROJECT_ENTRIES:
                    return entries
        return entries

    def search(self, query: str, file_pattern: str = "*") -> list[str]:
        """Search visible paths and bounded UTF-8 text contents."""
        if not query.strip():
            raise ValueError("Search query cannot be empty.")
        if not file_pattern.strip():
            raise ValueError("File pattern cannot be empty.")

        matches: list[str] = []
        lowered_query = query.casefold()
        for relative in self.inspect():
            if relative.endswith("/"):
                continue
            path = self._resolve(relative)
            if not path.is_file():
                continue
            if not fnmatch(path.name, file_pattern) and not fnmatch(
                relative, file_pattern
            ):
                continue

            if lowered_query in relative.casefold():
                matches.append(f"{relative}: [path match]")
            if path.stat().st_size > MAX_FILE_BYTES:
                continue

            try:
                with path.open("r", encoding="utf-8") as file:
                    for line_number, line in enumerate(file, start=1):
                        if lowered_query in line.casefold():
                            matches.append(
                                f"{relative}:{line_number}: {line.strip()[:240]}"
                            )
                            if len(matches) >= MAX_SEARCH_RESULTS:
                                return matches
            except UnicodeDecodeError:
                continue

            if len(matches) >= MAX_SEARCH_RESULTS:
                return matches
        return matches

    def read(self, relative_path: str) -> str:
        path = self._resolve(relative_path)
        if not path.is_file():
            raise FileNotFoundError(f"File does not exist: {relative_path}")
        if path.stat().st_size > MAX_READ_BYTES:
            raise ValueError(f"File exceeds the {MAX_READ_BYTES}-byte read limit.")
        return path.read_text(encoding="utf-8")

    def create(self, relative_path: str, content: str) -> str:
        path = self._resolve(relative_path)
        _validate_content(content)
        if path.exists():
            raise FileExistsError(f"File already exists: {relative_path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="") as file:
            file.write(content)
        return path.relative_to(self.root).as_posix()

    def replace_once(
        self, relative_path: str, old_text: str, new_text: str
    ) -> str:
        if not old_text:
            raise ValueError("old_text cannot be empty.")
        _validate_content(new_text)
        path = self._resolve(relative_path)
        if not path.is_file():
            raise FileNotFoundError(f"File does not exist: {relative_path}")
        if path.stat().st_size > MAX_FILE_BYTES:
            raise ValueError(f"File exceeds the {MAX_FILE_BYTES}-byte edit limit.")

        content = path.read_text(encoding="utf-8")
        count = content.count(old_text)
        if count != 1:
            raise ValueError(
                f"Expected old_text exactly once; found {count} occurrences."
            )
        updated = content.replace(old_text, new_text, 1)
        _validate_content(updated)
        path.write_text(updated, encoding="utf-8")
        return path.relative_to(self.root).as_posix()


def _validate_content(content: str) -> None:
    if not isinstance(content, str):
        raise TypeError("File content must be text.")
    if "\x00" in content:
        raise ValueError("File content cannot contain null characters.")
    if len(content.encode("utf-8")) > MAX_FILE_BYTES:
        raise ValueError(f"File content exceeds the {MAX_FILE_BYTES}-byte limit.")


def _contains_symlink(path: Path, root: Path) -> bool:
    current = root
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        return True
    for part in parts:
        current = current / part
        if current.is_symlink():
            return True
    return False
