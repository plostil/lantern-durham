import { useEffect, useRef, useState, type RefObject } from "react";
import { Map as MapLibre, NavigationControl, setWorkerUrl, type ExpressionSpecification, type GeoJSONSource, type StyleSpecification } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import type { View } from "./App";
import { cellAt, centre, loadStreets, type Release } from "./data";

setWorkerUrl(workerUrl);

const LIGHT = {
  ground: "#f6f4f7", green: "#dfebda", water: "#bcd9e8", path: "#cfc7d2", road: "#ffffff", casing: "#b7adbc", rail: "#8d8392",
  ink: "#1d1420", halo: "#ffffff", pick: "#1d1420", care: "#c2340f",
  forecast: ["#e6d3ea", "#c391cf", "#7b3f89"], recorded: ["#e6d3ea", "#c391cf", "#9356a2", "#5b2466"],
};
const DARK: typeof LIGHT = {
  ground: "#1f1823", green: "#24302a", water: "#23465a", path: "#4a3f50", road: "#75697c", casing: "#1f1823", rail: "#8d8392",
  ink: "#f3ecf5", halo: "#19131c", pick: "#ffffff", care: "#ff8a66",
  forecast: ["#3d2846", "#76418a", "#b274c4"], recorded: ["#3d2846", "#6a3a7c", "#a063b4", "#e0b0ee"],
};

const box = (r: Release, c: number) => {
  const [x, y] = centre(r, c), w = r.grid.width / 2, h = r.grid.height / 2;
  return [[[x - w, y - h], [x + w, y - h], [x + w, y + h], [x - w, y + h], [x - w, y - h]]];
};
const squares = (r: Release, shade: number[]): GeoJSON.FeatureCollection => ({
  type: "FeatureCollection",
  features: shade.map((s, c) => ({ type: "Feature", id: c, properties: { s }, geometry: { type: "Polygon", coordinates: box(r, c) } })),
});
/** Names near the map's edge grow inwards, so a narrow screen does not cut them off. */
const side = (r: Release, [lon]: [number, number]) => {
  const x = (lon - r.grid.west) / (r.grid.width * r.grid.columns);
  return x < 0.17 ? "left" : x > 0.76 ? "right" : "center";
};
const picked = (r: Release, c: number): GeoJSON.Feature => ({ type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: box(r, c) } });
const fill = (colours: string[]): ExpressionSpecification =>
  ["match", ["get", "s"], ...colours.flatMap((c, i) => [i + 1, c]), "rgba(0,0,0,0)"] as unknown as ExpressionSpecification;
const width = (far: number, near: number): ExpressionSpecification => ["interpolate", ["exponential", 1.6], ["zoom"], 11, far, 16, near];
const is = (...k: string[]): ExpressionSpecification => ["in", ["get", "k"], ["literal", k]];

