import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { request } from "./client";

export interface Category {
  id: number;
  name: string;
}

export interface ActivityTypeItem {
  code: string;
  name: string;
}

export function getCategories() {
  return request<Category[]>("/categories");
}

export function getActivityTypes() {
  return request<ActivityTypeItem[]>("/activity-types");
}

export function createCategory(name: string) {
  return request<Category>("/categories/create", "POST", { name });
}

export function renameCategory(id: number, name: string) {
  return request<Category>(`/categories/${id}`, "PUT", { name });
}

export function deleteCategory(id: number) {
  return request<void>(`/categories/${id}`, "DELETE");
}

export function useCategories() {
  return useQuery({ queryKey: ["categories"], queryFn: getCategories, staleTime: Infinity });
}

export function useActivityTypes() {
  return useQuery({ queryKey: ["activity-types"], queryFn: getActivityTypes, staleTime: Infinity });
}

// The list never goes stale on its own (staleTime: Infinity), so every change refreshes it.
// Packages embed their categories' names
function useCategoryMutation<Args, Result>(mutationFn: (args: Args) => Promise<Result>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["categories"] });
      queryClient.invalidateQueries({ queryKey: ["packages"] });
    },
  });
}

export function useCreateCategory() {
  return useCategoryMutation((name: string) => createCategory(name));
}

export function useRenameCategory() {
  return useCategoryMutation(({ id, name }: { id: number; name: string }) => renameCategory(id, name));
}

export function useDeleteCategory() {
  return useCategoryMutation((id: number) => deleteCategory(id));
}
