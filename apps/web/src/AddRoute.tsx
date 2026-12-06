import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, errorMessage, type Stop } from "./api";

function useDebounced<T>(value: T, ms = 300) {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

function StopPicker({
  label,
  value,
  onChange,
}: {
  label: string;
  value: Stop | null;
  onChange: (s: Stop | null) => void;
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

export default function AddRoute({ onDone }: { onDone: () => void }) {
  const qc = useQueryClient();
  const [origin, setOrigin] = useState<Stop | null>(null);
  const [dest, setDest] = useState<Stop | null>(null);
  const [name, setName] = useState("");

  const sameStop = !!origin && !!dest && origin.stop_id === dest.stop_id;
  const lines = useQuery({
    queryKey: ["lines", origin?.stop_id, dest?.stop_id],
    queryFn: () => api.lines(origin!.stop_id, dest!.stop_id),
    enabled: !!origin && !!dest && !sameStop,
  });
  const save = useMutation({
    mutationFn: () =>
      api.createRoute({
        name: name.trim(),
        origin: origin!.stop_id,
        dest: dest!.stop_id,
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["routes"] });
      onDone();
    },
  });

  const hasService = (lines.data?.length ?? 0) > 0;
  const canSave =
    !!origin &&
    !!dest &&
    hasService &&
    name.trim().length > 0 &&
    !save.isPending;

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (canSave) save.mutate();
      }}
    >
      <StopPicker label="Board at" value={origin} onChange={setOrigin} />
      <StopPicker label="Get off at" value={dest} onChange={setDest} />

      {sameStop && <p className="error">Pick two different stops.</p>}
      {lines.isFetching && <p className="muted">Checking for a direct bus…</p>}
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
        {save.isPending ? "Saving…" : "Save route"}
      </button>
    </form>
  );
}
