from typing import Any

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.mcp_client import (
    call_mcp_tool,
    discover_server_tools,
)
from backend.agent import run_agent

from backend.auth import (
    SignupRequest,
    LoginRequest,
    register_user,
    authenticate_user,
    create_access_token,
    get_current_user,
)


app = FastAPI(
    title="MCP Hub API",
    description="Backend API for connecting AI applications with MCP servers",
    version="1.0.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


ALLOWED_TOOLS = {
    "calculator": [
        "add",
        "subtract",
        "multiply",
        "divide",
    ],
    "docs": [
        "list_documents",
        "read_document",
        "search_documents",
        "semantic_search",
    ],
    "database": [
        "list_tables",
        "describe_table",
        "get_table_data",
        "read_query",
    ],
    "github": [
        "get_repository",
        "list_issues",
        "list_branches",
        "read_file",
    ],
    "files": [
        "list_files",
        "read_file",
        "search_files",
    ],
}


class ToolCallRequest(BaseModel):
    server: str
    tool: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class AgentChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


@app.get("/")
def home():
    return {
        "message": "Welcome to MCP Hub Backend",
        "status": "running",
    }


@app.get("/api/health")
def health_check():
    return {
        "success": True,
        "application": "MCP Hub",
        "backend": "running",
        "mcp_servers": "Connected on demand",
    }


@app.get("/api/info")
def application_info():
    return {
        "name": "MCP Hub",
        "version": "1.0.0",
        "description": "A platform for connecting AI applications with MCP servers",
        "servers": list(ALLOWED_TOOLS.keys()),
    }


@app.get("/api/servers")
def get_servers(
    current_user: dict[str, Any] = Depends(get_current_user),
):
    return {
        "success": True,
        "servers": [
            {
                "name": server_name,
                "tools": tools,
            }
            for server_name, tools in ALLOWED_TOOLS.items()
        ],
    }


@app.get("/api/servers/{server_name}/tools")
async def get_server_tools(
    server_name: str,
    current_user: dict[str, Any] = Depends(get_current_user),
):

    if server_name not in ALLOWED_TOOLS:
        raise HTTPException(
            status_code=404,
            detail="MCP server not found.",
        )

    try:
        tools = await discover_server_tools(
            server_name,
            ALLOWED_TOOLS[server_name],
        )

        return {
            "success": True,
            "server": server_name,
            "total_tools": len(tools),
            "tools": tools,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=f"Tool discovery failed: {error}",
        )


# ---------------- AUTHENTICATION ----------------

@app.post(
    "/api/auth/signup",
    status_code=status.HTTP_201_CREATED,
)
def signup(request: SignupRequest):

    user = register_user(request)
    token = create_access_token(user["id"])

    return {
        "success": True,
        "message": "Account created successfully.",
        "access_token": token,
        "token_type": "bearer",
        "user": user,
    }


@app.post("/api/auth/login")
def login(request: LoginRequest):

    user = authenticate_user(request)
    token = create_access_token(user["id"])

    return {
        "success": True,
        "message": "Login successful.",
        "access_token": token,
        "token_type": "bearer",
        "user": user,
    }


@app.get("/api/auth/me")
def get_my_profile(
    current_user: dict[str, Any] = Depends(get_current_user),
):
    return {
        "success": True,
        "user": current_user,
    }


# ---------------- PROTECTED MCP TOOLS ----------------

@app.post("/api/tools/call")
async def execute_tool(
    request: ToolCallRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
):

    if request.server not in ALLOWED_TOOLS:
        raise HTTPException(
            status_code=404,
            detail="MCP server not found.",
        )

    if request.tool not in ALLOWED_TOOLS[request.server]:
        raise HTTPException(
            status_code=403,
            detail="This tool is not enabled through the API.",
        )

    try:
        result = await call_mcp_tool(
            request.server,
            request.tool,
            request.arguments,
        )

        if result.startswith("Tool execution failed:"):
            raise HTTPException(
                status_code=502,
                detail=result,
            )

        return {
            "success": True,
            "server": request.server,
            "tool": request.tool,
            "result": result,
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=f"MCP tool execution failed: {error}",
        )


# ---------------- PROTECTED AI AGENT ----------------

@app.post("/api/agent/chat")
async def agent_chat(
    request: AgentChatRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
):

    try:
        result = await run_agent(request.message)

        return {
            "success": result["success"],
            "question": request.message,
            "answer": result["answer"],
            "tools_used": result["tools_used"],
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=f"AI Agent execution failed: {error}",
        )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )
