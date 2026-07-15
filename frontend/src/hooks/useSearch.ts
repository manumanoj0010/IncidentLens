import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { SimilarIncidentsResponse } from "@/types";

export function useSimilarIncidents(incidentId: string | undefined) {
  return useQuery<SimilarIncidentsResponse>({
    queryKey: ["similar-incidents", incidentId],
    queryFn: () =>
      api.get<SimilarIncidentsResponse>(`/search/similar/${incidentId}`),
    enabled: !!incidentId,
    staleTime: 60_000,
  });
}
