param(
    [Parameter(Mandatory = $true)]
    [string]$SourceScriptRoot,

    [Parameter(Mandatory = $true)]
    [string]$ProjectRoot,

    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[^\\/:*?"<>|\r\n]+$')][string]$ProjectName,

    [Parameter(Mandatory = $true)]
    [ValidateRange(1, 999)]
    [int]$EpisodeCount
)

$ErrorActionPreference = 'Stop'

$sourceRoot = (Resolve-Path -LiteralPath $SourceScriptRoot).Path
$projectPath = (Resolve-Path -LiteralPath $ProjectRoot).Path
$productionName = "${ProjectName}正片1-${EpisodeCount}"
$productionPath = Join-Path $projectPath $productionName
$assetPath = Join-Path $productionPath '人设 世界观 资产图'

. "$PSScriptRoot/asset_plan.ps1"
$copyPlan = Get-AssetPlan $sourceRoot $EpisodeCount
foreach ($item in $copyPlan) {
    $target = Join-Path $assetPath $item.TargetName
    if (Test-Path -LiteralPath $target -PathType Leaf) {
        $sourceHash = (Get-FileHash -LiteralPath $item.Source -Algorithm SHA256).Hash
        $targetHash = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
        if ($sourceHash -ne $targetHash) {
            throw "目标已有同名但内容不同的文件，未覆盖：$target"
        }
    }
}

if (-not (Test-Path -LiteralPath $productionPath -PathType Container)) {
    New-Item -ItemType Directory -Path $productionPath | Out-Null
}
if (-not (Test-Path -LiteralPath $assetPath -PathType Container)) {
    New-Item -ItemType Directory -Path $assetPath | Out-Null
}

foreach ($item in $copyPlan) {
    $target = Join-Path $assetPath $item.TargetName
    if (-not (Test-Path -LiteralPath $target -PathType Leaf)) {
        [IO.File]::Copy($item.Source, $target, $false)
    }

    $sourceHash = (Get-FileHash -LiteralPath $item.Source -Algorithm SHA256).Hash
    $targetHash = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
    if ($sourceHash -ne $targetHash) {
        throw "复制后哈希不一致：$target"
    }
}

Write-Output "完成：已复制并核验分集资料、人物设定和世界观至 $assetPath"

