import { useState } from "react";
import { Alert } from "@/components/Alert/Alert";
import { AttractionMap } from "@/components/AttractionMap/AttractionMap";
import { Button } from "@/components/Button/Button";
import { Panel } from "@/components/Panel/Panel";
import { Tabs } from "@/components/Tabs/Tabs";
import type { Attraction } from "@/lib/api/attractions";
import type { ItineraryDay } from "@/lib/api/itineraries";
import { costText, routePoints, stopPoints } from "@/lib/attraction";
import type { Detour } from "@/lib/attraction";
import { formatDistance, formatDuration } from "@/lib/format";

// Generic so dayLabel gets the same days it was given: a trip's carry a date, a plan's don't
type RouteMapPanelProps<Day extends ItineraryDay> = {
  days: Day[];
  attractions: Attraction[];
  // The day shown first, 1-based
  initialDay?: number;
  // Marks the stop in progress; the rest are drawn muted
  currentActivityId?: number;
  // Tab labels; "Día N" by default
  dayLabel?: (day: Day) => string;
  subtitle?: string;
  // The way to an alternative, drawn over its day until it is cleared
  detour?: Detour | null;
  onClearDetour?: () => void;
  id?: string;
};

// The day's stops on the map, joined in the order they are visited
export function RouteMapPanel<Day extends ItineraryDay>({
  days,
  attractions,
  initialDay,
  currentActivityId,
  dayLabel = day => `Día ${day.day}`,
  subtitle = "Las atracciones de cada día, en el orden en que se recorren.",
  detour,
  onClearDetour,
  id,
}: RouteMapPanelProps<Day>) {
  const [day, setDay] = useState(String(detour?.day ?? initialDay ?? days[0]?.day ?? ""));

  // A new detour brings its day to the front; the guide can still switch tabs afterwards.
  // React's way of following a prop: compare with the last one seen, during the render
  const [lastDetour, setLastDetour] = useState(detour);
  if (detour !== lastDetour) {
    setLastDetour(detour);
    if (detour) setDay(String(detour.day));
  }

  const current = days.find(item => String(item.day) === day) ?? days[0];
  const points = current ? stopPoints(current.stops, attractions, currentActivityId) : [];
  // Only over the day it belongs to: on another day it would join stops that aren't there
  const detourPoints = detour && current?.day === detour.day ? routePoints(detour.fromId, detour.route, attractions) : [];

  return (
    <Panel id={id} title="Mapa del recorrido" subtitle={subtitle}>
      {detour && (
        <Alert
          tone="info"
          title={`Camino a ${detour.label}`}
          action={
            <Button variant="ghost" size="sm" onClick={onClearDetour}>
              Quitar
            </Button>
          }
        >
          {formatDuration(detour.route.minutes)} · {costText(detour.route.cost)} ·{" "}
          {formatDistance(detour.route.meters)}
          {current?.day !== detour.day && `. Está en el día ${detour.day}.`}
        </Alert>
      )}
      {days.length > 1 && (
        <Tabs
          label="Días del mapa"
          items={days.map(item => ({ key: String(item.day), label: dayLabel(item) }))}
          value={current ? String(current.day) : undefined}
          onChange={setDay}
        />
      )}
      <AttractionMap
        points={points}
        route
        detour={detourPoints}
        label={current ? `Mapa del ${dayLabel(current).toLowerCase()}` : "Mapa"}
      />
    </Panel>
  );
}