function style(r: Release, shade: number[], view: View, cell: number, t: typeof LIGHT): StyleSpecification {
  const round = { "line-cap": "round", "line-join": "round" } as const;
  const label = { "text-font": ["Hanken Grotesk Variable"], "text-padding": 4 };
  const halo = { "text-color": t.ink, "text-halo-color": t.halo, "text-halo-width": 1.6 };
  return {
    version: 8,
    sources: {
      streets: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
      squares: { type: "geojson", data: squares(r, shade) },
      picked: { type: "geojson", data: picked(r, cell) },
      places: { type: "geojson", data: { type: "FeatureCollection", features: r.places.map((p, i) => ({
        type: "Feature", properties: { name: p.name, i, side: side(r, p.at) }, geometry: { type: "Point", coordinates: p.at } })) } },
    },
    layers: [
      { id: "ground", type: "background", paint: { "background-color": t.ground } },
      { id: "green", type: "fill", source: "streets", filter: is("green"), paint: { "fill-color": t.green } },
      { id: "squares", type: "fill", source: "squares", paint: { "fill-color": fill(view === "forecast" ? t.forecast : t.recorded), "fill-opacity": 0.82, "fill-antialias": false } },
      { id: "water", type: "fill", source: "streets", filter: ["all", is("water"), ["==", ["geometry-type"], "Polygon"]], paint: { "fill-color": t.water } },
      { id: "river", type: "line", source: "streets", filter: ["all", is("water", "stream"), ["==", ["geometry-type"], "LineString"]], paint: { "line-color": t.water, "line-width": width(0.8, 4) } },
      { id: "paths", type: "line", source: "streets", minzoom: 13.5, filter: is("path"), paint: { "line-color": t.path, "line-width": width(0.4, 1.6), "line-dasharray": [2, 1.5] } },
      { id: "casing", type: "line", source: "streets", minzoom: 12.5, filter: is("minor", "middle", "major"), layout: round,
        paint: { "line-color": t.casing, "line-width": width(1.2, 10) } },
      { id: "minor", type: "line", source: "streets", filter: is("minor"), layout: round, paint: { "line-color": t.road, "line-width": width(0.5, 7.5) } },
      { id: "middle", type: "line", source: "streets", filter: is("middle"), layout: round, paint: { "line-color": t.road, "line-width": width(1.3, 11) } },
      { id: "major", type: "line", source: "streets", filter: is("major"), layout: round, paint: { "line-color": t.road, "line-width": width(2.2, 14) } },
      { id: "rail", type: "line", source: "streets", filter: is("rail"), paint: { "line-color": t.rail, "line-width": width(1, 3), "line-dasharray": [4, 2] } },
      { id: "care", type: "line", source: "squares", filter: ["==", ["get", "s"], view === "forecast" ? 3 : -1], paint: { "line-color": t.care, "line-width": 1.6 } },
      { id: "names", type: "symbol", source: "streets", minzoom: 14, filter: ["all", ["has", "n"], is("minor", "middle", "major")],
        layout: { ...label, "symbol-placement": "line", "text-field": ["get", "n"], "text-size": 12 }, paint: halo },
      { id: "picked-edge", type: "line", source: "picked", paint: { "line-color": t.halo, "line-width": 9 } },
      { id: "picked", type: "line", source: "picked", paint: { "line-color": t.pick, "line-width": 4 } },
      // Names go on top, so the ring around the chosen square never hides one.
      { id: "places", type: "symbol", source: "places", layout: { ...label, "text-field": ["get", "name"], "text-size": ["interpolate", ["linear"], ["zoom"], 11, 12, 15, 16], "symbol-sort-key": ["get", "i"],
        "text-anchor": ["get", "side"] }, paint: halo },
    ],
  };
}

export type Camera = { center: [number, number]; zoom: number };
type Props = { free: boolean; r: Release; camera: RefObject<Camera | null>; shade: number[]; view: View; cell: number; move: boolean; onMoved: () => void; onPick: (cell: number) => void };

/** How far the map can move. streets.json covers the narrower area. A wide, short map may show bare ground at the sides, so that the whole city fits. */
function edges(r: Release, free: boolean): [number, number, number, number] {
  const { west, north, columns, rows, width, height } = r.grid, side = free ? 0.2 : 0.03;
  return [west - side, north - rows * height - 0.02, west + columns * width + side, north + 0.02];
}

