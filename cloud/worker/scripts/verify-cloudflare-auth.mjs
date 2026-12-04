const token = process.env.CLOUDFLARE_API_TOKEN;
const accountId = process.env.CLOUDFLARE_ACCOUNT_ID;
if (!token) throw new Error("CLOUDFLARE_API_TOKEN is missing.");
if (!accountId || !/^[0-9a-f]{32}$/i.test(accountId)) {
  throw new Error("CLOUDFLARE_ACCOUNT_ID is missing or is not a 32-character account ID.");
}

async function request(path) {
  const response = await fetch(`https://api.cloudflare.com/client/v4${path}`, {
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }
  });
  const payload = await response.json().catch(() => ({}));
  const errors = Array.isArray(payload.errors) ? payload.errors : [];
  const detail = errors.map(e => [e?.code != null ? `Cloudflare ${e.code}` : "", e?.message || ""].filter(Boolean).join(": ")).filter(Boolean).join("; ");
  if (!response.ok || payload.success === false) {
    throw new Error(`Cloudflare preflight failed for ${path} (HTTP ${response.status})${detail ? `: ${detail}` : ""}.`);
  }
  return payload.result;
}

const verification = await request("/user/tokens/verify");
if (verification?.status !== "active") {
  throw new Error(`Cloudflare token verification returned status '${verification?.status || "unknown"}', not 'active'.`);
}
console.log("Cloudflare API token is valid and active.");

const account = await request(`/accounts/${accountId}`);
if (!account?.id || account.id.toLowerCase() !== accountId.toLowerCase()) {
  throw new Error("CLOUDFLARE_ACCOUNT_ID did not resolve to the expected Cloudflare account.");
}
console.log(`Cloudflare account ID matches: ${account.name || "account verified"}.`);
