# ReaForge Agent Demo

## REAPER 音频搭子人格升级

本版已把 `D:/7_DesignerSoftware/Feishu-to-REAPER-Agent-main` 与 Codex 本地 skill `feishu-reaper-agent` 的人格规则封装进 demo：`knowledge/FeishuReaperAgent`。网页里的 Agent 面板现在会先理解用户的听感、素材类型和交付目标，再决定是给制作建议、追问关键信息，还是通过 bridge 生成真实 REAPER 命令。

演示时可以直接输入自然语言，例如“脚步有点软，做硬一点的石地变体”“爆炸太糊，查峰值和低中频堆积”“把 UI 点击声整理成 Unity/Wwise 交付”。Agent 会用游戏音频语境回答，并同步更新计划、Project View、ReaScript 预览和 Live bridge payload。

## 网页内置 Agent 对话

`REAPER 音频搭子 Live` 现在可直接在网页中对话，不再要求先启动 bridge 才能回复。“你好”会正常进入聊天；涉及播放、停止、录音、轨道创建、素材变体、QA marker、EQ、压缩、混响、渲染、Unity/Wwise 交付等 REAPER 意图时，网页会自动捕捉成右侧命令预览。Bridge 在线时自动同步到真实 REAPER；Bridge 不在线时仍可完整演示 Agent 判断、计划和 payload。

面向游戏音频工作者的 REAPER AI Agent 演示项目。Demo 覆盖官网入口、本地应用、真实案例试听、SFX 生成、GameAudioDesigner 知识包、真实本机 Bridge、REAPER ReaScript 同步、QA 与交付说明。

## REAPER Knowledge Ops 新增模块

已合并 `D:/7_DesignerSoftware/20260505/20260505` 的社区知识库工程，源码位于 `knowledge-crawler/reaper-community-crawler`。

这个模块补齐了 Agent 的“长期学习”能力：

- `crawler.py`：基于 Playwright 的 REAPER 中文社区异步爬虫，支持日期/关键词筛选、增量更新、图片本地化和流式处理。
- `database.py`：SQLite 知识库封装，包含 posts schema、WAL、索引、审核字段、多模态状态、元数据硬过滤和标签检索接口。
- `app_review.py`：Streamlit 人工审核后台，支持分类/标签/审核状态筛选、重新 AI 分类、视觉支持开关和统一保存。
- `README_Crawler.md`：原始操作说明和架构文档。

官网新增 “REAPER Knowledge Ops” 板块，用可交互方式展示 Fetch -> Clean -> AI Categorize -> Human Review -> RAG Publish。它的价值是让 Agent 不只会执行 REAPER 命令，还能从社区经验、脚本分享、技巧帖和 QA 帖中形成可审核、可追溯、可复用的知识来源。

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

Demo 覆盖痛点、官网下载、本地应用、AI 对话、本地知识库、社区知识采集审核、真实音效库试听、SFX 生成、真实 Bridge、REAPER 控制、脚本生成、执行反馈、QA、历史管理和交付导出。价值是把“想一个声音 -> 查团队/社区方法库 -> 搜素材/生成素材 -> 试听 -> 命名 -> 导入 REAPER -> 检查 -> 交付”连成可落地链路。

### 创新性 25%

不是通用 DAW 聊天机器人，而是面向游戏音频资产生产：自然语言驱动声音设计参数、真实音效库、REAPER 项目同步、SFXR/Footsteppr 合成、Wwise/Unity 交付、团队知识包复用，以及 REAPER 社区经验的 AI 清洗、审核和 RAG 发布。

### 技术实现性 25%

架构以本地 Bridge + Agent Planner + Tool Router + REAPER ReaScript API 为核心。静态页面负责交互与展示；真实模式通过本机 Python HTTP bridge 和 REAPER Lua companion 执行；SFX Lab 用浏览器 Web Audio 真实生成 WAV；Knowledge Ops 通过 Playwright、AI 分类器、SQLite、Streamlit 审核后台和元数据检索接口支撑 RAG。

## 总项目结果展示

1. Demo 展示：打开 `index.html` 可查看官网、本地应用、真实 Agent、SFX Lab、Knowledge Ops、架构与评分映射；启动 bridge 后可连接真实 REAPER。
2. 核心代码展示：`web-agent-core.js`、`bridge/reaforge_http_bridge.py`、`bridge/reaforge_reaper_companion.lua`、`sfx-workbench.js`、`knowledge-crawler/reaper-community-crawler/*.py`。
3. 项目亮点：自然语言到 REAPER 执行、可播放音效生成、真实素材库试听、Unity/Wwise 交付、社区知识库审核发布。
4. AI 亮点：意图识别、任务分解、RAG 知识工程、SFX 参数规划、AI 分类清洗、人机协同审核、本地工具执行。
5. 补充信息：演示版不包含收费系统；下载包包含源码与静态演示，不包含 `.env`。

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
