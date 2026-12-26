$ErrorActionPreference='Stop'
$repo=Split-Path $PSScriptRoot
$scripts="$repo/skills/video-submission-prep/scripts"
$python = if (Get-Command py -ErrorAction SilentlyContinue) { 'py' } else { 'python' }
& $python -X utf8 -B "$repo/tests/test_storyboard.py"
if ($LASTEXITCODE) { throw '结构化分镜测试失败' }
$root=Join-Path ([IO.Path]::GetTempPath()) ("短剧 test "+[guid]::NewGuid())
function Reject([scriptblock]$action,[string]$expected){
    try { & $action | Out-Null } catch {
        if($_.Exception.Message -like "*$expected*"){Write-Output "PASS 拒绝 $expected"; return}
        throw
    }
    throw "未拒绝 $expected"
}
& "$repo/demo.ps1" "$root/双集"
& "$repo/demo.ps1" "$root/双集"
$src="$root/剧情"
[void][IO.Directory]::CreateDirectory($src)
foreach($dir in '样片','测试'){[void][IO.Directory]::CreateDirectory("$root/单集/$dir")}
foreach($f in '第1集.md','人物设定.md'){Copy-Item -LiteralPath "$repo/examples/末班之前/剧情/$f" -Destination $src}
$p=@{ProjectName='示例';ProjectRoot="$root/单集";SourceScriptRoot=$src;EpisodeCount=1}
function Copy-Fixture { & "$scripts/copy_production_assets.ps1" @p }
function Test-Fixture { & "$scripts/validate_submission.ps1" @p -Durations 12 }
Reject {Copy-Fixture} '缺少源文件'
'旧版' | Set-Content "$src/世界观.md"
Copy-Fixture
$bgm="$root/单集/第01-01集_BGM与音效建议.md"
$valid="## 第01集：钟表`n| 0s-6s | 轻声 |`n| 6s-12s | 收尾 |"
$valid | Set-Content $bgm -Encoding utf8
Test-Fixture
$valid.Replace('6s-12s','6.0001s-12s')|Set-Content $bgm -Encoding utf8
Reject {Test-Fixture} '时间格式无效'
$valid.Replace('6s-12s','6.001s-12s')|Set-Content $bgm -Encoding utf8
Reject {Test-Fixture} '时间不连续'
($valid+"`n"+$valid)|Set-Content $bgm -Encoding utf8
Reject {Test-Fixture} '标题数量异常'
foreach($start in '5s','7s'){
    $valid.Replace('6s-12s',"$start-12s") | Set-Content $bgm -Encoding utf8
    Reject {Test-Fixture} '时间不连续'
}
$valid.Replace('12s','11s')|Set-Content $bgm -Encoding utf8
Reject {Test-Fixture} '未覆盖'
$valid | Set-Content $bgm -Encoding utf8
$target="$root/单集/示例正片1-1/人设 世界观 资产图/第一集.md"
'手动修改' | Set-Content $target
Reject {Test-Fixture} '哈希不一致'
Reject {Copy-Fixture} '未覆盖'
if((Get-Content $target) -ne '手动修改'){throw '文件被覆盖'}
'重复'|Set-Content "$src/世界观设定.md"
Reject {Copy-Fixture} '多个候选'
Reject {Test-Fixture} '多个候选'
Write-Output "PASS 全部通过，测试数据保留在 $root"
