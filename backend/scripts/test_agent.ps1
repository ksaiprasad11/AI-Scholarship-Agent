$b = "http://127.0.0.1:8000"
$pass = 0; $fail = 0

function Assert($label, $cond) {
    if ($cond) { Write-Host "  PASS  $label"; $script:pass++ }
    else        { Write-Host "  FAIL  $label"; $script:fail++ }
}

function Wait-Run($runId, $maxSec=12) {
    $done = @("COMPLETED","FAILED","CANCELLED","WAITING_FOR_APPROVAL")
    for ($i=0; $i -lt $maxSec*4; $i++) {
        Start-Sleep -Milliseconds 250
        $s = Invoke-RestMethod "$b/agent/runs/$runId" -ErrorAction SilentlyContinue
        if ($done -contains $s.status) { return $s }
    }
    return (Invoke-RestMethod "$b/agent/runs/$runId")
}

# ── Setup ─────────────────────────────────────────────────────────────────────
Write-Host "=== SETUP ==="
$prof = Invoke-RestMethod -Method POST -Uri "$b/profiles" -ContentType "application/json" `
  -Body '{"full_name":"Kavya Nair","gender":"female","state":"Kerala","category":"obc","education_level":"ug","course":"B.Tech","branch":"Computer Science","current_year":2,"total_years":4,"percentage":81.0,"cgpa":8.1,"twelfth_percentage":87.0,"annual_income":290000,"nationality":"Indian"}'
$profId = $prof.id
Write-Host "  Profile: $profId"

$scholarships = Invoke-RestMethod "$b/scholarships"
$techSchol = $scholarships | Where-Object { $_.name -like "*TechFuture*" } | Select-Object -First 1
$scSchol   = $scholarships | Where-Object { $_.name -like "*Post-Matric*SC*" } | Select-Object -First 1
Write-Host "  TechFuture ID: $($techSchol.id)"
Write-Host "  SC scholarship ID: $($scSchol.id)"

# ── TEST 1: find_scholarships ─────────────────────────────────────────────────
Write-Host "`n=== TEST 1: find_scholarships intent ==="
$r1 = Invoke-RestMethod -Method POST -Uri "$b/agent/run" -ContentType "application/json" `
  -Body "{`"profile_id`":`"$profId`",`"request`":`"Find scholarships I am eligible for`"}"
$s1 = Wait-Run $r1.run_id
Assert "Status COMPLETED"     ($s1.status -eq "COMPLETED")
Assert "Intent: find_schol"   ($s1.plan.intent -eq "find_scholarships")
Assert "Has plan goal"         ($s1.plan.goal -ne $null)
Assert "Steps present"         ($s1.steps.Count -gt 0)
$eligStep = $s1.steps | Where-Object { $_.step_name -eq "check_eligibility_all" }
Assert "check_eligibility_all ran" ($eligStep -ne $null)
Assert "Found eligible schols"     ($eligStep.detail.eligible_count -gt 0)
Write-Host "  eligible_count=$($eligStep.detail.eligible_count)"
$eligStep.detail.eligible | Select-Object -First 3 | ForEach-Object {
    Write-Host "  ELIGIBLE: $($_.scholarship_name) score=$([math]::Round($_.match_score*100))%"
}

