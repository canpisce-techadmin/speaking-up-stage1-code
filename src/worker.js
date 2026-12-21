// Speaking Up - back-end service (Cloudflare Worker).
// Serves /api/*. Static files in ./public are served by the platform before this code runs.
//
// Bindings (see wrangler.toml):  DB = D1 database,  FILES = R2 bucket
// Secrets (see .dev.vars.example): ADMIN_USER, ADMIN_PASSWORD, SESSION_SECRET, RESEND_API_KEY

// ---------- settings you may want to change ----------
const MAX_FILES = 5;                       // evidence files per report
const MAX_FILE_BYTES = 10 * 1024 * 1024;   // 10 MB each
const ALLOWED_EXT = ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'jpg', 'jpeg', 'png', 'txt'];
const SESSION_HOURS = 8;

// One row per report branch. Keys match the Administrator page.
const BRANCHES = {
  dpa: 'DPA form',
  adpa: 'DPA form while the DPA is away',
  record: 'Record-only report',
  td: 'Technical Director form',
  onbCE: 'Onboard MLC: Chief Engineer stage',
  onbM: 'Onboard MLC: Shipmaster stage',
  onbCo: 'Onboard MLC: Company stage (DPA / ADPA)'
};
const SUBMIT_BRANCHES = ['dpa', 'record', 'td', 'onbCE', 'onbM', 'onbCo'];

// Report status. "closed_nfa" is the record-only case: Closed, no further action.
const STATUS = {
  received: 'Received',
  acknowledged: 'Acknowledged',
  investigating: 'Under investigation',
  feedback: 'Feedback ready',
  closed: 'Closed',
  closed_nfa: 'Closed: no further action'
};
const ORDER = ['received', 'acknowledged', 'investigating', 'feedback', 'closed'];

const DEFAULT_SETTINGS = {
  dpa: '', adpa: '', record: '', td: '', onbCE: '', onbM: '', onbCo: '',
  sender: '', subject: 'Speaking Up report {ref}', dpaAway: false
};

// ---------- database ----------
const SCHEMA = [
  // The whole report lives in one table for now ("data" and "report" are JSON).
  `CREATE TABLE IF NOT EXISTS reports (
     ref TEXT PRIMARY KEY,
     created_at TEXT NOT NULL,
     updated_at TEXT NOT NULL,
     status TEXT NOT NULL,
     branch TEXT NOT NULL,
     who TEXT, category TEXT, subcategories TEXT, urgency TEXT, vessel TEXT,
     anonymous INTEGER NOT NULL DEFAULT 1,
     data TEXT NOT NULL,
     report TEXT NOT NULL,
     handling TEXT,
     feedback TEXT,
     satisfaction TEXT,
     unresolved TEXT,
     email_status TEXT,
     upload_token TEXT
   )`,
  `CREATE TABLE IF NOT EXISTS files (
     id TEXT PRIMARY KEY, ref TEXT NOT NULL, kind TEXT NOT NULL,
     name TEXT NOT NULL, type TEXT, size INTEGER, r2_key TEXT NOT NULL, created_at TEXT NOT NULL
   )`,
  `CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)`,
  `CREATE TABLE IF NOT EXISTS change_log (
     id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, admin TEXT NOT NULL, text TEXT NOT NULL
   )`,
  `CREATE TABLE IF NOT EXISTS outbox (
     id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, ref TEXT, kind TEXT NOT NULL,
     recipients TEXT, subject TEXT, status TEXT NOT NULL, error TEXT
   )`
];
let schemaReady = false;
async function ensureSchema(env) {
  if (schemaReady) return;
  await env.DB.batch(SCHEMA.map((sql) => env.DB.prepare(sql)));
  schemaReady = true;
}

async function getSettings(env) {
  const row = await env.DB.prepare('SELECT value FROM settings WHERE key = ?').bind('main').first();
  let saved = {};
  try { saved = row ? JSON.parse(row.value) : {}; } catch (e) { saved = {}; }
  return Object.assign({}, DEFAULT_SETTINGS, saved);
}

// ---------- small helpers ----------
const now = () => new Date().toISOString();
const json = (body, status = 200) => new Response(JSON.stringify(body), {
  status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' }
});
const fail = (status, message) => json({ error: message }, status);
const okMail = (a) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(a);
const parts = (v) => String(v || '').split(/[,;\s]+/).filter(Boolean);
const cleanName = (n) => String(n || 'file').replace(/[^\p{L}\p{N} ._-]/gu, '_').slice(0, 120);
const b64 = (buf) => { const u = new Uint8Array(buf); let s = ''; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); };
const b64url = (buf) => b64(buf).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const enc = new TextEncoder();

