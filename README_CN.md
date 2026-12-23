# Yuanjing Storyforge · 元境·漫界工坊

在付费生成前看一遍全片节奏，逐镜记录修改意见，核对字幕与预算。Studio 是当前分支的开发预览，正式版 1.9.3 尚未包含这些功能。

![《最后一束光》分镜预演](assets/studio-preview.png)

这是 [@263311487-ux](https://github.com/263311487-ux) 的个人开源项目。Skill 和 Studio 共用本地分镜文件。

## 改一句剧情，后面哪些镜头要动？

```sh
python3 -m ai_comic_drama.studio retakes
```

点击「试一试 · 把钥匙留给林」。第一集没交出钥匙，第二集谁来开门，第三集谁来归还？打开紫色镜头查看原因，勾选需补拍的镜头，检查费用变化。可以撤销、重做、导出和读回返修单。只在本地推演，不会下单。

![三集返修示例](assets/retakes.png)

自有分镜文件按剧情顺序传入。以下文件名仅为示例。

```sh
storyforge retakes ep1.json ep2.json ep3.json --rate 0.588 --minimum 6
storyforge retakes ep1.json ep2.json ep3.json --apply retakes.json --out work/draft-02
```

单价为示例值，不传单价时自有项目显示「未设费率」。只改独立字幕不增加视频生成估算。对白、画面和出镜状态改动按整镜重拍保守估算。另选的复核镜头只参与预算，不改原稿。应用返修单时，原清单内容及顺序必须匹配，新目录必须不存在。完整说明见[返修指南](references/retakes.md)。

## 用三个例子检查返修结果

在仓库根目录安装开发版后可分别试用。

```sh
storyforge captions examples/captions/current.srt examples/captions/revised.srt --out work/check.html
storyforge retakes examples/continuity/ep01.json examples/continuity/ep02.json
storyforge receipts examples/receipts/retakes.json examples/receipts/receipts.json
```

- [对白校对](references/captions.md)　找到顺序错位的两句，核对重复台词，导出新 SRT。可用 `--audio` 带入本地录音。需自备两份字幕，工具不做语音识别。
- [跨集角色](examples/continuity/README.md)　把陆岚的红绸从右腕改到左腕，查看下一集受影响的两个镜头。三年前的闪回保留原来造型。
- [返修对账](references/receipts.md)　第一镜两次尝试合计 5.30 元，比原估算多 0.60 元。第二镜待结算。示例用虚构数据，实际项目需提供对应账单。

## 先看一遍示例

在仓库根目录用 Python 3.11 或更新版本运行。Windows 可将 python3 换成 python 或 py -3.11。

```sh
python3 -m ai_comic_drama.studio demo
```

《最后一束光》使用四幅原创概念图，全长 24 秒。点击播放或拖动滑块，选择镜头写下意见，关闭前点「导出审片笔记」。页面本地运行，无需模型账号。示例费率仅作说明。

## 试自己的故事

```sh
python3 -m pip install .
python3 scripts/init_manifest.py --out work/my-episode.json --title "我的第一集"
```

编辑生成的清单，填写人物、场景、动作、镜头和时长。先用仓库样例验证命令，再把下列路径换成自己的清单。

```sh
python3 scripts/validate_manifest.py examples/episode.json --strict
storyforge studio examples/episode.json --rate 0.588 --minimum 6
storyforge report examples/episode.json --rate 0.588 --minimum 6 --cap 10
python3 scripts/quickstart.py examples/episode.json --out work/first
```

- 默认页面在 `work/studio.html`，报告在 `work/review.json`。用 `--out` 指定新位置，避免覆盖旧结果。
- 加 `--boards 图片目录`，按镜头编号放置 S01.jpg、S02.png 等。自带图片会嵌入 HTML，分享前请检查内容。没有图片的镜头显示文字卡。
- 加 `--srt 文件路径` 检查外部字幕。标记过快、过长、过短、重叠等问题，点击提示跳到对应时刻。默认时间轴由剧本推算，未做语音识别。
- `--receipts` 接收按镜头汇总的 JSON，例如 `{"S01":"3.53"}`。金额由使用者提供。未提交回执的镜头保留待核实状态。
- 报告的 `--cap` 超额返回退出码 2。对实际运行器设置预算，需要在清单里同时配置 `budget.video_pricing` 和 `budget.max_reserved`。详见[操作说明](references/studio.md)。

## 导演预演与改稿对照

点击播放查看示例的运镜、人物调度、表演提示与配乐。选择「运镜 关」可以静看画面。示例配乐由程序在本地合成。自己的项目可以提供从第 0 秒对齐的本地音轨，页面分别控制两轨音量。临时对白只用于预演，不修改视频原声。

```sh
storyforge studio work/new.json --compare work/old.json --music work/music.wav --voice work/voice.wav
storyforge report work/new.json --compare work/old.json --strict-story
```

以上命令使用自备文件。参考 [示例清单](ai_comic_drama/demo.json) 填写 direction、requires 和 sets。story_state 定义初始事实，每镜先检查入镜条件，再应用出镜变化。倒叙可用独立 timeline。报告的 review 只标记待复核镜头。修订对照不自动改稿或重拍。只有明确填写的事实能参与检查，画面与剧本是否相符仍需人工判断。

## 修改和返修

```sh
python3 scripts/run_mock.py examples/episode.json --state work/demo-state.json
python3 scripts/run_mock.py examples/episode.json --state work/demo-state.json --dry-run
```

修改镜头后先查看计划。只有字幕文字修订时，用镜头字段 `subtitle`，保留原始 `dialogue`。需要重新生成的改动会标记为 `revise`，确认后给模拟运行命令加 `--approve-revisions`。结果不明的任务先查证，历史状态缺少输入指纹也需要人工复核。模拟运行不生成实际视频。

下载过返修镜头后，拼片必须使用对应的 `--state`。技术验收、内容审查和发布批准分别记录。

[英文文档](README.md) · [路线图](ROADMAP.md) · [贡献指南](CONTRIBUTING.md) · [Apache-2.0](LICENSE)
