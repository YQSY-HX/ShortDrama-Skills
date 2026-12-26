function Get-AssetPlan {
param([string]$sourceRoot,[int]$EpisodeCount)
function Resolve-UniqueSourceFile {
    param(
        [string[]]$CandidateNames,
        [string]$Label
    )

    $matches = @()
    foreach ($name in $CandidateNames) {
        $path = Join-Path $sourceRoot $name
        if (Test-Path -LiteralPath $path -PathType Leaf) {
            $matches += (Resolve-Path -LiteralPath $path).Path
        }
    }
    $matches = @($matches | Select-Object -Unique)

    if ($matches.Count -eq 0) {
        throw "缺少源文件：${Label}。候选名称：$($CandidateNames -join '、')"
    }
    if ($matches.Count -gt 1) {
        throw "${Label}存在多个候选源文件，无法自动选择：$($matches -join '、')"
    }
    return $matches[0]
}

$episode1 = Resolve-UniqueSourceFile -CandidateNames @('第一集.md', '第1集.md', '1.md', '01.md') -Label '第一集'
$episode2 = if ($EpisodeCount -ge 2) { Resolve-UniqueSourceFile -CandidateNames @('第二集.md', '第2集.md', '2.md', '02.md') -Label '第二集' }
$characters = Resolve-UniqueSourceFile -CandidateNames @('人物设定.md') -Label '人物设定'
$world = Resolve-UniqueSourceFile -CandidateNames @('世界观设定.md', '世界观.md') -Label '世界观'

@(
    [pscustomobject]@{ Source = $episode1; TargetName = '第一集.md' }
    if ($episode2) { [pscustomobject]@{ Source = $episode2; TargetName = '第二集.md' } }
    [pscustomobject]@{ Source = $characters; TargetName = '人物设定.md' }
    [pscustomobject]@{ Source = $world; TargetName = '世界观.md' }
)
}