// Reference: SU-<year>-<8 characters>. Random and hard to guess, because it is what a reporter tracks with.
function newRef() {
  const A = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  const r = crypto.getRandomValues(new Uint8Array(8));
  let s = ''; r.forEach((b) => { s += A[b % A.length]; });
  return 'SU-' + new Date().getUTCFullYear() + '-' + s;
}
const randomId = () => b64url(crypto.getRandomValues(new Uint8Array(18)));
const validRef = (r) => /^SU-\d{4}-[A-Z2-9]{8}$/.test(r);

async function hmac(secret, text) {
  const key = await crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return b64url(await crypto.subtle.sign('HMAC', key, enc.encode(text)));
}
// Compares two strings without leaking where they differ.
async function same(a, b) { const k = 'cmp'; return (await hmac(k, String(a))) === (await hmac(k, String(b))); }

// ---------- administrator session ----------
const adminReady = (env) => !!(env.ADMIN_USER && env.ADMIN_PASSWORD);
const sessionSecret = (env) => env.SESSION_SECRET || ('su:' + env.ADMIN_PASSWORD);
async function makeToken(env, user) {
  const body = b64url(enc.encode(JSON.stringify({ u: user, exp: Date.now() + SESSION_HOURS * 3600 * 1000 })));
  return body + '.' + (await hmac(sessionSecret(env), body));
}
async function readToken(env, request) {
  if (!adminReady(env)) return null;
  const h = request.headers.get('authorization') || '';
  const t = h.startsWith('Bearer ') ? h.slice(7) : '';
  const [body, sig] = t.split('.');
  if (!body || !sig || !(await same(sig, await hmac(sessionSecret(env), body)))) return null;
  try {
    const p = JSON.parse(atob(body.replace(/-/g, '+').replace(/_/g, '/')));
    return p.exp > Date.now() ? p.u : null;
  } catch (e) { return null; }
}

// ---------- email ----------
// The one place that talks to an email provider. To use another provider (for example Microsoft 365
// through Graph), replace the fetch below; everything else stays the same.
// Returns { status: 'sent' | 'not_configured' | 'held' | 'failed', error? }.
async function sendEmail(env, { from, to, subject, text, attachments }) {
  if (!to || !to.length) return { status: 'held', error: 'No recipient address is set for this branch.' };
  if (!env.RESEND_API_KEY || !from) return { status: 'not_configured', error: 'Email is not set up (sender address or API key missing).' };
  try {
    const res = await fetch('https://api.resend.com/emails', {
      method: 'POST',
      headers: { authorization: 'Bearer ' + env.RESEND_API_KEY, 'content-type': 'application/json' },
      body: JSON.stringify({ from, to, subject, text, attachments: (attachments || []).map((a) => ({ filename: a.filename, content: a.content })) })
    });
    if (res.ok) return { status: 'sent' };
    return { status: 'failed', error: 'Provider answered ' + res.status + ': ' + (await res.text()).slice(0, 300) };
  } catch (e) {
    return { status: 'failed', error: String(e && e.message || e) };
  }
}
async function logEmail(env, ref, kind, recipients, subject, result) {
  await env.DB.prepare('INSERT INTO outbox (at, ref, kind, recipients, subject, status, error) VALUES (?,?,?,?,?,?,?)')
    .bind(now(), ref, kind, recipients, subject, result.status, result.error || null).run();
}

// ---------- reporter API ----------
async function createReport(env, request) {
  const body = await request.json().catch(() => null);
  if (!body || typeof body !== 'object') return fail(400, 'The report could not be read.');
  const { data, report, meta } = body;
  if (!data || typeof data !== 'object' || !Array.isArray(report) || !meta) return fail(400, 'The report is incomplete.');
  if (SUBMIT_BRANCHES.indexOf(meta.branch) < 0) return fail(400, 'Unknown report branch.');
  if (JSON.stringify(body).length > 400000) return fail(413, 'The report text is too long.');

  const settings = await getSettings(env);
  const branch = meta.branch === 'dpa' && settings.dpaAway ? 'adpa' : meta.branch;
  const anonymous = meta.anonymous !== false;
  // An anonymous report carries no reporter identity, whatever the browser sent.
  if (anonymous && data.f) ['name', 'rank', 'job', 'jobOther', 'share', 'sign', 'repName', 'repSign'].forEach((k) => { delete data.f[k]; });

  const ref = newRef();
  const token = randomId();
  const t = now();
  const status = meta.branch === 'record' ? 'closed_nfa' : 'received';
  await env.DB.prepare(
    `INSERT INTO reports (ref, created_at, updated_at, status, branch, who, category, subcategories, urgency, vessel, anonymous, data, report, email_status, upload_token)
     VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`
  ).bind(ref, t, t, status, branch, String(meta.who || ''), String(meta.category || ''), JSON.stringify(meta.subcategories || []),
    String(meta.urgency || ''), String(meta.vessel || ''), anonymous ? 1 : 0, JSON.stringify(data), JSON.stringify(report), 'pending', token).run();
  return json({ ref, uploadToken: token, branch });
}

