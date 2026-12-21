#!/usr/bin/env python3
"""Builds public/index.html from Niraj's prototype index.html.

The prototype's screens, styles and wording are kept. This script only changes the places
where the page has to talk to the server (save, email, files, tracking, administrator).
Each change is an exact text replacement and the script stops if the prototype text it
expects is not there, so a newer prototype file fails loudly instead of silently.

Usage: python3 tools/build_frontend.py <prototype index.html> public/index.html
"""
import re
import sys

src, dst = sys.argv[1], sys.argv[2]
html = open(src, encoding='utf-8').read()


def rep(old, new, count=1):
    global html
    found = html.count(old)
    if found != count:
        raise SystemExit('Expected %d occurrence(s), found %d, of: %s' % (count, found, old[:90]))
    html = html.replace(old, new)


def rep_re(pattern, new, count=1):
    global html
    html, n = re.subn(pattern, new, html)
    if n != count:
        raise SystemExit('Expected %d regex match(es), found %d, of: %s' % (count, n, pattern[:90]))


# ------------------------------------------------------------------ page head
rep('<title>Speaking Up TEST version</title>',
    '<title>Speaking Up</title>\n'
    '<script>try { if (!sessionStorage.getItem("su_signed_in")) location.replace("login.html"); } catch (e) {}</script>')
rep('<noscript>This test app needs JavaScript.</noscript>', '<noscript>Speaking Up needs JavaScript.</noscript>')

# ------------------------------------------------------------------ reporter screens
# Welcome: the sample case desk link is for testers only.
rep('''      <a href="#cases" style="min-height: 48px; display: flex; align-items: center; justify-content: center; font-weight: 600">Testers: open the sample case desk</a>''',
    '''      <sc-if value="{{ isTest }}"><a href="#cases" style="min-height: 48px; display: flex; align-items: center; justify-content: center; font-weight: 600">Testers: open the sample case desk</a></sc-if>''')

# Attach evidence: real file picker.
rep('''<div style="border: 1px dashed #5F7787; border-radius: 8px; padding: 12px; font-size: 14px; color: #435A68">Attachments are switched off in the test version.</div></div>''',
    '''<label style="border: 1px dashed #5F7787; border-radius: 8px; padding: 12px; font-size: 14px; color: #0B5C7A; font-weight: 600; cursor: pointer; text-align: center; background: #FFFFFF; position: relative">Add files<input type="file" multiple="multiple" accept="{{ fileAccept }}" onChange="{{ addFiles }}" style="position: absolute; width: 1px; height: 1px; opacity: 0; overflow: hidden"></label>
        <div style="font-size: 13px; color: #435A68">{{ fileHint }}</div>
        <sc-for list="{{ files }}" as="x"><div style="display: flex; align-items: center; justify-content: space-between; gap: 8px; background: #FFFFFF; border: 1px solid #CBD8E0; border-radius: 8px; padding: 8px 10px; font-size: 14px"><span style="min-width: 0; overflow-wrap: anywhere">{{ x.name }} <span style="color: #435A68">({{ x.size }})</span></span><button type="button" onClick="{{ x.remove }}" style="flex-shrink: 0; min-height: 36px; padding: 0 10px; background: transparent; color: #B3261E; border: 1px solid #B3261E; border-radius: 8px; font: inherit; font-size: 13px">Remove</button></div></sc-for>
        <sc-if value="{{ hasFileErr }}"><div role="alert" style="font-size: 13px; color: #B3261E">{{ fileErr }}</div></sc-if></div>''')

# Submit: show a server error under the button.
rep('''font: inherit; font-weight: 600">{{ submitLabel }}</button>''',
    '''font: inherit; font-weight: 600">{{ submitLabel }}</button>
      <sc-if value="{{ hasSubmitErr }}"><div role="alert" style="background: #FDECEA; border: 1px solid #B3261E; border-radius: 10px; padding: 12px; color: #7A150F">Your report was not sent. {{ submitErr }}</div></sc-if>''')

# EthicsPoint warning is for testers only.
rep('''      <div role="alert" style="background: #FDECEA; border: 2px solid #B3261E; border-radius: 10px; padding: 12px; color: #7A150F"><strong>Testers: stop here.</strong> This QR code and button open the <strong>live</strong> EthicsPoint system. Do not file a test report.</div>''',
    '''      <sc-if value="{{ isTest }}"><div role="alert" style="background: #FDECEA; border: 2px solid #B3261E; border-radius: 10px; padding: 12px; color: #7A150F"><strong>Testers: stop here.</strong> This QR code and button open the <strong>live</strong> EthicsPoint system. Do not file a test report.</div></sc-if>''')

