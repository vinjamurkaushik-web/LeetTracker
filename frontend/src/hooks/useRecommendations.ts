// The batch shown by a recommendation card: the latest stored batch of its mode, replaced
// by a new one when the user generates. Reopening the dashboard shows the last batch again
// instead of generating (which would use up repeat-avoidance history on every page load).
import { useCallback } from "react";
import type { Api } from "../services/api";
import type { RecommendationBatch, RecommendationMode } from "../types/api";
import { useAction } from "./useAction";
import { setApiCache, useApi } from "./useApi";

export function useRecommendations(mode: RecommendationMode) {
  const key = `recommendations-latest:${mode}`;
  const latest = useApi(key, (api) => api.latestRecommendation(mode));
  const { run, pending, error } = useAction(
    (api: Api, request: (api: Api) => Promise<RecommendationBatch>) => request(api),
  );
  const { reload } = latest;

  const generate = useCallback(
    async (request: (api: Api) => Promise<RecommendationBatch>) => {
      const batch = await run(request);
      if (batch) {
        setApiCache(key, batch);
        reload(); // shows the cached new batch at once, then confirms it from the backend
      }
      return batch;
    },
    [run, key, reload],
  );

  return { latest, generate, generating: pending, generateError: error };
}
