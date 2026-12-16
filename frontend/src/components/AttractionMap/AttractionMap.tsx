import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router";
import { divIcon } from "leaflet";
import type { LatLngTuple, Map as LeafletMap } from "leaflet";
import { MapContainer, Marker, Pane, Polyline, TileLayer, Tooltip, useMap, useMapEvents, ZoomControl } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { Button } from "@/components/Button/Button";
import { usePrefetchAttraction } from "@/lib/api/attractions";
import "./AttractionMap.css";

export type MapPoint = {
  id: string | number;
  lat: number;
  lng: number;
  label: string;
  // The page its card opens once it is selected
  attractionId: number;
  // Drawn bigger and in the route colour
  highlighted?: boolean;
};

export type LatLng = { lat: number; lng: number };

// What a map tells the page of an attraction when it opens it, to go on from the same view
export type AttractionPageState = { mapZoom: number; mapCenter: { x: number; y: number } } | null;

type AttractionMapProps = {
  points: MapPoint[];
  // Joins the points in their order, as the stops of a day
  route?: boolean;
  // A second route drawn on top in another colour, as the way to an alternative
  detour?: MapPoint[];
  // The point selected from the start, and how close: the map opens on it, with no flight. It
  // keeps its look when nothing is selected, to tell it from the rest
  focus?: { id: MapPoint["id"]; zoom?: number };
  // The location being picked; clicking the map moves it
  picked?: LatLng | null;
  onPick?: (position: LatLng) => void;
  label: string;
  height?: number;
  className?: string;
};

// Centre of La Habana, for a map with nothing to show yet
const DEFAULT_CENTER: LatLngTuple = [23.1367, -82.3589];

// How close the map comes to a selected point
const SELECTED_ZOOM = 14;
const FLIGHT_SECONDS = 1.4;

// How the map frames several points
const FRAME = { padding: [32, 32] as [number, number], maxZoom: 16 };

function toKey(points: LatLng[]) {
  return points.map(point => `${point.lat},${point.lng}`).join("|");
}

function toPositions(key: string) {
  return key ? key.split("|").map(item => item.split(",").map(Number) as LatLngTuple) : [];
}

// Frames every point, or flies to the selected one and back. The keys keep it from moving the
// map on each render
function Camera({ positionsKey, selectedKey, startZoom }: { positionsKey: string; selectedKey: string; startZoom?: number }) {
  const map = useMap();
  const lastSelected = useRef<string | null>(null);

  useEffect(() => {
    const animate = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const flight = { animate, duration: FLIGHT_SECONDS };
    const isFirst = lastSelected.current === null;
    const isBack = !isFirst && lastSelected.current !== "" && selectedKey === "";
    const isSame = lastSelected.current === selectedKey;
    lastSelected.current = selectedKey;

    if (selectedKey && isFirst) {
      map.setView(toPositions(selectedKey)[0], startZoom ?? SELECTED_ZOOM, { animate: false });
      return;
    }
    // Other points arrived or left: the selected one is still in its place
    if (selectedKey && isSame) return;

    // Leaflet stretches the lines while it flies, so they hide until it arrives
    const container = map.getContainer();
    const showLines = () => container.classList.remove("attraction-map__canvas--flying");
    if (animate && (selectedKey || isBack)) {
      container.classList.add("attraction-map__canvas--flying");
      map.once("moveend", showLines);
    }

    const positions = toPositions(selectedKey || positionsKey);
    if (selectedKey) map.flyTo(positions[0], Math.max(map.getZoom(), SELECTED_ZOOM), flight);
    else if (positions.length === 1) map.setView(positions[0], 15, { animate });
    else if (positions.length > 1 && isBack) map.flyToBounds(positions, { ...FRAME, ...flight });
    else if (positions.length > 1) map.fitBounds(positions, { ...FRAME, animate });

    return () => {
      map.off("moveend", showLines);
      showLines();
    };
  }, [map, positionsKey, selectedKey, startZoom]);

  return null;
}

function dotIcon(look: string, size: number) {
  return divIcon({ className: `attraction-map__dot attraction-map__dot--${look}`, iconSize: [size, size] });
}

// HTML markers and not Leaflet's circles: those are part of the drawing it stretches while it
// zooms, so from far away a dot would cover the whole map
const ICONS = {
  muted: dotIcon("muted", 14),
  highlighted: dotIcon("highlighted", 18),
  detour: dotIcon("detour", 14),
  alternative: dotIcon("detour", 18),
  selected: dotIcon("selected", 24),
  picked: dotIcon("picked", 24),
};

type DotProps = {
  point: MapPoint;
  label: string;
  look: keyof typeof ICONS;
  selected: boolean;
  onSelect?: () => void;
};