# Sent screen: say what really happened, and show the real reference.
rep('''      <div style="background: #FDECEA; border: 1px solid #B3261E; border-radius: 10px; padding: 12px; color: #7A150F"><strong>Test only:</strong> nothing was sent to anyone.</div>
      <p style="margin: 0">{{ end.text }}</p>''',
    '''      <sc-if value="{{ hasSentNote }}"><div role="status" style="background: {{ sentBg }}; border: 1px solid {{ sentBd }}; border-radius: 10px; padding: 12px; color: {{ sentFg }}">{{ sentNote }}</div></sc-if>
      <p style="margin: 0">{{ end.text }}</p>''')
rep('''          <div style="font-size: 24px; font-weight: 700">SU-SAMPLE-001</div>''',
    '''          <div style="font-size: 24px; font-weight: 700; overflow-wrap: anywhere">{{ ref }}</div>''')
rep('''      <div style="background: #FDECEA; border: 1px solid #B3261E; border-radius: 10px; padding: 12px; color: #7A150F"><strong>Test only:</strong> generated on this screen. Nothing is stored or sent.</div>
      <div style="font-size: 14px; color: #435A68">{{ rptConf }} Reference SU-SAMPLE-001.</div>''',
    '''      <div style="font-size: 14px; color: #435A68">{{ rptConf }} Reference {{ ref }}.</div>''')

# Track my report: real status from the server.
rep('''placeholder="SU-SAMPLE-001" style="min-height: 48px; border: 1px solid #5F7787; border-radius: 8px; padding: 0 10px; font: inherit; font-weight: 400">
      </label>
      <div style="background: #FFFFFF; border: 1px solid #CBD8E0; border-radius: 12px; padding: 16px; display: flex; flex-direction: column; gap: 8px">
        <span style="font-size: 13px; color: #435A68">Sample status</span>
        <div>Received: done</div>
        <div>Acknowledged: done</div>
        <div>Investigation: report generated</div>
        <div><strong>Feedback to you: ready</strong></div>
        <div style="background: #F3F6F8; border-radius: 8px; padding: 12px">[Feedback from the case owner appears here]</div>
      </div>''',
    '''placeholder="SU-2026-XXXXXXXX" autocomplete="off" autocapitalize="characters" style="min-height: 48px; border: 1px solid #5F7787; border-radius: 8px; padding: 0 10px; font: inherit; font-weight: 400">
      </label>
      <button type="button" onClick="{{ loadTrack }}" style="min-height: 52px; flex-shrink: 0; background: #0B5C7A; color: #FFFFFF; border: 0; border-radius: 10px; font: inherit; font-weight: 600">{{ trackLabel }}</button>
      <sc-if value="{{ hasTrackErr }}"><div role="alert" style="background: #FDECEA; border: 1px solid #B3261E; border-radius: 10px; padding: 12px; color: #7A150F">{{ trackErr }}</div></sc-if>
      <sc-if value="{{ hasTrack }}">
      <div style="background: #FFFFFF; border: 1px solid #CBD8E0; border-radius: 12px; padding: 16px; display: flex; flex-direction: column; gap: 8px">
        <span style="font-size: 13px; color: #435A68">Status of {{ track.ref }}: {{ track.statusLabel }}</span>
        <sc-for list="{{ trackSteps }}" as="x"><div style="font-weight: {{ x.weight }}">{{ x.text }}</div></sc-for>
        <sc-if value="{{ hasFeedback }}"><div style="background: #F3F6F8; border-radius: 8px; padding: 12px; white-space: pre-wrap; overflow-wrap: anywhere">{{ track.feedback }}</div></sc-if>
      </div>
      </sc-if>''')

# ------------------------------------------------------------------ administrator screen
rep('<span style="font-size: 12px; color: #B8D3E0">BW Epic Kosan Maritime · Prototype</span>',
    '<span style="font-size: 12px; color: #B8D3E0">BW Epic Kosan Maritime</span>')
rep('''<div style="background: #FFF2CC; border: 1px solid #A87F1A; border-radius: 8px; padding: 10px 12px; font-size: 14px">Test login only. User name <strong>admin</strong>, password <strong>test-admin</strong>. The live system uses company single sign-on with the Speaking Up administrator role and a second factor.</div>''',
    '''<div style="background: #FFF2CC; border: 1px solid #A87F1A; border-radius: 8px; padding: 10px 12px; font-size: 14px">Sign in with the administrator account set on the server. Company single sign-on with a second factor replaces this once it is available.</div>''')
rep('User name or password not correct.</div>', '{{ loginMsg }}</div>')
rep('<strong>Change log (this session)</strong>', '<strong>Change log</strong>')
rep('''          Test version: changes last only until the page is reloaded and no email is sent. In the live system every change is logged with the administrator's name, and the log cannot be edited. Addresses on this page are made up.''',
    '''          {{ sideNote }}''')

