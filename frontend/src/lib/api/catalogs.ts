import { useQuery } from "@tanstack/react-query";
import { request } from "./client";

export interface Category {
  id: number;
  name: string;
}

export interface ActivityTypeItem {
  code: string;
  name: string;
}

// Attractions and packages pick their city from this list instead of typing it
export interface City {
  id: number;
  name: string;
}

export function getCategories() {
  return request<Category[]>("/categories");
}

export function getActivityTypes() {
  return request<ActivityTypeItem[]>("/activity-types");
}

export function useCategories() {
  return useQuery({ queryKey: ["categories"], queryFn: getCategories, staleTime: Infinity });
}

export function getCities() {
  return request<City[]>("/cities");
}

export function useCities() {
  return useQuery({ queryKey: ["cities"], queryFn: getCities, staleTime: Infinity });
}

export function useActivityTypes() {
  return useQuery({ queryKey: ["activity-types"], queryFn: getActivityTypes, staleTime: Infinity });
}
