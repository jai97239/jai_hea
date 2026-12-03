import { readFile, writeFile } from "node:fs/promises";

const accountId = process.env.CLOUDFLARE_ACCOUNT_ID;
const apiToken = process.env.CLOUDFLARE_API_TOKEN;
if (!accountId || !/^[0-9a-f]{32}$/i.test(accountId)) {
  throw new Error("CLOUDFLARE_ACCOUNT_ID must be a 32-character Cloudflare account ID.");
}
if (!apiToken) {
  throw new Error("CLOUDFLARE_API_TOKEN must be set in the deployment environment.");
}

const apiBase = `https://api.cloudflare.com/client/v4/accounts/${accountId}/d1/database`;
const headers = {
  Authorization: `Bearer ${apiToken}`,
  "Content-Type": "application/json"
};

async function cloudflareRequest(url, options = {}) {
  const response = await fetch(url, { ...options, headers: { ...headers, ...(options.headers || {}) } });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok || payload.success === false) {
    const errors = Array.isArray(payload.errors) ? payload.errors : [];
    const details = errors.map(error => {
      const code = error?.code != null ? `[Cloudflare ${error.code}]` : "";
      return [code, error?.message].filter(Boolean).join(" ");
    }).filter(Boolean).join("; ");
    const message = details || `Cloudflare API HTTP ${response.status}`;
    if (response.status === 401 || errors.some(error => [10000, 10001].includes(Number(error?.code)))) {
      throw new Error(`Cloudflare rejected CLOUDFLARE_API_TOKEN (HTTP ${response.status}): ${message}. Check that this is the newly generated, unexpired token copied in full, and that CLOUDFLARE_ACCOUNT_ID belongs to the same Cloudflare account.`);
    }
    if (response.status === 403 || errors.some(error => [1002, 1003, 1004].includes(Number(error?.code)))) {
      throw new Error(`Cloudflare denied the D1 operation (HTTP ${response.status}): ${message}. The token needs D1 Admin access at the target account scope to create/list the database.`);
    }
    throw new Error(`Cloudflare API request failed (HTTP ${response.status}): ${message}`);
  }
  return payload;
}

let database;
for (let page = 1; page <= 20 && !database; page++) {
  const listing = await cloudflareRequest(`${apiBase}?page=${page}&per_page=100`);
  const databases = Array.isArray(listing.result) ? listing.result : [];
  database = databases.find(item => item.name === "atlas-memory");
  if (databases.length < 100) break;
}

if (!database) {
  const created = await cloudflareRequest(apiBase, {
    method: "POST",
    body: JSON.stringify({
      name: "atlas-memory",
      primary_location_hint: "apac",
      read_replication: { mode: "disabled" }
    })
  });
  database = created.result;
}

const databaseId = database?.uuid;
if (!databaseId || !/^[0-9a-f-]{36}$/i.test(databaseId)) {
  throw new Error("Cloudflare did not return a valid D1 database UUID.");
}

const configPath = new URL("../wrangler.toml", import.meta.url);
const config = await readFile(configPath, "utf8");
if (!/database_id\s*=\s*"[0-9a-f-]{36}|database_id\s*=\s*"REPLACE_WITH_D1_DATABASE_ID"/i.test(config)) {
  throw new Error("Could not find the expected D1 database_id setting in wrangler.toml.");
}
const updated = config.replace(
  /database_id\s*=\s*"[^"]+"/,
  `database_id = "${databaseId}"`
);
await writeFile(configPath, updated, "utf8");
console.log("ATLAS D1 database is ready and bound in wrangler.toml.");
