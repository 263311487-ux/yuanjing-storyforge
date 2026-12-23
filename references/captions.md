# 对照两份字幕，逐句听原声

```sh
storyforge captions examples/captions/current.srt examples/captions/revised.srt --out work/check.html
```

示例中前两句顺序变了，两条「快看」不能唯一配对。最后一句只改了标点和少量时间。点上方筛选按钮查看各类差异，编辑校对稿文字后导出新 SRT。页面只在本地运行。

### 带入自己的作品

先备好原字幕、单独核过时间的候选字幕和可选的本地试听音频。两份 SRT 必须使用 UTF-8。音频需从同一时间零点开始，支持 32 MiB 以内的 WAV 或 MP3。示例文件名需要换成自己的文件。

```sh
storyforge captions current.srt timed.srt --audio original.wav --title "第三集" --out work/episode-3.html
storyforge captions current.srt timed.srt --json --out work/episode-3.json
```

- 「听原声」按候选时间播放前后各留约 0.35 秒的片段。对照同一时段原字幕和原稿中同句的出现时间。
- 对比时忽略大小写、空格和标点。前后只有一处整句匹配时才给出时间差。默认任一端偏移超过 0.6 秒或完全不重叠都要复核。可用 `--tolerance` 调整到 0–60 秒。分句、译文、重复对白、删句和改词需要人工判断。
- 导出保留校对稿的起止时间和手动换行。分类反映两份输入时的状态。导出包含所有条目，筛选不删句。空文字、空段、重叠、逆序和零时长会阻止导出。时间错误请先修正候选 SRT。
- HTML 内含完整对白和可选音频，按私人素材保管。JSON 不含音轨，仍含两份字幕文本。`overlap`、`matches` 与 `unpaired` 均为从 0 开始的原字幕数组下标，`delta` 以秒表示候选起点减原起点。
- 工具不做语音识别，不会改动影音文件或自动去除已烧录的字幕。发布时请在无字幕母版上应用校对稿。若改动了对白表演或重剪了片段，重新核对音轨时间。

### English quick reference

Run `storyforge captions CURRENT.srt CANDIDATE.srt --out review.html` with two UTF-8 tracks. Add `--audio TRACK.wav` for local listening. The page embeds the audio and both scripts. Use `--json` without audio for a comparison report. Times come from the candidate SRT. Changes to cue text are exported as a new SRT. Repeated lines and resegmented sentences need human review. This tool does not transcribe or render media.
