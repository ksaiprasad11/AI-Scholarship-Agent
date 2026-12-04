/**
 * Demo Scholarship Portal
 *
 * A minimal Node.js HTTP server (no dependencies) that simulates a scholarship
 * application portal in two states:
 *
 *   VERSION 1 — Button text: "Apply Now"
 *   VERSION 2 — Button text: "Start Application"  (simulates a website change)
 *
 * The agent learns the workflow from Version 1.  When you switch to Version 2,
 * the learned selector fails and the recovery system kicks in.
 *
 * Usage:
 *   node server.js              # starts in Version 1
 *   node server.js --v2         # starts in Version 2
 *   PORTAL_VERSION=2 node server.js
 *
 * Endpoints:
 *   GET  /           → main application page (HTML)
 *   POST /apply      → simulates form submission (JSON response)
 *   GET  /version    → returns current version as JSON
 *   POST /version    → switch version at runtime { "version": 1 | 2 }
 *   GET  /status     → returns portal health
 *   GET  /form-data  → returns the current form field list (JSON)
 *   POST /reset      → resets submission state
 */

const http = require("http");
const url = require("url");

// ── State ─────────────────────────────────────────────────────────────────────
let portalVersion =
  process.argv.includes("--v2") || process.env.PORTAL_VERSION === "2" ? 2 : 1;

let submissionLog = [];

// ── HTML templates ─────────────────────────────────────────────────────────────

