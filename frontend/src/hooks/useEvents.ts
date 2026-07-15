import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { EventListResponse } from "@/types";

export function useEvents(
  incidentId: string | undefined,
  params?: { severity?: string; service?: string; limit?: number; offset?: number },
) {
  const searchParams = new URLSearchParams();
  if (params?.severity) searchParams.set("severity", params.severity);
  if (params?.service) searchParams.set("service", params.service);
  if (params?.limit) searchParams.set("limit", String(params.limit));
  if (params?.offset) searchParams.set("offset", String(params.offset));

  const qs = searchParams.toString();
  const endpoint = `/incidents/${incidentId}/events${qs ? `?${qs}` : ""}`;

  return useQuery<EventListResponse>({
    queryKey: ["events", incidentId, params],
    queryFn: () => api.get<EventListResponse>(endpoint),
    enabled: !!incidentId,
  });
}

export function useEventServices(incidentId: string | undefined) {
  return useQuery<string[]>({
    queryKey: ["event-services", incidentId],
    queryFn: () => api.get<string[]>(`/incidents/${incidentId}/events/services`),
    enabled: !!incidentId,
  });
}
