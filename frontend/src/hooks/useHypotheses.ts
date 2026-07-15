import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { HypothesesListResponse, HypothesisItem } from "@/types";

export function useHypotheses(incidentId: string | undefined) {
  return useQuery<HypothesesListResponse>({
    queryKey: ["hypotheses", incidentId],
    queryFn: () =>
      api.get<HypothesesListResponse>(
        `/incidents/${incidentId}/hypotheses`,
      ),
    enabled: !!incidentId,
  });
}

export function useGenerateHypotheses(incidentId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () =>
      api.post<HypothesesListResponse>(
        `/incidents/${incidentId}/hypotheses/generate`,
      ),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ["hypotheses", incidentId],
      });
    },
  });
}

export function useUpdateHypothesisStatus(incidentId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      hypothesisId,
      status,
    }: {
      hypothesisId: string;
      status: string;
    }) =>
      api.patch<HypothesisItem>(
        `/incidents/${incidentId}/hypotheses/${hypothesisId}/status`,
        { status },
      ),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ["hypotheses", incidentId],
      });
    },
  });
}
