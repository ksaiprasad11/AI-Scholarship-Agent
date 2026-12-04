"""End-to-end tests for the agent orchestration layer."""
import asyncio
import sys
import time
import pathlib
import urllib.request
import urllib.error
import json as json_mod

BASE = "http://127.0.0.1:8000"
PASS = 0
FAIL = 0


def req(method, path, body=None, expect_status=None):
    url = f"{BASE}{path}"
    data = json_mod.dumps(body).encode() if body else None
    headers = {"Content-Type": "application/json"}
    r = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r) as resp:
            status = resp.status
            content = resp.read().decode()
            return status, json_mod.loads(content) if content else {}
    except urllib.error.HTTPError as e:
        content = e.read().decode()
        try:
            body_json = json_mod.loads(content)
        except Exception:
            body_json = {"raw": content}
        return e.code, body_json


def check(label, condition):
    global PASS, FAIL
    if condition:
        print(f"  PASS  {label}")
        PASS += 1
    else:
        print(f"  FAIL  {label}")
        FAIL += 1


def wait_run(run_id, max_sec=15):
    done = {"COMPLETED", "FAILED", "CANCELLED", "WAITING_FOR_APPROVAL"}
    deadline = time.time() + max_sec
    while time.time() < deadline:
        time.sleep(0.4)
        status, state = req("GET", f"/agent/runs/{run_id}")
        if status == 200 and state.get("status") in done:
            return state
    # return last state even if not terminal
    _, state = req("GET", f"/agent/runs/{run_id}")
    return state


# ── SETUP ─────────────────────────────────────────────────────────────────────
print("=== SETUP ===")
status, prof = req("POST", "/profiles", {
    "full_name": "Kavya Nair", "gender": "female", "state": "Kerala",
    "category": "obc", "education_level": "ug", "course": "B.Tech",
    "branch": "Computer Science", "current_year": 2, "total_years": 4,
    "percentage": 81.0, "cgpa": 8.1, "twelfth_percentage": 87.0,
    "annual_income": 290000, "nationality": "Indian"
})
assert status == 201, f"Profile creation failed: {prof}"
prof_id = prof["id"]
print(f"  Profile: {prof_id}")

_, scholarships = req("GET", "/scholarships")
tech = next((s for s in scholarships if "TechFuture" in s["name"]), None)
sc_schol = next((s for s in scholarships if "Post-Matric" in s["name"] and "SC" in s["name"]), None)
assert tech, "TechFuture scholarship not found"
assert sc_schol, "SC scholarship not found"
print(f"  TechFuture: {tech['id']}")
print(f"  SC:         {sc_schol['id']}")

# ── TEST 1: find_scholarships ─────────────────────────────────────────────────
print("\n=== TEST 1: find_scholarships intent ===")
status, r1 = req("POST", "/agent/run", {"profile_id": prof_id, "request": "Find scholarships I am eligible for"})
check("POST /agent/run returns 202", status == 202)
check("run_id present", "run_id" in r1)
s1 = wait_run(r1["run_id"])
check("Status COMPLETED", s1["status"] == "COMPLETED")
check("Intent find_scholarships", s1.get("plan", {}).get("intent") == "find_scholarships")
check("Has goal", bool(s1.get("plan", {}).get("goal")))
check("Steps present", len(s1.get("steps", [])) > 0)
elig_step = next((s for s in s1.get("steps", []) if s["step_name"] == "check_eligibility_all"), None)
check("check_eligibility_all ran", elig_step is not None)
if elig_step:
    detail = elig_step.get("detail", {})
    check("Found eligible scholarships", detail.get("eligible_count", 0) > 0)
    print(f"  eligible_count={detail.get('eligible_count')}")
    for e in (detail.get("eligible") or [])[:3]:
        print(f"  ELIGIBLE: {e['scholarship_name']} score={round(e['match_score']*100)}%")

# ── TEST 2: check_eligibility (TechFuture) ────────────────────────────────────
print("\n=== TEST 2: check_eligibility (TechFuture) ===")
status, r2 = req("POST", "/agent/run", {
    "profile_id": prof_id, "scholarship_id": tech["id"],
    "request": "Am I eligible for the TechFuture scholarship?"
})
check("POST returns 202", status == 202)
s2 = wait_run(r2["run_id"])
check("Status COMPLETED", s2["status"] == "COMPLETED")
check("Intent check_eligibility", s2.get("plan", {}).get("intent") == "check_eligibility")
ck = next((s for s in s2.get("steps", []) if s["step_name"] == "check_eligibility"), None)
check("check_eligibility step ran", ck is not None)
if ck:
    check("Eligible=True", ck["detail"].get("eligible") is True)
    score = round(ck["detail"].get("match_score", 0) * 100)
    print(f"  eligible={ck['detail'].get('eligible')} score={score}%")
    for c in (ck["detail"].get("matched_criteria") or []):
        print(f"  MATCHED: {c['criterion']}")