# "DPA is away" switch inside Email settings.
rep('''<div style="font-size: 14px; background: #E3EEF8; border-radius: 8px; padding: 10px 12px"><strong>Attachment (fixed):</strong>''',
    '''<label style="display: flex; gap: 10px; align-items: flex-start; font-weight: 600"><input type="checkbox" checked="{{ away }}" onChange="{{ toggleAway }}" style="width: 22px; height: 22px; flex-shrink: 0; margin: 0"><span>The DPA is away: send new DPA reports to the ADPA</span></label>
          <div style="font-size: 14px; background: #E3EEF8; border-radius: 8px; padding: 10px 12px"><strong>Attachment (fixed):</strong>''')

# Reports received: a real list, placed under the Save button in the left column.
CARD = 'background: #FFFFFF; border: 1px solid #CBD8E0; border-radius: 12px; padding: 20px; display: flex; flex-direction: column; gap: 14px'
BTN2 = 'min-height: 44px; padding: 0 14px; background: transparent; color: #0B5C7A; border: 1px solid #0B5C7A; border-radius: 8px; font: inherit'
rep('''            <div role="status" style="font-weight: 600; color: {{ msgFg }}">{{ msg }}</div>
          </sc-if>
        </div>
      </div>
''',
    '''            <div role="status" style="font-weight: 600; color: {{ msgFg }}">{{ msg }}</div>
          </sc-if>
        </div>

        <div style="''' + CARD + '''">
          <div style="display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px">
            <h2 style="margin: 0; font-size: 18px">Reports received</h2>
            <button type="button" onClick="{{ refresh }}" style="''' + BTN2 + '''">Refresh</button>
          </div>
          <div style="font-size: 14px; color: #435A68">Every submitted report is saved here. Open one to read it, download its files, set its status and write the feedback the reporter sees in Track my report.</div>
          <sc-if value="{{ noReports }}"><div style="font-size: 14px; color: #435A68">No reports yet.</div></sc-if>
          <sc-for list="{{ reports }}" as="c">
            <div style="border: 2px solid {{ c.bd }}; border-radius: 10px; padding: 14px; display: flex; flex-direction: column; gap: 8px; background: #FFFFFF">
              <div style="display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; align-items: center">
                <strong style="overflow-wrap: anywhere">{{ c.ref }}</strong>
                <span style="font-size: 13px; font-weight: 600; color: #0B5C7A">{{ c.statusLabel }}</span>
              </div>
              <div style="font-size: 14px; color: #435A68">{{ c.line1 }}</div>
              <div style="font-size: 14px; color: {{ c.mailFg }}">{{ c.line2 }}</div>
              <div><button type="button" onClick="{{ c.toggle }}" style="''' + BTN2 + '''">{{ c.openLabel }}</button></div>
              <sc-if value="{{ c.isOpen }}">
                <sc-if value="{{ c.loading }}"><div style="font-size: 14px; color: #435A68">Loading...</div></sc-if>
                <sc-for list="{{ c.sections }}" as="sec">
                  <div style="border-top: 1px solid #E1E8ED; padding-top: 8px; display: flex; flex-direction: column; gap: 4px">
                    <strong style="font-size: 14px">{{ sec.title }}</strong>
                    <sc-for list="{{ sec.rows }}" as="r"><div style="font-size: 14px; overflow-wrap: anywhere; white-space: pre-wrap"><span style="color: #435A68">{{ r.label }}: </span>{{ r.text }}</div></sc-for>
                  </div>
                </sc-for>
                <sc-if value="{{ c.hasFiles }}">
                  <div style="border-top: 1px solid #E1E8ED; padding-top: 8px; display: flex; flex-direction: column; gap: 6px">
                    <strong style="font-size: 14px">Files</strong>
                    <sc-for list="{{ c.files }}" as="x"><div style="display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; font-size: 14px"><span style="overflow-wrap: anywhere">{{ x.label }}</span><button type="button" onClick="{{ x.download }}" style="''' + BTN2 + '''; min-height: 36px; font-size: 13px">Download</button></div></sc-for>
                  </div>
                </sc-if>
                <sc-if value="{{ c.hasDetail }}">
                  <div style="border-top: 1px solid #E1E8ED; padding-top: 8px; display: flex; flex-direction: column; gap: 8px">
                    <strong style="font-size: 14px">Status</strong>
                    <div style="display: flex; flex-wrap: wrap; gap: 8px">
                      <sc-for list="{{ c.statusOpts }}" as="o"><button type="button" onClick="{{ o.pick }}" aria-pressed="{{ o.on }}" style="min-height: 40px; padding: 0 12px; background: {{ o.bg }}; color: {{ o.fg }}; border: 2px solid #0B5C7A; border-radius: 8px; font: inherit; font-size: 14px; font-weight: 600">{{ o.label }}</button></sc-for>
                    </div>
                    <label style="display: flex; flex-direction: column; gap: 6px; font-weight: 600; font-size: 14px">Feedback to the reporter (shown once the status is Feedback ready)
                      <textarea value="{{ c.feedback }}" onChange="{{ c.setFeedback }}" rows="4" style="border: 1px solid #5F7787; border-radius: 8px; padding: 10px; font: inherit; font-weight: 400"></textarea>
                    </label>
                    <sc-if value="{{ c.hasReply }}"><div style="background: #FFF2CC; border: 1px solid #A87F1A; border-radius: 8px; padding: 10px 12px; font-size: 14px; white-space: pre-wrap; overflow-wrap: anywhere">{{ c.reply }}</div></sc-if>
                    <div style="display: flex; flex-wrap: wrap; gap: 12px; align-items: center">
                      <button type="button" onClick="{{ c.save }}" style="min-height: 44px; padding: 0 18px; background: #0B5C7A; color: #FFFFFF; border: 0; border-radius: 10px; font: inherit; font-weight: 600">Save status and feedback</button>
                      <sc-if value="{{ c.msg }}"><div role="status" style="font-weight: 600; color: {{ c.msgFg }}">{{ c.msg }}</div></sc-if>
                    </div>
                  </div>
                </sc-if>
              </sc-if>
            </div>
          </sc-for>
        </div>
      </div>
''')

