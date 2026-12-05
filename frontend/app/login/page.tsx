"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

const DEMO_ACCOUNTS = [
  { id: "F0001", label: "Ramesh (farmer, Indore, hi)" },
  { id: "F0002", label: "Sunita (farmer, Ujjain, hi)" },
  { id: "S001", label: "Field Officer (Indore)" },
];

export default function LoginPage() {
  const router = useRouter();
  const [id, setId] = useState("F0001");
  const [code, setCode] = useState("123456");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id, code }),
      });
      if (!response.ok) {
        setError(
          response.status === 404
            ? "Unknown demo ID."
            : response.status === 401
              ? "Wrong demo code."
              : "Login failed, please try again.",
        );
        return;
      }
      router.push("/ask");
    } catch {
      setError("Cannot reach the server.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <div className="card">
        <h1>KisanVaani</h1>
        <p className="muted">
          Demo login. No real phone numbers or OTPs are used.
        </p>
        <form onSubmit={submit}>
          <label htmlFor="id">Demo ID</label>
          <input
            id="id"
            value={id}
            onChange={(event) => setId(event.target.value)}
            autoComplete="username"
            required
          />
          <label htmlFor="code">Demo code</label>
          <input
            id="code"
            value={code}
            onChange={(event) => setCode(event.target.value)}
            autoComplete="one-time-code"
            required
          />
          <button type="submit" disabled={busy}>
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
        {error ? <p className="error">{error}</p> : null}
        <p className="muted" style={{ marginTop: 18 }}>
          Or pick a demo account:
        </p>
        <div className="samples">
          {DEMO_ACCOUNTS.map((account) => (
            <button key={account.id} type="button" onClick={() => setId(account.id)}>
              {account.label}
            </button>
          ))}
        </div>
      </div>
    </main>
  );
}
