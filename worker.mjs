// Bind a D1 database as DB. Keep BMC_SIGNING_SECRET and COFFEE_READ_TOKEN in Secrets.
const encoder = new TextEncoder();
// One row for each payment.
const schema = `CREATE TABLE IF NOT EXISTS coffee (
  id INTEGER PRIMARY KEY, stamp INTEGER, amount TEXT, currency TEXT,
  refunded INTEGER NOT NULL, anonymous INTEGER NOT NULL, name TEXT, supporter INTEGER)`;
// One row for each paid period of a membership or a monthly support that an event told of. It is paid on, month after
// month, up to `until` or the next row: Buy Me a Coffee promises no event for a renewal.
const members = `CREATE TABLE IF NOT EXISTS member (
  id TEXT, start INTEGER, seen INTEGER NOT NULL, until INTEGER, amount TEXT NOT NULL, currency TEXT NOT NULL,
  months INTEGER NOT NULL, anonymous INTEGER NOT NULL, name TEXT, supporter INTEGER, PRIMARY KEY(id,start))`;
const reply = (status, data) => Response.json(data, {status, headers:{"Cache-Control":"no-store"}});
const bad = () => reply(400, {error:"invalid event"});
const denied = () => reply(401, {error:"unauthorized"});
const positive = n => Number.isSafeInteger(n) && n > 0;
const yes = v => [true,"true"].includes(v);

/** The name a supporter shows on the Buy Me a Coffee page, null for one who is anonymous or hid their message. */
function shown(d) {
  const name = typeof d.supporter_name === "string" ? d.supporter_name.trim().replace(/^@/,"") : "";
  return !name || /@|^(anonymous|someone|guest)$/i.test(name) ||
    d.supporter_name_type !== "default" || ![false,"false"].includes(d.note_hidden) ||
    ["anonymous","is_anonymous","support_is_anonymous"].some(
      k => k in d && ![false,"false",0,"0"].includes(d[k])) ? null : name;
}

async function subscription(e, env) {
  const d = e.data;
  if (d?.object !== e.type.split(".")[0] || !positive(d.id) || !positive(d.current_period_start) ||
      !positive(e.created) || !Number.isFinite(d.amount) || !/^[A-Z]{3}$/.test(d.currency) ||
      !["month","year"].includes(d.duration_type)) return bad();
  if (d.amount <= 0) return reply(200,{ignored:true});      // given for free
  const until = d.status === "canceled" || yes(d.canceled) ? d.canceled_at || e.created
    : d.status === "paused" || yes(d.paused) ? d.paused_at || e.created
    : yes(d.cancel_at_period_end) ? d.current_period_end : null;
  const name = shown(d);
  await env.DB.prepare(members).run();
  // Events may come out of order: the newest one of a period stays.
  await env.DB.prepare(`INSERT INTO member VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id,start) DO UPDATE SET
    seen=excluded.seen, until=excluded.until, amount=excluded.amount, currency=excluded.currency, months=excluded.months,
    anonymous=excluded.anonymous, name=excluded.name, supporter=excluded.supporter WHERE excluded.seen >= member.seen`)
    .bind(d.object+":"+d.id,d.current_period_start,e.created,until,String(d.amount),d.currency,
      d.duration_type === "year" ? 12 : 1,Number(name === null),name,positive(d.supporter_id) ? d.supporter_id : null).run();
  return reply(200,{received:true});
}

async function validSignature(raw, secret, hex) {
  if (!/^[0-9a-f]{64}$/i.test(hex || "")) return false;
  const key = await crypto.subtle.importKey("raw", encoder.encode(secret),
    {name:"HMAC",hash:"SHA-256"}, false, ["verify"]);
  return crypto.subtle.verify("HMAC", key, Uint8Array.from(hex.match(/../g), s => parseInt(s,16)), raw);
}