# ------------------------------------------------------------------ script: API helper
API = r'''<script>
// Speaking Up: calls to the back-end service (/api/*).
window.SU_CFG = { env: 'test', maxFiles: 5, maxFileMb: 10, allowedExt: ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'jpg', 'jpeg', 'png', 'txt'], adminReady: false };
window.SU_API = (function () {
  const OFFLINE = 'The server could not be reached. Check your connection and try again.';
  const read = async (res) => { let b = null; try { b = await res.json(); } catch (e) {} if (!res.ok) throw new Error((b && b.error) || OFFLINE); return b; };
  const send = (url, opts) => fetch(url, opts).then(read, () => { throw new Error(OFFLINE); });
  const call = (method, url, body, token) => send(url, { method, headers: Object.assign(body ? { 'content-type': 'application/json' } : {}, token ? { authorization: 'Bearer ' + token } : {}), body: body ? JSON.stringify(body) : undefined });
  return {
    config: () => call('GET', '/api/config'),
    // Step 1 saves the report and returns its reference. Step 2 uploads the PDF (which carries
    // the reference) and the evidence files; the server then emails the branch recipient.
    submit: async (payload, makePdf, files) => {
      const made = await call('POST', '/api/reports', payload);
      const fd = new FormData();
      fd.append('pdf', new Blob([makePdf(made.ref)], { type: 'application/pdf' }), made.ref + '_full_report.pdf');
      files.forEach((f) => fd.append('evidence', f, f.name));
      let done;
      try { done = await send('/api/reports/' + made.ref + '/complete', { method: 'POST', headers: { 'x-upload-token': made.uploadToken }, body: fd }); }
      catch (e) { done = { emailStatus: 'failed', evidenceSaved: 0, rejected: [], uploadFailed: files.length > 0 }; }
      return Object.assign({ ref: made.ref, evidenceSent: files.length }, done);
    },
    track: (ref) => call('GET', '/api/reports/' + encodeURIComponent(ref)),
    respond: (ref, satisfied, unresolved) => call('POST', '/api/reports/' + encodeURIComponent(ref) + '/respond', { satisfied, unresolved }),
    handling: (ref, handling, closed) => call('PUT', '/api/reports/' + encodeURIComponent(ref) + '/handling', { handling, closed }).catch(() => null),
    admin: (method, path, body, token) => call(method, '/api/admin/' + path, body, token),
    download: async (id, name, token) => {
      const res = await fetch('/api/admin/files/' + encodeURIComponent(id), { headers: { authorization: 'Bearer ' + token } });
      if (!res.ok) throw new Error('The file could not be downloaded.');
      const a = document.createElement('a'); a.href = URL.createObjectURL(await res.blob()); a.download = name; document.body.appendChild(a); a.click(); a.remove();
    }
  };
})();
// "Email me a copy (PDF)": the address is sent once with the PDF and is not stored.
window.SU_SEND_COPY = (bytes, addr, ref) => {
  const fd = new FormData();
  fd.append('email', addr); fd.append('ref', ref);
  fd.append('pdf', new Blob([bytes], { type: 'application/pdf' }), ref + '_report.pdf');
  return fetch('/api/email-copy', { method: 'POST', body: fd }).then((res) => { if (!res.ok) throw new Error('not sent'); });
};
</script>
<script>
const P = window.preact, h = P.h;'''
rep('<script>\nconst P = window.preact, h = P.h;', API)

# ------------------------------------------------------------------ script: reporter logic
rep("const REF = 'SU-SAMPLE-001';", "const REF = s.ref || 'SU-PENDING';")
rep("const pdfBytes = () => makePdf('Speaking Up complaint report', (onboard ? 'Not confidential.' : 'Confidential.') + ' Reference ' + REF + '.', 'Reporter: ' + (reveal ? f.name : 'not disclosed (' + (anonymous ? 'anonymous' : 'confidential') + ')'), rpt, REF);",
    "const pdfFor = (R) => makePdf('Speaking Up complaint report', (onboard ? 'Not confidential.' : 'Confidential.') + ' Reference ' + R + '.', 'Reporter: ' + (reveal ? f.name : 'not disclosed (' + (anonymous ? 'anonymous' : 'confidential') + ')'), rpt, R);\n"
    "    const pdfBytes = () => pdfFor(REF);")
