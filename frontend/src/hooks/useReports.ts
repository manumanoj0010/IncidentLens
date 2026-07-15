import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { IncidentReportItem, ReportsListResponse } from "@/types";

export function useReports(incidentId: string | undefined) {
  return useQuery<ReportsListResponse>({
    queryKey: ["reports", incidentId],
    queryFn: () =>
      api.get<ReportsListResponse>(`/incidents/${incidentId}/reports`),
    enabled: !!incidentId,
  });
}

export function useGenerateReport(incidentId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () =>
      api.post<IncidentReportItem>(
        `/incidents/${incidentId}/reports/generate`,
      ),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["reports", incidentId] });
    },
  });
}
