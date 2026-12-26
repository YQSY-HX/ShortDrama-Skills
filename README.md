# ShortDrama Skills · v0.2.0

从短剧剧本到分镜、资产提示词与交付检查。覆盖美、韩、日市场。新增逐镜状态记录、跨片段和跨集比对、按情绪节点整理剪映配乐搜索建议。

**[分镜使用手册](skills/episode-prompt/references/storyboard.md) · [使用与交付](docs/guide.md) · [开发与学习目标](docs/roadmap.md) · [更新记录](CHANGELOG.md) · [保留权利](LICENSE)**

## 五分钟离线试跑

解压后在仓库根目录打开 PowerShell 7，安装 Python 3.12（仅标准库）。在 Windows 上验证。无需联网、模型或 API Key。

```powershell
./demo.ps1
./tests/run.ps1
```

演示以原创《末班之前》为例，两集共 24 秒。一个修表师从停摆的怀表里发现一张明天的车票。观察第一集结束与第二集开头，怀表应在同一只手，内盖此时仍未打开。

[原始剧本](examples/末班之前/原剧本.md) → [结构化计划](examples/末班之前/storyboard.json) → [第一集提示词](examples/末班之前/单集提示词/第1集.md) → [第二集提示词](examples/末班之前/单集提示词/第2集.md) → [切点核对](examples/末班之前/切点核对.md) → [配乐建议](examples/末班之前/声音.md)

| 打开 out/末班之前-0.2.0 下的文件 | 可以做什么 |
|---|---|
| 分镜/timeline.json | 对照每段首尾、逐镜变化、资产槽位和时间 |
| 分镜/切点核对.md | 逐项检查同场衔接、跨集延续和人为登记的转场 |
| 分镜/单集提示词 | 对照分段局部时间及整集时间，确认参考图槽位 |
| 第01-02集_BGM与音效建议.md | 根据动作定位，按情绪试搜，标出留白和对白压低位置 |
| 末班之前正片1-2 | 核对复制的资料和原始剧本是否相同 |

重复执行遇到不同内容会停止。另存使用 `./demo.ps1 -OutputRoot './out/新试跑'`。测试保留独立的临时样本。旧版 Markdown 仅交付流程仍可单独使用。

## 能力边界

本例包含预先编写的分镜和部分参考素材描述，槽位为演示映射。Skill 负责指导分镜创作，Python 负责校验与排版。不会自动理解剧本、访问剪映、生成音频或视频，也不会替你认定画面合格。字幕使用剪映自动识别。

## 安装与使用

将整个仓库解压到工作区，保留五个目录的相对位置。让能读取本地文件的编程助手按下列路径读取对应 SKILL.md 和它引用的资料。这样无需全局安装。若已有同名 Skill，请明确使用本仓库路径。适配其他客户端时，先核实其文件访问与脚本权限。

| 先后关系 | 输入 | 结果 |
|---|---|---|
| [1 · shortplay](skills/shortplay/SKILL.md) | 原稿与目标市场 | 剧情目录和进度文件 |
| [2 · episode-prompt](skills/episode-prompt/SKILL.md) | 已确认的分集剧本 | 可分别制作的镜头片段 |
| [3 · reference-prompt](skills/reference-prompt/SKILL.md) | 镜头与世界观 | 人物、场景、道具提示词 |
| [可选 · character-reference-refiner](skills/character-reference-refiner/SKILL.md) | 前两集和已有角色提示词 | 独立的成年角色精修文档 |
| [交付 · video-submission-prep](skills/video-submission-prep/SKILL.md) | 审阅通过的剧本、设定和时长 | 正片资料与全剧 BGM 建议 |

前两种提示词 Skill 会读取 shortplay 的市场规则，不能只复制单个目录。交付可以在剧本确认后独立执行。由用户逐步指定 Skill，不自动串联。

[跟做教程与故障处理](docs/guide.md) · [版本记录](CHANGELOG.md) · [许可状态](LICENSE)

请在仓库外保存真实剧本、生成素材与密钥。只使用有权处理的素材，调用外部模型前核对数据发送范围。