# Email me a copy no longer downloads the file as a side effect; Download PDF does that.
rep("      const bytes = savePdf();\n      if (typeof window !== 'undefined' && typeof window.SU_SEND_COPY === 'function') {",
    "      const bytes = pdfBytes();\n      this.setState({ copyMsg: 'Sending...', copyBad: false });\n      if (typeof window !== 'undefined' && typeof window.SU_SEND_COPY === 'function') {")
rep("'The email could not be sent. Your PDF was downloaded instead.'", "'The email could not be sent. Use Download PDF instead.'")

LOGIC = r'''
    // ---- Speaking Up back-end: submit, files, tracking ----
    const CFG = window.SU_CFG;
    const branchKey = onboard ? ({ hod: 'onbCE', master: 'onbM', company: 'onbCo' }[first] || 'onbCo') : route === 'record' ? 'record' : route === 'td' ? 'td' : 'dpa';
    const doSubmit = () => {
      if (cannotSubmit || s.busy) return;
      this.setState({ busy: true, submitErr: '' });
      const data = { who, cat, subs, route, anon, discussed: s.discussed || null, hasRep: s.hasRep || null, why: s.why || null, f: Object.assign({}, f), acc, picks, ticks };
      delete data.f.ref; delete data.f.more;
      const meta = { branch: branchKey, who: shore ? 'Shore employee' : 'Seafarer', category: { A: 'A. MLC related', B: 'B. Major violation', C: 'C. Other complaint' }[cat] || '', subcategories: subs, urgency: f.urgency, vessel: f.vessel, anonymous };
      window.SU_API.submit({ data, report: rpt, meta }, (R) => pdfFor(R), s.files || []).then(
        (r) => this.setState({ busy: false, ref: r.ref, sentInfo: r, files: [], fileErr: '', step: 'sent', hist: this.state.hist.concat(step), sheet: null }),
        (e) => this.setState({ busy: false, submitErr: (e && e.message) || 'Please try again.' }));
    };
    const fileSize = (n) => (n >= 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB');
    const fileList = (s.files || []).map((x, i) => ({ name: x.name, size: fileSize(x.size), remove: () => this.setState({ files: (this.state.files || []).filter((y, n) => n !== i), fileErr: '' }) }));
    const addFiles = (e) => {
      const cur = (this.state.files || []).slice(); const errs = [];
      Array.prototype.forEach.call(e.target.files || [], (x) => {
        const ext = (x.name.split('.').pop() || '').toLowerCase();
        if (CFG.allowedExt.indexOf(ext) < 0) errs.push(x.name + ': this file type is not allowed');
        else if (x.size > CFG.maxFileMb * 1048576) errs.push(x.name + ': larger than ' + CFG.maxFileMb + ' MB');
        else if (cur.length >= CFG.maxFiles) errs.push(x.name + ': only ' + CFG.maxFiles + ' files can be attached');
        else cur.push(x);
      });
      e.target.value = '';
      this.setState({ files: cur, fileErr: errs.join('. ') });
    };
    const si = s.sentInfo || null;
    const mailed = si && si.emailStatus === 'sent';
    const sentNote = !si ? '' : (mailed ? 'Your report has been saved and emailed to the recipient.' : 'Your report has been saved. The notification email has not been sent yet; the report is held in the system for the administrator.')
      + (si.evidenceSaved ? ' Evidence files saved: ' + si.evidenceSaved + '.' : '')
      + (si.uploadFailed ? ' Your evidence files could not be uploaded.' : '')
      + (si.rejected && si.rejected.length ? ' Not saved: ' + si.rejected.join(', ') + '.' : '');
    const sentWarn = si && (!mailed || si.uploadFailed || (si.rejected && si.rejected.length));
    const tr = s.track || null;
    const loadTrack = () => {
      const r = (f.ref || '').trim().toUpperCase();
      if (!r) { this.setState({ track: null, trackErr: 'Enter your reference.' }); return; }
      this.setState({ trackBusy: true, trackErr: '' });
      window.SU_API.track(r).then(
        (t) => this.setState({ track: t, trackBusy: false, fb: null }),
        (e) => this.setState({ track: null, trackBusy: false, trackErr: (e && e.message) || 'Please try again.' }));
    };
    const answer = (ok) => () => {
      if (!tr) return;
      window.SU_API.respond(tr.ref, ok, ok ? '' : f.more).then(
        () => this.setState({ fb: ok ? 'ok' : 'sent', f: Object.assign({}, this.state.f, { more: '' }) }),
        (e) => this.setState({ trackErr: (e && e.message) || 'Please try again.' }));
    };
'''
rep("\n    // ---- onboard handling (Appendix D01 / D12.1) ----", LOGIC + "\n    // ---- onboard handling (Appendix D01 / D12.1) ----")

