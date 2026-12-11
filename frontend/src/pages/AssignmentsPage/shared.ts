import type { ItinerarySummary } from "@/lib/api/itineraries";
import { formatDays, formatItineraryCode } from "@/lib/format";

export function itineraryLabel(item: ItinerarySummary) {
  return `${formatItineraryCode(item.id)} · ${formatDays(item.days)} · ${item.guide_name}`;
}

export function touristCount(count: number) {
  return count === 1 ? "1 turista" : `${count} turistas`;
}
