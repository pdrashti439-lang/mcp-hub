
import { useEffect, useRef, useState, type FormEvent } from "react";
import "./App.css";

type Server = { name: string; tools: string[] };

type SchemaProperty = {
  type?: string;
  title?: string;
  description?: string;
  default?: unknown;
  enum?: unknown[];
  items?: SchemaProperty;
  properties?: Record<string, SchemaProperty>;
};

type ToolDefinition = {
  name: string;
  description?: string;
  input_schema?: {
    type?: string;
    properties?: Record<string, SchemaProperty>;
    required?: string[];
  };
};

type Message = {
  role: "assistant" | "user";
  content: string;
  tools?: { server: string; tool: string }[];
};

type ToolResult = {
  success: boolean;
  output: string;
};

const API = "http://127.0.0.1:8000";

const serverInfo: Record<string, { icon: string; description: string; color: string }> = {
  calculator: { icon: "∑", description: "Mathematical operations", color: "violet" },
  docs: { icon: "▤", description: "Document search and knowledge", color: "blue" },
  database: { icon: "▦", description: "Database queries and records", color: "green" },
  github: { icon: "⌘", description: "Repository integrations", color: "orange" },
  files: { icon: "▱", description: "File management and search", color: "pink" },
};

const toolDescriptions: Record<string, string> = {
  add: "Add two numbers.",
  subtract: "Subtract the second number from the first.",
  multiply: "Multiply two numbers.",
  divide: "Divide the first number by the second.",
  list_documents: "Display documents available in the documents folder.",
  read_document: "Read the contents of a selected document.",
  search_documents: "Search documents using keywords.",
  semantic_search: "Search documents by meaning using AI embeddings.",
  list_tables: "Display available database tables.",
  describe_table: "Display the columns and data types of a database table.",
  get_table_data: "Retrieve records from a database table.",
  read_query: "Execute an approved read-only database query.",
  get_repository: "Retrieve GitHub repository information.",
  list_issues: "List issues in a GitHub repository.",
  list_branches: "List repository branches.",
  read_file: "Read a file from the selected repository or files folder.",
  list_files: "Display available files.",
  search_files: "Search for files by filename.",
};

function initialValuesForTool(tool?: ToolDefinition): Record<string, unknown> {
  const properties = tool?.input_schema?.properties || {};
  const required = tool?.input_schema?.required || [];
  const values: Record<string, unknown> = {};

  Object.entries(properties).forEach(([name, property]) => {
    if (Object.prototype.hasOwnProperty.call(property, "default")) {
      values[name] = property.default;
    } else if (required.includes(name)) {
      if (property.enum?.length) values[name] = property.enum[0];
      else if (property.type === "boolean") values[name] = false;
      else if (property.type === "array") values[name] = [];
      else if (property.type === "object") values[name] = {};
      else values[name] = "";
    } else if (property.type === "boolean") {
      values[name] = false;
    }
  });

  return values;
}

function parseEnumValue(value: string, property: SchemaProperty): unknown {
  const match = property.enum?.find((item) => String(item) === value);
  return match === undefined ? value : match;
}