async function receive(request, env) {
  if (!env.BMC_SIGNING_SECRET) return reply(503,{error:"missing signing secret"});
  if (Number(request.headers.get("Content-Length")) > 65536) return bad();
  if (!request.headers.get("x-signature-sha256")) return denied();
  const reader = request.body?.getReader();
  if (!reader) return bad();
  const bytes = new Uint8Array(65536);
  let n = 0;
  for (;;) {
    const {done,value} = await reader.read();
    if (done) break;
    if (n + value.length > bytes.length) { await reader.cancel(); return bad(); }
    bytes.set(value,n);
    n += value.length;
  }
  const raw = bytes.subarray(0,n);
  if (!await validSignature(raw,env.BMC_SIGNING_SECRET,request.headers.get("x-signature-sha256"))) return denied();
  let e;
  try { e = JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(raw)); } catch { return bad(); }
  if (typeof e?.live_mode !== "boolean") return bad();
  if (!e.live_mode) return reply(200,{test:true});
  if (/^(membership|recurring_donation)\.(started|updated|cancelled|paused)$/.test(e.type)) return subscription(e,env);
  if (!["donation.created","donation.refunded"].includes(e.type)) return reply(200,{ignored:true});
  const d = e.data;
  if (d?.object !== "payment" || !positive(d.id)) return bad();
  const refund = e.type === "donation.refunded" || d.status === "refunded" || ["true",true].includes(d.refunded);
  await env.DB.prepare(schema).run();
  const privateReceipt = ["private","is_private"].some(k => k in d && ![false,"false",0,"0"].includes(d[k]));
  if (refund || privateReceipt) {
    // A refund remains final even if delivery order is reversed.
    await env.DB.prepare("INSERT OR REPLACE INTO coffee(id,refunded,anonymous) VALUES(?,1,1)").bind(d.id).run();
  } else {
    if (d.status !== "succeeded" || !["false",false].includes(d.refunded) ||
        !positive(d.created_at) || d.created_at > Math.floor(Date.now()/1000)+300 ||
        !Number.isFinite(d.amount) || d.amount <= 0 || !/^[A-Z]{3}$/.test(d.currency)) return bad();
    const name = shown(d);
    // The name shown and the supporter's number, and nothing else of them.
    await env.DB.prepare("INSERT OR IGNORE INTO coffee VALUES(?,?,?,?,0,?,?,?)")
      .bind(d.id,d.created_at,String(d.amount),d.currency,Number(name === null),name,
        positive(d.supporter_id) ? d.supporter_id : null).run();
  }
  return reply(200,{received:true});
}

async function serve(request,env) {
  const url = new URL(request.url);
  if (url.pathname === "/webhook" && request.method === "POST") {
    if (!env.DB) return reply(503,{error:"missing DB"});
    if (!request.headers.has("x-signature-sha256")) return denied();
    return receive(request,env);
  }
  if (["/receipts","/members"].includes(url.pathname) && request.method === "GET") {
    if (!env.BMC_SIGNING_SECRET || !env.DB) return reply(503,{error:"not ready"});
    if (!env.COFFEE_READ_TOKEN || env.COFFEE_READ_TOKEN.length < 32 ||
        env.COFFEE_READ_TOKEN === env.BMC_SIGNING_SECRET ||
        request.headers.get("Authorization") !== "Bearer "+env.COFFEE_READ_TOKEN) return denied();
    const after = Number(url.searchParams.get("after") || 0);
    if (!Number.isSafeInteger(after) || after < 0) return bad();
    const coffee = url.pathname === "/receipts";
    await env.DB.prepare(coffee ? schema : members).run();
    const {results} = await env.DB.prepare(coffee ? "SELECT * FROM coffee WHERE id > ? ORDER BY id LIMIT 200"
      : "SELECT rowid AS row, * FROM member WHERE rowid > ? ORDER BY rowid LIMIT 200").bind(after).all();
    return reply(200,{schema:1,[coffee ? "receipts" : "members"]:results});
  }
  if (url.pathname === "/health" && request.method === "GET") {
    const ready = Boolean(env.DB && env.BMC_SIGNING_SECRET && env.COFFEE_READ_TOKEN?.length >= 32 &&
      env.COFFEE_READ_TOKEN !== env.BMC_SIGNING_SECRET);
    return reply(ready ? 200 : 503,{ready});
  }
  return reply(404,{error:"not found"});
}

export default {
  async fetch(request, env) {
    try { return await serve(request,env); }
    catch { return reply(503,{error:"unavailable"}); }
  }
};
