# Seed script to add demo data to the database

$API_BASE = "http://localhost:8000/api"

Write-Host "🌱 Seeding AI Scholarship Agent Database" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Create a scholarship
Write-Host "Adding demo scholarship..." -ForegroundColor Yellow

$scholarshipData = @{
    name = "TechFuture Excellence Scholarship 2026"
    provider = "TechFuture Foundation"
    description = "Annual scholarship for undergraduate students pursuing engineering courses with demonstrated academic excellence and financial need."
    website_url = "https://techfuture.example.com"
    application_url = "https://techfuture.example.com/apply"
    amount = "₹1,00,000"
    amount_value = 100000
    currency = "INR"
    deadline = "2026-12-31"
    is_recurring = $true
    min_education_level = "12th"
    eligible_education_levels = @("ug", "pg")
    eligible_courses = @("Engineering")
    eligible_branches = @("Computer Science", "Electronics", "Mechanical", "Civil")
    min_percentage = 75.0
    min_cgpa = 7.5
    max_annual_income = 1000000
    eligible_categories = @("general", "obc", "obc_ncl", "sc", "st", "ews")
    eligible_genders = @()
    eligible_states = @("Maharashtra", "Karnataka", "Telangana", "Tamil Nadu")
    required_documents = @("10th Certificate", "12th Certificate", "College Transcript", "Income Certificate", "Essay")
    additional_rules = "Students must be Indian citizens. Merit-cum-means basis."
    is_demo = $true
} | ConvertTo-Json

try {
    $res = Invoke-RestMethod -Uri "$API_BASE/scholarships" -Method Post -Body $scholarshipData -ContentType "application/json" -ErrorAction Stop
    Write-Host "✓ Scholarship created: $($res.id)" -ForegroundColor Green
    $scholarshipId = $res.id
}
catch {
    Write-Host "⚠️  Failed to create scholarship: $($_)" -ForegroundColor Yellow
}

Write-Host ""

# Try to get scholarships
Write-Host "Verifying scholarships..." -ForegroundColor Yellow
try {
    $scholarships = Invoke-RestMethod -Uri "$API_BASE/scholarships" -Method Get -ErrorAction Stop
    Write-Host "✓ Total scholarships in database: $($scholarships.Count)" -ForegroundColor Green
    
    if ($scholarships.Count -gt 0) {
        Write-Host ""
        Write-Host "Available scholarships:" -ForegroundColor Cyan
        foreach ($s in $scholarships | Select-Object -First 5) {
            Write-Host "  - $($s.name)" -ForegroundColor Gray
        }
    }
}
catch {
    Write-Host "❌ Error fetching scholarships: $($_)" -ForegroundColor Red
}

Write-Host ""
Write-Host "✨ Seeding complete!" -ForegroundColor Green
