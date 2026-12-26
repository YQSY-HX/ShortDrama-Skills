param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectRoot,

    [Parameter(Mandatory = $true)]
    [string]$SourceScriptRoot,

    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[^\\/:*?"<>|\r\n]+$')][string]$ProjectName,

    [Parameter(Mandatory = $true)]
    [ValidateRange(1,999)][int]$EpisodeCount,

    [Parameter(Mandatory = $true)]
    [decimal[]]$Durations
)

$ErrorActionPreference = 'Stop'

if ($EpisodeCount -lt 1) {
    throw 'EpisodeCount必须大于0。'
}

if ($Durations.Count -ne $EpisodeCount) {
    throw "Durations数量必须等于EpisodeCount：期望$EpisodeCount，实际$($Durations.Count)。"
}

$resolvedRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path
$resolvedSourceRoot = (Resolve-Path -LiteralPath $SourceScriptRoot).Path

foreach ($category in @('测试', '样片')) {
    $categoryPath = Join-Path $resolvedRoot $category
    if (-not (Test-Path -LiteralPath $categoryPath -PathType Container)) {
        throw "缺少目录：$categoryPath"
    }
}

$testChildren = @(Get-ChildItem -LiteralPath (Join-Path $resolvedRoot '测试') -Directory)
if ($testChildren.Count -gt 0) {
    throw "测试目录不应由新版工作流创建子目录，当前发现：$($testChildren.Name -join '、')"
}

$productionName = "${ProjectName}正片1-${EpisodeCount}"
$productionPath = Join-Path $resolvedRoot $productionName
if (-not (Test-Path -LiteralPath $productionPath -PathType Container)) {
    throw "缺少按实际集数命名的正片目录：$productionPath"
}

$assetPath = Join-Path $productionPath '人设 世界观 资产图'
if (-not (Test-Path -LiteralPath $assetPath -PathType Container)) {
    throw "缺少正片基础资料目录：$assetPath"
}

. "$PSScriptRoot/asset_plan.ps1"
$assetChecks = Get-AssetPlan $resolvedSourceRoot $EpisodeCount
foreach ($item in $assetChecks) {
    $targetPath = Join-Path $assetPath $item.TargetName
    if (-not (Test-Path -LiteralPath $targetPath -PathType Leaf)) {
        throw "正片基础资料缺少：$targetPath"
    }
    $sourceHash = (Get-FileHash -LiteralPath $item.Source -Algorithm SHA256).Hash
    $targetHash = (Get-FileHash -LiteralPath $targetPath -Algorithm SHA256).Hash
    if ($sourceHash -ne $targetHash) {
        throw "正片基础资料与审查区源文件哈希不一致：$targetPath"
    }
}

$expectedBgmName = '第01-{0:D2}集_BGM与音效建议.md' -f $EpisodeCount
$bgmPath = Join-Path $resolvedRoot $expectedBgmName
if (-not (Test-Path -LiteralPath $bgmPath -PathType Leaf)) {
    throw "缺少按实际集数命名的BGM与音效建议：$bgmPath"
}

$content = Get-Content -LiteralPath $bgmPath -Raw -Encoding UTF8
if ($content -match '(?i)\bM[0-9]+\b') {
    throw 'BGM文档包含禁止使用的音乐编号代称。'
}

$headers = [regex]::Matches($content, '(?m)^## 第(\d+)集：')
if ($headers.Count -ne $EpisodeCount) { throw '声音表标题数量异常' }
for ($index = 0; $index -lt $EpisodeCount; $index++) {
    $label = '{0:D2}' -f ($index + 1)
    $start = $headers[$index].Index
    if ($headers[$index].Groups[1].Value -ne $label) {
        throw "BGM文档缺少第${label}集章节。"
    }

    if ($index + 1 -lt $EpisodeCount) {
        $end = $headers[$index+1].Index
        $section = $content.Substring($start, $end - $start)
    }
    else {
        $section = $content.Substring($start)
    }

    $rows = @($section -split '\r?\n' | Where-Object { $_ -match '^\s*\|' })
    $cursor = [decimal]0
    $seen = 0
    foreach ($row in $rows) {
        if ($row -match '^\s*\|\s*(时间(段|范围)?|时段|:?-+:?)\s*\|') { continue }
        $range = [regex]::Match($row, '^\s*\|\s*(\d+(?:\.\d{1,3})?)s[—-](\d+(?:\.\d{1,3})?)s\s*\|')
        if (!$range.Success) { throw "第$label 集时间格式无效：$row" }
        $rangeStart = [decimal]::Parse($range.Groups[1].Value,[CultureInfo]::InvariantCulture)
        $rangeEnd = [decimal]::Parse($range.Groups[2].Value,[CultureInfo]::InvariantCulture)
        if ($rangeStart -ne $cursor) { throw "第$label 集时间不连续，期望 $cursor 秒，实际 $rangeStart 秒" }
        if ($rangeEnd -le $rangeStart) { throw "第$label 集存在无效时间段" }
        $cursor = $rangeEnd
        $seen++
    }
    if (!$seen) { throw "第$label 集没有可识别的时间表" }

    if ($cursor -ne $Durations[$index]) {
        throw "第${label}集未覆盖到总时长：期望$($Durations[$index])s，实际${cursor}s。"
    }
}

Write-Output "验证通过：新版目录、正片基础资料哈希和 $EpisodeCount 集BGM时间覆盖均符合要求。"
