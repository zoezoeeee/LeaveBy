import { lazy, Suspense, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, errorMessage, type Arrival, type Route } from "./api";

const RouteMap = lazy(() => import("./RouteMap")); // map library is only downloaded when a map is opened

const formatTime = (iso: string) =>
  new Date(iso).toLocaleTimeString("en-IE", {
    hour: "2-digit",
    minute: "2-digit",
  });

function delayText(seconds: number | null) {
  if (seconds === null) return "scheduled";
  const m = Math.round(seconds / 60);
  if (m === 0) return "on time";
  return m > 0 ? `${m} min late` : `${-m} min early`;
}

function ArrivalRow({ a }: { a: Arrival }) {
  return (
    <li className="arrival">
      <div className="eta">
        {a.minutes_away === 0 ? "Due" : `${a.minutes_away} min`}
      </div>
      <div className="meta">
        <span className="badge">{a.line}</span>
        <span>
          {a.stops_away === 0
            ? "Your stop is next"
            : `${a.stops_away} stop${a.stops_away === 1 ? "" : "s"} away`}
        </span>
        <span className="muted">{delayText(a.delay_seconds)}</span>
      </div>
    </li>
  );
}

export default function RouteCard({ route, onEdit }: { route: Route; onEdit: () => void }) {
  const qc = useQueryClient();
  const [showMap, setShowMap] = useState(false);
  const arrivals = useQuery({
    queryKey: ["arrivals", route.id, route.origin_stop_id, route.dest_stop_id],
    queryFn: () => api.arrivals(route.id),
    refetchInterval: 60_000, // matches the backend's 60s cache
  });
  const remove = useMutation({
    mutationFn: () => api.deleteRoute(route.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["routes"] }),
  });

  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>{route.name}</h2>
          <p className="muted">
            {route.origin_name} #{route.origin_stop_code} → {route.dest_name} #
            {route.dest_stop_code}
          </p>
        </div>
        <div className="card-actions">
          <button
            type="button"
            className="route-action"
            onClick={onEdit}
            aria-label={`Edit ${route.name}`}
          >
            Edit
          </button>
          <button
            type="button"
            className="route-action danger"
            onClick={() =>
              window.confirm(`Delete "${route.name}"?`) && remove.mutate()
            }
          >
            Delete
          </button>
        </div>
      </div>

      {arrivals.isPending && <p className="muted">Loading live times…</p>}
      {arrivals.isError && (
        <p className="error">{errorMessage(arrivals.error)}</p>
      )}
      {arrivals.data && (
        <>
          {arrivals.data.stale && (
            <p className="warn">
              Live data is unavailable. Showing older data.
            </p>
          )}
          {arrivals.data.arrivals.length === 0 ? (
            <p className="muted">No upcoming buses in the live feed.</p>
          ) : (
            <ul className="arrivals">
              {arrivals.data.arrivals.map((a) => (
                <ArrivalRow key={a.trip_id} a={a} />
              ))}
            </ul>
          )}

          <div className="card-foot">
            <span className="muted small">
              Updated {formatTime(arrivals.data.updated_at)}
            </span>
            <button className="link" onClick={() => setShowMap(!showMap)}>
              {showMap ? "Hide map" : "Map"}
            </button>
          </div>

          {showMap && (
            <Suspense fallback={<p className="muted">Loading map…</p>}>
              <RouteMap data={arrivals.data} />
            </Suspense>
          )}
        </>
      )}
    </section>
  );
}
