# Test script for AI Scholarship Agent orchestrator
# This script will:
# 1. Setup demo data (profile + scholarship)
# 2. Start a run
# 3. Monitor SSE stream
# 4. Approve the submission
# 5. Verify completion

$BASE_URL = "http://localhost:8000"
$API_BASE = $BASE_URL  # No /api prefix needed

Write-Host "🧪 AI Scholarship Agent - Orchestrator Test" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""

# Step 1: Setup demo data
Write-Host "📝 Step 1: Setting up demo data..." -ForegroundColor Yellow

try {
    $setupRes = Invoke-RestMethod -Uri "$API_BASE/demo/setup" -Method Post -ErrorAction Stop
    $profileId = $setupRes.profile_id
    $scholarshipId = $setupRes.scholarship_id
    Write-Host "✓ Demo data ready" -ForegroundColor Green
    Write-Host "  Profile: $profileId" -ForegroundColor Gray
    Write-Host "  Scholarship: $scholarshipId" -ForegroundColor Gray
}
catch {
    Write-Host "❌ Failed to setup demo data: $($_)" -ForegroundColor Red
    exit 1
}
Write-Host ""

# Step 2: Create run
Write-Host "🚀 Step 2: Starting agent run..." -ForegroundColor Yellow

$runData = @{
    profile_id = $profileId
    scholarship_id = $scholarshipId
} | ConvertTo-Json

$runRes = Invoke-RestMethod -Uri "$API_BASE/runs" -Method Post -Body $runData -ContentType "application/json" -ErrorAction Stop
$runId = $runRes.id
Write-Host "✓ Run created: $runId" -ForegroundColor Green
Write-Host ""

# Step 3: Monitor SSE stream
Write-Host "📡 Step 3: Monitoring SSE stream (20 seconds)..." -ForegroundColor Yellow
Write-Host ""

$sseUrl = "$BASE_URL/runs/$runId/stream"
$eventCount = 0
$seenIds = @{}
$completed = $false
$startTime = Get-Date

try {
    # Create a web request for SSE
    $request = [System.Net.HttpWebRequest]::CreateHttp($sseUrl)
    $request.Method = "GET"
    $request.Timeout = 25000
    
    $response = $request.GetResponse()
    $stream = $response.GetResponseStream()
    $reader = New-Object System.IO.StreamReader($stream)
    
    while (-not $reader.EndOfStream -and -not $completed) {
        $line = $reader.ReadLine()
        
        if ($line -match "^data: (.+)$") {
            $json = $Matches[1]
            $event = $json | ConvertFrom-Json
            
            # Track events
            if ($event.type -eq "step") {
                if (-not $seenIds.Contains($event.id)) {
                    $seenIds[$event.id] = $true
                    Write-Host "  ✓ $($event.step_name)" -ForegroundColor Cyan
                    if ($event.detail -and $event.detail.message) {
                        Write-Host "    └─ $($event.detail.message)" -ForegroundColor Gray
                    }
                    $eventCount++
                }
            }
            elseif ($event.type -eq "awaiting_approval") {
                Write-Host "  ⏸️  Awaiting approval..." -ForegroundColor Magenta
                $completed = $true
            }
            elseif ($event.type -eq "completed") {
                Write-Host "  ✅ Completed!" -ForegroundColor Green
                $completed = $true
            }
            elseif ($event.type -eq "failed") {
                Write-Host "  ❌ Failed!" -ForegroundColor Red
                $completed = $true
            }
        }
        
        # 20 second timeout for demo
        if ((Get-Date) - $startTime | Select-Object -ExpandProperty TotalSeconds | % { $_ -gt 25 }) {
            break
        }
    }
    
    $reader.Close()
    $response.Close()
}
catch {
    Write-Host "⚠️  Stream read completed or timed out" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Total steps received: $eventCount" -ForegroundColor Cyan
Write-Host ""

# Step 4: Get current run state
Write-Host "📊 Step 4: Checking run status..." -ForegroundColor Yellow

$currentRun = Invoke-RestMethod -Uri "$API_BASE/runs/$runId" -Method Get -ErrorAction Stop
Write-Host "Status: $($currentRun.status)" -ForegroundColor Cyan
Write-Host "Steps: $($currentRun.steps.Count)" -ForegroundColor Cyan
Write-Host ""

# Step 5: If awaiting approval, approve it
if ($currentRun.status -eq "AWAITING_APPROVAL") {
    Write-Host "✅ Step 5: Approving submission..." -ForegroundColor Yellow
    
    $approveRes = Invoke-RestMethod -Uri "$API_BASE/runs/$runId/approve" -Method Post -ErrorAction Stop
    Write-Host "Approval sent" -ForegroundColor Green
    Write-Host ""
    
    # Wait for completion
    Write-Host "⏳ Waiting for completion (10 seconds)..." -ForegroundColor Yellow
    Start-Sleep -Seconds 2
    
    for ($i = 0; $i -lt 8; $i++) {
        $finalRun = Invoke-RestMethod -Uri "$API_BASE/runs/$runId" -Method Get -ErrorAction Stop
        if ($finalRun.status -eq "COMPLETED") {
            Write-Host "✅ Run completed!" -ForegroundColor Green
            break
        }
        Write-Host "  Status: $($finalRun.status)  Steps: $($finalRun.steps.Count)" -ForegroundColor Gray
        Start-Sleep -Seconds 1
    }
} else {
    Write-Host "⏸️  Orchestrator is at status: $($currentRun.status)" -ForegroundColor Cyan
    $finalRun = $currentRun
}

# Final summary
Write-Host ""
Write-Host "📋 Final Status:" -ForegroundColor Cyan
Write-Host "Run ID: $runId"
Write-Host "Status: $($finalRun.status)"
Write-Host "Steps: $($finalRun.steps.Count)"
Write-Host "Profile: $profileId"
Write-Host "Scholarship: $scholarshipId"
Write-Host ""
Write-Host "✨ Test complete!" -ForegroundColor Green