function page(version) {
  const buttonText = version === 1 ? "Apply Now" : "Start Application";
  const buttonId = version === 1 ? "apply-now-btn" : "start-application-btn";
  const versionLabel = `Version ${version}`;

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>TechFuture Merit Scholarship — ${versionLabel}</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
           background: #f8fafc; color: #1e293b; padding: 2rem; }
    .container { max-width: 720px; margin: 0 auto; }
    .header { background: #1d4ed8; color: white; padding: 1.5rem 2rem;
              border-radius: 12px; margin-bottom: 2rem; }
    .header h1 { font-size: 1.5rem; }
    .header p { opacity: 0.85; font-size: 0.9rem; margin-top: 0.4rem; }
    .version-badge { display: inline-block; background: rgba(255,255,255,0.2);
                     padding: 0.2rem 0.6rem; border-radius: 999px;
                     font-size: 0.75rem; margin-top: 0.5rem; }
    .card { background: white; border: 1px solid #e2e8f0; border-radius: 12px;
            padding: 1.5rem; margin-bottom: 1.5rem; }
    .card h2 { font-size: 1.1rem; margin-bottom: 1rem; color: #1e293b; }
    .field { margin-bottom: 1rem; }
    .field label { display: block; font-size: 0.85rem; font-weight: 500;
                   color: #475569; margin-bottom: 0.4rem; }
    .field input, .field select, .field textarea {
      width: 100%; padding: 0.6rem 0.75rem; border: 1px solid #cbd5e1;
      border-radius: 8px; font-size: 0.95rem; }
    .field textarea { height: 80px; resize: vertical; }
    .row { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }
    .apply-btn { display: block; width: 100%; padding: 1rem;
                 background: #1d4ed8; color: white; border: none;
                 border-radius: 10px; font-size: 1.1rem; font-weight: 600;
                 cursor: pointer; margin-top: 1rem; transition: background 0.2s; }
    .apply-btn:hover { background: #1e40af; }
    .success { display: none; background: #dcfce7; border: 1px solid #86efac;
               border-radius: 10px; padding: 1.5rem; text-align: center;
               color: #15803d; }
    .success h3 { font-size: 1.2rem; margin-bottom: 0.5rem; }
    .note { font-size: 0.8rem; color: #94a3b8; text-align: center; margin-top: 1rem; }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>TechFuture Merit Scholarship</h1>
      <p>For undergraduate engineering students demonstrating academic excellence.</p>
      <span class="version-badge">${versionLabel}</span>
    </div>

    <div class="card" id="form-card">
      <h2>Application Form</h2>
      <form id="application-form" action="/apply" method="POST">
        <div class="row">
          <div class="field">
            <label for="full_name">Full Name *</label>
            <input type="text" id="full_name" name="full_name"
                   placeholder="Your full name" required />
          </div>
          <div class="field">
            <label for="dob">Date of Birth</label>
            <input type="date" id="dob" name="dob" />
          </div>
        </div>

        <div class="row">
          <div class="field">
            <label for="email">Email Address *</label>
            <input type="email" id="email" name="email"
                   placeholder="you@example.com" required />
          </div>
          <div class="field">
            <label for="phone">Mobile Number</label>
            <input type="tel" id="phone" name="phone"
                   placeholder="9876543210" />
          </div>
        </div>

        <div class="row">
          <div class="field">
            <label for="college">College / Institution *</label>
            <input type="text" id="college" name="college"
                   placeholder="College name" required />
          </div>
          <div class="field">
            <label for="branch">Branch / Specialisation</label>
            <input type="text" id="branch" name="branch"
                   placeholder="e.g. Computer Science" />
          </div>
        </div>

        <div class="row">
          <div class="field">
            <label for="percentage">Latest Percentage / CGPA</label>
            <input type="text" id="percentage" name="percentage"
                   placeholder="e.g. 82.5% or 8.2 CGPA" />
          </div>
          <div class="field">
            <label for="income">Annual Family Income (₹)</label>
            <input type="number" id="income" name="income"
                   placeholder="e.g. 350000" />
          </div>
        </div>

        <div class="field">
          <label for="statement">Personal Statement</label>
          <textarea id="statement" name="statement"
                    placeholder="Why do you deserve this scholarship?"></textarea>
        </div>

        <!-- The button ID and text change between versions -->
        <button type="button" id="${buttonId}" class="apply-btn"
                onclick="submitForm()">${buttonText}</button>
      </form>
    </div>

    <div class="success" id="success-card">
      <h3>✓ Application Submitted Successfully</h3>
      <p>Your application has been received. Reference: <strong id="ref-id"></strong></p>
    </div>

    <p class="note">
      Demo portal — AI Scholarship Agent hackathon MVP •
      Portal ${versionLabel}
    </p>
  </div>

  <script>
    function submitForm() {
      const form = document.getElementById("application-form");
      const data = {};
      new FormData(form).forEach((v, k) => data[k] = v);

      fetch("/apply", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data)
      })
      .then(r => r.json())
      .then(res => {
        if (res.success) {
          document.getElementById("form-card").style.display = "none";
          document.getElementById("success-card").style.display = "block";
          document.getElementById("ref-id").textContent = res.reference_id;
        }
      })
      .catch(err => alert("Submission error: " + err.message));
    }
  </script>
</body>
</html>`;
}

// ── HTTP server ────────────────────────────────────────────────────────────────

const PORT = parseInt(process.env.PORTAL_PORT || "3001", 10);

function readBody(req) {
  return new Promise((resolve) => {
    let body = "";
    req.on("data", (chunk) => (body += chunk));
    req.on("end", () => {
      try {
        resolve(JSON.parse(body));
      } catch {
        resolve({});
      }
    });
  });
}

const server = http.createServer(async (req, res) => {
  const { pathname } = url.parse(req.url || "/");
  const method = req.method || "GET";

  // CORS — allow the Next.js frontend and the backend to call this
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");

  if (method === "OPTIONS") {
    res.writeHead(204);
    res.end();
    return;
  }

  // ── GET / → main application page ────────────────────────────────────────
  if (pathname === "/" && method === "GET") {
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    res.end(page(portalVersion));
    return;
  }

  // ── GET /version ──────────────────────────────────────────────────────────
  if (pathname === "/version" && method === "GET") {
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(
      JSON.stringify({
        version: portalVersion,
        apply_button_text: portalVersion === 1 ? "Apply Now" : "Start Application",
        apply_button_id: portalVersion === 1 ? "apply-now-btn" : "start-application-btn",
      })
    );
    return;
  }

  // ── POST /version → switch version ────────────────────────────────────────
  if (pathname === "/version" && method === "POST") {
    const body = await readBody(req);
    const v = parseInt(body.version, 10);
    if (v === 1 || v === 2) {
      portalVersion = v;
      console.log(`[demo-portal] Switched to Version ${portalVersion}`);
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(
        JSON.stringify({
          success: true,
          version: portalVersion,
          apply_button_text: portalVersion === 1 ? "Apply Now" : "Start Application",
        })
      );
    } else {
      res.writeHead(400, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ error: "version must be 1 or 2" }));
    }
    return;
  }

  // ── POST /apply → process application ─────────────────────────────────────
  if (pathname === "/apply" && method === "POST") {
    const body = await readBody(req);
    const ref = "REF-" + Date.now().toString(36).toUpperCase();

    const submission = {
      reference_id: ref,
      submitted_at: new Date().toISOString(),
      portal_version: portalVersion,
      data: body,
    };
    submissionLog.push(submission);

    console.log(`[demo-portal] Application received (${ref}) via v${portalVersion}`);

    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(
      JSON.stringify({
        success: true,
        reference_id: ref,
        message: "Application received. Reference: " + ref,
        submitted_at: submission.submitted_at,
      })
    );
    return;
  }

  // ── GET /form-data → field list ───────────────────────────────────────────
  if (pathname === "/form-data" && method === "GET") {
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(
      JSON.stringify({
        version: portalVersion,
        fields: [
          { id: "full_name",  label: "Full Name",     type: "text",     required: true },
          { id: "dob",        label: "Date of Birth",  type: "date",     required: false },
          { id: "email",      label: "Email Address",  type: "email",    required: true },
          { id: "phone",      label: "Mobile Number",  type: "tel",      required: false },
          { id: "college",    label: "College",        type: "text",     required: true },
          { id: "branch",     label: "Branch",         type: "text",     required: false },
          { id: "percentage", label: "Percentage/CGPA",type: "text",     required: false },
          { id: "income",     label: "Annual Income",  type: "number",   required: false },
          { id: "statement",  label: "Personal Statement", type: "textarea", required: false },
        ],
        submit_button: {
          id: portalVersion === 1 ? "apply-now-btn" : "start-application-btn",
          text: portalVersion === 1 ? "Apply Now" : "Start Application",
          selector: portalVersion === 1 ? "#apply-now-btn" : "#start-application-btn",
        },
      })
    );
    return;
  }

  // ── GET /submissions → view log ────────────────────────────────────────────
  if (pathname === "/submissions" && method === "GET") {
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ count: submissionLog.length, submissions: submissionLog }));
    return;
  }

  // ── POST /reset → clear log ────────────────────────────────────────────────
  if (pathname === "/reset" && method === "POST") {
    submissionLog = [];
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ success: true, message: "Submission log cleared" }));
    return;
  }

  // ── GET /status ────────────────────────────────────────────────────────────
  if (pathname === "/status" && method === "GET") {
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(
      JSON.stringify({
        status: "ok",
        service: "demo-scholarship-portal",
        portal_version: portalVersion,
        submissions_count: submissionLog.length,
        url: `http://localhost:${PORT}`,
      })
    );
    return;
  }

  // ── 404 ───────────────────────────────────────────────────────────────────
  res.writeHead(404, { "Content-Type": "application/json" });
  res.end(JSON.stringify({ error: "Not found", path: pathname }));
});

server.listen(PORT, "127.0.0.1", () => {
  console.log(`\n  Demo Portal running at http://localhost:${PORT}`);
  console.log(`  Version: ${portalVersion} — Button: "${portalVersion === 1 ? "Apply Now" : "Start Application"}"`);
  console.log(`\n  Switch version:  POST http://localhost:${PORT}/version  { "version": 2 }`);
  console.log(`  View page:       http://localhost:${PORT}/`);
  console.log(`  Form fields:     GET  http://localhost:${PORT}/form-data`);
  console.log(`  Submissions:     GET  http://localhost:${PORT}/submissions\n`);
});

module.exports = { server, getVersion: () => portalVersion };
