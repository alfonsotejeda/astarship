/**
 * The arithmetic behind the two live examples of the docs page.
 *
 * It mirrors `backend/app/services/itinerary_generator.py` (quotas) and
 * `backend/app/services/attraction_network/tariff.py` (travel), and its tests reuse the
 * backend's cases: if one of those files changes, change this one with it.
 */

/** How many of the activities a percentage stands for, rounding halves up (`_quota`) */
export function quota(value: number, activityCount: number): number {
  return Math.floor((value * activityCount + 50) / 100);
}

/** A category's minimum: its quota, but at least one activity for any positive share */
export function categoryQuota(value: number, activityCount: number): number {
  return Math.max(quota(value, activityCount), value > 0 ? 1 : 0);
}

export type DemoTravel = { mode: "walk" | "taxi"; seconds: number; cost: number };

/** The default `Tariff`: walk up to 1.2 km at 1 m/s, a taxi beyond, nothing past 50 km */
export function travel(meters: number): DemoTravel | null {
  if (meters > 50_000) return null;
  if (meters <= 1_200) return { mode: "walk", seconds: meters / 1, cost: 0 };
  return { mode: "taxi", seconds: 360 + meters / (20 / 3.6), cost: 2 + meters * 0.0015 };
}
