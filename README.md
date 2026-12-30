# MCP Hub – AI-Powered Model Context Protocol Workspace

MCP Hub is a web-based workspace that connects AI applications with multiple Model Context Protocol (MCP) servers through a centralized interface.

It combines a React frontend, FastAPI backend, PostgreSQL database and a locally hosted Ollama language model to provide AI-assisted interaction with tools and data.

## Features

### 1. Dashboard
- Centralized MCP workspace.
- Overview of available MCP servers.
- Server and tool discovery.
- Light and dark themes.

### 2. MCP Tool Explorer
- Discover available MCP tools.
- View tool input schemas.
- Execute tools through the backend.
- Display tool execution results.

### 3. AI Assistant
- AI-powered conversational interface.
- Uses a locally hosted Ollama model.
- Discovers permitted MCP tools.
- Executes tools when required by a user request.
- Returns responses with tool usage information.

### 4. MCP Servers

The project currently includes five MCP servers:

| Server | Purpose |
|---|---|
| Calculator | Mathematical operations |
| Docs | Document listing, reading and searching |
| Database | Database table inspection and read queries |
| GitHub | Repository information and read operations |
| Files | File listing, reading and searching |

The AI agent uses an allowlist to restrict which tools it can discover and execute.

### 5. Authentication
- User registration and login.
- Password hashing using bcrypt.
- JWT-based authentication.
- Protected API endpoints.
- Session persistence in the frontend.

### 6. Database
- PostgreSQL 16.
- pgvector extension.
- Document storage.
- Document chunk storage and vector embeddings.
- User account storage.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React 19 |
| Language | TypeScript |
| Frontend tooling | Vite |
| Backend | Python, FastAPI |
| API server | Uvicorn |
| MCP integration | MCP Python SDK |
| AI model runtime | Ollama |
| Language model | Qwen 2.5 3B |
| Database | PostgreSQL 16 |
| Vector database support | pgvector |
| Authentication | JWT |
| Password security | bcrypt |
| HTTP client | httpx |
| Python dependency manager | uv |
| Containerization | Docker Compose |

## Project Architecture

```text
                       USER
                         |
                         v
                REACT FRONTEND
                React + TypeScript
                         |
                         v
                  FASTAPI BACKEND
                         |
             +-----------+-----------+
             |           |           |
             v           v           v
        AUTHENTICATION  AI AGENT   TOOL API
             |           |           |
             |           v           |
             |         OLLAMA        |
             |       Qwen 2.5        |
             |           |           |
             |           v           |
             |      MCP CLIENT       |
             |           |           |
             |     +-----+-----+     |
             |     |     |     |     |
             |     v     v     v     v
             | Calculator Docs Database
             | GitHub and Files
             |
             v
        POSTGRESQL DATABASE
        Users and Documents
E0F
