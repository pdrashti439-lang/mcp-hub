
from pathlib import Path

from mcp.server import MCPServer


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FILES_DIR = PROJECT_ROOT / "data" / "files"

MAX_FILE_SIZE = 5 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    ".txt",
    ".md",
    ".csv",
    ".json",
}

mcp = MCPServer("Files MCP Server")


def get_safe_file_path(filename: str) -> Path:
    """Validate a filename and restrict access to the approved folder."""

    if not filename or Path(filename).name != filename:
        raise ValueError("Invalid filename. Use a filename without folders.")

    file_path = FILES_DIR / filename

    if file_path.is_symlink():
        raise ValueError("Symbolic links are not allowed.")

    if file_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError("This file type is not allowed.")

    resolved_path = file_path.resolve()

    try:
        resolved_path.relative_to(FILES_DIR.resolve())
    except ValueError:
        raise ValueError("Access outside the approved folder is not allowed.")

    return resolved_path


@mcp.tool()
def list_files() -> str:
    """List files in the approved files folder."""

    FILES_DIR.mkdir(parents=True, exist_ok=True)

    files = []

    for file_path in sorted(FILES_DIR.iterdir()):
        if file_path.is_symlink() or not file_path.is_file():
            continue

        if (
            file_path.suffix.lower() in ALLOWED_EXTENSIONS
            and file_path.stat().st_size <= MAX_FILE_SIZE
        ):
            files.append(file_path.name)

    if not files:
        return "No files found."

    return "Available files:\n" + "\n".join(files)


@mcp.tool()
def read_file(filename: str) -> str:
    """Read a text file from the approved folder."""

    file_path = get_safe_file_path(filename)

    if not file_path.is_file():
        raise FileNotFoundError("File not found.")

    if file_path.stat().st_size > MAX_FILE_SIZE:
        raise ValueError("File exceeds the 5 MB limit.")

    return file_path.read_text(
        encoding="utf-8",
        errors="replace"
    )


@mcp.tool()
def write_file(
    filename: str,
    content: str,
    overwrite: bool = False
) -> str:
    """Create a new file or update an existing file."""

    file_path = get_safe_file_path(filename)

    if len(content.encode("utf-8")) > MAX_FILE_SIZE:
        raise ValueError("Content exceeds the 5 MB limit.")

    if file_path.is_symlink():
        raise ValueError("Symbolic links are not allowed.")

    if file_path.exists() and not overwrite:
        raise FileExistsError(
            "File already exists. Set overwrite to true to replace it."
        )

    FILES_DIR.mkdir(parents=True, exist_ok=True)

    file_path.write_text(content, encoding="utf-8")

    return f"File saved successfully: {filename}"


@mcp.tool()
def delete_file(filename: str) -> str:
    """Delete a file from the approved folder."""

    file_path = get_safe_file_path(filename)

    if file_path.is_symlink():
        raise ValueError("Symbolic links are not allowed.")

    if not file_path.is_file():
        raise FileNotFoundError("File not found.")

    file_path.unlink()

    return f"File deleted successfully: {filename}"


@mcp.tool()
def search_files(query: str) -> str:
    """Search approved files by filename."""

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    FILES_DIR.mkdir(parents=True, exist_ok=True)

    matches = []

    for file_path in sorted(FILES_DIR.iterdir()):
        if file_path.is_symlink() or not file_path.is_file():
            continue

        if (
            file_path.suffix.lower() in ALLOWED_EXTENSIONS
            and file_path.stat().st_size <= MAX_FILE_SIZE
            and query.lower() in file_path.name.lower()
        ):
            matches.append(file_path.name)

    if not matches:
        return "No matching files found."

    return "Matching files:\n" + "\n".join(matches)


if __name__ == "__main__":
    FILES_DIR.mkdir(parents=True, exist_ok=True)
    mcp.run()
