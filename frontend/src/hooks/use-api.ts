"use client";

import { useEffect, useReducer, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { useSession } from "@/components/session";

type State<T> = { requestId: string; data?: T; error?: string };

export function useApi<T>(path: string | null, pollMs?: number) {
  const { key } = useSession();
  const [version, refresh] = useReducer((value: number) => value + 1, 0);
  const [state, setState] = useState<State<T>>({ requestId: "" });
  const requestId = JSON.stringify([path, key, version]);
  useEffect(() => {
    if (!path || !key) return;
    const controller = new AbortController();
    const fetchData = () => api<T>(path, key, { signal: controller.signal })
      .then((data) => setState({ requestId, data }))
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setState({ requestId, error: errorMessage(error) });
      });
    let timer: ReturnType<typeof setTimeout> | undefined;
    const poll = async () => {
      await fetchData();
      if (pollMs && !controller.signal.aborted) timer = setTimeout(poll, pollMs);
    };
    void poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [key, path, pollMs, requestId]);
  const current = state.requestId === requestId ? state : undefined;
  return { data: current?.data, error: current?.error, loading: Boolean(path && key && !current), refresh };
}