// Second step of a submission: the browser sends the PDF it generated (it needs the reference first)
// and any evidence files. Then the report email goes to the branch recipient.
async function completeReport(env, request, ref) {
  const row = await env.DB.prepare('SELECT ref, branch, upload_token FROM reports WHERE ref = ?').bind(ref).first();
  const token = request.headers.get('x-upload-token') || '';
  if (!row || !row.upload_token || !(await same(token, row.upload_token))) return fail(403, 'This report cannot be changed.');
  const form = await request.formData().catch(() => null);
  if (!form) return fail(400, 'The files could not be read.');

  const rejected = [];
  const pdf = form.get('pdf');
  let pdfBytes = null;
  if (pdf && typeof pdf === 'object' && pdf.size > 0 && pdf.size <= MAX_FILE_BYTES) {
    pdfBytes = await pdf.arrayBuffer();
    const key = ref + '/' + ref + '_full_report.pdf';
    await env.FILES.put(key, pdfBytes, { httpMetadata: { contentType: 'application/pdf' } });
    await env.DB.prepare('INSERT INTO files (id, ref, kind, name, type, size, r2_key, created_at) VALUES (?,?,?,?,?,?,?,?)')
      .bind(randomId(), ref, 'pdf', ref + '_full_report.pdf', 'application/pdf', pdfBytes.byteLength, key, now()).run();
  }
  const evidence = form.getAll('evidence').filter((f) => f && typeof f === 'object' && 'size' in f);
  let saved = 0;
  for (const f of evidence) {
    const ext = (f.name.split('.').pop() || '').toLowerCase();
    if (saved >= MAX_FILES) { rejected.push(f.name + ' (too many files)'); continue; }
    if (ALLOWED_EXT.indexOf(ext) < 0) { rejected.push(f.name + ' (file type not allowed)'); continue; }
    if (f.size > MAX_FILE_BYTES) { rejected.push(f.name + ' (larger than ' + MAX_FILE_BYTES / 1048576 + ' MB)'); continue; }
    const id = randomId();
    const key = ref + '/evidence/' + id + '_' + cleanName(f.name);
    await env.FILES.put(key, await f.arrayBuffer(), { httpMetadata: { contentType: f.type || 'application/octet-stream' } });
    await env.DB.prepare('INSERT INTO files (id, ref, kind, name, type, size, r2_key, created_at) VALUES (?,?,?,?,?,?,?,?)')
      .bind(id, ref, 'evidence', cleanName(f.name), f.type || '', f.size, key, now()).run();
    saved++;
  }

  // Email the branch recipient. The body holds no report details and no reporter identity.
  const settings = await getSettings(env);
  const to = parts(settings[row.branch]).filter(okMail);
  const subject = String(settings.subject || DEFAULT_SETTINGS.subject).split('{ref}').join(ref);
  const text = 'A new Speaking Up report has been received for: ' + BRANCHES[row.branch] + '.\n\n'
    + 'Reference: ' + ref + '\n\n'
    + 'The full report is attached as a PDF. Open it on a secure device and do not forward it.\n'
    + (saved ? saved + ' evidence file(s) are held in the Speaking Up system.\n' : '')
    + '\nThis message was sent automatically. Do not reply.';
  const result = pdfBytes
    ? await sendEmail(env, { from: settings.sender, to, subject, text, attachments: [{ filename: ref + '_full_report.pdf', content: b64(pdfBytes) }] })
    : { status: 'failed', error: 'The report PDF did not arrive, so no email was sent.' };
  await logEmail(env, ref, 'report:' + row.branch, to.join(', '), subject, result);
  await env.DB.prepare('UPDATE reports SET email_status = ?, upload_token = NULL, updated_at = ? WHERE ref = ?').bind(result.status, now(), ref).run();
  return json({ ref, emailStatus: result.status, evidenceSaved: saved, rejected });
}

