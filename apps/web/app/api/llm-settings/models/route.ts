import { getApiBaseUrl } from "../../../../lib/api";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const apiBaseUrl = getApiBaseUrl();
  if (!apiBaseUrl) {
    return Response.json({ detail: "A_SHARE_API_BASE_URL is not configured" }, { status: 503 });
  }
  const response = await fetch(`${apiBaseUrl}/settings/llm/models`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: await request.text(),
    cache: "no-store",
  });
  const text = await response.text();
  return new Response(text, {
    status: response.status,
    headers: {
      "content-type": response.headers.get("content-type") ?? "application/json; charset=utf-8",
    },
  });
}