function App() {
  const [theme, setTheme] = useState<"light" | "dark">(
    () => (localStorage.getItem("mcp-theme") as "light" | "dark") || "light"
  );

  const [servers, setServers] = useState<Server[]>([]);
  const [online, setOnline] = useState(false);
  const [loading, setLoading] = useState(true);

  const [selectedServer, setSelectedServer] = useState("");
  const [selectedTool, setSelectedTool] = useState("");
  const [toolSchemas, setToolSchemas] = useState<Record<string, ToolDefinition[]>>({});
  const [formValues, setFormValues] = useState<Record<string, unknown>>({});
  const [schemaLoading, setSchemaLoading] = useState(false);
  const [executingTool, setExecutingTool] = useState(false);
  const [toolResult, setToolResult] = useState<ToolResult | null>(null);

  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);

  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content:
        "Hello! I'm your MCP Hub assistant. I can use your connected tools to answer questions and complete tasks. What would you like to explore?",
    },
  ]);

  const chatEnd = useRef<HTMLDivElement>(null);

  useEffect(() => {
    localStorage.setItem("mcp-theme", theme);
  }, [theme]);

  useEffect(() => {
    fetchServers();
  }, []);

  useEffect(() => {
    chatEnd.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  async function fetchServers() {
    setLoading(true);

    try {
      const response = await fetch(`${API}/api/servers`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("mcp-access-token") || ""}`,
        },
      });
      if (!response.ok) throw new Error("Backend unavailable");

      const data = await response.json();
      const availableServers: Server[] = data.servers || [];
      setServers(availableServers);
      setOnline(true);

      setSchemaLoading(true);
      const schemaEntries = await Promise.all(
        availableServers.map(async (server) => {
          try {
            const schemaResponse = await fetch(
              `${API}/api/servers/${encodeURIComponent(server.name)}/tools`,
              {
                headers: {
                  Authorization: `Bearer ${localStorage.getItem("mcp-access-token") || ""}`,
                },
              }
            );
            if (!schemaResponse.ok) throw new Error(`Could not load ${server.name} schemas`);
            const schemaData = await schemaResponse.json();
            return [server.name, (schemaData.tools || []) as ToolDefinition[]] as const;
          } catch {
            return [server.name, [] as ToolDefinition[]] as const;
          }
        })
      );

      const schemaMap = Object.fromEntries(schemaEntries) as Record<string, ToolDefinition[]>;
      setToolSchemas(schemaMap);
      setSchemaLoading(false);

      if (availableServers.length > 0) {
        const firstServer = availableServers[0];
        const chosenServer = availableServers.find((item) => item.name === selectedServer)
          || firstServer;
        const chosenTool = chosenServer.tools.includes(selectedTool)
          ? selectedTool
          : chosenServer.tools[0] || "";

        setSelectedServer(chosenServer.name);
        setSelectedTool(chosenTool);

        const definition = schemaMap[chosenServer.name]?.find(
          (item) => item.name === chosenTool
        );

        setFormValues(initialValuesForTool(definition));
      }
    } catch {
      setOnline(false);
      setServers([]);
      setToolSchemas({});
      setSchemaLoading(false);
    } finally {
      setLoading(false);
    }
  }

  function selectServer(server: Server) {
    const nextTool = server.tools[0] || "";
    const definition = toolSchemas[server.name]?.find(
      (item) => item.name === nextTool
    );

    setSelectedServer(server.name);
    setSelectedTool(nextTool);
    setFormValues(initialValuesForTool(definition));
    setToolResult(null);
  }

  function selectTool(tool: string) {
    const definition = toolSchemas[selectedServer]?.find(
      (item) => item.name === tool
    );

    setSelectedTool(tool);
    setFormValues(initialValuesForTool(definition));
    setToolResult(null);
  }

  function updateField(name: string, value: unknown) {
    setFormValues((current) => ({ ...current, [name]: value }));
  }

  function getToolArguments(): Record<string, unknown> {
    const definition = toolSchemas[selectedServer]?.find(
      (item) => item.name === selectedTool
    );

    const properties = definition?.input_schema?.properties || {};
    const required = definition?.input_schema?.required || [];
    const result: Record<string, unknown> = {};

    Object.entries(properties).forEach(([name, property]) => {
      const value = formValues[name];

      if (value === undefined || value === null || value === "") {
        if (required.includes(name)) {
          throw new Error(`Please enter the required field: ${property.title || name}`);
        }
        return;
      }

      if (property.type === "number" || property.type === "integer") {
        const numberValue = Number(value);

        if (!Number.isFinite(numberValue)) {
          throw new Error(`${name} must be a valid number.`);
        }

        result[name] = property.type === "integer"
          ? Math.trunc(numberValue)
          : numberValue;
      } else if (property.type === "object" || property.type === "array") {
        if (typeof value === "string") {
          try {
            const parsedValue = JSON.parse(value);

            if (property.type === "array" && !Array.isArray(parsedValue)) {
              throw new Error(`${name} must be a JSON array.`);
            }

            if (
              property.type === "object" &&
              (parsedValue === null ||
                Array.isArray(parsedValue) ||
                typeof parsedValue !== "object")
            ) {
              throw new Error(`${name} must be a JSON object.`);
            }

            result[name] = parsedValue;
          } catch (error) {
            throw new Error(
              error instanceof Error ? error.message : `${name} contains invalid JSON.`
            );
          }
        } else {
          result[name] = value;
        }
      } else {
        result[name] = value;
      }
    });

    return result;
  }

  async function executeTool() {
    if (!selectedServer || !selectedTool || executingTool) return;

    let parsedArguments: Record<string, unknown>;

    try {
      parsedArguments = getToolArguments();
    } catch (error) {
      setToolResult({
        success: false,
        output: error instanceof Error
          ? error.message
          : "Please check the tool inputs.",
      });
      return;
    }

    setExecutingTool(true);
    setToolResult(null);

    try {
      const response = await fetch(`${API}/api/tools/call`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${localStorage.getItem("mcp-access-token") || ""}`,
        },
        body: JSON.stringify({
          server: selectedServer,
          tool: selectedTool,
          arguments: parsedArguments,
        }),
      });

      const data = await response.json();

      if (!response.ok || data.success === false) {
        throw new Error(
          data.detail || data.error || data.output || "Tool execution failed."
        );
      }

      // FIX: FastAPI returns the tool output in data.result.
      setToolResult({
        success: true,
        output: typeof data.result === "string"
          ? data.result
          : JSON.stringify(data.result ?? data, null, 2),
      });
    } catch (error) {
      setToolResult({
        success: false,
        output: error instanceof Error
          ? error.message
          : "Tool execution failed.",
      });
    } finally {
      setExecutingTool(false);
    }
  }

  async function ask(question: string) {
    const cleanQuestion = question.trim();
    if (!cleanQuestion || sending) return;

    setMessages((current) => [
      ...current,
      { role: "user", content: cleanQuestion },
    ]);

    setMessage("");
    setSending(true);

    try {
      const response = await fetch(`${API}/api/agent/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${localStorage.getItem("mcp-access-token") || ""}`,
        },
        body: JSON.stringify({ message: cleanQuestion }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || data.error || "The assistant could not complete the request."
        );
      }

      setMessages((current) => [
        ...current,
        {
          role: "assistant",

          // FIX: FastAPI returns the AI response in data.answer.
          content: data.answer || "I couldn't generate a response.",

          tools: data.tools_used || [],
        },
      ]);
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: error instanceof Error
            ? error.message
            : "Something went wrong.",
        },
      ]);
    } finally {
      setSending(false);
    }
  }

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await ask(message);
  }

  function toggleTheme() {
    setTheme((current) => (current === "light" ? "dark" : "light"));
  }

  const selectedDefinition = toolSchemas[selectedServer]?.find(
    (tool) => tool.name === selectedTool
  );

  const toolProperties = Object.entries(
    selectedDefinition?.input_schema?.properties || {}
  );

  const requiredFields = selectedDefinition?.input_schema?.required || [];

  return (
    <div className={`app-shell ${theme}`}>
      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />

      <main className="dashboard">
        <header className="topbar">
          <a className="brand" href="#home">
            <span className="brand-icon">✧</span>
            <span>MCP<span className="brand-accent">HUB</span></span>
          </a>

          <nav className="main-nav">
            <a className="active" href="#home">Overview</a>
            <a href="#tools">Tool Explorer</a>
            <a href="#assistant">AI Assistant</a>
          </nav>

          <div className="topbar-actions">
            <span className={`connection-pill ${online ? "connected" : "disconnected"}`}>
              <i />
              {loading ? "CONNECTING" : online ? "ALL SYSTEMS ONLINE" : "BACKEND OFFLINE"}
            </span>

            <button
              className="theme-toggle"
              onClick={toggleTheme}
              title="Toggle theme"
            >
              {theme === "light" ? "☾" : "☀"}
            </button>
          </div>
        </header>

        <section className="hero-section" id="home">
          <div className="hero-copy">
            <div className="eyebrow">
              <span /> MODEL CONTEXT PROTOCOL WORKSPACE
            </div>

            <h1>One hub.<br /><span>Infinite</span> possibilities.</h1>

            <p>
              Connect your tools, bring your data together, and let your local AI
              assistant turn complex workflows into simple conversations.
            </p>

            <div className="hero-actions">
              <a className="primary-link" href="#tools">
                Explore MCP tools <span>↗</span>
              </a>

              <a className="secondary-link" href="#assistant">
                Meet your AI assistant
              </a>
            </div>
          </div>

          <div className="hero-visual">
            <div className="orbit orbit-one" />
            <div className="orbit orbit-two" />
            <div className="orbit orbit-three" />

            <div className="hero-core">
              <span>✧</span>
              <small>MCP</small>
            </div>

            <div className="orbit-node node-calculator">
              <span>∑</span>
              <small>CALCULATOR</small>
            </div>

            <div className="orbit-node node-docs">
              <span>▤</span>
              <small>DOCS</small>
            </div>

            <div className="orbit-node node-database">
              <span>▦</span>
              <small>DATABASE</small>
            </div>

            <div className="orbit-node node-github">
              <span>⌘</span>
              <small>GITHUB</small>
            </div>

            <div className="orbit-node node-files">
              <span>▱</span>
              <small>FILES</small>
            </div>
          </div>
        </section>

        <section className="metrics-grid">
          <div className="metric-card">
            <div className="metric-icon purple">◈</div>

            <div>
              <span>CONNECTED SERVERS</span>
              <strong>{servers.length.toString().padStart(2, "0")}</strong>
            </div>

            <small>ACTIVE</small>
          </div>

          <div className="metric-card">
            <div className="metric-icon blue">⌘</div>

            <div>
              <span>AVAILABLE TOOLS</span>
              <strong>
                {servers.reduce(
                  (sum, server) => sum + server.tools.length,
                  0
                ).toString().padStart(2, "0")}
              </strong>
            </div>

            <small>DISCOVERED</small>
          </div>

          <div className="metric-card">
            <div className="metric-icon green">✧</div>

            <div>
              <span>AI ENGINE</span>
              <strong className="metric-engine">QWEN 2.5</strong>
            </div>

            <small>LOCAL MODEL</small>
          </div>
        </section>

        <section className="workspace-section" id="tools">
          <div className="section-heading">
            <div>
              <div className="section-label">YOUR CONNECTED ECOSYSTEM</div>
              <h2>Explore & execute tools</h2>
              <p>Discover the capabilities of every connected MCP server.</p>
            </div>

            <button
              className="refresh-button"
              onClick={fetchServers}
              disabled={loading}
            >
              ↻ {loading ? "Refreshing..." : "Refresh connections"}
            </button>
          </div>

          <div className="server-grid">
            {servers.map((server) => {
              const info = serverInfo[server.name] || {
                icon: "◈",
                description: "Connected MCP server",
                color: "violet",
              };

              return (
                <button
                  className={`server-card ${selectedServer === server.name ? "selected" : ""}`}
                  key={server.name}
                  onClick={() => selectServer(server)}
                >
                  <span className={`server-icon ${info.color}`}>
                    {info.icon}
                  </span>

                  <span className="server-card-copy">
                    <strong>{server.name}</strong>
                    <small>{info.description}</small>
                  </span>

                  <span className="server-tool-count">
                    {server.tools.length} tools
                  </span>
                </button>
              );
            })}
          </div>

          <div className="tool-explorer-layout">
            <section className="tool-list-panel">
              <div className="panel-heading">
                <div>
                  <span className="section-label">AVAILABLE CAPABILITIES</span>
                  <h3>{selectedServer || "Select a server"}</h3>
                </div>

                <span className="panel-count">
                  {servers.find((server) => server.name === selectedServer)?.tools.length || 0} TOOLS
                </span>
              </div>

              <div className="tool-list">
                {(servers.find((server) => server.name === selectedServer)?.tools || []).map((tool) => (
                  <button
                    className={`tool-list-item ${selectedTool === tool ? "active" : ""}`}
                    key={tool}
                    onClick={() => selectTool(tool)}
                  >
                    <span className="tool-item-symbol">⌘</span>

                    <span>
                      <strong>{tool}</strong>
                      <small>
                        {toolDescriptions[tool] || "Execute this MCP tool."}
                      </small>
                    </span>

                    <span className="tool-item-arrow">›</span>
                  </button>
                ))}

                {!loading &&
                  selectedServer &&
                  (servers.find((server) => server.name === selectedServer)?.tools.length || 0) === 0 && (
                    <div className="schema-empty">
                      No tools are available for this server.
                    </div>
                  )}
              </div>
            </section>

            <section className="tool-detail-panel">
              <div className="tool-detail-heading">
                <div>
                  <span className="section-label">MCP TOOL INTERFACE</span>
                  <h3>{selectedTool || "Choose a tool"}</h3>
                </div>

                <span className="tool-ready-badge">
                  <i /> READY
                </span>
              </div>

              <p className="tool-detail-description">
                {selectedDefinition?.description ||
                  toolDescriptions[selectedTool] ||
                  "Select a tool to view its input fields and execute it."}
              </p>

              <div className="tool-form-area">
                <div className="tool-form-title">
                  <strong>Tool arguments</strong>
                  <span>{toolProperties.length} INPUT FIELDS</span>
                </div>

                {schemaLoading ? (
                  <div className="schema-empty">
                    Loading tool input schema...
                  </div>
                ) : toolProperties.length === 0 ? (
                  <div className="schema-empty">
                    This tool does not require any input fields. You can execute it directly.
                  </div>
                ) : (
                  <div className="schema-fields">
                    {toolProperties.map(([fieldName, property]) => {
                      const required = requiredFields.includes(fieldName);
                      const fieldId = `tool-input-${fieldName}`;
                      const label = property.title || fieldName.replace(/_/g, " ");
                      const value = formValues[fieldName];

                      const inputValue =
                        value === undefined || value === null
                          ? ""
                          : String(value);

                      return (
                        <div className="tool-field schema-field" key={fieldName}>
                          <label htmlFor={fieldId}>
                            {label}
                            {required && <span className="required-mark"> *</span>}
                            <small>{property.type || "text"}</small>
                          </label>

                          {property.enum && property.enum.length > 0 ? (
                            <select
                              id={fieldId}
                              value={String(value ?? property.enum[0])}
                              onChange={(event) =>
                                updateField(
                                  fieldName,
                                  parseEnumValue(event.target.value, property)
                                )
                              }
                            >
                              {property.enum.map((option) => (
                                <option key={String(option)} value={String(option)}>
                                  {String(option)}
                                </option>
                              ))}
                            </select>
                          ) : property.type === "boolean" ? (
                            <label className="schema-checkbox" htmlFor={fieldId}>
                              <input
                                id={fieldId}
                                type="checkbox"
                                checked={Boolean(value)}
                                onChange={(event) =>
                                  updateField(fieldName, event.target.checked)
                                }
                              />

                              <span>
                                {Boolean(value) ? "Enabled" : "Disabled"}
                              </span>
                            </label>
                          ) : property.type === "object" || property.type === "array" ? (
                            <textarea
                              id={fieldId}
                              value={
                                typeof value === "string"
                                  ? value
                                  : JSON.stringify(
                                      value ?? (property.type === "array" ? [] : {}),
                                      null,
                                      2
                                    )
                              }
                              onChange={(event) =>
                                updateField(fieldName, event.target.value)
                              }
                              rows={4}
                              spellCheck={false}
                              placeholder={property.type === "array" ? "[]" : "{}"}
                            />
                          ) : (
                            <input
                              id={fieldId}
                              type={
                                property.type === "number" || property.type === "integer"
                                  ? "number"
                                  : "text"
                              }
                              step={property.type === "integer" ? "1" : "any"}
                              value={inputValue}
                              onChange={(event) =>
                                updateField(fieldName, event.target.value)
                              }
                              placeholder={
                                property.default !== undefined
                                  ? String(property.default)
                                  : `Enter ${label.toLowerCase()}`
                              }
                            />
                          )}

                          {property.description && (
                            <span className="schema-field-description">
                              {property.description}
                            </span>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}

                <span className="tool-input-hint">
                  Fields are generated automatically from the selected MCP tool schema. * Required fields.
                </span>
              </div>

              <div className="tool-execute-row">
                <span>Execution uses your FastAPI backend.</span>

                <button
                  className="tool-execute-button"
                  onClick={executeTool}
                  disabled={!online || !selectedTool || executingTool}
                >
                  {executingTool ? "Executing..." : "▶ Execute tool"}
                </button>
              </div>

              {toolResult && (
                <div
                  className={`tool-result ${
                    toolResult.success
                      ? "tool-result-success"
                      : "tool-result-error"
                  }`}
                >
                  <div className="tool-result-heading">
                    <strong>
                      {toolResult.success
                        ? "Execution successful"
                        : "Execution failed"}
                    </strong>

                    <span>
                      {toolResult.success ? "SUCCESS" : "ERROR"}
                    </span>
                  </div>

                  <pre>{toolResult.output}</pre>
                </div>
              )}
            </section>
          </div>

          <section className="assistant-panel" id="assistant">
            <div className="assistant-heading">
              <div className="assistant-heading-left">
                <div className="assistant-mark">✧</div>

                <div>
                  <div className="section-label">YOUR AI COMPANION</div>
                  <h2>Ask your workspace</h2>
                </div>
              </div>

              <span className="assistant-status">
                <i /> READY
              </span>
            </div>

            <div className="assistant-context">
              <span className="context-icon">✦</span>
              <span>
                Powered by <strong>Qwen 2.5</strong> and your MCP tools
              </span>
            </div>

            <div className="conversation">
              {messages.map((item, index) => (
                <div
                  className={`conversation-message ${item.role}`}
                  key={index}
                >
                  {item.role === "assistant" && (
                    <div className="conversation-avatar">✧</div>
                  )}

                  <div className="conversation-body">
                    <div className="conversation-author">
                      {item.role === "assistant" ? "MCP ASSISTANT" : "YOU"}
                    </div>

                    <div className="conversation-bubble">
                      {item.content}
                    </div>

                    {item.tools && item.tools.length > 0 && (
                      <div className="used-tools">
                        <span>TOOLS EXECUTED</span>

                        {item.tools.map((tool, i) => (
                          <code key={i}>
                            {tool.server}.{tool.tool}
                          </code>
                        ))}
                      </div>
                    )}
                  </div>

                  {item.role === "user" && (
                    <div className="user-avatar-small">D</div>
                  )}
                </div>
              ))}

              {sending && (
                <div className="conversation-message">
                  <div className="conversation-avatar">✧</div>

                  <div className="conversation-body">
                    <div className="conversation-author">
                      MCP ASSISTANT
                    </div>

                    <div className="conversation-bubble thinking">
                      Working on your request...
                    </div>
                  </div>
                </div>
              )}

              <div ref={chatEnd} />
            </div>

            <div className="prompt-suggestions">
              <span>TRY ASKING</span>

              <button onClick={() => ask("What is 25 plus 15? Use the calculator tool.")}>
                Calculate 25 + 15 <b>↗</b>
              </button>

              <button onClick={() => ask("Show me the available database tables.")}>
                Explore database <b>↗</b>
              </button>

              <button onClick={() => ask("List the available files.")}>
                List my files <b>↗</b>
              </button>
            </div>

            <form className="message-composer" onSubmit={sendMessage}>
              <input
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                placeholder="Ask your assistant anything..."
                disabled={sending}
              />

              <button
                type="submit"
                disabled={sending || !message.trim()}
              >
                {sending ? "..." : "Send ↗"}
              </button>
            </form>

            <div className="privacy-note">
              Your AI model runs locally on your machine through Ollama.
            </div>
          </section>
        </section>

        <section className="bottom-section">
          <div className="bottom-heading">
            <div>
              <div className="section-label">WORKSPACE SNAPSHOT</div>
              <h2>Your platform at a glance</h2>
            </div>

            <span>LIVE CONNECTION DATA</span>
          </div>

          <div className="snapshot-grid">
            <div className="snapshot-item">
              <span className="snapshot-number">01</span>
              <div>
                <strong>Connect</strong>
                <p>Bring external services into one workspace.</p>
              </div>
            </div>

            <div className="snapshot-item">
              <span className="snapshot-number">02</span>
              <div>
                <strong>Discover</strong>
                <p>Explore tools exposed by your MCP servers.</p>
              </div>
            </div>

            <div className="snapshot-item">
              <span className="snapshot-number">03</span>
              <div>
                <strong>Execute</strong>
                <p>Run connected tools directly from your workspace.</p>
              </div>
            </div>
          </div>
        </section>

        <footer className="footer">
          <span>© 2026 MCP HUB</span>
          <span>MODEL CONTEXT PROTOCOL · LOCAL AI WORKSPACE</span>
        </footer>
      </main>
    </div>
  );
}

export default App;
