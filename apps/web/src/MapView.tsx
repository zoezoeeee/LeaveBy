import { useEffect, useRef } from "react";
import * as maplibregl from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import "maplibre-gl/dist/maplibre-gl.css";
import { CARTO_KEY } from "./config";
import { BusMarker, type MapBus, type MapPoint } from "./busMarker";

maplibregl.setWorkerUrl(workerUrl); // must run before any map is created

type Store = Partial<Record<"stop" | "user", maplibregl.Marker>>;

const lngLat = (p: MapPoint): [number, number] => [p.lon, p.lat];

const div = (cls: string) => {
  const d = document.createElement("div");
  d.className = cls;
  return d;
};

function sync(
  map: maplibregl.Map,
  store: Store,
  key: keyof Store,
  pos: MapPoint | null,
  make: () => HTMLElement,
) {
  const existing = store[key];
  if (!pos) {
    existing?.remove();
    delete store[key];
    return;
  }
  if (existing) existing.setLngLat(lngLat(pos));
  else
    store[key] = new maplibregl.Marker({ element: make() })
      .setLngLat(lngLat(pos))
      .addTo(map);
}

export default function MapView({
  stop,
  bus,
  user,
}: {
  stop: MapPoint;
  bus: MapBus | null;
  user: MapPoint | null;
}) {
  const box = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const store = useRef<Store>({});
  const busRef = useRef<BusMarker | null>(null);
  const fitKey = useRef("");
  const hasBus = !!bus;

  // Create the map once.
  useEffect(() => {
    if (!box.current) return;
    const dark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    const map = new maplibregl.Map({
      container: box.current,
      style: `https://basemaps.cartocdn.com/gl/${dark ? "dark-matter" : "voyager"}-gl-style/style.json?key=${CARTO_KEY}`,
      center: lngLat(stop),
      zoom: 15,
      attributionControl: { compact: true }, // CARTO / OpenStreetMap credit must stay visible
    });
    map.addControl(
      new maplibregl.NavigationControl({ showCompass: false }),
      "top-right",
    );
    mapRef.current = map;
    return () => {
      busRef.current?.destroy();
      busRef.current = null;
      map.remove();
      mapRef.current = null;
      store.current = {};
      fitKey.current = "";
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Stop and user markers, plus the initial fit to all points.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    sync(map, store.current, "stop", stop, () => div("mk-stop"));
    sync(map, store.current, "user", user, () => div("mk-user"));

    // Re-fit only when a marker appears or disappears, so the view isn't yanked while the user pans.
    const key = `${hasBus}-${!!user}`;
    if (fitKey.current !== key) {
      fitKey.current = key;
      const points = [stop, bus, user].filter((p): p is MapPoint => !!p);
      if (points.length > 1) {
        const bounds = new maplibregl.LngLatBounds(
          lngLat(points[0]),
          lngLat(points[0]),
        );
        points.forEach((p) => bounds.extend(lngLat(p)));
        map.fitBounds(bounds, { padding: 56, maxZoom: 16, duration: 0 });
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stop.lat, stop.lon, hasBus, user?.lat, user?.lon]);

  // The bus: created once, then glides to each new GPS fix.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (!bus) {
      busRef.current?.destroy();
      busRef.current = null;
      return;
    }
    if (!busRef.current) busRef.current = new BusMarker(map, bus);
    busRef.current.update(bus);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [bus?.id, bus?.lat, bus?.lon, bus?.label, bus?.approx, bus?.bearing]);

  return <div ref={box} className="map" />;
}
