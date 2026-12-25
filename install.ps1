# iciici Forge 的安裝程式：雙擊 install.bat 會執行它。已經裝過的話，再執行一次就是修復或更新
#
# 做的事：下載最新版並核對內容 → 準備 Python → 交給新版裡的 update.py 裝其他東西。不需要系統管理員權限，也不改系統設定
# 參數：-Dir 裝在哪裡   -Zip 用已經下載好的安裝檔（iciici-forge-版本.zip）   -Yes 不要停下來問

param([string]$Dir = '', [string]$Zip = '', [switch]$Yes)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'                                           # 內建的進度條會讓下載慢很多
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12     # 舊的 PowerShell 預設連不上 GitHub
Add-Type -AssemblyName System.IO.Compression.FileSystem
$repo = if ($env:FORGE_REPO) { $env:FORGE_REPO } else { 'ivanivanpao/iciici-forge' }
$tools = if ($env:FORGE_TOOLS) { $env:FORGE_TOOLS } else { Join-Path $env:LOCALAPPDATA 'iciici-forge\tools' }
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('iciici-forge-' + [Guid]::NewGuid().ToString('N').Substring(0, 8))

function Get-Checked([string]$Url, [string]$File, [string]$Sha256) {
    Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $File
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash -ne $Sha256) { throw "下載的內容不對（SHA-256 不符），沒有安裝：$Url" }
}

$code = 1
try {
    if (-not [Environment]::Is64BitOperatingSystem -or [Environment]::OSVersion.Version.Build -lt 17763) { throw '需要 64 位元的 Windows 10（1809 以後）或 Windows 11' }
    if (-not $Dir) {
        # 從裝好的工具資料夾裡執行：就是要修復或更新那一份
        $here = $PSScriptRoot -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'release.json')) -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot '.update'))
        $Dir = if ($here) { $PSScriptRoot } else { Join-Path $HOME 'iciici-forge' }
        Write-Host 'iciici Forge 安裝程式' -ForegroundColor Cyan
        Write-Host ''
        Write-Host '會安裝：iciici Forge，還有它需要、而你的電腦還沒有的程式：'
        Write-Host '  Python 3.10、Git、Godot 4.8、Blender 5.3、GUT、Claude Code（都從官方網站下載）'
        Write-Host '最多下載約 1 GB，裝好約 3 GB，不需要系統管理員權限。做模型和遊戲時要用你自己的 Claude 帳號。'
        Write-Host ''
        if (-not $Yes) {
            $in = Read-Host "裝在 $Dir`n直接按 Enter 開始，或輸入別的完整路徑"
            if ($in.Trim()) { $Dir = $in.Trim().Trim('"') }
        }
    }
    if (-not [IO.Path]::IsPathRooted($Dir)) { throw "要寫完整路徑，例如 D:\iciici-forge。收到：$Dir" }
    $Dir = [IO.Path]::GetFullPath($Dir)
    if ($Dir.Length -gt 3) { $Dir = $Dir.TrimEnd('\', '/') }                           # 結尾的 \ 會讓後面的參數黏在一起
    New-Item -ItemType Directory -Path $tmp | Out-Null

    if (-not $Zip) {
        Write-Host '查詢最新版'
        $rel = Invoke-RestMethod -UseBasicParsing -Uri "https://api.github.com/repos/$repo/releases/latest" -Headers @{ 'User-Agent' = 'iciici-forge-install' }
        $asset = @($rel.assets | Where-Object { $_.name -match '^iciici-forge-[\d.]+\.zip$' })[0]
        if (-not $asset -or "$($asset.digest)" -notmatch '^sha256:[0-9a-f]{64}$') { throw '最新的發布裡沒有安裝檔，或 GitHub 沒有提供它的 SHA-256' }
        $Zip = Join-Path $tmp 'forge.zip'
        Write-Host "下載 iciici Forge $($rel.tag_name)"
        Get-Checked $asset.browser_download_url $Zip $asset.digest.Substring(7)
    }
    [IO.Compression.ZipFile]::ExtractToDirectory((Resolve-Path -LiteralPath $Zip).ProviderPath, (Join-Path $tmp 'src'))
    $src = @(Get-ChildItem -LiteralPath (Join-Path $tmp 'src') -Directory)[0].FullName
    $info = Get-Content -LiteralPath (Join-Path $src 'release.json') -Raw -Encoding UTF8 | ConvertFrom-Json

    $p = @($info.tools | Where-Object { $_.id -eq 'python' })[0]
    $home310 = Join-Path $tools "python-$($p.version)"                                # 位置和 update.py 的 tool_path 一樣
    $py = Join-Path $home310 $p.file
    if (-not (Test-Path -LiteralPath $py)) {
        Write-Host "下載 Python $($p.version)（約 $($p.mb) MB）"
        $f = Join-Path $tmp 'python.zip'
        Get-Checked $p.url $f $p.sha256
        New-Item -ItemType Directory -Force -Path $tools | Out-Null
        $new = Join-Path $tools ('.new-' + [Guid]::NewGuid().ToString('N').Substring(0, 8))      # 解開後再改名：有那個資料夾就代表是完整的
        try {
            [IO.Compression.ZipFile]::ExtractToDirectory($f, $new)
            if (Test-Path -LiteralPath $home310) { Remove-Item -LiteralPath $home310 -Recurse -Force }      # 上次沒裝完整的
            Move-Item -LiteralPath (Join-Path $new $p.inside) -Destination $home310
        } finally {
            if (Test-Path -LiteralPath $new) { Remove-Item -LiteralPath $new -Recurse -Force }
        }
    }
    $more = @(if ($Yes) { '--yes' })
    & $py -I -X utf8 (Join-Path $src 'update.py') install --from $src --root $Dir @more
    $code = $LASTEXITCODE
} catch {
    Write-Host "`n沒有完成：$($_.Exception.Message)" -ForegroundColor Red
    Write-Host '可以直接再執行一次，已經下載好的程式不會重新下載。'
} finally {
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue }
}
exit $code
