import { appendFile } from "node:fs/promises";

const token = process.env.CLOUDFLARE_API_TOKEN;
const configuredAccountId = process.env.CLOUDFLARE_ACCOUNT_ID;
if (!token) throw new Error("CLOUDFLARE_API_TOKEN is missing.");
if (!configuredAccountId || !/^[0-9a-f]{32}$/i.test(configuredAccountId)) {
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

const accountResult = await request("/accounts?per_page=50");
const accounts = Array.isArray(accountResult) ? accountResult : [];
if (!accounts.length) throw new Error("The token is valid, but Cloudflare returned no accessible accounts. Check that the token is scoped to the intended account and includes Account: Read.");
let account = accounts.find(item => String(item.id || "").toLowerCase() === configuredAccountId.toLowerCase());
if (!account && accounts.length === 1) {
  account = accounts[0];
  console.log(`Configured account ID did not match. Automatically selecting the only account accessible to this token: ${account.name || "unnamed account"}.`);
} else if (!account) {
  const choices = accounts.map(item => `${item.name || "unnamed"} (ID ending ${String(item.id || "").slice(-6)})`).join("; ");
  throw new Error(`Configured account ID did not match. This token can access multiple accounts: ${choices}. Set CLOUDFLARE_ACCOUNT_ID to the intended account ID.`);
}
if (!/^[0-9a-f]{32}$/i.test(String(account.id || ""))) throw new Error("Cloudflare returned an account with an invalid ID.");
if (process.env.GITHUB_ENV) await appendFile(process.env.GITHUB_ENV, `CLOUDFLARE_ACCOUNT_ID=${account.id}\\n`, "utf8");
process.env.CLOUDFLARE_ACCOUNT_ID = account.id;
console.log(`Cloudflare account verified: ${account.name || "account"}.`);
