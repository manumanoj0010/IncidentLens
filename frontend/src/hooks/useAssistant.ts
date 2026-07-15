import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { InvestigationAnswer, QueryHistoryResponse } from "@/types";

export function useAskQuestion(incidentId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (question: string) =>
      api.post<InvestigationAnswer>(
        `/incidents/${incidentId}/assistant/ask`,
        { question },
      ),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ["assistant-history", incidentId],
      });
    },
  });
}

export function useQueryHistory(incidentId: string | undefined) {
  return useQuery<QueryHistoryResponse>({
    queryKey: ["assistant-history", incidentId],
    queryFn: () =>
      api.get<QueryHistoryResponse>(
        `/incidents/${incidentId}/assistant/history`,
      ),
    enabled: !!incidentId,
  });
}
