# ReaForge Agent Demo

面向游戏音频工作者的 REAPER AI Agent 演示项目。Demo 覆盖官网入口、本地应用、真实案例试听、SFX 生成、GameAudioDesigner 知识包、真实本机 Bridge、REAPER ReaScript 同步、QA 与交付说明。

## 直接运行

双击打开 `index.html` 即可运行静态演示。下载包在 `downloads/ReaForge-Agent-Demo.zip`，解压后同样双击其中的 `index.html`。

## 真实 Agent 非模拟模式

页面新增了 “Live Local Agent Bridge / 真实 Agent” 区块。它不会假装连接：页面会探测 `http://127.0.0.1:8765`，只有本地 bridge 和 REAPER companion 都运行后，才显示真实连接。

运行步骤：

1. 双击 `bridge/start_live_bridge.bat`，启动本地 HTTP bridge。
2. 打开 REAPER。
3. 在 REAPER 里打开 `Actions > Show action list... > ReaScript > Load`，加载并运行 `bridge/reaforge_reaper_companion.lua`。
4. 回到网页，点击“真实 Agent”区块里的“检测 Bridge”。
5. 输入自然语言，例如“给当前脚步素材做 5 个变体，按 UCS 命名，并在 REAPER 里加 ready region”。

真实链路是：

```text
浏览器自然语言 -> localhost HTTP bridge -> runtime/command.txt
-> REAPER Lua companion 轮询 -> ReaScript 修改项目
-> runtime/result.txt / heartbeat.txt -> 网页显示回执
```

支持的真实 REAPER 操作包括：创建脚步/武器/UI/SFX 占位 item、批量变体、QA marker、Unity 交付 region、Wwise Event/SoundBank/RTPC/Switch 标记、轨道整理和 Agent note marker。

## GameAudioDesigner 知识包

已将 `D:/7_DesignerSoftware/GameAudioDesigner` 的全部内容封装到 `knowledge/GameAudioDesigner`，并生成 `knowledge/GameAudioDesigner/manifest.json`。页面左侧的 “GameAudioDesigner Pack” 可以一键应用三套知识：

- `Game Audio`：音频类别、优先级、混音层级、ducking、3D audio、反模式，用于 REAPER 轨道分析和变体策略。
- `Procedural`：程序化 SFX、参数映射、Web Audio/引擎音频回调约束、生成音频验证，用于 SFX Lab。
- `Wwise`：Events、SoundBanks、Init.bnk、RTPC、States、Switches、WAAPI、Spatial Audio，用于导出交接。

## Project View 真实试听

`assets/audio` 内置公开授权案例音效，覆盖 UI 点击、脚步、武器挥砍、爆炸和环境底噪。Project View 的 clip 可点击试听，顶部 transport 按钮用于回到开头、播放当前 clip、停止播放。

点击“导入音效库”可以选择自己的 WAV/MP3/OGG/M4A。演示版会按文件名关键词自动映射：

- `footstep / step / walk / run / 脚步` -> Footsteps
- `sword / swish / weapon / slash / 刀 / 剑` -> Weapons
- `explosion / boom / impact / 爆炸` -> Explosion
- `amb / loop / forest / wind / rain / 环境` -> Ambience
- `ui / click / confirm / select / button / 点击` -> UI

## SFX Lab 功能覆盖

参考 Retro/Game SFX Generator 的核心能力已合并到 demo：

- 16 个预设：random、pickupCoin、laserShoot、explosion、powerup、hitHurt、jump、4 类 footstep、click、blipSelect、synth、tone、mutate。
- 两套合成思路：SFXR 风格参数合成，以及 Footsteppr 风格脚步材质合成。
- 四种基础波形：square、sawtooth、sine、noise。
- 四种脚步材质：snow、grass、dirt、gravel。
- 完整参数面板：envelope、frequency、modulation、texture、filter、footstep dynamics。
- 采样率与位深：44.1k、22.05k、11.025k、8k，16 bit / 8 bit。
- 真实本地音频生成：浏览器 Web Audio 生成样本、绘制波形、播放、下载 WAV。
- 历史保存、历史播放、改名、删除、JSON 查看/复制/编辑/应用、WAV/JSON/MP3/OGG 导出、历史 ZIP 批量导出。

## 评分维度对应

### 完整性与价值 50%

Demo 覆盖痛点、官网下载、本地应用、AI 对话、本地知识库、真实音效库试听、SFX 生成、真实 Bridge、REAPER 控制、脚本生成、执行反馈、QA、历史管理和交付导出。价值是把“想一个声音 -> 查团队方法库 -> 搜素材/生成素材 -> 试听 -> 命名 -> 导入 REAPER -> 检查 -> 交付”连成可落地链路。

### 创新性 25%

不是通用 DAW 聊天机器人，而是面向游戏音频资产生产：自然语言驱动声音设计参数、真实音效库、REAPER 项目同步、SFXR/Footsteppr 合成、Wwise/Unity 交付、团队知识包复用。

### 技术实现性 25%

架构以本地 Bridge + Agent Planner + Tool Router + REAPER ReaScript API 为核心。静态页面负责交互与展示；真实模式通过本机 Python HTTP bridge 和 REAPER Lua companion 执行；SFX Lab 用浏览器 Web Audio 真实生成 WAV。

## 公开参考

- Reagent / ReaperAgent 官网与文档：https://www.reaperagent.com/docs
- REAPER ReaScript API：https://www.reaper.fm/sdk/reascript/reascripthelp.html
- Game SFX Generator Web：https://mowangblog.github.io/game-sfx-generator-web/
- OpenGameArt CC0 click：https://opengameart.org/content/click
- OpenGameArt CC0 footstep sample：https://opengameart.org/content/footsteps-1
- OpenGameArt CC0 swishes：https://opengameart.org/content/swishes-sound-pack
- OpenGameArt CC0 chunky explosion：https://opengameart.org/content/chunky-explosion
- OpenGameArt CC0 crickets ambience：https://opengameart.org/content/crickets-ambient-noise-loopable
- Audiokinetic ReaWwise：https://github.com/audiokinetic/ReaWwise
- LKC Tools 游戏音频工作流：https://www.lkctools.com/
