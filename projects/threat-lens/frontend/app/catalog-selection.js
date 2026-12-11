"use client";

import { useState } from "react";

export default function CatalogSelection({ children, snapshot }) {
  const [count, setCount] = useState(0);
  const [message, setMessage] = useState("");
  return <form method="get" onChange={event => {
    const checked = event.currentTarget.querySelectorAll('input[name="record_id"]:checked');
    if (checked.length > 8) {
      event.target.checked = false;
      setMessage("Remove a record before selecting another.");
      return;
    }
    setCount(checked.length);
    setMessage("");
  }}>
    <input type="hidden" name="snapshot" value={snapshot} />
    <div className="catalog-selection">
      <span role="status">{count} of 8 selected on this page. {message}</span>
      <button className="button" formAction="/research" disabled={!count}>Send to Research</button>
      <button className="button" formAction="/reports" disabled={!count}>Send to Reports</button>
    </div>
    {children}
  </form>;
}
