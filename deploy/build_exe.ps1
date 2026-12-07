# Compila o Sources Uploads com PyInstaller.
#   Executavel:  powershell -ExecutionPolicy Bypass -File deploy\build_exe.ps1 -SkipInno
#   Instalador:  powershell -ExecutionPolicy Bypass -File deploy\build_exe.ps1
#
# Saida: dist\SourcesUploads\   (onedir; o servico do Windows exige o processo real)
#        dist\SourcesUploads-v<versao>-Setup.exe
param(
    [switch]$InnoOnly,
    [switch]$SkipInno
)
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Get-AppVersion {
    $line = Select-String -Path (Join-Path $Root "app\version.py") -Pattern '__version__\s*=\s*"([^"]+)"' | Select-Object -First 1
    if (-not $line) {
        throw "Nao achei __version__ em app\version.py"
    }
    return $line.Matches[0].Groups[1].Value
}

function Clear-DistFolder {
    $Dist = Join-Path $Root "dist"
    if (Test-Path $Dist) {
        Write-Host "Limpando pasta dist..."
        try {
            Remove-Item -LiteralPath $Dist -Recurse -Force
        }
        catch {
            throw "Nao foi possivel limpar dist\. Feche o Sources Uploads se estiver em execucao. $_"
        }
    }
    New-Item -ItemType Directory -Force -Path $Dist | Out-Null
}

function Invoke-InnoSetup {
    param([Parameter(Mandatory = $true)][string]$Version)
    $candidates = @(
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
    )
    $iscc = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $iscc) {
        Write-Host "Inno Setup 6 nao encontrado (ISCC.exe). Executavel pronto em dist\SourcesUploads."
        return
    }
    $iss = Join-Path $PSScriptRoot "sources_uploads.iss"
    Write-Host "Gerando instalador Inno Setup..."
    & $iscc "/DMyAppVersion=$Version" $iss
    if ($LASTEXITCODE -ne 0) {
        throw "ISCC falhou com codigo $LASTEXITCODE"
    }
}

$Version = Get-AppVersion
$Out = Join-Path $Root "dist\SourcesUploads"
$ExeName = "SourcesUploads.exe"

if ($InnoOnly) {
    $exe = Join-Path $Out $ExeName
    if (-not (Test-Path $exe)) {
        throw "Nao achei $exe. Rode o build sem -InnoOnly antes."
    }
    Invoke-InnoSetup -Version $Version
    return
}

Write-Host "Instalando dependencias de build..."
py -m pip install -r requirements.txt -r deploy/requirements-build.txt

Clear-DistFolder

Write-Host "Gravando informacao de versao v$Version..."
py -c "from app.version import gravar_info_versao; from pathlib import Path; gravar_info_versao(Path(r'build/file_version_info.txt'))"
if ($LASTEXITCODE -ne 0) {
    throw "Falha ao gravar file_version_info.txt"
}

Write-Host "Compilando com PyInstaller..."
py -m PyInstaller --noconfirm --clean deploy/sources_uploads.spec
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller falhou com codigo $LASTEXITCODE"
}

$Built = Join-Path $Out $ExeName
if (-not (Test-Path $Built)) {
    throw "Executavel nao encontrado: $Built"
}

if (-not $SkipInno) {
    Invoke-InnoSetup -Version $Version
}

Write-Host "Executavel: $Out\$ExeName"
if (-not $SkipInno) {
    Write-Host "Instalador: dist\SourcesUploads-v$Version-Setup.exe"
}
