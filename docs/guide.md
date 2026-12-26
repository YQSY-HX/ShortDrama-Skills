# 从原稿到交付

## 结构化流程

先读[分镜指南](../skills/episode-prompt/references/storyboard.md)。演示中每段上限人为设为 8 秒，方便演练切点。新项目以自己的模型和制作要求为准。为旧稿加入分镜时先在副本中试跑，注意已有 Markdown 进度不代表结构化分镜已通过。

## 用新目录复现示例

在可写工作区建立一个独立项目，只复制 examples/末班之前/原剧本.md。不要把示例进度复制进去。以下指令逐条发送给能读写工作区的助手，把“新项目”替换为实际目录。示例输出用于对照，不要求模型逐字复现。

1. 读取 skills/shortplay/SKILL.md。用新项目的原剧本.md 做 US 市场标准改编，保留悬疑反转。先建立人物、语言关系与世界观，等我确认。
2. 确认设定后制作两集，每集 12 秒，标题标出总时长，场次标出起止秒数。核对第 1 集收尾与第 2 集开场怀表在哪只手。
3. 读取 skills/episode-prompt/SKILL.md，逐集生成分镜。核对每集时长、动作、台词和片段边界。30 秒是工作流配置，可按实际生成工具调整。
4. 读取 skills/reference-prompt/SKILL.md，生成两集参考提示词。检查角色是否复用、车票日期与故事是否一致。
5. 可选精修时，向 character-reference-refiner 明确指定剧情源目录、独立的精修输出位置和现有角色提示词。单集项目先跳过此可选步骤。
6. 审阅通过后，读取 skills/video-submission-prep/SKILL.md，以新项目的剧情目录为只读来源，先确认各集时长，再准备声音表和提交目录。没有试听素材时标注“剧本预估”。

## 文件交接

同一项目根目录下保留 project_status.json、剧情、单集提示词及三种参考提示词目录。继续制作前对照实际文件检查进度。改动人物或剧情后人工复核受影响的镜头与参考图，当前版本不会自动使旧结果失效。

剧情目录使用 第1集.md、人物设定.md、世界观设定.md。兼容旧版 世界观.md，只留一种文件名。连续集数由制作人核对，脚本只复制前两集（单集只复制第一集），声音表覆盖所有集。输出目录必须与源目录分开。

## 手动运行交付脚本

下面以仓库示例为输入。在仓库根目录打开 PowerShell 7。替换为自己项目时先准备输出根目录、空的“测试”目录、“样片”目录，以及按实际集数命名的 [声音表](../skills/video-submission-prep/references/deliverable-formats.md)。首次运行 demo.ps1 可建立示例所需文件。

```powershell
./demo.ps1
$p = @{
    SourceScriptRoot = './examples/末班之前/剧情'
    ProjectRoot = './out/末班之前-0.2.0'
    ProjectName = '末班之前'
    EpisodeCount = 2
}
& ./skills/video-submission-prep/scripts/copy_production_assets.ps1 @p
& ./skills/video-submission-prep/scripts/validate_submission.ps1 @p -Durations @(12,12)
```

单集传 EpisodeCount = 1，时长例如 -Durations 12，声音文件名为 第01-01集_BGM与音效建议.md。支持整数秒或最多三位小数秒，使用完整标题“## 第01集：标题”。校验器识别表格中的 0s-6s 或 0s—6s，无法判断音效是否合适。确认所有时间行符合格式。

- 出现多个候选时，将历史版本移出源目录后再运行。
- 遇到目标哈希不同，先人工比对，另建输出目录保留旧稿。
- 时间不连续时，检查前后两行的交界，确认起点为零、终点等于剧本时长。
- 测试目录中已有子目录时，改用空白输出目录。不要删除原有制作资料。
