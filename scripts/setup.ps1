param(
    [Parameter(Mandatory=$true)][string]$InstallDir,
    [string]$Python = 'python',
    [string]$PackageIndex = 'https://pypi.org/simple',
    [switch]$SkipWeights
)

$ErrorActionPreference = 'Stop'
$T8Commit = '99eea04ceedbfd6c8ce6f85f3457edfb68ca9280'
$InstallDir = [IO.Path]::GetFullPath($InstallDir)
$T8Root = Join-Path $InstallDir 't8'
$ModelRoot = Join-Path $InstallDir 'models'
$VenvRoot = Join-Path $InstallDir '.venv'
$PythonExe = Join-Path $VenvRoot 'Scripts/python.exe'
$DownloadScript = Join-Path $PSScriptRoot 'download_models.py'

function Check-Exit([string]$Action) {
    if ($LASTEXITCODE -ne 0) { throw "$Action failed with exit code $LASTEXITCODE" }
}

Get-Command git, ffmpeg, nvidia-smi -ErrorAction Stop | Out-Null
& $Python -c 'import struct, sys; assert sys.version_info[:2] == (3, 12) and struct.calcsize("P") == 8, "Select 64-bit Python 3.12 with -Python"'
Check-Exit 'Python version check'
& nvidia-smi --query-gpu=name,memory.total,memory.free,driver_version --format=csv
Check-Exit 'NVIDIA driver check'
if (!(Test-Path -LiteralPath $T8Root)) {
    New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null
    & git clone --depth 1 --branch v1.0.0 https://github.com/T8mars/Comfyui-SenseNova-Realita-T8 $T8Root
    Check-Exit 'T8 checkout'
}
$ActualCommit = & git -C $T8Root rev-parse HEAD
Check-Exit 'T8 revision check'
if ($ActualCommit -ne $T8Commit) { throw "Unexpected T8 revision at $T8Root. Use a separate installation directory." }

if (!(Test-Path -LiteralPath $PythonExe -PathType Leaf)) {
    & $Python -m venv $VenvRoot
    Check-Exit 'Virtual environment setup'
}
& $PythonExe -m pip install --index-url https://download.pytorch.org/whl/cu130 'torch==2.9.1' 'torchvision==0.24.1'
Check-Exit 'PyTorch CUDA install'
& $PythonExe -m pip install --index-url $PackageIndex -r (Join-Path $T8Root 'requirements.txt') 'diffusers==0.40.0' 'transformers==5.24.1' 'huggingface-hub==1.33.0' 'safetensors==0.8.0' 'numpy==2.3.2' 'pillow<13' 'triton-windows==3.6.0.post26'
Check-Exit 'Realita dependencies'
$env:PYTHONPATH = $T8Root
$env:PYTHONDONTWRITEBYTECODE = '1'
& $PythonExe -c 'import torch, triton; from realita_native.local import LocalPipeline; assert torch.cuda.is_available() and torch.cuda.is_bf16_supported(); print(torch.__version__, torch.cuda.get_device_name(0), triton.__version__)'
Check-Exit 'Realita CUDA runtime check'
if (!$SkipWeights) {
    & $PythonExe -u $DownloadScript --t8 $T8Root --models $ModelRoot
    Check-Exit 'Q4_0 download and verification'
}