function trackView(row) {
  const at = ORDER.indexOf(row.status);
  const nfa = row.status === 'closed_nfa';
  const state = (i, done, pending) => (nfa || at >= i ? done : pending);
  return {
    ref: row.ref, status: row.status, statusLabel: STATUS[row.status] || row.status,
    received: row.created_at, updated: row.updated_at,
    steps: nfa
      ? [{ label: 'Received', state: 'done' }, { label: 'Recorded', state: 'closed: no further action' }]
      : [{ label: 'Received', state: 'done' },
        { label: 'Acknowledged', state: state(1, 'done', 'pending') },
        { label: 'Investigation', state: at >= 3 ? 'report generated' : at === 2 ? 'in progress' : 'pending' },
        { label: 'Feedback to you', state: at >= 3 ? 'ready' : 'pending' }],
    feedback: at >= 3 ? (row.feedback || '') : '',
    canRespond: row.status === 'feedback' && !row.satisfaction,
    satisfaction: row.satisfaction || null,
    closed: row.status === 'closed' || nfa
  };
}
async function trackReport(env, ref) {
  const row = await env.DB.prepare('SELECT ref, status, created_at, updated_at, feedback, satisfaction FROM reports WHERE ref = ?').bind(ref).first();
  if (!row) return fail(404, 'No report was found with this reference.');
  return json(trackView(row));
}
async function respondToFeedback(env, request, ref) {
  const body = await request.json().catch(() => ({}));
  const row = await env.DB.prepare('SELECT ref, status, satisfaction FROM reports WHERE ref = ?').bind(ref).first();
  if (!row) return fail(404, 'No report was found with this reference.');
  if (row.status !== 'feedback') return fail(409, 'This report is not waiting for your answer.');
  if (body.satisfied === true) {
    await env.DB.prepare('UPDATE reports SET satisfaction = ?, status = ?, updated_at = ? WHERE ref = ?').bind('yes', 'closed', now(), ref).run();
  } else {
    await env.DB.prepare('UPDATE reports SET satisfaction = ?, unresolved = ?, status = ?, updated_at = ? WHERE ref = ?')
      .bind('no', String(body.unresolved || '').slice(0, 5000), 'investigating', now(), ref).run();
  }
  return json({ ok: true });
}
// Onboard handler record (Appendix D01 stages). Saved against the report as it moves.
async function saveHandling(env, request, ref) {
  const body = await request.json().catch(() => null);
  const row = await env.DB.prepare('SELECT ref, branch FROM reports WHERE ref = ?').bind(ref).first();
  if (!row || !body || row.branch.indexOf('onb') !== 0) return fail(404, 'No onboard complaint was found with this reference.');
  const text = JSON.stringify(body.handling || {});
  if (text.length > 100000) return fail(413, 'The handling record is too long.');
  await env.DB.prepare('UPDATE reports SET handling = ?, status = ?, updated_at = ? WHERE ref = ?')
    .bind(text, body.closed ? 'closed' : 'investigating', now(), ref).run();
  return json({ ok: true });
}
// "Email me a copy": the address is used for this one email and is not stored anywhere.
async function emailCopy(env, request) {
  const form = await request.formData().catch(() => null);
  if (!form) return fail(400, 'The request could not be read.');
  const addr = String(form.get('email') || '').trim();
  const ref = String(form.get('ref') || '');
  const pdf = form.get('pdf');
  if (!okMail(addr) || !validRef(ref) || !pdf || typeof pdf !== 'object' || pdf.size > MAX_FILE_BYTES) return fail(400, 'The request is incomplete.');
  const exists = await env.DB.prepare('SELECT ref FROM reports WHERE ref = ?').bind(ref).first();
  if (!exists) return fail(404, 'No report was found with this reference.');
  const settings = await getSettings(env);
  const subject = 'Your Speaking Up report ' + ref;
  const result = await sendEmail(env, {
    from: settings.sender, to: [addr], subject,
    text: 'A copy of your Speaking Up report is attached as a PDF.\n\nKeep the reference ' + ref + ' to track your report.\n\nThis message was sent automatically. Do not reply.',
    attachments: [{ filename: ref + '_report.pdf', content: b64(await pdf.arrayBuffer()) }]
  });
  await logEmail(env, ref, 'copy-to-reporter', '(not stored)', subject, result);
  return result.status === 'sent' ? json({ ok: true }) : fail(503, 'The email could not be sent.');
}