# Onboard handler: keep the handling record on the server as the complaint moves.
rep("    const advance = () => {\n",
    "    const advance = () => {\n"
    "      if (s.ref) window.SU_API.handling(s.ref, { stage: stageKey, path, stages: (this.state.handling || hs).d }, d.resolved === 'Yes');\n")

rep("who: 'seafarer', sheet: null, cat: '', openCat: '', subs: [], anon: null, discussed: null, route: null, fb: null, why: null, ticks: {}, hasRep: null, handling: null });",
    "who: 'seafarer', sheet: null, cat: '', openCat: '', subs: [], anon: null, discussed: null, route: null, fb: null, why: null, ticks: {}, hasRep: null, handling: null, ref: null, sentInfo: null, files: [], fileErr: '', busy: false, submitErr: '', track: null, trackErr: '' });")

rep("      missing: need.join(', '), cannotSubmit, submit: go('sent'),",
    "      missing: need.join(', '), cannotSubmit: cannotSubmit || !!s.busy, submit: doSubmit, submitErr: s.submitErr || '', hasSubmitErr: !!s.submitErr,\n"
    "      isTest: CFG.env !== 'live', ref: REF,\n"
    "      files: fileList, addFiles, fileErr: s.fileErr || '', hasFileErr: !!s.fileErr, fileAccept: CFG.allowedExt.map((x) => '.' + x).join(','),\n"
    "      fileHint: 'Optional. Up to ' + CFG.maxFiles + ' files, ' + CFG.maxFileMb + ' MB each: PDF, Word, Excel, images or text.',\n"
    "      hasSentNote: !!si && step === 'sent', sentNote, sentBg: sentWarn ? '#FFF2CC' : '#E6F4EA', sentBd: sentWarn ? '#A87F1A' : '#1B6B3A', sentFg: sentWarn ? '#5C4200' : '#14532D',\n"
    "      loadTrack, trackLabel: s.trackBusy ? 'Checking...' : 'Check status', trackErr: s.trackErr || '', hasTrackErr: !!s.trackErr, hasTrack: !!tr, track: tr || {},\n"
    "      trackSteps: tr ? tr.steps.map((x, i) => ({ text: x.label + ': ' + x.state, weight: i === tr.steps.length - 1 && x.state !== 'pending' ? 700 : 400 })) : [], hasFeedback: !!(tr && tr.feedback),")
rep("      submitBg: cannotSubmit ? '#6B7F8C' : '#0B5C7A',", "      submitBg: cannotSubmit || s.busy ? '#6B7F8C' : '#0B5C7A',")
rep("      submitLabel: onboard ? 'Submit onboard complaint'", "      submitLabel: s.busy ? 'Submitting...' : onboard ? 'Submit onboard complaint'")
rep("      fbAsk: !fb, fbIsMore: fb === 'more', fbDone: fb === 'ok' || fb === 'sent',",
    "      fbAsk: !!(tr && tr.canRespond) && !fb, fbIsMore: fb === 'more', fbDone: fb === 'ok' || fb === 'sent',")
rep("      fbOk: () => this.setState({ fb: 'ok' }), fbMore: () => this.setState({ fb: 'more' }), fbSend: () => this.setState({ fb: 'sent' }),",
    "      fbOk: answer(true), fbMore: () => this.setState({ fb: 'more' }), fbSend: answer(false),")

# ------------------------------------------------------------------ script: administrator logic
rep("state = { auth: false, user: '', pass: '', loginErr: false, draft: null, saved: null, sender: 'speakingup-noreply@example.test', subject: 'Speaking Up report {ref}', log: [], msg: '', bad: false, prev: null };",
    "state = { auth: false, token: '', user: '', pass: '', loginErr: false, loginMsg: '', draft: null, saved: null, sender: '', subject: 'Speaking Up report {ref}', away: false, mailReady: false, log: [], msg: '', bad: false, prev: null, reports: [], open: null, detail: {}, edit: {} };\n"
    "  // Loads what the server holds: settings, change log and the reports received.\n"
    "  apply(d) {\n"
    "    const s = d.settings; const br = {}; ['dpa', 'adpa', 'record', 'td', 'onbCE', 'onbM', 'onbCo'].forEach((k) => { br[k] = s[k] || ''; });\n"
    "    this.setState({ draft: br, saved: br, sender: s.sender || '', subject: s.subject || 'Speaking Up report {ref}', away: !!s.dpaAway, mailReady: !!d.emailConfigured,\n"
    "      log: d.log.map((l) => ({ text: l.at.slice(0, 16).replace('T', ' ') + ' UTC · ' + l.admin + ' · ' + l.text })) });\n"
    "  }\n"
    "  expired(e) { if (e && /sign in again/i.test(e.message || '')) { this.setState({ auth: false, token: '', loginErr: true, loginMsg: 'Your session has ended. Please sign in again.' }); return true; } return false; }\n"
    "  loadAll(token) {\n"
    "    const t = token || this.state.token;\n"
    "    window.SU_API.admin('GET', 'settings', null, t).then((d) => this.apply(d), (e) => this.expired(e));\n"
    "    window.SU_API.admin('GET', 'reports', null, t).then((d) => this.setState({ reports: d.reports }), (e) => this.expired(e));\n"
    "  }")
