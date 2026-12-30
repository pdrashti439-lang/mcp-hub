
from pathlib import Path
import re

import numpy as np
from mcp.server import MCPServer

from database import get_connection
from embedding import split_into_chunks, generate_embeddings
from pypdf import PdfReader


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS_DIR = PROJECT_ROOT / "data" / "documents"

MAX_FILE_SIZE = 10 * 1024 * 1024
ALLOWED_EXTENSIONS = {".txt", ".md", ".pdf"}

mcp = MCPServer("Docs MCP Server")


def get_safe_file_path(filename: str) -> Path:
    """Allow access only to approved document files."""

    if not filename or Path(filename).name != filename:
        raise ValueError("Invalid filename.")

    original_path = DOCUMENTS_DIR / filename

    if original_path.is_symlink():
        raise ValueError("Symbolic links are not allowed.")

    file_path = original_path.resolve()

    try:
        file_path.relative_to(DOCUMENTS_DIR.resolve())
    except ValueError:
        raise ValueError(
            "Access outside the documents folder is not allowed."
        )

    if not file_path.is_file():
        raise FileNotFoundError("Document not found.")

    if file_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported document type.")

    if file_path.stat().st_size > MAX_FILE_SIZE:
        raise ValueError("Document exceeds the 10 MB limit.")

    return file_path


def extract_text(file_path: Path) -> str:
    """Extract text from TXT, Markdown and PDF files."""

    extension = file_path.suffix.lower()

    if extension in {".txt", ".md"}:
        return file_path.read_text(
            encoding="utf-8",
            errors="replace"
        )

    if extension == ".pdf":
        reader = PdfReader(str(file_path))

        if reader.is_encrypted:
            raise ValueError("Encrypted PDF files are not supported.")

        pages = []

        for page in reader.pages:
            pages.append(page.extract_text() or "")

        return "\n".join(pages)

    raise ValueError("Unsupported document format.")


@mcp.tool()
def list_documents() -> str:
    """List documents available in the approved folder."""

    DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)

    files = []

    for file_path in sorted(DOCUMENTS_DIR.iterdir()):
        if file_path.is_symlink() or not file_path.is_file():
            continue

        if (
            file_path.suffix.lower() in ALLOWED_EXTENSIONS
            and file_path.stat().st_size <= MAX_FILE_SIZE
        ):
            files.append(file_path.name)

    if not files:
        return "No documents found."

    return "Available documents:\n" + "\n".join(files)


@mcp.tool()
def read_document(filename: str) -> str:
    """Read an approved document."""

    file_path = get_safe_file_path(filename)
    content = extract_text(file_path)

    if not content.strip():
        return "No readable text found."

    return content[:12000]


@mcp.tool()
def search_documents(
    query: str,
    max_results: int = 5
) -> str:
    """Search document paragraphs using keyword matching."""

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if len(query) > 500:
        raise ValueError("Search query is too long.")

    if not 1 <= max_results <= 10:
        raise ValueError("max_results must be between 1 and 10.")

    query_words = set(re.findall(r"\w+", query.lower()))
    results = []

    for file_path in sorted(DOCUMENTS_DIR.iterdir()):
        if file_path.is_symlink() or not file_path.is_file():
            continue

        if file_path.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue

        try:
            safe_path = get_safe_file_path(file_path.name)
            content = extract_text(safe_path)
        except Exception:
            continue

        paragraphs = [
            p.strip()
            for p in re.split(r"\n+", content)
            if p.strip()
        ]

        for paragraph in paragraphs:
            paragraph_words = set(
                re.findall(r"\w+", paragraph.lower())
            )

            score = len(query_words.intersection(paragraph_words))

            if score:
                results.append(
                    (score, file_path.name, paragraph[:1000])
                )

    results.sort(key=lambda item: item[0], reverse=True)

    if not results:
        return "No matching information found."

    output = ["Keyword search results:"]

    for index, (score, filename, content) in enumerate(
        results[:max_results], start=1
    ):
        output.append(
            f"\nResult {index}\n"
            f"Document: {filename}\n"
            f"Match score: {score}\n"
            f"Content: {content}"
        )

    return "\n".join(output)


@mcp.tool()
def index_document(filename: str) -> str:
    """Extract, chunk, embed and save a document in PostgreSQL."""

    file_path = get_safe_file_path(filename)
    content = extract_text(file_path)

    if not content.strip():
        raise ValueError("Document contains no readable text.")

    chunks = split_into_chunks(content)

    if not chunks:
        raise ValueError("No document chunks were generated.")

    if len(chunks) > 2000:
        raise ValueError("Document creates too many chunks.")

    embeddings = generate_embeddings(chunks)

    if embeddings.shape[1] != 384:
        raise ValueError("Unexpected embedding dimensions.")

    with get_connection() as connection:
        row = connection.execute(
            """
            INSERT INTO documents (filename, file_type, file_size)
            VALUES (%s, %s, %s)
            ON CONFLICT (filename)
            DO UPDATE SET
                file_type = EXCLUDED.file_type,
                file_size = EXCLUDED.file_size
            RETURNING id
            """,
            (
                file_path.name,
                file_path.suffix.lower(),
                file_path.stat().st_size
            )
        ).fetchone()

        document_id = row[0]

        connection.execute(
            "DELETE FROM document_chunks WHERE document_id = %s",
            (document_id,)
        )

        # Psycopg 3 executemany belongs to the cursor.
        with connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO document_chunks
                    (document_id, chunk_index, content, embedding)
                VALUES (%s, %s, %s, %s)
                """,
                [
                    (
                        document_id,
                        index,
                        chunk,
                        np.asarray(embedding, dtype=np.float32)
                    )
                    for index, (chunk, embedding)
                    in enumerate(zip(chunks, embeddings))
                ]
            )

    return (
        f"Successfully indexed {filename}.\n"
        f"Document ID: {document_id}\n"
        f"Chunks stored: {len(chunks)}"
    )


@mcp.tool()
def semantic_search(
    query: str,
    max_results: int = 5
) -> str:
    """Find relevant document passages using AI embeddings."""

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if len(query) > 500:
        raise ValueError("Search query is too long.")

    if not 1 <= max_results <= 10:
        raise ValueError("max_results must be between 1 and 10.")

    query_embedding = generate_embeddings([query])[0]
    query_vector = np.asarray(query_embedding, dtype=np.float32)

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                d.filename,
                c.content,
                1 - (c.embedding <=> %s) AS similarity
            FROM document_chunks AS c
            JOIN documents AS d
                ON d.id = c.document_id
            WHERE c.embedding IS NOT NULL
            ORDER BY c.embedding <=> %s
            LIMIT %s
            """,
            (query_vector, query_vector, max_results)
        ).fetchall()

    if not rows:
        return "No indexed document content found. Index a document first."

    output = ["Semantic search results:"]

    for index, (filename, content, similarity) in enumerate(
        rows, start=1
    ):
        output.append(
            f"\nResult {index}\n"
            f"Document: {filename}\n"
            f"Similarity: {float(similarity):.4f}\n"
            f"Content: {content}"
        )

    return "\n".join(output)


if __name__ == "__main__":
    DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
    mcp.run()
