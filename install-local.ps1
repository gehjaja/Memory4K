# Optional. Manual CPU and model download. Prefer the in-app model panel.
$ErrorActionPreference='Stop'
$root = Join-Path $PSScriptRoot 'runtime'
New-Item -ItemType Directory -Path $root -Force | Out-Null
function Get-VerifiedComponent([string]$Url,[string]$Path,[string]$Expected) {
    if (Test-Path -LiteralPath $Path) {
        if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -eq $Expected) {return}
        throw "Existing file differs, preserving $Path"
    }
    $part="$Path.partial"
    for ($n=0;$n -lt 6;$n++) {
        curl.exe --fail --location --proto '=https' --proto-redir '=https' --continue-at - --connect-timeout 20 --max-time 600 -o $part $Url
        if ($LASTEXITCODE -eq 0) {break}
    }
    if (!(Test-Path -LiteralPath $part) -or (Get-FileHash -LiteralPath $part -Algorithm SHA256).Hash -ne $Expected) {
        throw "Incomplete or invalid SHA-256: $part"
    }
    Move-Item -LiteralPath $part -Destination $Path
}
$llama = Join-Path $root 'llama'
if (!(Test-Path -LiteralPath (Join-Path $llama 'llama-server.exe'))) {
    $zip = Join-Path $root 'cpu.zip'
    Get-VerifiedComponent 'https://github.com/ggml-org/llama.cpp/releases/download/b8100/llama-b8100-bin-win-cpu-x64.zip' $zip '5e341b8f855e62ca740b397ed162ccf4e4e1f3a6126415d65a6bc68dc39afc73'
    Expand-Archive -LiteralPath $zip -DestinationPath $llama
}
Get-VerifiedComponent 'https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf?download=true' (Join-Path $root 'qwen3.gguf') '3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597'
Write-Output 'Local runtime and model are present.'
