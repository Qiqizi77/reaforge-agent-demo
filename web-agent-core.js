(() => {
  "use strict";

  const BRIDGE_URL = "http://127.0.0.1:8765";
  const $ = (selector) => document.querySelector(selector);
  const SESSION_KEY = "reaforge-live-agent-session";
  const sessionId = (() => {
    try {
      const existing = window.localStorage?.getItem(SESSION_KEY);
      if (existing) return existing;
      const created = `web-session-${Date.now()}-${Math.random().toString(16).slice(2)}`;
      window.localStorage?.setItem(SESSION_KEY, created);
      return created;
    } catch {
      return `web-session-${Date.now()}`;
    }
  })();

  const ACTIONS = {
    chat: "conversation",
    diagnostic: "bridge_diagnostic",
    play: "transport_play",
    stop: "transport_stop",
    record: "transport_record",
    track: "create_track",
    variations: "create_variations",
    qa: "qa_markers",
    sfx: "create_sfx_placeholder",
    eq: "apply_eq_starting_point",
    comp: "apply_compression_starting_point",
    reverb: "space_design_starting_point",
    render: "render_or_export_queue",
    unity: "unity_handoff",
    wwise: "wwise_handoff",
    organize: "organize_project",
    note: "agent_note"
  };

  const COMMAND_ACTIONS = new Set([
    ACTIONS.play,
    ACTIONS.stop,
    ACTIONS.record,
    ACTIONS.track,
    ACTIONS.variations,
    ACTIONS.qa,
    ACTIONS.sfx,
    ACTIONS.eq,
    ACTIONS.comp,
    ACTIONS.reverb,
    ACTIONS.render,
    ACTIONS.unity,
    ACTIONS.wwise,
    ACTIONS.organize,
    ACTIONS.note
  ]);

  const DEMO_PROMPTS = [
    "你好",
    "播放当前工程",
    "停止播放",
    "新建一条 UI 音效轨道",
    "脚步太软，帮我做 5 个硬一点的石地变体",
    "爆炸太糊，查峰值和低中频堆积并标 marker",
    "这个 UI 点击声太薄，用 ReaEQ 给我一个处理起点",
    "武器挥砍冲击不够，用 ReaComp 给动态处理建议",
    "环境声太干，给一点空间感但不要拖尾",
    "把 UI 点击声整理成 Unity Addressables 交付",
    "整理 Wwise Event、Switch 和 SoundBank 交付",
    "如何确认 bridge、Lua companion 和 REAPER 权限链路接稳？"
  ];

  const agentState = {
    turns: [],
    lastIntent: null,
    lastCommand: null
  };

  function nowId() {
    return `web-agent-${Date.now()}`;
  }

  function countFromText(text, fallback = 3) {
    const match = text.match(/(\d+)\s*(个|条|段|variants?|items?)?/i);
    if (!match) return fallback;
    return Math.max(1, Math.min(12, Number(match[1])));
  }

  function categoryFromText(text) {
    if (/(脚步|footstep|walk|run|stone|grass|snow|gravel|地面|材质)/i.test(text)) return "footstep";
    if (/(武器|刀|剑|挥砍|weapon|sword|blade|slash|hit|impact)/i.test(text)) return "weapon";
    if (/(爆炸|爆破|冲击|explosion|boom)/i.test(text)) return "explosion";
    if (/(环境|氛围|ambience|ambient|wind|rain|forest|cricket|loop)/i.test(text)) return "ambience";
    if (/(ui|点击|按钮|确认|菜单|click|button|confirm|select)/i.test(text)) return "ui";
    return "sfx";
  }

  function nameBase(category) {
    return {
      footstep: "FS_Footstep_Stone_Play",
      weapon: "WP_Sword_Slash_Agent",
      explosion: "EXP_Impact_Agent",
      ambience: "AMB_Loop_Agent",
      ui: "UI_Click_Agent",
      sfx: "SFX_Agent_Generated"
    }[category] || "SFX_Agent_Generated";
  }

  function inferIntent(prompt) {
    const text = prompt.trim();
    const lower = text.toLowerCase();

    const followUp = inferFollowUpIntent(text);
    if (followUp) return followUp;

    if (/^(你好|您好|hello|hi|hey|在吗|嗨|哈喽)[！!。.\s]*$/i.test(lower)) {
      return {
        action: ACTIONS.chat,
        title: "自然对话",
        category: "chat",
        sendsCommand: false,
        plan: ["接住对话", "等待你的素材、听感或 REAPER 目标", "只在明确需要时捕捉执行命令"]
      };
    }

    if (/(你是谁|你是什么|你的名字|介绍一下你|自我介绍|who are you|what are you)/i.test(text)) {
      return chatIntent("identity", "身份说明", [
        "说明 Agent 身份",
        "说明能聊和能执行的边界",
        "等待用户给出素材、听感或 REAPER 目标"
      ]);
    }

    if (/(你能做什么|你会什么|有什么功能|能干嘛|功能|能力|help|帮助)/i.test(text)) {
      return chatIntent("capabilities", "能力说明", [
        "说明自然对话能力",
        "说明游戏音频制作能力",
        "说明 REAPER 指令自动捕捉与 bridge 同步"
      ]);
    }

    if (/(怎么用|如何使用|怎么演示|演示流程|demo.*怎么|下载后.*怎么|运行方式|使用方式)/i.test(text)) {
      return chatIntent("usage", "使用说明", [
        "先在网页直接对话",
        "再输入 REAPER 或游戏音频任务",
        "需要真实同步时启动 bridge 和 Lua companion"
      ]);
    }

    if (/(架构|原理|怎么实现|技术实现|方案|bridge.*是什么|lua.*作用|companion.*作用|本地 agent|local agent)/i.test(text)) {
      return chatIntent("architecture", "架构说明", [
        "解释网页 Agent、命令捕捉、bridge、Lua companion 的关系",
        "说明离线演示和真实 REAPER 同步两条路径",
        "说明本地工程不会上传"
      ]);
    }

    if (/(评分|维度|完整性|价值|创新|技术实现|比赛|答辩|路演|亮点)/i.test(text)) {
      return chatIntent("score", "评分表达", [
        "对应完整性与价值",
        "对应创新性",
        "对应技术实现性"
      ]);
    }

    if (/(reaper\s*是什么|什么是\s*reaper|reaper.*干嘛|daw.*是什么)/i.test(text)) {
      return chatIntent("reaper_intro", "REAPER 说明", [
        "解释 REAPER 在游戏音频里的定位",
        "解释为什么 Agent 适合接 REAPER",
        "给出可演示动作"
      ]);
    }

    if (/(谢谢|感谢|辛苦|可以了|ok|好的|明白)/i.test(text)) {
      return chatIntent("thanks", "确认回应", [
        "确认收到",
        "继续保持待命",
        "提示可以继续输入创作目标"
      ]);
    }

    if (/(怎么|如何|怎样|告诉我|确认|检查|验证|接稳|排查|运行步骤|下载.*demo|bridge|companion|listen\.lua|lua|权限链路|health)/i.test(text)
        && /(bridge|companion|lua|reaper|reascript|demo|链路|权限|心跳|health)/i.test(text)) {
      return {
        action: ACTIONS.diagnostic,
        title: "连接排查",
        category: "diagnostic",
        sendsCommand: false,
        plan: [
          "确认 Python bridge 是否在线",
          "确认 REAPER Lua companion 是否有心跳",
          "确认 ReaScript 权限和 runtime 文件是否正常",
          "用最小非破坏命令完成闭环测试"
        ]
      };
    }

    if (isAudioQuestion(text) && !isExecutionRequest(text)) {
      return chatIntent("audio_advice", "音频建议", [
        "先判断听感问题",
        "给 REAPER 原生处理起点",
        "说明如果要执行可以继续说“帮我处理/同步到 REAPER”"
      ], categoryFromText(text));
    }

    if (/(播放|play|开始播)/i.test(text)) return commandIntent(ACTIONS.play, "播放控制", text, 1);
    if (/(停止|stop|暂停|pause)/i.test(text)) return commandIntent(ACTIONS.stop, "停止/暂停", text, 1);
    if (/(录音|record)/i.test(text)) return commandIntent(ACTIONS.record, "录音控制", text, 1);
    if (/(新建轨|创建轨|加一条轨|track)/i.test(text)) return commandIntent(ACTIONS.track, "轨道创建", text, 1);
    if (/(wwise|waapi|soundbank|rtpc|switch|state|event|事件|声音银行)/i.test(text)) return commandIntent(ACTIONS.wwise, "Wwise 交付", text, 3);
    if (/(unity|addressable|addressables|csv|交付表|导出表)/i.test(text)) return commandIntent(ACTIONS.unity, "Unity 交付", text, 3);
    if (/(导出|渲染|render|export|wav|批量输出)/i.test(text)) return commandIntent(ACTIONS.render, "渲染导出", text, 3);
    if (/(qa|峰值|peak|clip|clipping|削波|过载|爆炸.*糊|太糊|顶峰|检查)/i.test(text)) return commandIntent(ACTIONS.qa, "听感 QA", text, 3);
    if (/(eq|均衡|低中频|刺耳|闷|薄|厚|浑|高频|低频)/i.test(text)) return commandIntent(ACTIONS.eq, "EQ 处理", text, 3);
    if (/(压缩|compress|reacomp|动态|冲击力|瞬态)/i.test(text)) return commandIntent(ACTIONS.comp, "动态处理", text, 3);
    if (/(混响|空间|reverb|远|近|空间感|尾音)/i.test(text)) return commandIntent(ACTIONS.reverb, "空间处理", text, 3);
    if (/(变体|variation|随机|duplicate|复制|pitch|多版本|脚步.*硬|脚步.*软)/i.test(text)) return commandIntent(ACTIONS.variations, "素材变体", text, 5);
    if (/(生成|合成|占位|placeholder|sfx|音效|科幻|魔法|ui click|点击声)/i.test(text)) return commandIntent(ACTIONS.sfx, "占位音效", text, 3);
    if (/(整理|归类|命名|rename|organize|ucs|region|marker)/i.test(text)) return commandIntent(ACTIONS.organize, "工程整理", text, 3);

    return {
      action: ACTIONS.chat,
      title: "自然对话",
      category: "general",
      sendsCommand: false,
      plan: ["理解当前问题", "按游戏音频与 REAPER Agent 语境回答", "必要时说明边界或追问一个关键点"]
    };
  }

  function inferFollowUpIntent(text) {
    const lastCommand = agentState.lastCommand;
    const lastIntent = agentState.lastIntent;
    if (!lastIntent && !lastCommand) return null;

    const wantsCountChange = /(改成|换成|变成|数量|几个|几条|再来|少一点|多一点)/i.test(text);
    const countMatch = text.match(/(\d+)\s*(个|条|段|variants?|items?)?/i);
    if (lastCommand && wantsCountChange) {
      const count = countMatch ? Math.max(1, Math.min(12, Number(countMatch[1]))) : lastCommand.params.count;
      return {
        action: lastCommand.action,
        title: `${lastIntent?.title || "上一条命令"}调整`,
        category: lastCommand.params.category || "sfx",
        count,
        sendsCommand: true,
        plan: [
          `沿用上一条 ${lastIntent?.title || "REAPER"} 意图`,
          `把数量调整为 ${count}`,
          "重新生成命令预览",
          "bridge 在线时同步更新到 REAPER"
        ],
        followUp: true
      };
    }

    if (/(继续|就这样|按这个来|照这个做|执行|同步|发到 reaper|同步到 reaper|send it|do it)/i.test(text) && lastCommand) {
      return {
        action: lastCommand.action,
        title: `${lastIntent?.title || "上一条命令"}继续执行`,
        category: lastCommand.params.category || "sfx",
        count: lastCommand.params.count || 1,
        sendsCommand: true,
        plan: [
          "沿用上一条命令上下文",
          "保留类别、命名和处理计划",
          "重新生成可同步 payload",
          "bridge 在线时发送给 REAPER companion"
        ],
        followUp: true
      };
    }

    if (/(为什么|原因|为啥|这么做|这样做|解释一下|展开说|细说)/i.test(text)) {
      return chatIntent("why_followup", "追问解释", [
        "引用上一轮上下文",
        "解释判断原因",
        "给可继续推进的下一步"
      ]);
    }

    if (/(同步了吗|连上了吗|执行了吗|成功了吗|结果呢|状态|有没有写入|reaper 里有吗)/i.test(text)) {
      return chatIntent("status_followup", "状态追问", [
        "读取上一条命令语境",
        "说明网页预览与 bridge/REAPER 同步状态的区别",
        "提示如何验证结果"
      ]);
    }

    if (/(那|这个|它|上一条|刚才)/i.test(text) && lastIntent) {
      return chatIntent("context_followup", "上下文追问", [
        "沿用上一轮语境",
        "回答当前追问",
        "必要时给下一步操作"
      ]);
    }

    return null;
  }

  function chatIntent(category, title, plan, audioCategory = "chat") {
    return {
      action: ACTIONS.chat,
      title,
      category,
      audioCategory,
      sendsCommand: false,
      plan
    };
  }

  function isExecutionRequest(text) {
    return /(帮我|给我|执行|同步|写入|创建|新建|生成|做|处理|加|导入|导出|渲染|播放|停止|录音|标|整理|改|应用|send|sync|create|make|apply|render|export|play|stop)/i.test(text);
  }

  function isAudioQuestion(text) {
    return /(脚步|footstep|爆炸|武器|挥砍|ui|点击|环境声|ambience|音效|声音|听感|太软|太硬|太薄|太糊|刺耳|闷|冲击|峰值|混响|空间|eq|压缩|reacomp|reaeq|wwise|unity|素材|命名|ucs)/i.test(text)
      && /(为什么|怎么|如何|建议|思路|分析|原因|区别|解释|怎么办|好不好|可以吗|需要吗)/i.test(text);
  }

  function commandIntent(action, title, text, fallbackCount) {
    const category = categoryFromText(text);
    return {
      action,
      title,
      category,
      count: countFromText(text, fallbackCount),
      sendsCommand: true,
      plan: planFor(action, category)
    };
  }

  function planFor(action, category) {
    const label = nameBase(category);
    const plans = {
      [ACTIONS.play]: ["捕捉播放意图", "发送 transport play", "回读 REAPER 状态"],
      [ACTIONS.stop]: ["捕捉停止/暂停意图", "发送 transport stop", "保持项目不变"],
      [ACTIONS.record]: ["捕捉录音意图", "确认不会覆盖素材", "发送 record 命令"],
      [ACTIONS.track]: ["创建目标轨道", "写入游戏音频类别命名", "准备后续导入或处理"],
      [ACTIONS.variations]: ["保留原始 item", "复制非破坏式变体", `按 ${label}_## 命名`, "创建 ready region"],
      [ACTIONS.qa]: ["扫描峰值和听感风险", "给可疑 item 写 marker", "提供 ReaEQ/ReaComp 起点"],
      [ACTIONS.sfx]: ["解析音效类型和听感目标", "生成可试听占位变体", "准备导入 REAPER"],
      [ACTIONS.eq]: ["判断频段问题", "给 ReaEQ 起点", "把处理建议写入 item/marker"],
      [ACTIONS.comp]: ["判断瞬态和动态问题", "给 ReaComp 起点", "保留冲击力优先"],
      [ACTIONS.reverb]: ["判断空间距离和尾音", "给 pre-delay/decay 起点", "避免过湿"],
      [ACTIONS.render]: ["整理渲染 region", "生成导出命名", "等待确认后输出"],
      [ACTIONS.unity]: ["整理 Addressables 路径", "生成 region 和 CSV 草表", "保持可预览不覆盖"],
      [ACTIONS.wwise]: ["整理 Wwise Event/Switch/RTPC 口径", "生成交付 marker", "准备中间件表"],
      [ACTIONS.organize]: ["扫描轨道和 item 命名", "按类别归类", "写入 region/marker 辅助交付"],
      [ACTIONS.note]: ["记录当前创作判断", "不改动素材", "等待进一步执行指令"]
    };
    return plans[action] || plans[ACTIONS.note];
  }

  function buildCommand(prompt, intent) {
    return {
      id: nowId(),
      prompt,
      action: intent.action,
      agent: "web-embedded-feishu-reaper-agent",
      sendsCommand: true,
      skipAgent: true,
      params: {
        category: intent.category,
        count: intent.count || 1,
        nameBase: nameBase(intent.category),
        source: "REAPER 音频搭子 Web Agent",
        plan: intent.plan,
        syncMode: "auto-if-bridge-online"
      },
      createdAt: new Date().toISOString()
    };
  }

  function buildConversationPreview(prompt, intent) {
    return {
      id: nowId(),
      prompt,
      agent: "web-embedded-feishu-reaper-agent",
      action: intent.action,
      category: intent.category,
      sendsCommand: false,
      plan: intent.plan,
      createdAt: new Date().toISOString()
    };
  }

  function replyFor(prompt, intent) {
    if (intent.action === ACTIONS.chat) {
      if (/^(你好|您好|hello|hi|hey|在吗|嗨|哈喽)/i.test(prompt.trim())) {
        return "在，我是 REAPER 音频搭子。你可以直接跟我说声音目标，比如“脚步太软”“爆炸太糊”“帮我整理 Wwise 交付”，我会先给创作判断；如果听到明确的 REAPER 指令，我会自动捕捉成命令预览。";
      }
      return chatReply(prompt, intent);
    }

    if (intent.action === ACTIONS.diagnostic) {
      return [
        "这类问题我直接给检查步骤，不会生成音效命令。",
        "下载 demo 后，先运行 `bridge/start_live_bridge.bat` 或 `bridge/start_live_bridge.ps1`。浏览器打开 `http://127.0.0.1:8765/health`，看到 `bridge: true` 说明本机 bridge 在线。",
        "然后打开 REAPER，在 `Actions > Show action list... > ReaScript > Load` 里加载并运行 `bridge/reaforge_reaper_companion.lua`。回网页点 `检测 Bridge`，`Bridge=Online` 且 `REAPER Companion=Connected` 才算 companion 接稳。",
        "如果 `/health` 里已经能看到 `reaperVersion` 和 `project`，但页面仍显示 companion 未连接，说明旧版 Lua 心跳时间基准不一致。请关闭 bridge 窗口后重新运行 bat，再在 REAPER 里重新加载并运行新版 `reaforge_reaper_companion.lua`。",
        "最后发一个最小非破坏命令，比如“创建 1 个 UI click 占位 item”。如果右侧出现 payload、Bridge Result 有回执、REAPER 里出现 item 或 marker，这条链路就通了。"
      ].join("\n\n");
    }

    const categoryText = {
      footstep: "脚步",
      weapon: "武器",
      explosion: "爆炸/冲击",
      ambience: "环境声",
      ui: "UI",
      sfx: "SFX"
    }[intent.category] || "SFX";

    const intros = {
      [ACTIONS.play]: "收到，这是播放控制，我会把它当成 transport 命令捕捉。",
      [ACTIONS.stop]: "收到，这是停止/暂停控制，不会改动工程内容。",
      [ACTIONS.record]: "收到，这是录音控制。真实执行前我会尽量避免覆盖已有素材。",
      [ACTIONS.track]: `收到，这是轨道创建需求，我会按 ${categoryText} 类别准备命名。`,
      [ACTIONS.variations]: `我听懂了，你要解决的是 ${categoryText} 素材的重复感和可替换性，不是简单复制。`,
      [ACTIONS.qa]: `我听懂了，你现在关心 ${categoryText} 的峰值安全、糊度和复听定位。`,
      [ACTIONS.sfx]: `收到，你要的是能进流程的 ${categoryText} 占位声，先让项目当天能听到反馈。`,
      [ACTIONS.eq]: "我听懂了，这是听感修正。先判断频段，再给 ReaEQ 起点，不直接乱堆效果。",
      [ACTIONS.comp]: "我听懂了，这是动态和瞬态问题。会先保留冲击力，再给压缩起点。",
      [ACTIONS.reverb]: "我听懂了，这是空间距离和尾音问题。会先控制干湿比、pre-delay 和 decay。",
      [ACTIONS.render]: "收到，这是渲染/导出队列需求。我会先生成可预览队列，不覆盖文件。",
      [ACTIONS.unity]: "收到，这是 Unity 交付需求。我会整理 Addressables 路径、region 和表格口径。",
      [ACTIONS.wwise]: "收到，这是 Wwise 交付需求。我会整理 Event、Switch/State、RTPC 或 SoundBank 口径。",
      [ACTIONS.organize]: "收到，这是工程整理需求。我会先按轨道、item 名和 region 做归类。"
    };

    return [
      intros[intent.action] || "我已捕捉到一个可执行的 REAPER 意图。",
      `我已经自动生成命令预览：动作「${intent.title}」，类别「${categoryText}」，数量 ${intent.count || 1}。`,
      `计划是：${intent.plan.join(" -> ")}。`,
      "如果 bridge 在线，我会把这个 payload 同步给本机 REAPER；如果不在线，对话和演示仍然完整，命令会留在右侧预览。"
    ].join("\n\n");
  }

  function chatReply(prompt, intent) {
    const last = agentState.lastIntent;
    if (intent.category === "identity") {
      return "我是 REAPER 音频搭子，一个面向游戏音频工作的本地 Agent 演示入口。我不是单纯的提示词按钮：你可以正常问我问题，也可以直接说“播放当前工程”“脚步做 5 个变体”“爆炸查峰值”“整理 Wwise 交付”。普通问题我直接回答；涉及 REAPER 执行的内容，我会自动捕捉成右侧命令预览，bridge 在线时同步到真实 REAPER。";
    }

    if (intent.category === "capabilities") {
      return [
        "我能做三类事。",
        "第一，像创作搭子一样聊游戏音频：判断脚步、武器、UI、爆炸、环境声的听感问题，给 ReaEQ、ReaComp、空间处理、命名和交付建议。",
        "第二，自动捕捉 REAPER 指令：播放、停止、录音、新建轨、做变体、写 QA marker、生成占位音效、整理 region、Unity/Wwise 交付和渲染队列。",
        "第三，连接真实 REAPER：网页先生成 payload，bridge 在线时交给 Lua companion 执行；不在线时也能完整演示对话、计划和命令预览。"
      ].join("\n\n");
    }

    if (intent.category === "usage") {
      return [
        "最稳的演示方式是先把我当正常 Agent 聊。",
        "第一步，输入“你是谁”或“你能做什么”，证明它不是死按钮。第二步，输入“脚步太软，做 5 个石地变体”，右侧会自动出现 `create_variations` payload。第三步，输入“播放当前工程”或“爆炸太糊查峰值”，证明 REAPER 指令会被自动捕捉。",
        "如果现场要连真实 REAPER，再启动 `bridge/start_live_bridge.bat`，在 REAPER 里运行 `bridge/reaforge_reaper_companion.lua`。Bridge 只是同步层，不影响网页 Agent 先完成对话演示。"
      ].join("\n\n");
    }

    if (intent.category === "architecture") {
      return [
        "这套 demo 是两层结构：网页内置 Agent 负责即时对话、意图识别和命令预览；本机 bridge 负责把捕捉到的 REAPER payload 发给 Lua companion。",
        "Lua companion 在 REAPER 里常驻轮询 `bridge/runtime/command.txt`，执行后写 `result.txt` 和 `heartbeat.txt`。这样网页可以知道 bridge 是否在线、REAPER 是否接上、最近一次执行是否成功。",
        "下载包里也封装了 `local-agent/Feishu-to-REAPER-Agent-main`，用于展示真实本地 Agent 工程和人格规则；网页演示不依赖云端，也不会上传你的工程文件。"
      ].join("\n\n");
    }

    if (intent.category === "score") {
      return [
        "按评分维度讲，我会这样表达。",
        "完整性与价值：从自然语言需求，到声音判断、SFX 生成/素材试听、REAPER 命令预览、bridge 同步、QA marker、Unity/Wwise 交付，形成闭环，解决游戏音频重复操作和交付易错的问题。",
        "创新性：不是通用聊天机器人，而是把游戏音频语境、REAPER ReaScript、Web Audio SFX、素材库和中间件交付结合成一个垂直 Agent。",
        "技术实现性：前端即时 Agent、Python HTTP bridge、REAPER Lua companion、Web Audio 合成、真实音效试听和本地 Agent 工程封装，现场可以稳定演示，后续也能替换成更强 LLM。"
      ].join("\n\n");
    }

    if (intent.category === "reaper_intro") {
      return "REAPER 是一款很适合游戏音频制作的 DAW，强在轻量、可脚本化、批量编辑、region/marker 管理和 ReaScript 自动化。我的价值不是替代 REAPER，而是把“做变体、查峰值、整理命名、导出交付”这些重复动作变成自然语言可控的工作流。";
    }

    if (intent.category === "audio_advice") {
      const category = intent.audioCategory || categoryFromText(prompt);
      return audioAdviceReply(prompt, category);
    }

    if (intent.category === "thanks") {
      return "收到。我会保持在这个对话里，普通问题直接答；只要你说到明确的 REAPER 动作，我就自动捕捉成右侧命令预览。";
    }

    if (intent.category === "why_followup") {
      if (agentState.lastCommand) {
        const cmd = agentState.lastCommand;
        return `我这么判断是因为上一条已经被识别成「${agentState.lastIntent?.title || cmd.action}」：类别是 ${cmd.params.category}，数量是 ${cmd.params.count}。\n\n以游戏音频工作流看，先把需求拆成“素材类别、听感目标、交付动作”三件事，才能避免只给空泛建议。比如脚步变体要保留原始 item、做轻微 pitch/起点扰动、按 ${cmd.params.nameBase}_## 命名，再用 region 标出 ready 范围。\n\n你可以继续说“改成 3 个”“同步到 REAPER”“换成草地材质”，我会沿用这条上下文。`;
      }
      return "我可以展开，但需要先有一个具体上下文。你可以先给我一个声音问题，比如“脚步太软”或“爆炸太糊”，我会先判断原因，再给 REAPER 处理路径。";
    }

    if (intent.category === "status_followup") {
      if (!agentState.lastCommand) {
        return "目前还没有上一条 REAPER 命令。你可以先说“播放当前工程”或“脚步做 5 个变体”，我会生成 payload，再告诉你是否同步。";
      }
      return "上一条命令已经在网页里生成了预览。是否真正写进 REAPER，要看右侧 Bridge Result：如果显示“已同步到本机 Bridge”并且 REAPER companion 在线，REAPER 会轮询执行；如果显示 bridge 未启动，那它只是停留在网页 payload 演示，没有改工程。你也可以打开 `http://127.0.0.1:8765/health` 看 `reaperConnected`。";
    }

    if (intent.category === "context_followup") {
      if (agentState.lastCommand) {
        const cmd = agentState.lastCommand;
        return `我接着上一条说。当前上下文是「${agentState.lastIntent?.title || cmd.action}」，目标类别 ${cmd.params.category}，数量 ${cmd.params.count}。\n\n如果你想调整，我可以直接改 payload：比如“改成 3 个”“换成 UI”“加 QA marker”。如果你想执行，就说“同步到 REAPER”。`;
      }
      return "我会接上下文，但现在上一条还只是普通对话，没有可继续的 REAPER 命令。你可以先给一个具体声音任务。";
    }

    if (last?.sendsCommand) {
      return `我理解你是在接着上一个「${last.title}」往下聊。你可以告诉我想改数量、命名、材质、还是要不要同步到 REAPER；我会沿用上一次上下文继续处理。`;
    }

    return [
      "我理解你的问题了，但这句还没有明确到需要执行 REAPER。",
      "我先按游戏音频助手的方式回答：如果你是在聊素材，我可以帮你判断听感、命名、变体、QA 或交付；如果你是在下指令，直接说“播放”“做 5 个变体”“导出 Unity/Wwise”，我会自动捕捉。",
      "你也可以继续追问，我会沿着当前上下文接着聊，不会要求你每次重说一遍。"
    ].join("\n\n");
  }

  function audioAdviceReply(prompt, category) {
    const advice = {
      footstep: [
        "脚步“软”通常不是单一音量问题，更常见是瞬态不够、低中频太散、材质层缺少硬边。",
        "在 REAPER 里可以先试三个起点：ReaEQ 轻削 250-450 Hz 的浑浊，2-5 kHz 小幅补一点摩擦/石子边缘；再用很轻的 ReaComp 保留 attack，不要把落地瞬态压平；最后做 3-5 个 pitch 和起点轻微变化的 take，避免重复感。",
        "如果你想让我直接落到项目里，可以说“帮我做 5 个硬一点的石地脚步变体”。"
      ],
      explosion: [
        "爆炸“糊”多半是低中频堆积、尾音太长或瞬态和主体没有层次。",
        "处理起点：先查峰值和 clipping；ReaEQ 在 120-350 Hz 找堆积点轻削 2-4 dB；保留 40-90 Hz 的重量但别让它顶满；ReaComp 只抓 2-3 dB，attack 不要太短，否则冲击会塌。",
        "如果要执行，可以说“爆炸太糊，查峰值并标 marker”。"
      ],
      ui: [
        "UI 点击声太薄时，先别急着加大混响。它通常缺的是短促的身体感和清晰瞬态。",
        "可以叠一个很短的低中频 tick，控制在 60-120 ms 内；ReaEQ 轻补 1-3 kHz 的清晰度，削掉多余低频；尾音保持短，避免和菜单动画拖在一起。",
        "如果要做占位声，可以说“生成 3 个科幻 UI 确认点击声”。"
      ],
      weapon: [
        "武器挥砍不够狠，常见原因是 whoosh、impact 和尾部金属层没有分工。",
        "起点是把挥砍空气感放在前半段，impact 保留瞬态，金属尾音稍微错开；ReaComp 不要重压，必要时用 ReaEQ 在 3-6 kHz 控制刺耳。",
        "如果要落进 REAPER，可以说“武器挥砍冲击不够，给动态处理建议并标 marker”。"
      ],
      ambience: [
        "环境声要先判断它服务的是空间、情绪还是信息提示。太干会像素材贴图，太湿又容易糊掉定位。",
        "可以先用短 pre-delay 和受控 decay 做空间感，保留主体干声；循环类素材要检查头尾相位和噪声突变。",
        "如果要整理交付，可以说“把环境声整理成 loop region 并标注 Unity/Wwise 交付”。"
      ],
      sfx: [
        "这个声音问题我会先拆成瞬态、主体、尾音、频段和交付目标五块看。",
        "REAPER 里优先用原生工具起步：ReaEQ 清频段，ReaComp 控动态，必要时加短空间；命名和 region 同步按游戏事件来整理。",
        "你给我素材类型和目标听感，我就能继续收窄到具体参数。"
      ]
    };
    return (advice[category] || advice.sfx).join("\n\n");
  }

  function rememberTurn(prompt, intent, preview) {
    agentState.lastIntent = intent;
    if (preview?.sendsCommand) agentState.lastCommand = preview;
    agentState.turns.push({ prompt, intent: intent.title, sendsCommand: Boolean(preview?.sendsCommand) });
    if (agentState.turns.length > 8) agentState.turns.shift();
  }

  function scenarioFor(action) {
    if (action === ACTIONS.qa || action === ACTIONS.eq || action === ACTIONS.comp || action === ACTIONS.reverb) return "qa";
    if (action === ACTIONS.unity || action === ACTIONS.wwise || action === ACTIONS.render || action === ACTIONS.organize) return "export";
    if (action === ACTIONS.sfx) return "sfx";
    if (action === ACTIONS.diagnostic) return "prefs";
    return "variations";
  }

  function setBadge(text) {
    const badge = $("#liveModeBadge");
    if (badge) badge.textContent = text;
  }

  function appendLiveBubble(who, text) {
    const stream = $("#liveChatStream");
    if (!stream) {
      window.appendLiveMessage?.(who, text);
      return null;
    }
    const message = document.createElement("div");
    message.className = `live-message ${who}`;
    message.textContent = text;
    stream.append(message);
    stream.scrollTop = stream.scrollHeight;
    return message;
  }

  function updateBubble(bubble, text) {
    if (bubble) {
      bubble.textContent = text;
      const stream = $("#liveChatStream");
      if (stream) stream.scrollTop = stream.scrollHeight;
      return;
    }
    appendLiveBubble("agent", text);
  }

  async function askRealAgent(prompt) {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 140000);
    try {
      const response = await fetch(`${BRIDGE_URL}/agent-chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt, sessionId }),
        signal: controller.signal
      });
      let data = {};
      try {
        data = await response.json();
      } catch {
        data = {};
      }
      const answer = (data.answer || data.message || "").trim();
      if (!response.ok || !answer) {
        throw new Error(answer || `Local agent returned HTTP ${response.status}`);
      }
      return {
        ok: true,
        answer,
        agent: data.agent || {},
        health: data.health || {}
      };
    } finally {
      window.clearTimeout(timer);
    }
  }

  async function trySyncBridge(command) {
    try {
      const health = await fetch(`${BRIDGE_URL}/health`, { cache: "no-store" }).then((response) => response.json());
      if (!health?.bridge) {
        window.updateLiveResult?.("网页 Agent 已生成命令", "Bridge 未在线，未同步到 REAPER；演示对话不受影响。");
        return;
      }

      const response = await fetch(`${BRIDGE_URL}/command`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(command)
      });
      const data = await response.json();
      window.updateLiveResult?.(
        data.accepted ? "已同步到本机 Bridge" : "Bridge 未接受命令",
        data.message || "等待 REAPER Lua companion 轮询执行。"
      );
      window.checkLiveBridge?.({ silent: true });
    } catch {
      window.updateLiveResult?.("网页 Agent 已生成命令", "Bridge 未启动或不可访问；右侧 payload 可作为功能演示。");
    }
  }

  async function handleLiveSubmit(event) {
    const form = event.target.closest?.("#liveAgentForm");
    if (!form) return;
    event.preventDefault();
    event.stopPropagation();
    event.stopImmediatePropagation();

    const input = $("#liveAgentInput");
    const prompt = input?.value.trim();
    if (!prompt) return;

    const intent = inferIntent(prompt);
    const preview = intent.sendsCommand ? buildCommand(prompt, intent) : buildConversationPreview(prompt, intent);

    appendLiveBubble("user", prompt);
    const thinking = appendLiveBubble("agent", "我听到了，正在交给本机 Feishu-to-REAPER Agent 处理。");
    window.updateLivePreview?.({
      ...preview,
      agent: "feishu-reaper-agent-cli",
      status: "waiting-for-local-agent",
      bridgeEndpoint: `${BRIDGE_URL}/agent-chat`
    });
    setBadge("real-agent");
    window.updateLiveResult?.(
      "正在调用本机 Agent",
      "网页会把你的原话发给 D:\\7_DesignerSoftware\\Feishu-to-REAPER-Agent-main；涉及 REAPER 的意图再自动同步 bridge。"
    );

    let agentAnswer = "";
    let agentInfo = {};
    let agentStatus = "fallback";
    let agentHealth = null;
    try {
      const realAgent = await askRealAgent(prompt);
      agentAnswer = realAgent.answer;
      agentInfo = realAgent.agent || {};
      agentStatus = "answered";
      agentHealth = realAgent.health || null;
      updateBubble(thinking, agentAnswer);
      setBadge(intent.sendsCommand ? "real-agent + reaper" : "real-agent");
      window.updateLiveResult?.(
        "本机 Agent 已回复",
        agentInfo.projectDir ? `回答来自 ${agentInfo.projectDir}` : "回答来自本机 Feishu-to-REAPER Agent。"
      );
    } catch (error) {
      agentAnswer = replyFor(prompt, intent);
      updateBubble(thinking, `本机 Agent 暂时没有回到网页，我先用页面内置的降级逻辑接住这句：\n\n${agentAnswer}`);
      setBadge(intent.sendsCommand ? "fallback + reaper" : "fallback");
      window.updateLiveResult?.(
        "本机 Agent 未响应",
        `${error?.message || "请确认 bridge 已重启并包含 /agent-chat 接口。"}`
      );
    }

    const previewWithAgent = {
      ...preview,
      agent: "feishu-reaper-agent-cli",
      agentStatus,
      agentProjectDir: agentInfo.projectDir || "",
      agentAnswerPreview: agentAnswer.slice(0, 1200)
    };

    window.updateLivePreview?.(previewWithAgent);
    rememberTurn(prompt, intent, previewWithAgent);

    if (intent.plan) window.setPlan?.(intent.plan);
    if (intent.action !== ACTIONS.chat) window.setScenario?.(scenarioFor(intent.action), { runEffect: true });
    if (input) input.value = "";

    if (intent.sendsCommand) {
      window.updateLiveResult?.("已自动捕捉 REAPER 意图", "对话已由本机 Agent 回复；现在把 REAPER payload 写入 bridge。");
      trySyncBridge(previewWithAgent);
    } else if (agentHealth) {
      window.checkLiveBridge?.({ silent: true });
    }
  }

  function handleLiveInput(event) {
    if (event.target?.id !== "liveAgentInput") return;
    const prompt = event.target.value.trim();
    if (!prompt) return;
    const intent = inferIntent(prompt);
    setBadge(intent.sendsCommand ? "real-agent + capture" : "real-agent");
    window.updateLivePreview?.(intent.sendsCommand ? buildCommand(prompt, intent) : buildConversationPreview(prompt, intent));
  }

  function install() {
    const liveTitle = $(".live-chat-head strong");
    if (liveTitle) liveTitle.textContent = "REAPER 音频搭子 Live";
    const liveBadge = $("#liveModeBadge");
    if (liveBadge) liveBadge.textContent = "real-agent";
    const input = $("#liveAgentInput");
    if (input) {
      input.placeholder = "像聊天一样直接说：你是谁 / 我需要硬一点的脚步 / 播放当前工程 / 爆炸太糊帮我查峰值";
    }
    const stream = $("#liveChatStream");
    const first = stream?.querySelector(".live-message.agent");
    if (first) {
      first.textContent = "我在。这里会把你的原话交给本机 Feishu-to-REAPER Agent；普通问题由它回答，出现播放、变体、QA、EQ、导出、Unity/Wwise 交付这类 REAPER 意图时，我再自动捕捉成 payload 同步给 bridge。";
    }

    const liveSuggestions = $("#liveBuddySuggestions");
    if (liveSuggestions) {
      liveSuggestions.innerHTML = DEMO_PROMPTS.map((prompt) => `<button type="button">${prompt}</button>`).join("");
      liveSuggestions.onclick = (event) => {
        const button = event.target.closest("button");
        if (!button || !input) return;
        input.value = button.textContent.trim();
        input.dispatchEvent(new Event("input", { bubbles: true }));
        input.focus();
      };
    }

    document.addEventListener("submit", handleLiveSubmit, true);
    document.addEventListener("input", handleLiveInput, true);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", install);
  } else {
    install();
  }
})();
