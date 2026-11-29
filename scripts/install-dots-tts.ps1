param(
    [string]$ComfyUIRoot = '',
    [string]$PythonPath = '',
    [switch]$DownloadModel
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
if (-not $ComfyUIRoot) {
    $configPath = Join-Path $projectRoot 'backend/config.json'
    if (-not (Test-Path -LiteralPath $configPath)) { throw 'Specify -ComfyUIRoot or configure backend/config.json first.' }
    $config = Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
    if ($config.comfyui_app_dir) { $ComfyUIRoot = $config.comfyui_app_dir }
    else { $ComfyUIRoot = $config.comfyui_root }
}
if (-not $ComfyUIRoot) { throw 'ComfyUI root is empty.' }
$ComfyUIRoot = [IO.Path]::GetFullPath($ComfyUIRoot)
if (Test-Path -LiteralPath (Join-Path $ComfyUIRoot 'ComfyUI/main.py')) { $ComfyUIRoot = Join-Path $ComfyUIRoot 'ComfyUI' }
if (-not (Test-Path -LiteralPath (Join-Path $ComfyUIRoot 'main.py'))) { throw 'ComfyUI main.py was not found.' }
if (-not $PythonPath) {
    $portable = Join-Path (Split-Path $ComfyUIRoot -Parent) 'python_embeded/python.exe'
    if (Test-Path -LiteralPath $portable) { $PythonPath = $portable }
    else { throw 'Specify -PythonPath pointing to the Python interpreter used by ComfyUI.' }
}
$nodePath = Join-Path $ComfyUIRoot 'custom_nodes/Dots-TTS-ComfyUI'
if (-not (Test-Path -LiteralPath $nodePath)) {
    & git clone https://github.com/Saganaki22/Dots-TTS-ComfyUI.git $nodePath
    if ($LASTEXITCODE -ne 0) { throw 'Could not clone Dots-TTS-ComfyUI.' }
}
if (-not (Test-Path -LiteralPath (Join-Path $nodePath 'install.py'))) { throw 'Dots TTS install.py was not found.' }
# The upstream helper uses --no-deps and preserves ComfyUI torch/transformers/pydantic.
& $PythonPath (Join-Path $nodePath 'install.py')
if ($LASTEXITCODE -ne 0) { throw 'Dots TTS dependency setup failed.' }
$compatPatch = Join-Path $PSScriptRoot 'patch-dots-tts.py'
& $PythonPath $compatPatch (Join-Path $nodePath 'loader.py')
if ($LASTEXITCODE -ne 0) { throw 'Dots TTS compatibility check failed. Review the installed node before continuing.' }
if ($DownloadModel) {
    $modelsPath = Join-Path $ComfyUIRoot 'models/dotstts'
    $download = @"
from huggingface_hub import hf_hub_download
from pathlib import Path
import sys
root = Path(sys.argv[1])
for repo, filename, folder in [
    ('drbaph/dots.tts-soar-bf16', 'dots.tts-soar-bf16.safetensors', 'dots.tts-soar-bf16'),
    ('drbaph/dots.tts-common', 'speaker_encoder.safetensors', 'common'),
    ('drbaph/dots.tts-common', 'vocoder.safetensors', 'common'),
]:
    print('Downloading', filename, flush=True)
    hf_hub_download(repo_id=repo, filename=filename, local_dir=root / folder)
"@
    & $PythonPath -c $download $modelsPath
    if ($LASTEXITCODE -ne 0) { throw 'Model download failed. Run the same command again to resume.' }
}
Write-Host 'Setup finished. Restart ComfyUI when its current jobs are finished, then open the Speech menu.'