// ---------- administrator API ----------
async function adminLogin(env, request) {
  if (!adminReady(env)) return fail(503, 'The administrator account is not set up on the server yet.');
  const body = await request.json().catch(() => ({}));
  const good = (await same(String(body.user || '').trim(), env.ADMIN_USER)) & (await same(String(body.pass || ''), env.ADMIN_PASSWORD));
  if (!good) return fail(401, 'User name or password not correct.');
  return json({ token: await makeToken(env, env.ADMIN_USER), user: env.ADMIN_USER });
}
async function adminState(env) {
  const settings = await getSettings(env);
  const log = await env.DB.prepare('SELECT at, admin, text FROM change_log ORDER BY id DESC LIMIT 200').all();
  return { settings, log: log.results, emailConfigured: !!env.RESEND_API_KEY };
}
async function adminSave(env, request, admin) {
  const body = await request.json().catch(() => null);
  if (!body) return fail(400, 'The settings could not be read.');
  const before = await getSettings(env);
  const next = Object.assign({}, before);
  for (const k of Object.keys(BRANCHES)) {
    if (body[k] === undefined) continue;
    const bad = parts(body[k]).filter((a) => !okMail(a));
    if (bad.length) return fail(400, 'Not a valid address for ' + BRANCHES[k] + ': ' + bad.join(', '));
    next[k] = parts(body[k]).join(', ');
  }
  if (body.sender !== undefined) {
    const s = String(body.sender).trim();
    if (s && !okMail(s)) return fail(400, 'The sender address is not valid.');
    next.sender = s;
  }
  if (body.subject !== undefined) {
    if (String(body.subject).indexOf('{ref}') < 0) return fail(400, 'The subject must contain {ref}.');
    next.subject = String(body.subject).slice(0, 200);
  }
  if (body.dpaAway !== undefined) next.dpaAway = !!body.dpaAway;

  const changed = Object.keys(BRANCHES).filter((k) => next[k] !== before[k]).map((k) => BRANCHES[k]);
  if (next.sender !== before.sender) changed.push('Sender address');
  if (next.subject !== before.subject) changed.push('Subject');
  if (next.dpaAway !== before.dpaAway) changed.push(next.dpaAway ? 'DPA marked away (ADPA acting)' : 'DPA marked present');
  await env.DB.batch([
    env.DB.prepare('INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value').bind('main', JSON.stringify(next)),
    env.DB.prepare('INSERT INTO change_log (at, admin, text) VALUES (?,?,?)').bind(now(), admin, changed.length ? 'changed: ' + changed.join('; ') : 'saved, no changes')
  ]);
  return json(await adminState(env));
}
async function adminReports(env) {
  const rows = await env.DB.prepare(
    `SELECT r.ref, r.created_at, r.updated_at, r.status, r.branch, r.who, r.category, r.urgency, r.vessel, r.anonymous, r.email_status,
            r.feedback, r.satisfaction, r.unresolved,
            (SELECT COUNT(*) FROM files f WHERE f.ref = r.ref AND f.kind = 'evidence') AS evidence
     FROM reports r ORDER BY r.created_at DESC LIMIT 500`).all();
  return json({ reports: rows.results.map((r) => Object.assign(r, { statusLabel: STATUS[r.status] || r.status, branchLabel: BRANCHES[r.branch] || r.branch })), statuses: STATUS });
}
async function adminReport(env, ref) {
  const r = await env.DB.prepare('SELECT * FROM reports WHERE ref = ?').bind(ref).first();
  if (!r) return fail(404, 'Report not found.');
  const files = await env.DB.prepare('SELECT id, kind, name, type, size, created_at FROM files WHERE ref = ? ORDER BY created_at').bind(ref).all();
  const emails = await env.DB.prepare('SELECT at, kind, recipients, status, error FROM outbox WHERE ref = ? ORDER BY id').bind(ref).all();
  // Only the report as the reporter chose to share it is returned, not the raw form data.
  return json({
    ref: r.ref, created_at: r.created_at, status: r.status, statusLabel: STATUS[r.status], branch: r.branch, branchLabel: BRANCHES[r.branch],
    report: JSON.parse(r.report), handling: r.handling ? JSON.parse(r.handling) : null,
    feedback: r.feedback || '', satisfaction: r.satisfaction, unresolved: r.unresolved, files: files.results, emails: emails.results
  });
}
async function adminUpdateReport(env, request, ref, admin) {
  const body = await request.json().catch(() => null);
  const r = await env.DB.prepare('SELECT ref, status FROM reports WHERE ref = ?').bind(ref).first();
  if (!r || !body) return fail(404, 'Report not found.');
  const status = body.status !== undefined ? String(body.status) : r.status;
  if (!STATUS[status]) return fail(400, 'Unknown status.');
  const sets = ['status = ?', 'updated_at = ?']; const vals = [status, now()];
  if (body.feedback !== undefined) { sets.push('feedback = ?'); vals.push(String(body.feedback).slice(0, 5000)); }
  // Giving new feedback re-opens the reporter's "are you satisfied" question.
  if (status === 'feedback' && r.status !== 'feedback') sets.push('satisfaction = NULL');
  vals.push(ref);
  await env.DB.batch([
    env.DB.prepare('UPDATE reports SET ' + sets.join(', ') + ' WHERE ref = ?').bind(...vals),
    env.DB.prepare('INSERT INTO change_log (at, admin, text) VALUES (?,?,?)').bind(now(), admin, 'report ' + ref + ': status ' + STATUS[status] + (body.feedback !== undefined ? ', feedback updated' : ''))
  ]);
  return adminReport(env, ref);
}
async function adminFile(env, id) {
  const f = await env.DB.prepare('SELECT name, type, r2_key FROM files WHERE id = ?').bind(id).first();
  const obj = f ? await env.FILES.get(f.r2_key) : null;
  if (!obj) return fail(404, 'File not found.');
  return new Response(obj.body, { headers: {
    'content-type': f.type || 'application/octet-stream',
    'content-disposition': 'attachment; filename="' + f.name.replace(/[^\x20-\x7E]|"/g, '_') + '"',
    'cache-control': 'no-store', 'x-content-type-options': 'nosniff'
  } });
}

// ---------- router ----------
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname.replace(/\/+$/, '');
    const m = request.method;
    if (!path.startsWith('/api')) return new Response('Not found', { status: 404 });
    try {
      await ensureSchema(env);
      if (path === '/api/config' && m === 'GET') {
        return json({ env: env.APP_ENV === 'live' ? 'live' : 'test', maxFiles: MAX_FILES, maxFileMb: MAX_FILE_BYTES / 1048576, allowedExt: ALLOWED_EXT, adminReady: adminReady(env) });
      }
      if (path === '/api/reports' && m === 'POST') return await createReport(env, request);
      if (path === '/api/email-copy' && m === 'POST') return await emailCopy(env, request);

      let r = path.match(/^\/api\/reports\/([^/]+)(?:\/(complete|respond|handling))?$/);
      if (r) {
        const ref = decodeURIComponent(r[1]).trim().toUpperCase();
        if (!validRef(ref)) return fail(404, 'No report was found with this reference.');
        if (!r[2] && m === 'GET') return await trackReport(env, ref);
        if (r[2] === 'complete' && m === 'POST') return await completeReport(env, request, ref);
        if (r[2] === 'respond' && m === 'POST') return await respondToFeedback(env, request, ref);
        if (r[2] === 'handling' && m === 'PUT') return await saveHandling(env, request, ref);
      }

      if (path === '/api/admin/login' && m === 'POST') return await adminLogin(env, request);
      if (path.startsWith('/api/admin/')) {
        const admin = await readToken(env, request);
        if (!admin) return fail(401, 'Please sign in again.');
        if (path === '/api/admin/settings' && m === 'GET') return json(await adminState(env));
        if (path === '/api/admin/settings' && m === 'PUT') return await adminSave(env, request, admin);
        if (path === '/api/admin/reports' && m === 'GET') return await adminReports(env);
        r = path.match(/^\/api\/admin\/reports\/([^/]+)$/);
        if (r && m === 'GET') return await adminReport(env, decodeURIComponent(r[1]));
        if (r && m === 'PATCH') return await adminUpdateReport(env, request, decodeURIComponent(r[1]), admin);
        r = path.match(/^\/api\/admin\/files\/([^/]+)$/);
        if (r && m === 'GET') return await adminFile(env, decodeURIComponent(r[1]));
      }
      return fail(404, 'Not found.');
    } catch (e) {
      console.error(e);
      return fail(500, 'Something went wrong on the server. Please try again.');
    }
  }
};
