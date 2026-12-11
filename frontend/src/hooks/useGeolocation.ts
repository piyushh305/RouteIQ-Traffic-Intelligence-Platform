import { useCallback, useState } from "react";
import { Coordinate } from "../types/routeiq";

interface GeolocationState {
  position: Coordinate | null;
  loading: boolean;
  error: string | null;
  permissionGranted: boolean;
}

export function useGeolocation() {
  const [state, setState] = useState<GeolocationState>({
    position: null,
    loading: false,
    error: null,
    permissionGranted: false,
  });

  const requestLocation = useCallback((): Promise<Coordinate | null> => {
    return new Promise((resolve) => {
      if (!navigator.geolocation) {
        setState((s) => ({
          ...s,
          loading: false,
          error: "Geolocation is not supported by this browser.",
        }));
        resolve(null);
        return;
      }

      setState((s) => ({ ...s, loading: true, error: null }));
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const coord: Coordinate = {
            lat: Number(pos.coords.latitude.toFixed(6)),
            lon: Number(pos.coords.longitude.toFixed(6)),
          };
          setState({
            position: coord,
            loading: false,
            error: null,
            permissionGranted: true,
          });
          resolve(coord);
        },
        (err) => {
          setState((s) => ({
            ...s,
            loading: false,
            error:
              err.code === err.PERMISSION_DENIED
                ? "Location permission denied. You can search or click on the map instead."
                : "Unable to determine current location.",
          }));
          resolve(null);
        },
        { enableHighAccuracy: true, timeout: 8000, maximumAge: 30000 }
      );
    });
  }, []);

  return { ...state, requestLocation };
}
