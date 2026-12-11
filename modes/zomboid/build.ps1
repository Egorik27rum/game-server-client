param([string]$DistPath = 'dist', [switch]$OneDirectory)

& (Join-Path $PSScriptRoot 'build-qt.ps1') -DistPath $DistPath -OneDirectory:$OneDirectory
