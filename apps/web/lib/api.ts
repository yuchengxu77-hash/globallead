export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body) headers.set("Content-Type", "application/json");
  if (options.method && options.method !== "GET") headers.set("X-GlobalLead-Request", "1");
  const response = await fetch("/api/v1" + path, { ...options, headers, cache: "no-store" });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    const issue = error.issues?.[0]?.message;
    const detail = typeof error.detail === "string" ? error.detail : error.detail?.code;
    throw new ApiError(response.status, issue ?? detail ?? "请求失败，请重试");
  }
  return response.status === 204 ? undefined as T : await response.json();
}

export type Profile = { id: string; email: string; role: string; organization: string };
export type CompanyInput = { name: string; domain: string; country: string; industry: string; notes: string };
export type Company = Omit<CompanyInput, "domain"> & {
  id: string; domain: string | null; created_at: string; updated_at: string;
};
export type CompanyPage = { items: Company[]; total: number; page: number; page_size: number };
