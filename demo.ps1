param([string]$OutputRoot = (Join-Path $PSScriptRoot 'out/末班之前-0.2.0'))
$ErrorActionPreference = 'Stop'
$OutputRoot = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
$demo = Join-Path $PSScriptRoot 'examples/末班之前'
$scripts = Join-Path $PSScriptRoot 'skills/video-submission-prep/scripts'
$engine = Join-Path $PSScriptRoot 'skills/episode-prompt/scripts/storyboard.py'
$plan = Join-Path $demo 'storyboard.json'
$draft = Join-Path $OutputRoot '分镜'
$python = if (Get-Command py -ErrorAction SilentlyContinue) { 'py' } else { 'python' }
& $python -X utf8 -B $engine $plan --out $draft
if ($LASTEXITCODE -ne 0) { throw '分镜检查未通过，停止交付。' }
$episodes = (Get-Content -LiteralPath $plan -Raw -Encoding UTF8 | ConvertFrom-Json).episodes
$durations = @($episodes | ForEach-Object { [decimal]$_.duration_ms / 1000 })
foreach ($dir in '测试','样片') {
    [void][IO.Directory]::CreateDirectory((Join-Path $OutputRoot $dir))
}
$name = '第01-{0:D2}集_BGM与音效建议.md' -f $episodes.Count
$bgm = Join-Path $OutputRoot $name
$source = Join-Path $draft $name
if (!(Test-Path -LiteralPath $bgm)) {
    [IO.File]::Copy($source,$bgm)
} elseif ((Get-FileHash -LiteralPath $source).Hash -ne (Get-FileHash -LiteralPath $bgm).Hash) {
    throw '配乐建议已有修改，保留原稿，请改用新输出目录。'
}
$params = @{ProjectName='末班之前';EpisodeCount=$episodes.Count;ProjectRoot=$OutputRoot;SourceScriptRoot=(Join-Path $demo '剧情')}
& "$scripts/copy_production_assets.ps1" @params
& "$scripts/validate_submission.ps1" @params -Durations $durations
Write-Output $OutputRoot
