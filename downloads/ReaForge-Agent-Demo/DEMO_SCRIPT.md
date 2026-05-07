# 5 分钟演示讲稿

## 0:00 - 0:35 开场

这是 ReaForge Agent，一个专门协助游戏音频工作者使用 REAPER 的 AI Agent。它解决的不是“AI 生成一段声音”这么单点的问题，而是占位音效制作、批量变体、规范命名、QA 标记、REAPER 导入和引擎交付这一整条链路。

## 0:35 - 1:05 官网

官网第一屏说明产品形态：用户从官网下载本地客户端，本地客户端通过 Bridge 与 REAPER 对接，避免把工程文件直接上传云端。页面里的“下载 Demo”就是可运行演示包。

## 1:05 - 2:05 本地演示模式

进入本地应用演示后，点击“生成变体”“峰值 QA”“桥接设置”“导出交接”“生成音效”。这里展示的是稳定演示模式：Agent 生成计划、ReaScript 预览和 REAPER Project View 状态变化。

Project View 里的 clip 可以真实试听，顶部倒退、播放、停止按钮可控制当前选中素材。点击“导入音效库”可以选择自己的音频文件，Agent 会按文件名把素材映射到对应轨道。

左侧 GameAudioDesigner Pack 是从 `D:/7_DesignerSoftware/GameAudioDesigner` 封装进来的本地知识库。点击 Game Audio、Procedural、Wwise，可以看到 Agent 把方法库应用到 REAPER、SFX Lab 和交付队列。

## 2:05 - 3:05 真实 Agent 非模拟模式

滚动到 “Live Local Agent Bridge”。这一块不是模拟动画。

现场演示步骤：

1. 双击 `bridge/start_live_bridge.bat` 启动本地 HTTP bridge。
2. 在 REAPER 里加载并运行 `bridge/reaforge_reaper_companion.lua`。
3. 回到网页点击“检测 Bridge”。
4. 输入：“给当前脚步素材做 5 个变体，按 UCS 命名，并在 REAPER 里加 ready region。”

真实链路是：浏览器自然语言 -> localhost bridge -> REAPER Lua companion -> ReaScript 修改项目 -> bridge 回传执行结果。能体现真实连接、真实检测、真实执行，而不是只在网页里画效果。

## 3:05 - 4:15 AI Game SFX Lab

滚动到 SFX Lab。这里覆盖参考网页音效生成器的主要能力，并加入 Agent 工作流：

1. 选择 click、explosion、laserShoot、footstepGravel 等预设。
2. 切换 SFXR / Footsteppr。
3. 调整波形、脚步材质、包络、频率、调制、纹理、滤波、脚步动态。
4. 切换采样率和位深，点击“生成可播放 WAV”。
5. 展示试听、下载 WAV、导出 JSON、保存历史、批量 ZIP、MP3/OGG 回退机制。
6. 点击“加入 REAPER 队列”，选中 WAV 回到 Agent 面板，显示导入脚本和时间线素材。

## 4:15 - 4:40 技术架构

真实落地架构是：

音频设计师自然语言 -> Agent Planner -> Tool Router -> 本地 Bridge -> REAPER ReaScript API -> 项目变更与回执。

演示版包含两条路径：稳定模拟路径用于现场无 REAPER 环境时展示完整产品；真实 Bridge 路径用于连接本机 REAPER，证明方案可以落地。

## 4:40 - 5:00 价值总结

这个 demo 的价值是让游戏音频工作者把时间从重复操作拿回到声音设计上。创新点在于把 Agent、REAPER 自动化、真实素材库、程序化 SFX、Wwise/Unity 交付和团队知识库结合，而不是停留在通用聊天。