function Dot({ point, label, look, selected, onSelect }: DotProps) {
  return (
    <Marker
      position={[point.lat, point.lng]}
      icon={ICONS[selected ? "selected" : look]}
      zIndexOffset={selected || look === "selected" ? 1000 : 0}
      // Every attraction is also in a list; here they would be a hundred stops for the keyboard
      keyboard={false}
      // With nothing to select, the click reaches the map, which picks that place
      bubblingMouseEvents={!onSelect}
      eventHandlers={onSelect && { click: onSelect }}
    >
      {!selected && (
        <Tooltip direction="top" offset={[0, -8]}>
          {label}
        </Tooltip>
      )}
    </Marker>
  );
}

function PickHandler({ onPick }: { onPick: (position: LatLng) => void }) {
  useMapEvents({ click: event => onPick({ lat: event.latlng.lat, lng: event.latlng.lng }) });
  return null;
}

// OpenStreetMap tiles drawn with Leaflet (revision-frontend.md §2)
export function AttractionMap({
  points,
  route = false,
  detour = [],
  focus,
  picked,
  onPick,
  label,
  height = 320,
  className,
}: AttractionMapProps) {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [selectedId, setSelectedId] = useState<MapPoint["id"] | null>(focus?.id ?? null);
  const container = useRef<HTMLDivElement>(null);
  const leaflet = useRef<LeafletMap>(null);
  const prefetchAttraction = usePrefetchAttraction();
  // It goes on from the map of another page, whose tiles the browser already has
  const isContinued = focus?.zoom !== undefined;
  const classes = [
    "attraction-map",
    onPick && "attraction-map--picking",
    isContinued && "attraction-map--continued",
    className,
  ]
    .filter(Boolean)
    .join(" ");
  const framed = [...points, ...detour, ...(picked ? [picked] : [])];
  // A point that is no longer on the map stops being selected
  const selected = [...points, ...detour].find(point => point.id === selectedId);
  const selectedPage = selected && `/attractions/${selected.attractionId}`;

  // While picking, a click on a point picks its place, as anywhere else on the map
  const selecting = (point: MapPoint) => (onPick ? undefined : () => select(point));

  function select(point: MapPoint) {
    setSelectedId(point.id);
    prefetchAttraction(point.attractionId);
  }

  // The page goes on from this map: same zoom, and starting where this one is on the screen
  function openPage(page: string) {
    if (!container.current || !leaflet.current) return;
    const box = container.current.getBoundingClientRect();
    const state: AttractionPageState = {
      mapZoom: leaflet.current.getZoom(),
      mapCenter: { x: box.left + box.width / 2, y: box.top + box.height / 2 },
    };
    navigate(page, { state });
  }

  return (
    <div
      ref={container}
      className={classes}
      role="region"
      aria-label={label}
      style={{ height }}
    >
      {/* The wheel zooms while the cursor is over the map */}
      <MapContainer
        ref={leaflet}
        center={DEFAULT_CENTER}
        zoom={13}
        scrollWheelZoom
        zoomControl={false}
        fadeAnimation={!isContinued}
        className="attraction-map__canvas"
      >
        {/* Leaflet's default buttons are labelled in English */}
        <ZoomControl zoomInTitle="Acercar" zoomOutTitle="Alejar" />
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <Camera positionsKey={toKey(framed)} selectedKey={selected ? toKey([selected]) : ""} startZoom={focus?.zoom} />
        {onPick && <PickHandler onPick={onPick} />}

        {/* Its own pane, under the one the day's route is drawn in (400): where the detour shares
            a stretch or an attraction with the day, the day's line and stops stay on top. The
            order in the JSX is not enough: Leaflet stacks layers as they are added, and the
            detour always arrives later */}
        <Pane name="detour" style={{ zIndex: 350 }}>
          {detour.length > 1 && (
            <Polyline
              positions={detour.map(point => [point.lat, point.lng] as LatLngTuple)}
              className="attraction-map__detour"
            />
          )}

          {detour.map(point => (
            <Dot
              key={point.id}
              point={point}
              label={point.label}
              look={point.highlighted ? "alternative" : "detour"}
              selected={point === selected}
              onSelect={selecting(point)}
            />
          ))}
        </Pane>

        {route && points.length > 1 && (
          <Polyline
            positions={points.map(point => [point.lat, point.lng] as LatLngTuple)}
            className="attraction-map__route"
          />
        )}

        {points.map((point, index) => (
          <Dot
            key={point.id}
            point={point}
            label={route ? `${index + 1} · ${point.label}` : point.label}
            look={point.id === focus?.id ? "selected" : point.highlighted ? "highlighted" : "muted"}
            selected={point === selected}
            onSelect={selecting(point)}
          />
        ))}

        {picked && <Marker position={[picked.lat, picked.lng]} icon={ICONS.picked} interactive={false} keyboard={false} />}
      </MapContainer>

      {selected && (
        <div className="attraction-map__card" role="status">
          <span className="attraction-map__name">{selected.label}</span>
          <div className="attraction-map__actions">
            {selectedPage && selectedPage !== pathname && (
              <Button variant="primary" size="sm" onClick={() => openPage(selectedPage)}>
                Ver ficha
              </Button>
            )}
            <Button variant="ghost" size="sm" onClick={() => setSelectedId(null)}>
              Ver todo
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
