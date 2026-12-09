"use client";

import { useState, useTransition } from "react";
import { changeAI } from "./editorial-actions";

export default function Settings({ initial }) {
  const [usage, setUsage] = useState(initial.usage);
  const [error, setError] = useState(initial.error);
  const [pending, start] = useTransition();

  return <>
    <header className="section-header">
      <h1>Settings</h1>
      <p>Manage AI availability and check the local workspace's daily usage.</p>
    </header>
    <section className="panel research-panel editorial-fields">
      <h2>AI controls</h2>
      {error && <p className="notice" role="alert">{error}</p>}
      {usage && <>
        <p role="status">AI is {usage.enabled ? "enabled" : "disabled"}.</p>
        <p className="research-meta">Today (UTC) · {usage.requests}/{usage.request_limit} requests · {usage.reserved_calls}/{usage.call_limit} call slots reserved · {usage.input_tokens} input and {usage.output_tokens} output tokens reported</p>
        <button className="button" disabled={pending} onClick={() => start(async () => {
          setError("");
          const result = await changeAI(!usage.enabled);
          if (result.error) setError(result.error);
          else setUsage(result);
        })}>{pending ? "Saving…" : usage.enabled ? "Disable AI" : "Enable AI"}</button>
      </>}
    </section>
  </>;
}
