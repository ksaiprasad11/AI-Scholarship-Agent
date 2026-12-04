"""Quick smoke test for the eligibility engine."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from app.agent.eligibility_engine import evaluate

# ── Test 1: SC student, income 2L, 82%, UG → should be eligible ──────────────
p1 = {"category": "sc", "annual_income": 200000, "percentage": 82,
      "education_level": "ug", "state": "Maharashtra"}
s  = {"eligible_categories": ["sc"], "max_annual_income": 250000,
      "min_education_level": "12th",
      "eligible_education_levels": ["12th", "diploma", "ug", "pg", "phd"],
      "eligible_states": [], "min_percentage": None, "min_cgpa": None,
      "eligible_genders": [], "for_differently_abled": None}
r1 = evaluate(p1, s)
print("Test 1 (should pass): eligible=%s score=%.2f matched=%d failed=%d" %
      (r1.eligible, r1.match_score, len(r1.matched_criteria), len(r1.failed_criteria)))
assert r1.eligible

# ── Test 2: Income 5L > 2.5L cap → hard fail ─────────────────────────────────
p2 = dict(p1); p2["annual_income"] = 500000
r2 = evaluate(p2, s)
print("Test 2 (income fail): eligible=%s failed=%s" %
      (r2.eligible, [c["criterion"] for c in r2.failed_criteria]))
assert not r2.eligible

# ── Test 3: Missing income → still eligible (missing, not failed) ─────────────
p3 = dict(p1); p3["annual_income"] = None
r3 = evaluate(p3, s)
print("Test 3 (missing income): eligible=%s missing=%s" %
      (r3.eligible, [m["field"] for m in r3.missing_information]))
assert r3.eligible
assert any(m["field"] == "annual_income" for m in r3.missing_information)

# ── Test 4: Wrong category → fail ────────────────────────────────────────────
p4 = dict(p1); p4["category"] = "general"
r4 = evaluate(p4, s)
print("Test 4 (wrong category): eligible=%s" % r4.eligible)
assert not r4.eligible

# ── Test 5: Below min percentage → fail ──────────────────────────────────────
s5 = dict(s); s5["min_percentage"] = 80.0; s5["eligible_categories"] = []
p5 = {"percentage": 65.0, "education_level": "ug"}
r5 = evaluate(p5, s5)
print("Test 5 (pct fail): eligible=%s score=%.2f" % (r5.eligible, r5.match_score))
assert not r5.eligible

# ── Test 6: CGPA used when percentage missing ─────────────────────────────────
p6 = {"cgpa": 8.5, "education_level": "ug"}   # 8.5*9.5 = 80.75% → passes 75%
s6 = dict(s); s6["min_percentage"] = 75.0; s6["eligible_categories"] = []
r6 = evaluate(p6, s6)
print("Test 6 (cgpa fallback): eligible=%s score=%.2f" % (r6.eligible, r6.match_score))
assert r6.eligible

# ── Test 7: State filter ──────────────────────────────────────────────────────
s7 = dict(s); s7["eligible_states"] = ["Maharashtra"]; s7["eligible_categories"] = []
p7a = {"state": "Maharashtra", "education_level": "ug"}
p7b = {"state": "Karnataka", "education_level": "ug"}
r7a = evaluate(p7a, s7); r7b = evaluate(p7b, s7)
print("Test 7 (state): MH=%s KA=%s" % (r7a.eligible, r7b.eligible))
assert r7a.eligible and not r7b.eligible

# ── Test 8: Female-only scholarship ──────────────────────────────────────────
s8 = {"eligible_genders": ["female"], "eligible_categories": [], "eligible_states": [],
      "min_percentage": None, "min_cgpa": None, "for_differently_abled": None,
      "eligible_education_levels": [], "eligible_courses": [], "eligible_branches": []}
r8m = evaluate({"gender": "male"}, s8)
r8f = evaluate({"gender": "female"}, s8)
print("Test 8 (gender): male=%s female=%s" % (r8m.eligible, r8f.eligible))
assert not r8m.eligible and r8f.eligible

print("\nAll 8 engine tests passed.")
