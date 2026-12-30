
import re
import sys
from pathlib import Path

from mcp.server import MCPServer
from psycopg import sql

# Add the project root to Python's import path.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from servers.docs_server.database import get_connection


mcp = MCPServer("Database MCP Server")

ALLOWED_TABLES = {
    "documents",
    "document_chunks",
}


def validate_table_name(table_name: str) -> str:
    """Allow access only to approved tables."""

    if table_name not in ALLOWED_TABLES:
        raise ValueError("Access to this table is not allowed.")

    return table_name


@mcp.tool()
def list_tables() -> str:
    """List approved tables in the database."""

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_type = 'BASE TABLE'
              AND table_name = ANY(%s)
            ORDER BY table_name
            """,
            (list(ALLOWED_TABLES),)
        ).fetchall()

    if not rows:
        return "No approved tables found."

    return "Available approved tables:\n" + "\n".join(
        row[0] for row in rows
    )


@mcp.tool()
def describe_table(table_name: str) -> str:
    """Show the columns and data types of an approved table."""

    validate_table_name(table_name)

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = %s
            ORDER BY ordinal_position
            """,
            (table_name,)
        ).fetchall()

    if not rows:
        return "Table not found."

    output = [f"Table: {table_name}", "Columns:"]

    for column, data_type, nullable in rows:
        output.append(
            f"- {column}: {data_type} (nullable: {nullable})"
        )

    return "\n".join(output)


@mcp.tool()
def get_table_data(
    table_name: str,
    limit: int = 20
) -> str:
    """Read records from an approved table."""

    validate_table_name(table_name)

    if not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100.")

    query = sql.SQL(
        "SELECT * FROM {} LIMIT %s"
    ).format(sql.Identifier(table_name))

    with get_connection() as connection:
        cursor = connection.execute(query, (limit,))
        rows = cursor.fetchall()
        columns = [description.name for description in cursor.description]

    if not rows:
        return "No records found."

    output = [f"Table: {table_name}", "Records:"]

    for row_number, row in enumerate(rows, start=1):
        output.append(f"\nRecord {row_number}")

        for column, value in zip(columns, row):
            if column == "embedding":
                value = "[embedding vector]"

            output.append(f"{column}: {value}")

    return "\n".join(output)


@mcp.tool()
def read_query(query: str) -> str:
    """Execute a restricted, read-only SELECT query."""

    if not query or not query.strip():
        raise ValueError("Query cannot be empty.")

    if len(query) > 2000:
        raise ValueError("Query is too long.")

    cleaned_query = query.strip().rstrip(";").strip()

    if ";" in cleaned_query:
        raise ValueError("Only one SQL statement is allowed.")

    if not re.match(r"(?is)^SELECT\b", cleaned_query):
        raise ValueError("Only SELECT queries are allowed.")

    forbidden = re.compile(
        r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|"
        r"GRANT|REVOKE|COPY|CALL|DO|EXECUTE|PG_SLEEP|"
        r"SET|RESET|VACUUM|ANALYZE)\b",
        re.IGNORECASE
    )

    if forbidden.search(cleaned_query):
        raise ValueError("This SQL operation is not allowed.")

    mentioned_tables = re.findall(
        r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)",
        cleaned_query,
        re.IGNORECASE
    )

    if not mentioned_tables:
        raise ValueError("Query must read from an approved table.")

    for table_name in mentioned_tables:
        validate_table_name(table_name)

    with get_connection() as connection:
        with connection.transaction():
            connection.execute("SET TRANSACTION READ ONLY")
            connection.execute("SET LOCAL statement_timeout = '5s'")

            cursor = connection.execute(cleaned_query)
            rows = cursor.fetchmany(101)
            columns = [
                description.name
                for description in cursor.description
            ]

    if not rows:
        return "Query returned no records."

    output = ["Query results:"]

    for row_number, row in enumerate(rows[:100], start=1):
        output.append(f"\nRecord {row_number}")

        for column, value in zip(columns, row):
            if column == "embedding":
                value = "[embedding vector]"

            output.append(f"{column}: {value}")

    if len(rows) > 100:
        output.append("\nResults limited to 100 records.")

    return "\n".join(output)


if __name__ == "__main__":
    mcp.run()
