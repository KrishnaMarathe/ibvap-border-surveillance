param(
  [string]$SupabaseUrl,
  [string]$ServiceRoleKey,
  [string]$Bucket = "ibvap-evidence"
)
$envFile = Join-Path $PSScriptRoot "..\backend\.env"
$existing = @{}
if (Test-Path $envFile) {
  Get-Content $envFile | ForEach-Object {
    if ($_ -match '^([^=]+)=(.*)$') { $existing[$matches[1]] = $matches[2] }
  }
}
if (-not $existing['DATABASE_URL']) { throw "DATABASE_URL is missing. Configure PostgreSQL first." }
if (-not $SupabaseUrl) { $SupabaseUrl = Read-Host "Paste Supabase Project URL" }
if (-not $ServiceRoleKey) { $ServiceRoleKey = Read-Host "Paste Supabase Secret key" }
if (-not ($SupabaseUrl -and $ServiceRoleKey)) { throw "Both Supabase values are required." }
@"
DATABASE_URL=$($existing['DATABASE_URL'])
SUPABASE_URL=$SupabaseUrl
SUPABASE_SERVICE_ROLE_KEY=$ServiceRoleKey
SUPABASE_STORAGE_BUCKET=$Bucket
SIH_CORS_ORIGINS=http://localhost:5173
"@ | Set-Content -Path $envFile -Encoding UTF8
Write-Host "Supabase Storage settings saved to backend/.env."
Write-Host "Next: .\.venv\Scripts\python.exe tools\verify_supabase.py"