export function CrimeMap({ free, r, camera, shade, view, cell, move, onMoved, onPick }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<MapLibre>(null);
  const [state, setState] = useState<"loading" | "ready" | "failed">("loading");
  const [streets, setStreets] = useState<GeoJSON.FeatureCollection | "failed" | null>(null);
  const [dark, setDark] = useState(() => matchMedia("(prefers-color-scheme: dark)").matches);
  const theme = dark ? DARK : LIGHT;

  useEffect(() => { loadStreets().then(setStreets, () => setStreets("failed")); }, []);
  useEffect(() => {
    const q = matchMedia("(prefers-color-scheme: dark)");
    const change = () => setDark(q.matches);
    q.addEventListener("change", change);
    return () => q.removeEventListener("change", change);
  }, []);

  useEffect(() => {
    const { west, north, width, height, columns, rows } = r.grid;
    const east = west + width * columns, south = north - height * rows;
    let m: MapLibre;
    try {
      m = new MapLibre({
        container: box.current!, style: style(r, shade, view, cell, theme),
        ...(camera.current ?? { bounds: [west, south, east, north], fitBoundsOptions: { padding: 6 } }),
        maxBounds: edges(r, free), maxZoom: 17,
        canvasContextAttributes: { preserveDrawingBuffer: true }, // or the map prints blank
        cooperativeGestures: true, dragRotate: false, pitchWithRotate: false, touchPitch: false, attributionControl: false,
      });
    } catch {
      setState("failed");
      return;
    }
    m.touchZoomRotate.disableRotation();
    m.keyboard.disableRotation();
    m.addControl(new NavigationControl({ showCompass: false }), "top-right");
    m.getCanvas().setAttribute("aria-label", "Map of Durham City. The table view holds the same figures.");
    m.on("load", () => { map.current = m; setState("ready"); });
    m.on("click", (e) => {
      const c = cellAt(r, [e.lngLat.lng, e.lngLat.lat]);
      if (c !== null) onPick(c);
    });
    return () => {
      if (map.current) camera.current = { center: m.getCenter().toArray(), zoom: m.getZoom() };
      map.current = null;
      setState("loading");
      m.remove();
    };
    // The map is rebuilt only for a new release or colour theme. Everything else is updated below.
  }, [r, theme]);

  useEffect(() => {
    if (state === "ready" && streets && streets !== "failed") map.current?.getSource<GeoJSONSource>("streets")!.setData(streets);
  }, [state, streets]);
  useEffect(() => {
    const m = map.current; // empty while a theme change rebuilds the map
    if (state !== "ready" || !m) return;
    m.getSource<GeoJSONSource>("squares")!.setData(squares(r, shade));
    m.setPaintProperty("squares", "fill-color", fill(view === "forecast" ? theme.forecast : theme.recorded));
    m.setFilter("care", ["==", ["get", "s"], view === "forecast" ? 3 : -1]);
  }, [state, r, shade, view, theme]);
  useEffect(() => {
    if (state === "ready") map.current?.getSource<GeoJSONSource>("picked")!.setData(picked(r, cell));
  }, [state, r, cell]);
  useEffect(() => {
    const m = map.current;
    if (move && state === "failed") onMoved(); // nothing to move
    if (state !== "ready" || !m || !move) return;
    // On a phone the card floats over the foot of the map, so aim for the middle of what is left.
    const frame = m.getContainer().getBoundingClientRect(), card = document.querySelector(".peek")?.getBoundingClientRect();
    const hidden = card?.height ? Math.max(0, frame.bottom - card.top) : 0;
    m.easeTo({ offset: [0, -Math.min(hidden, frame.height * 0.6) / 2], center: centre(r, cell), zoom: Math.max(m.getZoom(), 14) });
    onMoved();
  }, [state, move]);

  useEffect(() => { // where the page itself scrolls, zooming takes Ctrl or two fingers, so the map cannot trap a reader
    if (state !== "ready" || !map.current) return;
    map.current.cooperativeGestures[free ? "disable" : "enable"]();
    map.current.setMaxBounds(edges(r, free));
  }, [state, r, theme, free]);

  return (
    <div className="map" data-state={state} data-streets={streets === "failed" ? "failed" : streets ? "loaded" : "loading"}>
      <div ref={box} />
      {state === "failed" && <p role="alert">The map can't be drawn in this browser. Use the Table button above for the same figures.</p>}
      {streets === "failed" && state !== "failed" && <p className="small" role="status">Street map not loaded</p>}
      <small>© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a></small>
    </div>
  );
}
