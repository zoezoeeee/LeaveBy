import { useEffect, useState } from "react";

interface State {
  pos: { lat: number; lon: number } | null;
  error: string | null;
}

export function useUserLocation(): State {
  const [state, setState] = useState<State>(() => ({
    pos: null,
    error:
      typeof navigator !== "undefined" && !("geolocation" in navigator)
        ? "Location is not supported on this device"
        : null,
  }));

  useEffect(() => {
    if (!("geolocation" in navigator)) return;

    const id = navigator.geolocation.watchPosition(
      (p) =>
        setState({
          pos: {
            lat: p.coords.latitude,
            lon: p.coords.longitude,
          },
          error: null,
        }),
      (e) =>
        setState({
          pos: null,
          error:
            e.code === e.PERMISSION_DENIED
              ? "Location permission denied"
              : "Could not get your location",
        }),
      {
        enableHighAccuracy: false,
        maximumAge: 30_000,
        timeout: 15_000,
      },
    );

    return () => navigator.geolocation.clearWatch(id);
  }, []);

  return state;
}
