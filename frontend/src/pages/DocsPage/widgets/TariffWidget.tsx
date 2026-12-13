import { useState } from "react";
import { costText } from "@/lib/attraction";
import { travel } from "@/lib/docsDemo";
import { formatDistance, formatDuration } from "@/lib/format";

// The slider grows faster as it moves right: short walks and long rides both get room
const MIN_METERS = 100;
const MAX_METERS = 52_000;

function metersAt(position: number): number {
  const meters = MIN_METERS * (MAX_METERS / MIN_METERS) ** (position / 100);
  return Math.round(meters / 50) * 50;
}

/** What one leg of the attraction network costs, with the tariff the backend uses */
export function TariffWidget() {
  const [position, setPosition] = useState(42);
  const meters = metersAt(position);
  const leg = travel(meters);

  return (
    <figure className="docs-widget">
      <figcaption>Pruébalo: la distancia en línea recta entre dos atracciones</figcaption>
      <div className="docs-widget__body">
        <label className="docs-widget__range">
          <span>
            Distancia <strong>{formatDistance(meters)}</strong>
          </span>
          <input
            type="range"
            min={0}
            max={100}
            value={position}
            onChange={event => setPosition(Number(event.target.value))}
          />
        </label>
        {leg ? (
          <dl className="docs-tariff" aria-live="polite">
            <div>
              <dt>Cómo</dt>
              <dd>{leg.mode === "walk" ? "A pie" : "En taxi"}</dd>
            </div>
            <div>
              <dt>Tiempo</dt>
              <dd>{formatDuration(Math.max(1, Math.round(leg.seconds / 60)))}</dd>
            </div>
            <div>
              <dt>Costo</dt>
              <dd>{costText(leg.cost)}</dd>
            </div>
          </dl>
        ) : (
          <p className="docs-widget__note" aria-live="polite">
            A más de 50 km no hay arista: esas dos atracciones no se conectan directamente.
          </p>
        )}
      </div>
    </figure>
  );
}
