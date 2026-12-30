<#
Installs what the voice needs in ~/.claude-speech: a Python environment and the Kokoro model.
Keeps what is already there. The folder is outside the project because Windows does not load
the speech libraries from a very long path.
#>
param([string]$Folder = "$HOME\.claude-speech")
$ErrorActionPreference = 'Stop'
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw 'uv is needed: https://docs.astral.sh/uv/' }

New-Item -ItemType Directory -Force $Folder | Out-Null
$python = "$Folder\venv\Scripts\python.exe"
if (-not (Test-Path $python)) { uv venv --python 3.13 "$Folder\venv" }
uv pip install --python $python 'kokoro-onnx==0.7.0' 'sounddevice==0.5.6'
if ($LASTEXITCODE) { throw 'The Python packages could not be installed.' }

$release = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0'
$files = @{ 'kokoro-v1.0.int8.onnx' = 92361271; 'voices-v1.0.bin' = 28214398 }
foreach ($name in $files.Keys) {
    $path = "$Folder\$name"
    if ((Test-Path $path) -and (Get-Item $path).Length -eq $files[$name]) { "Present: $name"; continue }
    curl.exe -L --fail -sS -o $path "$release/$name"
    if ($LASTEXITCODE -or (Get-Item $path).Length -ne $files[$name]) { throw "Download failed: $name" }
    "Downloaded: $name"
}
"Ready in $Folder"
