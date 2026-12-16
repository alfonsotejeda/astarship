import { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Activity } from "./activities";
import { request } from "./client";
import type { TravelMode } from "./trips";

export interface Attraction {
  id: number;
  name: string;
  address: string;
  latitude: number;
  longitude: number;
  // Activities that take place there (Activity —At— Attraction)
  activity_count: number;
}

// An edge of the attraction network (RF-32); it lives outside the relational schema (RNF-02)
export interface AttractionConnection {
  attraction_id: number;
  name: string;
  meters: number;
  minutes: number;
  cost: number;
  mode: TravelMode;
}

// A route over the network with its totals (RF-33); the legs add up to them exactly
export interface AttractionRoute {
  minutes: number;
  cost: number;
  meters: number;
  // Each leg arrives at the next attraction of the route
  legs: AttractionConnection[];
}

// An activity that can replace one that can't take place, and how to get there (RF-33)
export interface AttractionAlternative {
  activity: Activity;
  quickest: AttractionRoute;
  // null when, going the cheapest way, the group runs out of time
  cheapest: AttractionRoute | null;
}

export interface AttractionDetail extends Attraction {
  activities: Activity[];
  connections: AttractionConnection[];
}

export interface AttractionForm {
  name: string;
  address: string;
  latitude: number;
  longitude: number;
}

export function getAttractions() {
  return request<Attraction[]>("/attractions");
}

export function getAttraction(id: number) {
  return request<AttractionDetail>(`/attractions/${id}`);
}

// RF-33: the group is at the attraction and has `minutes` to travel to an alternative and do it.
// With the itinerary it follows, the activities already planned are not proposed. An empty list
// means there is none, which is not an error.
// With no time limit: every alternative the group can reach, soonest finished first
export function getAlternatives(attractionId: number, activityId: number, itineraryId?: number) {
  const query = new URLSearchParams({ activity_id: String(activityId) });
  if (itineraryId !== undefined) query.set("itinerary_id", String(itineraryId));
  return request<AttractionAlternative[]>(`/attractions/${attractionId}/alternatives?${query}`);
}

// RF-01: guides register them
export function createAttraction(form: AttractionForm) {
  return request<Attraction>("/attractions", "POST", form);
}

// Only the admin edits and deletes
export function updateAttraction(id: number, form: AttractionForm) {
  return request<Attraction>(`/attractions/${id}`, "PATCH", form);
}

// 409 while an activity still takes place there
export function deleteAttraction(id: number) {
  return request<void>(`/attractions/${id}`, "DELETE");
}

export function useAttractions() {
  return useQuery({ queryKey: ["attractions"], queryFn: getAttractions });
}

function attractionQuery(id: number) {
  return queryOptions({ queryKey: ["attractions", id], queryFn: () => getAttraction(id) });
}

export function useAttraction(id: number) {
  return useQuery(attractionQuery(id));
}

// Asks for an attraction before its page is opened, so that it opens without waiting
export function usePrefetchAttraction() {
  const queryClient = useQueryClient();
  return (id: number) => void queryClient.prefetchQuery(attractionQuery(id));
}

// Only asks once the guide has typed a window the API accepts (minutes >= 1)
// One request per stop: the time the group has is applied on screen, so changing it asks nothing
export function useAlternatives(attractionId: number, activityId: number, itineraryId?: number) {
  return useQuery({
    queryKey: ["attractions", attractionId, "alternatives", activityId, itineraryId],
    queryFn: () => getAlternatives(attractionId, activityId, itineraryId),
  });
}

export function useSaveAttraction() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, form }: { id: number | null; form: AttractionForm }) =>
      id === null ? createAttraction(form) : updateAttraction(id, form),
    // Activities show the attraction's name
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["attractions"] });
      queryClient.invalidateQueries({ queryKey: ["activities"] });
    },
  });
}

export function useDeleteAttraction() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: deleteAttraction,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["attractions"] }),
  });
}