# ── TEST 3: eligibility hard-fail (SC scholarship, profile is OBC) ────────────
print("\n=== TEST 3: eligibility hard-fail stops the run ===")
status, r3 = req("POST", "/agent/run", {
    "profile_id": prof_id, "scholarship_id": sc_schol["id"],
    "request": "Prepare application for Post-Matric SC scholarship"
})
check("POST returns 202", status == 202)
s3 = wait_run(r3["run_id"])
check("Status FAILED (not eligible)", s3["status"] == "FAILED")
error_msg = (s3.get("error") or "").lower()
check("Error mentions eligibility", "eligible" in error_msg or "not eligible" in error_msg)
print(f"  error: {s3.get('error')}")

# ── TEST 4: prepare_application → WAITING_FOR_APPROVAL (safety gate) ─────────
print("\n=== TEST 4: prepare_application → safety gate ===")
status, r4 = req("POST", "/agent/run", {
    "profile_id": prof_id, "scholarship_id": tech["id"],
    "request": "Prepare the application for TechFuture scholarship"
})
check("POST returns 202", status == 202)
s4 = wait_run(r4["run_id"], max_sec=20)
check("Reached WAITING_FOR_APPROVAL", s4["status"] == "WAITING_FOR_APPROVAL")
check("Intent prepare_application", s4.get("plan", {}).get("intent") == "prepare_application")
step_names = [s["step_name"] for s in s4.get("steps", [])]
check("mock_open_portal ran",        "mock_open_portal" in step_names)
check("mock_explore_workflow ran",   "mock_explore_workflow" in step_names)
check("mock_fill_form ran",          "mock_fill_form" in step_names)
check("mock_validate_form ran",      "mock_validate_form" in step_names)
check("request_human_approval ran",  "request_human_approval" in step_names)
print(f"  Steps: {step_names}")
fill_step = next((s for s in s4.get("steps", []) if s["step_name"] == "mock_fill_form"), None)
if fill_step:
    filled = fill_step["detail"].get("filled_count", 0)
    missing = fill_step["detail"].get("missing_count", 0)
    check("Fields were filled", filled > 0)
    print(f"  Filled: {filled}, Missing: {missing}")

# ── TEST 5: SAFETY — approve rejected on non-approval state ──────────────────
print("\n=== TEST 5: approve rejection on wrong status ===")
approve_status, _ = req("POST", f"/agent/runs/{r1['run_id']}/approve")
check("409 on approve COMPLETED run", approve_status == 409)

# ── TEST 6: approval flow ──────────────────────────────────────────────────────
print("\n=== TEST 6: approval flow → COMPLETED ===")
approve_status, approve_resp = req("POST", f"/agent/runs/{r4['run_id']}/approve")
check("Approve returns 200", approve_status == 200)
check("Approve status=approval_received", approve_resp.get("status") == "approval_received")
s4_final = wait_run(r4["run_id"], max_sec=15)
check("Run COMPLETED after approval", s4_final["status"] == "COMPLETED")
print(f"  Final status: {s4_final['status']}")

# ── TEST 7: keyword intent parsing ────────────────────────────────────────────
print("\n=== TEST 7: keyword intent parsing ===")
intent_tests = [
    ("Find scholarships for me",    "find_scholarships"),
    ("Why am I eligible",           "explain_eligibility"),
    ("Check if I qualify",          "check_eligibility"),
]
for request_text, expected_intent in intent_tests:
    _, rx = req("POST", "/agent/run", {"profile_id": prof_id, "request": request_text})
    sx = wait_run(rx.get("run_id", ""), max_sec=8)
    actual = sx.get("plan", {}).get("intent", "")
    check(f"intent '{expected_intent}' for '{request_text}'", actual == expected_intent)

# ── TEST 8: 404 on unknown run ────────────────────────────────────────────────
print("\n=== TEST 8: 404 on unknown run ID ===")
status_404, _ = req("GET", "/agent/runs/no-such-run-id")
check("404 on unknown run", status_404 == 404)

# ── TEST 9: cancel a run ──────────────────────────────────────────────────────
print("\n=== TEST 9: cancel a run ===")
_, r9 = req("POST", "/agent/run", {
    "profile_id": prof_id, "scholarship_id": tech["id"],
    "request": "Prepare application"
})
s9 = wait_run(r9.get("run_id", ""), max_sec=20)
if s9["status"] == "WAITING_FOR_APPROVAL":
    cancel_status, _ = req("POST", f"/agent/runs/{r9['run_id']}/cancel")
    check("Cancel returns 200", cancel_status == 200)
    s9f = wait_run(r9["run_id"], max_sec=8)
    check("Status CANCELLED after cancel", s9f["status"] == "CANCELLED")
else:
    print(f"  Skipped cancel (status was {s9['status']}, not WAITING_FOR_APPROVAL)")

# ── CLEANUP ───────────────────────────────────────────────────────────────────
print("\n=== CLEANUP ===")
req("DELETE", f"/profiles/{prof_id}")
print("  Profile deleted")

# ── SUMMARY ───────────────────────────────────────────────────────────────────
print(f"\n=== RESULTS: {PASS} passed, {FAIL} failed ===")
if FAIL == 0:
    print("ALL TESTS PASSED")
else:
    print("SOME TESTS FAILED")
    sys.exit(1)