# ── TEST 2: check_eligibility (single scholarship) ────────────────────────────
Write-Host "`n=== TEST 2: check_eligibility (TechFuture) ==="
$r2 = Invoke-RestMethod -Method POST -Uri "$b/agent/run" -ContentType "application/json" `
  -Body "{`"profile_id`":`"$profId`",`"scholarship_id`":`"$($techSchol.id)`",`"request`":`"Am I eligible for the TechFuture scholarship?`"}"
$s2 = Wait-Run $r2.run_id
Assert "Status COMPLETED"       ($s2.status -eq "COMPLETED")
Assert "Intent: check_elig"     ($s2.plan.intent -eq "check_eligibility")
$ck = $s2.steps | Where-Object { $_.step_name -eq "check_eligibility" }
Assert "check_eligibility ran"  ($ck -ne $null)
Assert "Eligible=true"          ($ck.detail.eligible -eq $true)
Write-Host "  eligible=$($ck.detail.eligible) score=$([math]::Round($ck.detail.match_score*100))%"
$ck.detail.matched_criteria | ForEach-Object { Write-Host "  MATCHED: $($_.criterion)" }

# ── TEST 3: eligibility FAIL (SC scholarship, wrong category) ─────────────────
Write-Host "`n=== TEST 3: eligibility hard-fail stops the run ==="
$r3 = Invoke-RestMethod -Method POST -Uri "$b/agent/run" -ContentType "application/json" `
  -Body "{`"profile_id`":`"$profId`",`"scholarship_id`":`"$($scSchol.id)`",`"request`":`"Prepare application for Post-Matric SC scholarship`"}"
$s3 = Wait-Run $r3.run_id
Assert "Status FAILED (not eligible)" ($s3.status -eq "FAILED")
Assert "Error mentions eligibility"   ($s3.error -like "*Not eligible*" -or $s3.error -like "*not eligible*")
Write-Host "  error: $($s3.error)"

# ── TEST 4: prepare_application → WAITING_FOR_APPROVAL (safety gate) ─────────
Write-Host "`n=== TEST 4: prepare_application → safety gate ==="
$r4 = Invoke-RestMethod -Method POST -Uri "$b/agent/run" -ContentType "application/json" `
  -Body "{`"profile_id`":`"$profId`",`"scholarship_id`":`"$($techSchol.id)`",`"request`":`"Prepare the application for TechFuture scholarship`"}"
$s4 = Wait-Run $r4.run_id 20
Assert "Reached WAITING_FOR_APPROVAL" ($s4.status -eq "WAITING_FOR_APPROVAL")
Assert "Intent: prepare_app"          ($s4.plan.intent -eq "prepare_application")
# Verify mock steps ran
$stepNames = $s4.steps | Select-Object -ExpandProperty step_name
Assert "mock_open_portal ran"       ($stepNames -contains "mock_open_portal")
Assert "mock_explore_workflow ran"  ($stepNames -contains "mock_explore_workflow")
Assert "mock_fill_form ran"         ($stepNames -contains "mock_fill_form")
Assert "mock_validate_form ran"     ($stepNames -contains "mock_validate_form")
Assert "request_human_approval ran" ($stepNames -contains "request_human_approval")
Write-Host "  Steps: $($stepNames -join ', ')"

# Verify fill result
$fillStep = $s4.steps | Where-Object { $_.step_name -eq "mock_fill_form" }
Assert "Fields were filled"  ($fillStep.detail.filled_count -gt 0)
Write-Host "  Filled fields: $($fillStep.detail.filled_count), missing: $($fillStep.detail.missing_count)"

# ── TEST 5: SAFETY — cannot approve when not WAITING_FOR_APPROVAL ─────────────
Write-Host "`n=== TEST 5: approve rejection (wrong status) ==="
try {
    Invoke-RestMethod -Method POST -Uri "$b/agent/runs/$($r1.run_id)/approve" | Out-Null
    Assert "Should reject approve on COMPLETED" $false
} catch {
    Assert "409 on approve COMPLETED run" ($_.Exception.Response.StatusCode -eq 409)
}

# ── TEST 6: keyword fallback covers all intents ───────────────────────────────
Write-Host "`n=== TEST 6: keyword intent parsing ==="
$intents = @(
    @{ req="Find scholarships for me"; expect="find_scholarships" }
    @{ req="Why am I eligible"; expect="explain_eligibility" }
    @{ req="Check if I qualify"; expect="check_eligibility" }
)
foreach ($t in $intents) {
    $rx = Invoke-RestMethod -Method POST -Uri "$b/agent/run" -ContentType "application/json" `
      -Body "{`"profile_id`":`"$profId`",`"request`":`"$($t.req)`"}"
    $sx = Wait-Run $rx.run_id
    Assert "intent '$($t.expect)' for '$($t.req)'" ($sx.plan.intent -eq $t.expect)
}

# ── TEST 7: 404 on unknown run ────────────────────────────────────────────────
Write-Host "`n=== TEST 7: 404 on unknown run ID ==="
try { Invoke-RestMethod "$b/agent/runs/no-such-run" | Out-Null; Assert "should 404" $false }
catch { Assert "404 on unknown run" ($_.Exception.Response.StatusCode -eq 404) }

# ── TEST 8: cancel an in-progress run ────────────────────────────────────────
Write-Host "`n=== TEST 8: cancel a run ==="
# Start a prepare_application run but cancel it immediately
$r8 = Invoke-RestMethod -Method POST -Uri "$b/agent/run" -ContentType "application/json" `
  -Body "{`"profile_id`":`"$profId`",`"scholarship_id`":`"$($techSchol.id)`",`"request`":`"Prepare application`"}"
# Wait until it hits WAITING_FOR_APPROVAL, then cancel
$s8w = Wait-Run $r8.run_id 20
if ($s8w.status -eq "WAITING_FOR_APPROVAL") {
    Invoke-RestMethod -Method POST -Uri "$b/agent/runs/$($r8.run_id)/cancel" | Out-Null
    $s8f = Wait-Run $r8.run_id 5
    Assert "Cancelled after approval gate" ($s8f.status -eq "CANCELLED")
} else {
    Assert "Reached approval gate (needed for cancel test)" ($s8w.status -eq "WAITING_FOR_APPROVAL")
}

# ── Cleanup ───────────────────────────────────────────────────────────────────
Write-Host "`n=== CLEANUP ==="
Invoke-RestMethod -Method DELETE -Uri "$b/profiles/$profId" | Out-Null
Write-Host "  Profile deleted"

Write-Host "`n=== RESULTS: $pass passed, $fail failed ==="
if ($fail -eq 0) { Write-Host "ALL TESTS PASSED" } else { Write-Host "SOME TESTS FAILED" }
