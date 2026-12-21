# Speaking Up web app

Mobile-responsive web app for raising and tracking a concern under the Speaking Up Policy (A.1.14), built from the requirements document of 18 Dec 2026.

- **Front end:** Niraj's prototype `index.html`, unchanged in look and wording, connected to a server. A new login page modelled on the ITSM login page.
- **Back end:** one Cloudflare Worker (`src/worker.js`) serving `/api/*`.
- **Database:** Cloudflare D1. One `reports` table holds the whole report as JSON.
- **File storage:** Cloudflare R2, for evidence files and the report PDF.

## Run it on your computer

Needs Node.js 18 or newer. No Cloudflare account is needed for a local run; the database and file storage are emulated in the `.wrangler` folder.

```
npm install
cp .dev.vars.example .dev.vars      # then open .dev.vars and fill in the values yourself
npm run dev
```

Open http://localhost:8787. To try it on a phone on the same Wi-Fi, run `npx wrangler dev --local --ip 0.0.0.0` and open `http://<your computer's IP>:8787`.

## What is in the folder

| Path | What it is |
| --- | --- |
| `public/login.html` | Login page. All three options open the home page without signing in, until the SSO APIs exist. |
| `public/index.html` | The app. Generated from the prototype by `tools/build_frontend.py`; do not edit by hand. |
| `public/logo.png` | BW Epic Kosan logo, taken from the prototype. |
| `src/worker.js` | The back-end service: reports, files, tracking, email, administrator. |
| `tools/build_frontend.py` | Rebuilds `public/index.html` from a prototype file. |
| `wrangler.toml` | Cloudflare configuration (database, file storage, test or live). |
| `.dev.vars.example` | Names of the secrets. Copy to `.dev.vars` and fill in. |

## Pages

| Address | Page |
| --- | --- |
| `/login` | Login |
| `/` | Reporter app: start a report, track a report |
| `/#admin` | Administrator: email addresses per branch, email settings, change log, reports received |
| `/#cases` | Case desk. Still the prototype's sample cases, not real data. |

## What changed from the prototype

Screens and wording are the prototype's. Only these parts changed:

1. **Submit** saves the report in the database, uploads the PDF and evidence files, and emails the branch recipient.
2. **Reference** is a real one, such as `SU-2026-GVG7W9MG`, in place of `SU-SAMPLE-001`.
3. **Attach evidence** is switched on: up to 5 files of 10 MB each (PDF, Word, Excel, JPG, PNG, TXT). Limits are at the top of `src/worker.js`.
4. **Track my report** shows the saved status and the feedback, and records the reporter's "satisfied / still have concerns" answer.
5. **Email me a copy** sends the PDF by email and no longer downloads it; the address is not stored.
6. **Administrator** signs in against the server, settings are saved, and the change log is permanent.
7. **Administrator, new "Reports received" card:** read a report, download its files, set its status, write the feedback.
8. **Administrator, new "DPA is away" tick box:** new DPA reports go to the ADPA address.
9. **Test banner** says reports are saved. It and the tester-only links disappear when `APP_ENV = "live"`.

## Email

Reports are saved whether or not email works. Until email is set up, each email is logged as "not sent" and the Administrator page shows it against the report.

To switch email on:

1. Put an email API key in `.dev.vars` as `RESEND_API_KEY` (the built-in sender uses Resend).
2. On the Administrator page, set the sender address and an address for each branch.

To use another provider, such as Microsoft 365 through Graph, replace the body of `sendEmail()` in `src/worker.js`. Nothing else needs to change.

## Rebuilding after Niraj sends a new prototype

```
python3 tools/build_frontend.py "path/to/new/index.html" public/index.html
```

The script makes exact text replacements and stops with a message if the new file no longer contains the text it expects.

## Deploy to Cloudflare

```
npx wrangler login
npx wrangler d1 create speaking-up              # paste the printed database_id into wrangler.toml
npx wrangler r2 bucket create speaking-up-files
npx wrangler secret put ADMIN_USER
npx wrangler secret put ADMIN_PASSWORD
npx wrangler secret put SESSION_SECRET
npx wrangler secret put RESEND_API_KEY          # only when email is ready
npm run deploy
```

The tables are created automatically on the first request. Then add the company URL as a custom domain on the Worker in the Cloudflare dashboard. Set `APP_ENV = "live"` in `wrangler.toml` for production.

## Not done yet

- **Sign-in.** The login page does not authenticate anyone, so the reporter pages and their API are open to anyone who has the address. Do not put this on a public URL with real reports until SSO is in place.
- **Case desk and onboard handler screens** are still the prototype's. The onboard handler record is saved with the report, but handlers have no sign-in or inbox of their own.
- **Lists** (categories, ranks, vessels, countries) are hard-coded in the page, as agreed for version 1.
- **Abuse protection** such as rate limiting and virus scanning of uploads is not included.
- **The login photo** is loaded from the ITSM site. To remove that dependency, save it as `public/login-side.jpg` and change the `url(...)` in `public/login.html`.