rep_re(r", def: '[^']*@example\.test' \}", ", def: '' }", 7)
rep("      login: (e) => { if (e && e.preventDefault) e.preventDefault(); if (st.user.trim() === 'admin' && st.pass === 'test-admin') this.setState({ auth: true, pass: '', loginErr: false }); else this.setState({ loginErr: true }); },\n"
    "      logout: () => this.setState({ auth: false, user: '', pass: '', msg: '', prev: null }),",
    "      loginMsg: st.loginMsg || 'User name or password not correct.',\n"
    "      login: (e) => {\n"
    "        if (e && e.preventDefault) e.preventDefault();\n"
    "        if (this._busy) return; this._busy = true;\n"
    "        window.SU_API.admin('POST', 'login', { user: st.user, pass: st.pass }).then(\n"
    "          (r) => { this._busy = false; this.setState({ auth: true, token: r.token, pass: '', loginErr: false, loginMsg: '' }); this.loadAll(r.token); },\n"
    "          (err) => { this._busy = false; this.setState({ loginErr: true, loginMsg: (err && err.message) || '' }); });\n"
    "      },\n"
    "      logout: () => this.setState({ auth: false, token: '', user: '', pass: '', msg: '', prev: null, reports: [], open: null, detail: {}, edit: {} }),")
rep("        if (!okMail(st.sender.trim())) {", "        if (st.sender.trim() && !okMail(st.sender.trim())) {")
rep("        const changed = BR.filter((b) => !b.fixed && (draft[b.k] || '') !== (saved[b.k] || '')).map((b) => label(b.k));\n"
    "        const stamp = new Date().toISOString().slice(0, 16).replace('T', ' ') + ' UTC';\n"
    "        const text = stamp + ' · admin · ' + (changed.length ? 'changed: ' + changed.join('; ') : 'saved, no address changes');\n"
    "        this.setState({ saved: draft, log: [{ text }].concat(st.log), msg: 'Saved.', bad: false });",
    "        window.SU_API.admin('PUT', 'settings', Object.assign({}, draft, { sender: st.sender.trim(), subject: st.subject, dpaAway: st.away }), st.token).then(\n"
    "          (d) => { this.apply(d); this.setState({ msg: 'Saved.', bad: false }); },\n"
    "          (err) => { if (!this.expired(err)) this.setState({ msg: 'Not saved. ' + ((err && err.message) || ''), bad: true }); });")

