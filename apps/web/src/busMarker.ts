import * as maplibregl from "maplibre-gl";

export interface MapPoint {
  lat: number;
  lon: number;
}
export interface MapBus extends MapPoint {
  id: string; // trip id: a different id means a different bus, so the marker jumps instead of gliding
  label: string;
  approx: boolean;
  bearing: number | null;
}

const GLIDE_MS = 8000; // how long the bus takes to slide to a new GPS fix
const JUMP_METRES = 1500; // farther than this, assume a different vehicle and jump

// Generic side-view double-decker, drawn facing right.
const BUS_SVG = `
<svg viewBox="0 0 64 40" width="34" height="21" xmlns="http://www.w3.org/2000/svg">
  <rect x="3" y="3" width="58" height="30" rx="5" fill="#2563eb" stroke="#fff" stroke-width="2.5"/>
  <rect x="3" y="17" width="58" height="3" fill="#facc15"/>
  <rect x="7" y="7" width="9" height="8" rx="1.5" fill="#e0f2fe"/>
  <rect x="18" y="7" width="9" height="8" rx="1.5" fill="#e0f2fe"/>
  <rect x="29" y="7" width="9" height="8" rx="1.5" fill="#e0f2fe"/>
  <rect x="40" y="7" width="9" height="8" rx="1.5" fill="#e0f2fe"/>
  <rect x="51" y="7" width="7" height="8" rx="1.5" fill="#e0f2fe"/>
  <rect x="7" y="22" width="9" height="7" rx="1.5" fill="#e0f2fe"/>
  <rect x="18" y="22" width="9" height="7" rx="1.5" fill="#e0f2fe"/>
  <rect x="31" y="21" width="7" height="12" rx="1" fill="#1e3a8a"/>
  <rect x="41" y="22" width="9" height="7" rx="1.5" fill="#e0f2fe"/>
  <rect x="52" y="21" width="7" height="9" rx="1.5" fill="#bae6fd"/>
  <circle cx="17" cy="34" r="5" fill="#0f172a" stroke="#fff" stroke-width="2"/>
  <circle cx="47" cy="34" r="5" fill="#0f172a" stroke="#fff" stroke-width="2"/>
</svg>`;

function distanceMetres(a: MapPoint, b: MapPoint) {
  const R = 6371000;
  const rad = Math.PI / 180;
  const dLat = (b.lat - a.lat) * rad;
  const dLon = (b.lon - a.lon) * rad;
  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

function bearingDegrees(a: MapPoint, b: MapPoint) {
  const rad = Math.PI / 180;
  const y = Math.sin((b.lon - a.lon) * rad) * Math.cos(b.lat * rad);
  const x =
    Math.cos(a.lat * rad) * Math.sin(b.lat * rad) -
    Math.sin(a.lat * rad) *
      Math.cos(b.lat * rad) *
      Math.cos((b.lon - a.lon) * rad);
  return (Math.atan2(y, x) / rad + 360) % 360;
}

/** A map marker for the next bus that glides smoothly to each new GPS fix. */
export class BusMarker {
  private readonly el: HTMLElement;
  private readonly marker: maplibregl.Marker;
  private id: string;
  private pos: MapPoint; // where the marker is drawn right now (changes during a glide)
  private heading: number | null;
  private raf: number | null = null;

  constructor(map: maplibregl.Map, bus: MapBus) {
    this.el = document.createElement("div");
    this.el.className = "mk-bus";
    this.el.innerHTML = `<span class="bus-label"></span><span class="bus-icon">${BUS_SVG}</span>`;
    this.id = bus.id;
    this.pos = { lat: bus.lat, lon: bus.lon };
    this.heading = bus.bearing;
    this.marker = new maplibregl.Marker({ element: this.el, anchor: "bottom" })
      .setLngLat([bus.lon, bus.lat])
      .addTo(map);
  }

  update(bus: MapBus): void {
    const label = this.el.querySelector(".bus-label");
    if (label) label.textContent = bus.label;
    this.el.classList.toggle("approx", bus.approx);

    const target = { lat: bus.lat, lon: bus.lon };
    const moved = distanceMetres(this.pos, target);

    if (this.id !== bus.id || moved > JUMP_METRES) {
      // a different bus (or a huge jump): don't slide across the map
      this.cancelGlide();
      this.id = bus.id;
      this.pos = target;
      this.heading = bus.bearing;
      this.marker.setLngLat([target.lon, target.lat]);
    } else if (moved > 3) {
      if (moved > 20) this.heading = bearingDegrees(this.pos, target);
      else if (bus.bearing !== null) this.heading = bus.bearing;
      this.glideTo(target);
    } else if (bus.bearing !== null) {
      this.heading = bus.bearing;
    }
    this.applyFacing();
  }

  destroy(): void {
    this.cancelGlide();
    this.marker.remove();
  }

  private cancelGlide(): void {
    if (this.raf !== null) {
      cancelAnimationFrame(this.raf);
      this.raf = null;
    }
  }

  // The icon faces right, so mirror it when the bus is heading west.
  private applyFacing(): void {
    const icon = this.el.querySelector<HTMLElement>(".bus-icon");
    if (icon)
      icon.style.transform =
        this.heading !== null && this.heading > 180 ? "scaleX(-1)" : "";
  }

  private glideTo(to: MapPoint): void {
    this.cancelGlide();
    const from = { ...this.pos };
    const start = performance.now();
    const step = (now: number) => {
      const t = Math.min(1, (now - start) / GLIDE_MS);
      const e = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2; // ease in-out
      this.pos = {
        lat: from.lat + (to.lat - from.lat) * e,
        lon: from.lon + (to.lon - from.lon) * e,
      };
      this.marker.setLngLat([this.pos.lon, this.pos.lat]);
      this.raf = t < 1 ? requestAnimationFrame(step) : null;
    };
    this.raf = requestAnimationFrame(step);
  }
}
