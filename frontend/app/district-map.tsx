"use client";

// The officer's district on an OpenStreetMap map: the district outline and one
// marker per village, sized by its number of farmers. Outlines and village
// points come from OpenStreetMap (public/geo/districts.json, fetched once with
// Nominatim); the pack itself has no coordinates. Leaflet loads in the browser
// only. Without internet the tiles are missing but the outline and markers stay.

import { useEffect, useRef } from "react";

import "leaflet/dist/leaflet.css";

type Geo = {
  districts: Record<string, { geometry: GeoJSON.Geometry | null; center: [number, number] | null }>;
  villages: Record<string, [number, number] | null>;
};

export default function DistrictMap({
  district,
  villages,
  label,
}: {
  district: string;
  villages: [string, number][];
  label: (village: string, count: number) => string;
}) {
  const box = useRef<HTMLDivElement>(null);
  const key = JSON.stringify(villages);

  useEffect(() => {
    if (!district) return;
    let cancelled = false;
    let map: import("leaflet").Map | null = null;

    (async () => {
      const L = (await import("leaflet")).default;
      const geo = (await fetch("/geo/districts.json").then((response) => response.json())) as Geo;
      if (cancelled || !box.current) return;

      map = L.map(box.current, { scrollWheelZoom: false, zoomControl: true });
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 14,
        attribution: "&copy; OpenStreetMap contributors",
      }).addTo(map);

      const info = geo.districts[district];
      const outline = info?.geometry
        ? L.geoJSON(info.geometry as GeoJSON.GeoJsonObject, {
            style: { color: "#1f7a3c", weight: 2.5, fillColor: "#8ce99a", fillOpacity: 0.22 },
          })
        : null;
      const points = villages
        .map(([village, count]) => ({ village, count, at: geo.villages[`${district}|${village}`] }))
        .filter((point): point is { village: string; count: number; at: [number, number] } => Boolean(point.at));

      // The view must be set before any shape is added (Leaflet clips shapes to it).
      if (outline) map.fitBounds(outline.getBounds(), { padding: [12, 12] });
      else if (points.length) map.fitBounds(L.latLngBounds(points.map((point) => point.at)).pad(0.6));
      else map.setView(info?.center || [20.6, 78.9], info?.center ? 9 : 4);

      outline?.addTo(map);
      const most = Math.max(1, ...points.map((point) => point.count));
      const view = map;
      points.forEach((point, index) => {
        L.circleMarker(point.at, {
          radius: 9 + (point.count / most) * 9,
          color: "#ffffff",
          weight: 3,
          fillColor: "#1f7a3c",
          fillOpacity: 0.95,
        })
          // Neighbouring villages: labels alternate left and right so they do not overlap.
          .bindTooltip(label(point.village, point.count), {
            permanent: true,
            direction: index % 2 === 0 ? "left" : "right",
            offset: index % 2 === 0 ? [-14, 0] : [14, 0],
            className: "map-label",
          })
          .addTo(view);
      });
    })();

    return () => {
      cancelled = true;
      map?.remove();
    };
    // Redraw when the district or its villages change.
  }, [district, key]);

  return <div ref={box} className="district-map" role="img" aria-label={district} />;
}

// All districts for the admin: each outline shaded by its open expert tickets
// and labelled with its counts (numbers only; the admin reads no farmer rows).
export function DistrictsMap({
  rows,
  label,
}: {
  rows: { district: string; farmers: number; open_tickets: number }[];
  label: (row: { district: string; farmers: number; open_tickets: number }) => string;
}) {
  const box = useRef<HTMLDivElement>(null);
  const key = JSON.stringify(rows);

  useEffect(() => {
    if (rows.length === 0) return;
    let cancelled = false;
    let map: import("leaflet").Map | null = null;

    (async () => {
      const L = (await import("leaflet")).default;
      const geo = (await fetch("/geo/districts.json").then((response) => response.json())) as Geo;
      if (cancelled || !box.current) return;

      map = L.map(box.current, { scrollWheelZoom: false });
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 12,
        attribution: "&copy; OpenStreetMap contributors",
      }).addTo(map);

      const most = Math.max(1, ...rows.map((row) => row.open_tickets));
      const layers = rows
        .map((row) => ({ row, info: geo.districts[row.district] }))
        .filter((item) => item.info?.geometry)
        .map(({ row, info }) => ({
          row,
          layer: L.geoJSON(info.geometry as GeoJSON.GeoJsonObject, {
            style: {
              color: "#1f7a3c",
              weight: 2,
              fillColor: row.open_tickets ? "#f08c00" : "#8ce99a",
              fillOpacity: row.open_tickets ? 0.2 + (row.open_tickets / most) * 0.45 : 0.3,
            },
          }),
        }));
      if (layers.length === 0) return;

      // The view must be set before any shape is added (Leaflet clips shapes to it).
      const bounds = L.latLngBounds([]);
      layers.forEach(({ layer }) => bounds.extend(layer.getBounds()));
      map.fitBounds(bounds, { padding: [16, 16] });

      const view = map;
      // Labels go west or east of each district, alternating by latitude, so
      // neighbouring districts (Indore and Ujjain, Nashik and Jalgaon) stay readable.
      const byLatitude = [...layers].sort((one, two) => two.layer.getBounds().getCenter().lat - one.layer.getBounds().getCenter().lat);
      byLatitude.forEach(({ row, layer }, index) => {
        layer.addTo(view);
        const west = index % 2 === 0;
        L.tooltip({ permanent: true, direction: west ? "left" : "right", offset: west ? [-6, 0] : [6, 0], className: "map-label" })
          .setLatLng(layer.getBounds().getCenter())
          .setContent(label(row))
          .addTo(view);
      });
    })();

    return () => {
      cancelled = true;
      map?.remove();
    };
    // Redraw when the counts change.
  }, [key]);

  return <div ref={box} className="district-map tall" role="img" />;
}
