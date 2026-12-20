import { useEffect, useRef } from "react";
import L from "leaflet";
export default function MapPanel({ a, route }: { a: any; route: any }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const map = L.map(ref.current!, {
      zoomAnimation: false,
      fadeAnimation: false,
      markerZoomAnimation: false,
    }).setView([a.lat, a.lon], 14);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "© OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);
    const bounds = L.latLngBounds([[a.lat, a.lon]]);
    function mark(p: any, c: string, title: string) {
      if (p.lat == null) return;
      const point: L.LatLngTuple = [p.lat, p.lon];
      bounds.extend(point);
      const label = document.createElement("b");
      label.textContent = title;
      L.circleMarker(point, {
        color: "white",
        fillColor: c,
        weight: 3,
        radius: 10,
        fillOpacity: 1,
      })
        .addTo(map)
        .bindTooltip(label);
    }
    mark(a, "#e94635", "Incident " + a.id);
    for (const v of a.vehicles) {
      mark(v, "#135ecd", v.name + (v.sim ? " • simulation" : ""));
      if (v.lat != null)
        L.polyline(
          [
            [v.lat, v.lon],
            [a.lat, a.lon],
          ],
          { dashArray: "6 6", weight: 2 },
        ).addTo(map);
    }
    for (const h of a.facilities) mark(h, "#008871", h.name);
    if (route?.incident === a.id) {
      const line = L.polyline(route.points, { color: "#08766f" }).addTo(map);
      bounds.extend(line.getBounds());
    }
    map.fitBounds(bounds, { animate: false, padding: [24, 24], maxZoom: 15 });
    return () => {
      map.remove();
    };
  }, [JSON.stringify([a.id, route, a.vehicles, a.facilities])]);
  return <div ref={ref} style={{ height: 245, borderRadius: 12, zIndex: 0 }} />;
}
