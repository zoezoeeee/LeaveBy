import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, errorMessage, type Route } from "./api";
import RouteCard from "./RouteCard";
import RouteForm from "./RouteForm";

function Home({ onAdd, onEdit }: { onAdd: () => void; onEdit: (route: Route) => void }) {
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
        <RouteCard key={r.id} route={r} onEdit={() => onEdit(r)} />
      ))}
    </>
  );
}

export default function App() {
  const [editor, setEditor] = useState<Route | "new" | null>(null);
  return (
    <div className="app">
      <header>
        <h1>LeaveBy</h1>
        <button className="link" onClick={() => setEditor(editor ? null : "new")}>
          {editor ? "Cancel" : "+ Add route"}
        </button>
      </header>
      {editor ? (
        <RouteForm
          route={editor === "new" ? undefined : editor}
          onDone={() => setEditor(null)}
        />
      ) : (
        <Home onAdd={() => setEditor("new")} onEdit={setEditor} />
      )}
    </div>
  );
}
