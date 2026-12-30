import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import "./Auth.css";

const API = "http://127.0.0.1:8000";
const TOKEN_KEY = "mcp-access-token";

type User = {
  id: number;
  full_name: string;
  email: string;
  is_active: boolean;
  created_at: string;
};

type AuthGateProps = {
  children: ReactNode;
};

export default function AuthGate({ children }: AuthGateProps) {
  const [user, setUser] = useState<User | null>(null);
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [checking, setChecking] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const token = localStorage.getItem(TOKEN_KEY);

    if (!token) {
      setChecking(false);
      return;
    }

    fetch(`${API}/api/auth/me`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error("Session expired. Please log in again.");
        }
        return response.json();
      })
      .then((data) => setUser(data.user))
      .catch(() => {
        localStorage.removeItem(TOKEN_KEY);
      })
      .finally(() => setChecking(false));
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      const endpoint =
        mode === "signup" ? "/api/auth/signup" : "/api/auth/login";

      const payload =
        mode === "signup"
          ? { full_name: name.trim(), email: email.trim(), password }
          : { email: email.trim(), password };

      const response = await fetch(`${API}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Authentication failed. Please try again."
        );
      }

      if (!data.access_token || !data.user) {
        throw new Error("The server returned an incomplete login response.");
      }

      localStorage.setItem(TOKEN_KEY, data.access_token);
      setUser(data.user);
      setPassword("");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to connect to the server."
      );
    } finally {
      setLoading(false);
    }
  }

  function logout() {
    localStorage.removeItem(TOKEN_KEY);
    setUser(null);
    setPassword("");
    setError("");
    setMode("login");
  }

  if (checking) {
    return (
      <div className="auth-loading">
        <div className="auth-spinner" />
        <p>Checking your session...</p>
      </div>
    );
  }

  if (user) {
    return (
      <>
        <div className="auth-account-bar">
          <div className="auth-account-info">
            <span className="auth-avatar">
              {user.full_name.charAt(0).toUpperCase()}
            </span>
            <span>
              <strong>{user.full_name}</strong>
              <small>{user.email}</small>
            </span>
          </div>
          <button className="auth-logout" onClick={logout}>
            Log out
          </button>
        </div>
        {children}
      </>
    );
  }

  return (
    <main className="auth-screen">
      <div className="auth-decoration auth-decoration-one" />
      <div className="auth-decoration auth-decoration-two" />

      <section className="auth-card">
        <div className="auth-logo">
          <span className="auth-logo-icon">✦</span>
          <span>MCP HUB</span>
        </div>

        <div className="auth-heading">
          <p className="auth-eyebrow">MODEL CONTEXT PROTOCOL WORKSPACE</p>
          <h1>{mode === "login" ? "Welcome back" : "Create your account"}</h1>
          <p>
            {mode === "login"
              ? "Sign in to continue to your MCP workspace."
              : "Create an account to access your personal MCP workspace."}
          </p>
        </div>

        <div className="auth-tabs">
          <button
            type="button"
            className={mode === "login" ? "active" : ""}
            onClick={() => {
              setMode("login");
              setError("");
            }}
          >
            Sign in
          </button>
          <button
            type="button"
            className={mode === "signup" ? "active" : ""}
            onClick={() => {
              setMode("signup");
              setError("");
            }}
          >
            Sign up
          </button>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          {mode === "signup" && (
            <label>
              Full name
              <input
                type="text"
                placeholder="Enter your full name"
                value={name}
                onChange={(event) => setName(event.target.value)}
                minLength={2}
                maxLength={100}
                required
              />
            </label>
          )}

          <label>
            Email address
            <input
              type="email"
              placeholder="you@example.com"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              maxLength={255}
              required
            />
          </label>

          <label>
            Password
            <input
              type="password"
              placeholder="Enter your password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              minLength={8}
              maxLength={72}
              required
            />
          </label>

          {error && <div className="auth-error">{error}</div>}

          <button className="auth-submit" type="submit" disabled={loading}>
            {loading
              ? "Please wait..."
              : mode === "login"
                ? "Sign in to MCP Hub →"
                : "Create account →"}
          </button>
        </form>

        <div className="auth-footer">
          <span className="auth-status-dot" />
          Secure authentication · Protected workspace
        </div>
      </section>
    </main>
  );
}
