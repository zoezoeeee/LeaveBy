import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, errorMessage, type Route, type RouteInput, type Stop } from "./api";

function useDebounced<T>(value: T, ms = 300) {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

type SelectedStop = Pick<Stop, "stop_id" | "stop_code" | "stop_name">;

function StopPicker({
  label,
  value,
  onChange,
}: {
  label: string;
  value: SelectedStop | null;
  onChange: (s: SelectedStop | null) => void;
}) {
  const [text, setText] = useState("");
  const term = useDebounced(text.trim());
  const results = useQuery({
    queryKey: ["stops", term],
    queryFn: () => api.searchStops(term),
    enabled: !value && term.length >= 2,
  });

  if (value) {
    return (
      <div className="field">
        <span className="label">{label}</span>
        <div className="picked">
          <span>
            <strong>{value.stop_name}</strong>{" "}
            <span className="muted">#{value.stop_code}</span>
          </span>
          <button type="button" className="link" onClick={() => onChange(null)}>
            Change
          </button>
        </div>
      </div>
    );
  }
  return (
    <div className="field">
      <span className="label">{label}</span>
      <input
        aria-label={label}
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="Stop name or number"
        autoComplete="off"
      />
      {results.isFetching && <p className="muted">Searching…</p>}
      {results.isError && (
        <p className="error">{errorMessage(results.error)}</p>
      )}
      {results.data?.length === 0 && <p className="muted">No stops found.</p>}
      <ul className="results">
        {results.data?.map((s) => (
          <li key={s.stop_id}>
            <button type="button" onClick={() => onChange(s)}>
              <strong>{s.stop_name}</strong>
              <span className="muted">#{s.stop_code}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function RouteForm({ route, onDone }: { route?: Route; onDone: () => void }) {
  const qc = useQueryClient();
  const [origin, setOrigin] = useState<SelectedStop | null>(
    route
      ? {
          stop_id: route.origin_stop_id,
          stop_code: route.origin_stop_code,
          stop_name: route.origin_name,
        }
      : null,
  );
  const [dest, setDest] = useState<SelectedStop | null>(
    route
      ? {
          stop_id: route.dest_stop_id,
          stop_code: route.dest_stop_code,
          stop_name: route.dest_name,
        }
      : null,
  );
  const [name, setName] = useState(route?.name ?? "");

  const sameStop = !!origin && !!dest && origin.stop_id === dest.stop_id;
  const lines = useQuery({
    queryKey: ["lines", origin?.stop_id, dest?.stop_id],
    queryFn: () => api.lines(origin!.stop_id, dest!.stop_id),
    enabled: !!origin && !!dest && !sameStop,
  });
  const save = useMutation({
    mutationFn: (body: RouteInput) =>
      route ? api.updateRoute(route.id, body) : api.createRoute(body),
    onSuccess: async (saved) => {
      if (route) {
        await qc.cancelQueries({ queryKey: ["routes"] });
        qc.setQueryData<Route[]>(["routes"], (routes) =>
          routes?.map((item) => (item.id === saved.id ? saved : item)),
        );
      }
      await qc.invalidateQueries({ queryKey: ["routes"] });
    },
  });

  const hasService = (lines.data?.length ?? 0) > 0;
  const canSave =
    !!origin &&
    !!dest &&
    !sameStop &&
    hasService &&
    name.trim().length > 0 &&
    !save.isPending;

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (canSave && origin && dest) {
          save.mutate(
            { name: name.trim(), origin: origin.stop_id, dest: dest.stop_id },
            { onSuccess: onDone },
          );
        }
      }}
    >
      {route && <h2 className="field">Edit route</h2>}
      <StopPicker label="Board at" value={origin} onChange={setOrigin} />
      <StopPicker label="Get off at" value={dest} onChange={setDest} />

      {sameStop && <p className="error">Pick two different stops.</p>}
      {lines.isFetching && <p className="muted">Checking for a direct bus…</p>}
      {lines.isError && <p className="error">{errorMessage(lines.error)}</p>}
      {lines.data && hasService && (
        <p>
          Direct bus:{" "}
          {lines.data.map((l) => (
            <span key={`${l.line}-${l.direction_id}`} className="badge">
              {l.line}
            </span>
          ))}
        </p>
      )}
      {lines.data && !hasService && (
        <p className="error">
          No direct bus between these stops. Each side of the road is a
          different stop, so check the direction.
        </p>
      )}

      <div className="field">
        <span className="label">Name</span>
        <input
          aria-label="Name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. To work"
          maxLength={100}
        />
      </div>

      {save.isError && <p className="error">{errorMessage(save.error)}</p>}
      <button className="primary" type="submit" disabled={!canSave}>
        {save.isPending ? "Saving…" : route ? "Save changes" : "Save route"}
      </button>
    </form>
  );
}