ADMIN_VALS = r'''
      away: st.away, toggleAway: () => this.setState({ away: !st.away, msg: '' }),
      sideNote: 'Every change is logged with the administrator\'s name, and the log cannot be edited. '
        + (st.mailReady ? 'Email delivery is set up: reports are emailed to the addresses on this page.' : 'Email delivery is not set up on the server yet: reports are saved and each email is logged as not sent.'),
      refresh: () => this.loadAll(),
      noReports: st.reports.length === 0,
      reports: st.reports.map((c) => {
        const isOpen = st.open === c.ref; const det = st.detail[c.ref]; const ed = st.edit[c.ref] || {};
        const status = ed.status !== undefined ? ed.status : c.status;
        const setEdit = (patch) => this.setState({ edit: Object.assign({}, this.state.edit, { [c.ref]: Object.assign({}, this.state.edit[c.ref], patch, { msg: '' }) }) });
        const mail = { sent: 'Email sent', held: 'Email held: no address for this branch', not_configured: 'Email not sent: email delivery is not set up', failed: 'Email failed', pending: 'Submission not completed' }[c.email_status] || c.email_status;
        const txt = (r) => r.value || (r.tags || []).map((t) => t.label).join(', ') || 'Not given';
        return {
          ref: c.ref, statusLabel: c.statusLabel, isOpen, bd: isOpen ? '#0B5C7A' : '#CBD8E0',
          line1: c.created_at.slice(0, 16).replace('T', ' ') + ' UTC · ' + c.branchLabel + ' · ' + (c.category || 'No category') + ' · ' + (c.who || '') + (c.anonymous ? ' · anonymous' : ''),
          line2: mail + (c.evidence ? ' · ' + c.evidence + ' evidence file' + (c.evidence > 1 ? 's' : '') : '') + (c.urgency ? ' · reply needed: ' + c.urgency : ''),
          mailFg: c.email_status === 'sent' ? '#1B6B3A' : '#8A5A00',
          openLabel: isOpen ? 'Close' : 'Open',
          toggle: () => {
            if (isOpen) { this.setState({ open: null }); return; }
            this.setState({ open: c.ref });
            window.SU_API.admin('GET', 'reports/' + encodeURIComponent(c.ref), null, st.token).then((d) => this.setState({ detail: Object.assign({}, this.state.detail, { [c.ref]: d }) }), (e) => this.expired(e));
          },
          loading: isOpen && !det, hasDetail: !!det,
          sections: det ? det.report.map((sec) => ({ title: sec.title, rows: sec.rows.filter((r) => r && r.label).map((r) => ({ label: r.label, text: txt(r) })) })) : [],
          hasFiles: !!(det && det.files.length),
          files: det ? det.files.map((x) => ({ label: (x.kind === 'pdf' ? 'Report PDF: ' : 'Evidence: ') + x.name + ' (' + Math.max(1, Math.round(x.size / 1024)) + ' KB)', download: () => window.SU_API.download(x.id, x.name, st.token).catch(() => setEdit({})) })) : [],
          statusOpts: ['received', 'acknowledged', 'investigating', 'feedback', 'closed'].concat(c.status === 'closed_nfa' ? ['closed_nfa'] : []).map((k) => ({ label: { received: 'Received', acknowledged: 'Acknowledged', investigating: 'Under investigation', feedback: 'Feedback ready', closed: 'Closed', closed_nfa: 'Closed: no further action' }[k], on: status === k, pick: () => setEdit({ status: k }), bg: status === k ? '#0B5C7A' : '#FFFFFF', fg: status === k ? '#FFFFFF' : '#0B5C7A' })),
          feedback: ed.feedback !== undefined ? ed.feedback : (det ? det.feedback : ''), setFeedback: (e) => setEdit({ feedback: e.target.value }),
          hasReply: !!(det && det.satisfaction), reply: det && det.satisfaction ? (det.satisfaction === 'yes' ? 'The reporter is satisfied and closed the incident.' : 'The reporter still has concerns: ' + (det.unresolved || '(nothing written)')) : '',
          msg: ed.msg || '', msgFg: ed.bad ? '#B3261E' : '#1B6B3A',
          save: () => {
            const body = { status }; if (ed.feedback !== undefined) body.feedback = ed.feedback;
            window.SU_API.admin('PATCH', 'reports/' + encodeURIComponent(c.ref), body, st.token).then(
              (d) => { this.setState({ detail: Object.assign({}, this.state.detail, { [c.ref]: d }), edit: Object.assign({}, this.state.edit, { [c.ref]: { msg: 'Saved.' } }) }); this.loadAll(); },
              (err) => { if (!this.expired(err)) this.setState({ edit: Object.assign({}, this.state.edit, { [c.ref]: Object.assign({}, ed, { msg: 'Not saved. ' + ((err && err.message) || ''), bad: true }) }) }); });
          }
        };
      }),'''
rep("      msg: st.msg, msgFg: st.bad ? '#B3261E' : '#1B6B3A',\n      hasPrev: !!st.prev,",
    "      msg: st.msg, msgFg: st.bad ? '#B3261E' : '#1B6B3A'," + ADMIN_VALS + "\n      hasPrev: !!st.prev,")

# ------------------------------------------------------------------ script: app shell
rep("""      h('div', { id: 'banner', role: 'note' },
        h('div', null, h('strong', null, 'TEST VERSION. '), 'Nothing is sent or stored. Use made-up names and events only.'),
        desk ? h('a', { href: '#report' }, 'Back to reporting app') : null,
        desk ? h('a', { href: adm ? '#cases' : '#admin', style: 'margin-left:16px' }, adm ? 'Case desk' : 'Administrator') : null),""",
    """      test || desk ? h('div', { id: 'banner', role: 'note' },
        test ? h('div', null, h('strong', null, 'TEST ENVIRONMENT. '), 'Reports are saved in the test database. Use made-up names and events only.') : null,
        desk && !adm ? h('div', null, 'The case desk below shows sample cases only.') : null,
        desk ? h('a', { href: '#report' }, 'Back to reporting app') : null,
        desk ? h('a', { href: adm ? '#cases' : '#admin', style: 'margin-left:16px' }, adm ? 'Case desk (sample)' : 'Administrator') : null) : null,""")
rep("const adm = location.hash === '#admin'; const desk = location.hash === '#cases' || adm;",
    "const adm = location.hash === '#admin'; const desk = location.hash === '#cases' || adm; const test = window.SU_CFG.env !== 'live';")
rep("P.render(h(App), document.getElementById('app'));",
    "// Read the server configuration first, then start the app (it still starts if the server is unreachable).\n"
    "window.SU_API.config().then((c) => { Object.assign(window.SU_CFG, c); }, () => {}).then(() => P.render(h(App), document.getElementById('app')));")

open(dst, 'w', encoding='utf-8').write(html)
print('Built', dst, len(html), 'bytes')
