# NEXUS AI developer helper for Windows 11 + PowerShell 7.
# Usage: pwsh -File scripts/dev.ps1 <setup|train|test|run|lint|smoke|up|down|tf|helm>
param(
    [ValidateSet("setup", "train", "test", "run", "lint", "smoke", "up", "down", "tf", "helm")]
    [string]$Command = "test"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$env:UV_CACHE_DIR = Join-Path $Root ".uv-cache"

function Invoke-Step([string]$Label, [scriptblock]$Action) {
    Write-Host "==> $Label" -ForegroundColor Cyan
    & $Action
    if ($LASTEXITCODE -ne 0) { throw "$Label failed with exit code $LASTEXITCODE" }
}

switch ($Command) {
    "setup" {
        if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }
        Invoke-Step "uv sync" { uv sync --extra dev --extra ml }
        Invoke-Step "train model" { uv run python -m ml.training.train --output-dir artifacts/models --tracking-uri "file:./mlruns" }
    }
    "train" {
        Invoke-Step "train model" { uv run python -m ml.training.train --output-dir artifacts/models --tracking-uri "file:./mlruns" }
    }
    "test" { Invoke-Step "pytest" { uv run pytest } }
    "lint" {
        Invoke-Step "ruff check" { uv run ruff check . }
        Invoke-Step "ruff format --check" { uv run ruff format --check . }
        Invoke-Step "mypy" { uv run mypy services/api/app automation/nexus_automation ml }
    }
    "run" {
        Invoke-Step "uvicorn" { uv run uvicorn app.main:app --app-dir services/api --reload --port 8000 }
    }
    "smoke" { Invoke-Step "smoke test" { bash scripts/linux/smoke_test.sh http://localhost:8000 } }
    "up" {
        Invoke-Step "compose up" { docker compose up -d --build postgres redis chroma api }
    }
    "down" { Invoke-Step "compose down" { docker compose down } }
    "tf" {
        Invoke-Step "terraform fmt" { terraform -chdir=infra/terraform/envs/dev fmt -check -recursive }
        Invoke-Step "terraform init" { terraform -chdir=infra/terraform/envs/dev init -backend=false -input=false }
        Invoke-Step "terraform validate" { terraform -chdir=infra/terraform/envs/dev validate }
    }
    "helm" {
        Invoke-Step "helm lint" { helm lint infra/helm/nexus-ai }
        Invoke-Step "helm template" { helm template nexus infra/helm/nexus-ai --namespace nexus-ai --set secrets.create=true --set secrets.apiKey=dev-local-key | Out-Null }
    }
}
