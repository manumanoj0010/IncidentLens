import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Source, SourceListResponse, SourceType } from "@/types";

export function useSources(incidentId: string | undefined) {
  return useQuery<SourceListResponse>({
    queryKey: ["sources", incidentId],
    queryFn: () => api.get<SourceListResponse>(`/incidents/${incidentId}/sources`),
    enabled: !!incidentId,
  });
}

export function useUploadSource(incidentId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({
      file,
      sourceType,
    }: {
      file: File;
      sourceType: SourceType;
    }) => {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("source_type", sourceType);

      const token = localStorage.getItem("access_token");
      const response = await fetch(`/api/v1/incidents/${incidentId}/sources`, {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: formData,
      });

      if (!response.ok) {
        const body = await response.json().catch(() => ({ detail: "Upload failed" }));
        throw new Error(body.detail ?? "Upload failed");
      }

      return response.json() as Promise<Source>;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["sources", incidentId] });
      queryClient.invalidateQueries({ queryKey: ["incident", incidentId] });
    },
  });
}

export function useDeleteSource(incidentId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (sourceId: string) =>
      api.delete(`/incidents/${incidentId}/sources/${sourceId}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["sources", incidentId] });
      queryClient.invalidateQueries({ queryKey: ["incident", incidentId] });
    },
  });
}
