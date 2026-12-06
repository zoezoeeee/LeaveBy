import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, errorMessage } from "./api";
import RouteCard from "./RouteCard";
import AddRoute from "./AddRoute";

function Home({ onAdd }: { onAdd: () => void }) {
  const routes = useQuery({
    queryKey: ["routes"],
    queryFn: () => api.routes(),
  });
  if (routes.isPending) return <p className="muted">Loading…</p>;
  if (routes.isError)
    return <p className="error">{errorMessage(routes.error)}</p>;
  if (routes.data.length === 0) {
    return (
      <div className="empty">
        <p className="muted">No saved routes yet.</p>
        <button className="primary" onClick={onAdd}>
          Add your first route
        </button>
      </div>
    );
  }
  return (
    <>
      {routes.data.map((r) => (
        <RouteCard key={r.id} route={r} />
      ))}
    </>
  );
}

export default function App() {
  const [adding, setAdding] = useState(false);
  return (
    <div className="app">
      <header>
        <h1>LeaveBy</h1>
        <button className="link" onClick={() => setAdding(!adding)}>
          {adding ? "Cancel" : "+ Add route"}
        </button>
      </header>
      {adding ? (
        <AddRoute onDone={() => setAdding(false)} />
      ) : (
        <Home onAdd={() => setAdding(true)} />
      )}
    </div>
  );
}
