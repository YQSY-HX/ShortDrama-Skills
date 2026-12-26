param(
    [Parameter(Mandatory = $true)]
    [string]$SourceScriptRoot,

    [Parameter(Mandatory = $true)]
    [string]$ProjectRoot,

    [Parameter(Mandatory = $true)]
    [string]$ProjectName,

    [Parameter(Mandatory = $true)]
    [ValidateRange(1, 999)]
    [int]$EpisodeCount
)

# 兼容旧调用入口：新版工作流不再向“测试”目录复制相邻集，
# 而是把第一集、第二集、人物设定和世界观复制到正片资产目录。
$replacementScript = Join-Path $PSScriptRoot 'copy_production_assets.ps1'
& $replacementScript @PSBoundParameters
return
