import type { MapPoint } from "@/components/AttractionMap/AttractionMap";
import type { Attraction, AttractionAlternative, AttractionForm, AttractionRoute } from "@/lib/api/attractions";
import type { ItineraryStop } from "@/lib/api/itineraries";
import type { TravelMode } from "@/lib/api/trips";
import { formatDecimal } from "@/lib/format";

// The form keeps what the user types; it becomes numbers when saved
// city is the id picked from the list, as text; "" until one is picked
export type AttractionDraft = { name: string; address: string; city: string; latitude: string; longitude: string };

export const EMPTY_DRAFT: AttractionDraft = { name: "", address: "", city: "", latitude: "", longitude: "" };

export const TRAVEL_MODE_LABEL: Record<TravelMode, string> = { walk: "A pie", taxi: "En taxi", bus: "En autobús" };

export function toDraft(attraction: Attraction): AttractionDraft {
  return {
    name: attraction.name,
    address: attraction.address,
    city: attraction.city_id === null ? "" : String(attraction.city_id),
    latitude: String(attraction.latitude),
    longitude: String(attraction.longitude),
  };
}

function coordinate(value: string, limit: number) {
  const number = Number(value.replace(",", "."));
  return value.trim() && Number.isFinite(number) && Math.abs(number) <= limit ? number : null;
}

export function draftErrors(draft: AttractionDraft) {
  const hasLocation = coordinate(draft.latitude, 90) !== null && coordinate(draft.longitude, 180) !== null;
  return {
    name: draft.name.trim() ? undefined : "Escribe el nombre de la atracción.",
    address: draft.address.trim() ? undefined : "Escribe la dirección.",
    city: draft.city ? undefined : "Elige la ciudad de la atracción.",
    location: hasLocation ? undefined : "Marca la ubicación en el mapa o escribe sus coordenadas.",
  };
}

// Null while the draft has errors
export function toForm(draft: AttractionDraft): AttractionForm | null {
  const latitude = coordinate(draft.latitude, 90);
  const longitude = coordinate(draft.longitude, 180);
  if (!draft.name.trim() || !draft.address.trim() || !draft.city || latitude === null || longitude === null) {
    return null;
  }
  return { name: draft.name.trim(), address: draft.address.trim(), city_id: Number(draft.city), latitude, longitude };
}

export function draftPosition(draft: AttractionDraft) {
  const lat = coordinate(draft.latitude, 90);
  const lng = coordinate(draft.longitude, 180);
  return lat !== null && lng !== null ? { lat, lng } : null;
}

export function attractionPoint(attraction: Attraction, highlighted = false): MapPoint {
  return {
    id: attraction.id,
    lat: attraction.latitude,
    lng: attraction.longitude,
    label: attraction.name,
    to: `/attractions/${attraction.id}`,
    highlighted,
  };
}

// The stops of a day in order, placed at their attractions; a stop without one is left out
export function stopPoints(stops: ItineraryStop[], attractions: Attraction[], currentId?: number): MapPoint[] {
  return stops.flatMap(stop => {
    const attraction = attractions.find(item => item.id === stop.attraction_id);
    if (!attraction) return [];
    return [
      {
        id: `${stop.order}-${stop.activity_id}`,
        lat: attraction.latitude,
        lng: attraction.longitude,
        label: `${stop.activity_name} · ${attraction.name}`,
        to: `/attractions/${attraction.id}`,
        highlighted: currentId === undefined || stop.activity_id === currentId,
      },
    ];
  });
}

// The way to an alternative (RF-33), drawn over the day's route
export type Detour = {
  // The day of the stop that can't take place, 1-based
  day: number;
  // Where the group is: the route starts here
  fromId: number;
  route: AttractionRoute;
  // What the map says it is showing
  label: string;
};

// Where the group is, then each attraction a leg arrives at; the last one is the alternative
export function routePoints(fromId: number, route: AttractionRoute, attractions: Attraction[]): MapPoint[] {
  const ids = [fromId, ...route.legs.map(leg => leg.attraction_id)];
  return ids.flatMap((id, index) => {
    const attraction = attractions.find(item => item.id === id);
    if (!attraction) return [];
    return [
      {
        id: `route-${id}`,
        lat: attraction.latitude,
        lng: attraction.longitude,
        label: index === 0 ? `Sale de ${attraction.name}` : attraction.name,
        to: `/attractions/${attraction.id}`,
        highlighted: index === ids.length - 1,
      },
    ];
  });
}

// The way to it that costs least; the API leaves it out only when it was given a time limit
export function cheapestRoute(alternative: AttractionAlternative) {
  return alternative.cheapest ?? alternative.quickest;
}

// Travelling that way and then doing the activity: what decides whether it fits in the time
export function finishMinutes(alternative: AttractionAlternative, route = alternative.quickest) {
  return route.minutes + alternative.activity.duration;
}

export type AlternativeChoice = {
  // The one the group finishes soonest, fitting in the time or not
  quickest: AttractionAlternative | null;
  // The cheapest way to an alternative; it may be the quickest one reached another way. null
  // when the quickest way is already the cheapest, so there is nothing else to show
  cheapest: AttractionAlternative | null;
  // The rest that fit in the minutes, soonest finished first
  others: AttractionAlternative[];
};

// What the guide sees when a stop can't take place. The API sends every reachable alternative
// soonest finished first, so the first is the quickest: if it doesn't fit, none does
export function chooseAlternatives(alternatives: AttractionAlternative[], minutes: number): AlternativeChoice {
  const quickest = alternatives[0] ?? null;
  // On a tie, the first: of two free ones, the one finished sooner
  const cheapest = alternatives.reduce<AttractionAlternative | null>(
    (best, item) => (best === null || cheapestRoute(item).cost < cheapestRoute(best).cost ? item : best),
    null,
  );
  const sameAsQuickest =
    cheapest !== null && cheapest === quickest && cheapestRoute(cheapest).cost === quickest.quickest.cost;
  const others = alternatives.filter(item => item !== quickest && item !== cheapest && finishMinutes(item) <= minutes);
  return { quickest, cheapest: sameAsQuickest ? null : cheapest, others };
}

// A free leg is the normal case when walking, so it is worth naming instead of showing "0 USD"
export function costText(cost: number) {
  return cost === 0 ? "gratis" : `${formatDecimal(cost, 2)} USD`;
}

export function attractionsText(count: number) {
  return count === 1 ? "1 atracción" : `${count} atracciones`;
}
