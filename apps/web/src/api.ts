const BASE = import.meta.env.VITE_API_URL ?? "/api";

export interface Stop {
  stop_id: string;
  stop_code: string | null;
  stop_name: string;
  stop_lat: number;
  stop_lon: number;
}
export interface Line {
  line: string;
  direction_id: number | null;
  headsign: string | null;
  trips: number;
}
export interface Route {
  id: number;
  name: string;
  origin_stop_id: string;
  origin_stop_code: string | null;
  origin_name: string;
  dest_stop_id: string;
  dest_stop_code: string | null;
  dest_name: string;
  created_at: string;
  lines: Line[];
}

export interface RouteInput {
  name: string;
  origin: string;
  dest: string;
}

export interface BusPosition {
  latitude: number;
  longitude: number;
  source: "gps" | "next_stop";
  bearing: number | null;
  reported_at: string | null;
}

export interface Arrival {
  trip_id: string;
  line: string;
  headsign: string | null;
  stops_away: number;
  minutes_away: number;
  expected_time: string;
  scheduled_time: string;
  delay_seconds: number | null;
  bus_position: BusPosition | null;
}

export interface Arrivals {
  origin: Stop;
  dest: Stop;
  updated_at: string;
  stale: boolean;
  matched_live_trips: number;
  arrivals: Arrival[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      ...init,
      headers: init?.body ? { "Content-Type": "application/json" } : undefined,
    });
  } catch {
    throw new Error("Can't reach the server. Check your connection.");
  }
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") msg = body.detail;
    } catch {
      /* keep default message */
    }
    throw new Error(msg);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export const errorMessage = (e: unknown) =>
  e instanceof Error ? e.message : "Something went wrong";

const q = encodeURIComponent;
export const api = {
  routes: () => request<Route[]>("/routes"),
  createRoute: (body: RouteInput) =>
    request<Route>("/routes", { method: "POST", body: JSON.stringify(body) }),
  updateRoute: (id: number, body: RouteInput) =>
    request<Route>(`/routes/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteRoute: (id: number) =>
    request<void>(`/routes/${id}`, { method: "DELETE" }),
  arrivals: (id: number) => request<Arrivals>(`/routes/${id}/arrivals`),
  searchStops: (text: string) =>
    request<Stop[]>(`/stops/search?q=${q(text)}&limit=8`),
  lines: (origin: string, dest: string) =>
    request<Line[]>(`/lines?origin=${q(origin)}&dest=${q(dest)}`),
};
