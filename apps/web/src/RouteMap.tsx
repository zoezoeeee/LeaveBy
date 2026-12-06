import { useEffect, useState } from "react";
import type { Arrivals } from "./api";
import { CARTO_KEY } from "./config";
import MapView from "./MapView";
import { useUserLocation } from "./useUserLocation";

function useNow(intervalMs: number) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), intervalMs);
    return () => clearInterval(id);
  }, [intervalMs]);
  return now;
}

const formatAge = (seconds: number) =>
  seconds < 60 ? `${seconds} s ago` : `${Math.round(seconds / 60)} min ago`;

export default function RouteMap({ data }: { data: Arrivals }) {
  const loc = useUserLocation();
  const now = useNow(10_000);

  if (!CARTO_KEY) {
    return (
      <p className="warn">
        Map key missing. Add VITE_CARTO_KEY to apps/web/.env.local and restart
        pnpm dev.
      </p>
    );
  }

  const next = data.arrivals[0];
  const pos = next?.bus_position;
  const bus =
    next && pos
      ? {
          id: next.trip_id,
          lat: pos.latitude,
          lon: pos.longitude,
          label: `${next.line} · ${next.minutes_away === 0 ? "Due" : `${next.minutes_away} min`}`,
          approx: pos.source !== "gps",
          bearing: pos.bearing,
        }
      : null;

  const gpsAge =
    pos?.source === "gps" && pos.reported_at
      ? Math.max(
          0,
          Math.round((now - new Date(pos.reported_at).getTime()) / 1000),
        )
      : null;

  return (
    <>
      <MapView
        stop={{ lat: data.origin.stop_lat, lon: data.origin.stop_lon }}
        bus={bus}
        user={loc.pos}
      />
      <p className="muted small">
        Red: your stop · Blue: you ·{" "}
        {bus
          ? bus.approx
            ? "bus shown at its next stop (approximate)"
            : `bus: live GPS${gpsAge !== null ? `, ${formatAge(gpsAge)}` : ""}`
          : "no bus position available"}
        {loc.error ? ` · ${loc.error}` : ""}
      </p>
    </>
  );
}
