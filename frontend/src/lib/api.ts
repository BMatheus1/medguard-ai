type ApiError = { error?: { message?: string; fields?: { msg: string }[] } };

export async function request(path: string, key: string, options?: RequestInit): Promise<Response> {
  const headers = new Headers(options?.headers);
  headers.set("Authorization", "Bearer " + key);
  if (typeof options?.body === "string") headers.set("Content-Type", "application/json");
  const response = await fetch("/api" + path, { ...options, headers, cache: "no-store" });
  if (!response.ok) {
    const body: ApiError = await response.json().catch(() => ({}));
    throw new Error(body.error?.fields?.[0]?.msg ?? body.error?.message ?? "Não foi possível concluir a solicitação.");
  }
  return response;
}

export async function api<T>(path: string, key: string, options?: RequestInit): Promise<T> {
  return (await request(path, key, options)).json() as Promise<T>;
}

export function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Ocorreu um erro inesperado.";
}
