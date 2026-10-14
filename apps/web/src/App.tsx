import { useEffect, useState } from "react";

export default function App() {
  const [status, setStatus] = useState("checking...");

  useEffect(() => {
    fetch("/api/health")
      .then((r) => r.json())
      .then((d) => setStatus(`API: ${d.status}, DB: ${d.db}`))
      .catch(() => setStatus("API unreachable"));
  }, []);

  return <h1>LeaveBy · {status}</h1>;
}
