(() => {
  "use strict";

  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => Array.from(document.querySelectorAll(selector));

  const quickPrompts = {
    variations: "这段脚步有点软，帮我按石地硬一点的方向做 5 个可替换变体，轻微随机 pitch，并同步到 REAPER",
    qa: "这个爆炸有点糊还容易顶峰，帮我扫峰值、标出可疑位置，并给一个不破坏冲击力的处理起点",
    prefs: "我想确认现在 bridge 和 REAPER 的 ReaScript 链路是否健康，顺手帮我打开相关设置排查",
    export: "把 UI 点击声整理成 Unity Addressables 交付队列，命名、region 和表格都先排好",
    sfx: "先做 3 个科幻 UI 确认点击声占位，短促清晰，可以试听并准备进 REAPER"
  };

  const suggestions = [
    "脚步有点软，做硬一点的石地变体",
    "爆炸糊在一起，查峰值和低中频堆积",
    "UI 点击声太薄，补一点身体感但别拖尾",
    "按我的素材库整理 Unity/Wwise 交付"
  ];

  const liveSuggestions = [
    "如何确认本机 bridge、Lua companion 和 REAPER 权限链路接稳？",
    "脚步有点软，做硬一点的石地变体",
    "爆炸糊在一起，查峰值和低中频堆积",
    "把 UI 点击声整理成 Unity/Wwise 交付"
  ];

  const actionLabels = {
    create_variations: "做素材变体",
    create_sfx_placeholder: "生成占位音效",
    qa_markers: "写入 QA marker",
    unity_handoff: "整理 Unity 交付",
    wwise_handoff: "整理 Wwise 交付",
    organize_project: "整理轨道与命名",
    agent_note: "记录创作判断"
  };

  const feishuBridgeUrl = "http://127.0.0.1:8765";

  function ready(callback) {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", callback);
    } else {
      callback();
    }
  }

  function classifyBuddyIntent(prompt) {
    const text = prompt.toLowerCase();
    const creativeCue = /(qa|peak|clip|clipping|爆|炸|冲击|糊|顶峰|过载|响度|削波|闷|乱|unity|addressable|addressables|wwise|waapi|event|rtpc|soundbank|导出|交付|表格|命名|region|csv|生成|合成|占位|placeholder|sfx|音效|click|点击|ui|科幻|魔法|脚步|footstep|变体|variation|随机|pitch|复制|版本|stone|grass|snow|材质|地面|武器|挥砍|ambience|环境)/i.test(text);

    if (/(bridge|reascript|lua|设置|偏好|连接|检测|健康|viewprefs|companion)/i.test(text) && !creativeCue) {
      return {
        key: "prefs",
        title: "Bridge 体检",
        action: "检查 REAPER 链路",
        diagnosis: "你现在要的不是创作处理，而是先确认本机 bridge、Lua companion 和 REAPER 权限链路有没有接稳。",
        reaperMove: "我会打开 ReaScript 相关设置，检查 companion 心跳，并把失败原因收敛到最短排查路径。",
        plan: [
          "先检测本地 bridge 是否在线，再读取 REAPER companion 心跳",
          "打开 ReaScript 偏好页，确认 Lua、脚本路径和扩展权限",
          "把可执行命令写成非破坏性检查，不碰工程素材",
          "如果 bridge 离线，保留命令预览，等你启动后继续发送"
        ]
      };
    }

    if (/(qa|peak|clip|clipping|爆|炸|冲击|糊|顶峰|过载|响度|削波|闷|乱)/i.test(text)) {
      return {
        key: "qa",
        title: "听感 QA",
        action: "找问题并加 marker",
        diagnosis: "我听懂了，你担心的是冲击素材的可读性和峰值安全，不只是单纯把音量调小。",
        reaperMove: "我会先标出可疑 item，再给 ReaEQ/ReaComp 的起点，避免一上来把爆炸的瞬态压塌。",
        plan: [
          "扫描爆炸、impact、weapon 类素材的峰值和命名线索",
          "把疑似 -1 dBFS 以上或听感糊的点写成 REAPER marker",
          "给低中频清理和压缩起点，保留瞬态冲击",
          "把 QA 结论回写到对话，方便你逐条复听"
        ]
      };
    }

    if (/(unity|addressable|addressables|wwise|waapi|event|rtpc|soundbank|导出|交付|表格|命名|region|csv)/i.test(text)) {
      return {
        key: "export",
        title: "交付整理",
        action: "整理命名与导出队列",
        diagnosis: "这更像交付前整理：你需要命名、region、引擎地址和中间件口径统一，而不是只渲染几个 wav。",
        reaperMove: "我会先把队列排出来，不覆盖文件；确认后再走渲染或写入 Unity/Wwise 表格。",
        plan: [
          "识别 UI、武器、脚步或环境声的事件类别",
          "统一 UCS 风格命名，创建可渲染 region",
          "生成 Unity Addressables 或 Wwise Event 的交付草表",
          "保留预览队列，避免误覆盖已有交付文件"
        ]
      };
    }

    if (/(生成|合成|占位|placeholder|sfx|音效|click|点击|ui|科幻|魔法|武器|挥砍|ambience|环境)/i.test(text)) {
      return {
        key: "sfx",
        title: "占位音效生成",
        action: "生成可试听占位声",
        diagnosis: "你要的是能进流程的占位声：先让设计和程序当天能听到反馈，再逐步替换成正式素材。",
        reaperMove: "我会把需求转成短促度、包络、材质和命名参数，生成可试听变体，并准备进 REAPER import queue。",
        plan: [
          "解析音效类型、材质、时长、瞬态和尾音目标",
          "生成 3 个可试听变体，并按游戏音频命名整理",
          "把选中版本加入 REAPER 导入队列或生成导入脚本",
          "记录生成参数，方便后续复用到同类事件"
        ]
      };
    }

    if (/(脚步|footstep|变体|variation|随机|pitch|复制|版本|stone|grass|snow|材质|地面)/i.test(text)) {
      return {
        key: "variations",
        title: "脚步变体",
        action: "做可替换变体",
        diagnosis: "你不是在要重复复制素材，而是在解决脚步重复感和材质可信度的问题。",
        reaperMove: "我会保留原始 item，复制出轻微 pitch、起点和位置扰动的版本，再按可交付命名排好。",
        plan: [
          "读取当前选中脚步 item 和 active take",
          "复制 5 个非破坏式变体，轻微随机 pitch、起点和时间位置",
          "按 FS_Footstep_Stone_Play_## 写入 take name",
          "创建 ready region，方便后续渲染或进中间件"
        ]
      };
    }

    return {
      key: "variations",
      title: "创作判断",
      action: "先理解意图",
      diagnosis: "我先把这句话当成创作需求来接：你可以继续描述听感、素材类型或交付目标，我会把它落到 REAPER 可执行步骤。",
      reaperMove: "如果你给出明确动作，我会再决定是做变体、查峰值、整理命名，还是只给制作建议。",
      plan: [
        "抓取你这句话里的素材类型、听感形容和交付目标",
        "先给可验证的制作判断，不编造素材状态",
        "能安全执行时再生成 REAPER 命令或 bridge payload",
        "缺关键信息时只追问一个最必要的问题"
      ]
    };
  }

  function composeBuddyReply(prompt, intent) {
    return [
      `${intent.diagnosis}`,
      `${intent.reaperMove}`,
      `我现在会按「${intent.title}」推进：先更新演示项目视图，再把步骤收敛成可执行计划。参数我先给起点，不把它说成唯一答案。`,
      `如果你后面导入自己的音效库，我会优先根据文件名、轨道、region 和当前选中 item 来判断，不需要你每次从头解释。`
    ].join("\n\n");
  }

  function composeLiveReply(command, bridgeState) {
    const intent = classifyBuddyIntent(command.prompt);
    const connected = Boolean(bridgeState?.reaperConnected);
    const bridge = Boolean(bridgeState?.bridge);
    const action = actionLabels[command.action] || intent.action;
    const connectionLine = connected
      ? "Bridge 和 REAPER companion 都在线，我会把命令写入本机队列，REAPER 轮询后会同步到项目里。"
      : bridge
        ? "Bridge 在线，但 REAPER companion 还没心跳。我先把命令排进本地队列，你在 REAPER 里运行 companion 后就能接上。"
        : "现在没检测到本地 bridge。我先把创作判断和命令预览摆出来，启动 bridge 后可以直接重发。";

    return [
      intent.diagnosis,
      `我把它翻译成「${action}」：素材类型 ${command.params.category}，数量 ${command.params.count}，命名基准 ${command.params.nameBase}。`,
      connectionLine
    ].join("\n\n");
  }

  function isBridgeDiagnosticQuestion(prompt) {
    const text = prompt.toLowerCase();
    const asksForSteps = /(如何|怎么|怎样|告诉我|请你告诉|下载.*demo|安装包|确认|检查|验证|接稳|排查|运行步骤|使用步骤|how|verify|check|setup|run|diagnose)/i.test(text);
    const bridgeTopic = /(bridge|lua|companion|reaper|reascript|权限|链路|本机|连接|心跳|demo)/i.test(text);
    return asksForSteps && bridgeTopic;
  }

  function isCorrectionPrompt(prompt) {
    return /(答非所问|不是我想要|不对|你没懂|认真修改|wrong|not what i want)/i.test(prompt);
  }

  function bridgeDiagnosticPreview(prompt) {
    return {
      type: "bridge_diagnostic_help",
      sendsCommand: false,
      prompt,
      healthUrl: "http://127.0.0.1:8765/health",
      checks: [
        "启动 bridge/start_live_bridge.bat 或 bridge/start_live_bridge.ps1",
        "访问 /health，确认 bridge=true",
        "在 REAPER Actions 中运行 bridge/reaforge_reaper_companion.lua",
        "回到页面点击检测 Bridge，确认 REAPER Companion=Connected",
        "发送一个最小非破坏命令，确认 Bridge Result 和 REAPER 项目变化"
      ]
    };
  }

  function composeBridgeDiagnosticAnswer() {
    return [
      "对，这种问题应该直接给你验证步骤，不应该被翻译成创作命令。",
      "下载并解压 demo 后，先双击 `bridge/start_live_bridge.bat`。如果你用 PowerShell，也可以运行 `bridge/start_live_bridge.ps1`。然后在浏览器打开 `http://127.0.0.1:8765/health`，看到 `bridge: true` 就说明本机 HTTP bridge 在线。",
      "接着打开 REAPER，在 `Actions > Show action list... > ReaScript > Load` 里加载并运行 `bridge/reaforge_reaper_companion.lua`。回到网页的 `REAPER 音频搭子 Live`，点击 `检测 Bridge`；`Bridge` 显示 `Online`，`REAPER Companion` 显示 `Connected`，才算 Lua companion 接上。",
      "权限链路看三处：REAPER 的 `Preferences > Plug-ins > ReaScript` 能正常打开；`bridge/runtime/heartbeat.txt` 会持续更新；`bridge/runtime/result.txt` 没有 Lua 或路径错误。如果 companion 一直 Offline，优先重跑 Lua companion，再检查 bridge 文件夹路径有没有被移动。",
      "最后做一个最小闭环测试：在 Live 输入“创建 1 个 UI click 占位 item”。如果右侧 Command Preview 生成 payload，Bridge Result 显示已发送或 REAPER 已回执，并且 REAPER 项目里出现 item/marker，说明 bridge、Lua companion 和 REAPER 权限链路已经接稳。"
    ].join("\n\n");
  }

  function composeCorrectionAnswer() {
    return [
      "收到，你这个输入是在纠正我，不是新的音效制作任务。",
      "我现在会停下，不发送 bridge 命令，也不生成素材 payload。后面我会先判断你是在问“运行/排查步骤”还是在要求“实际改 REAPER 工程”；只有后者才会进入执行链路。",
      "如果你要确认 demo 下载后的连接状态，直接问“如何确认 bridge、Lua companion 和 REAPER 接稳”，我会给检查步骤，而不是再说素材类型和数量。"
    ].join("\n\n");
  }

  function setBuddyMood(text) {
    const mood = $("#buddyMood");
    if (mood) mood.textContent = text;
    const pulse = $("#buddyPulse");
    if (pulse) pulse.textContent = "listening";
  }

  function tuneCopy() {
    const chatTitle = $(".chat-header strong");
    if (chatTitle) chatTitle.textContent = "REAPER 音频搭子";
    const chatLabel = $(".chat-header .label");
    if (chatLabel) chatLabel.textContent = "自然对话";
    const bridgeStatus = $("#bridgeStatus");
    if (bridgeStatus) bridgeStatus.textContent = "会聊，也能动 REAPER";

    const chatInput = $("#chatInput");
    if (chatInput) {
      chatInput.value = quickPrompts.variations;
      chatInput.placeholder = "直接说听感、素材类型或交付目标，例如：脚步有点软，帮我做石地变体";
    }

    const liveTitle = $(".live-chat-head strong");
    if (liveTitle) liveTitle.textContent = "REAPER 音频搭子 Live";
    const liveLabel = $(".live-chat-head .label");
    if (liveLabel) liveLabel.textContent = "真实本机对话";
    const liveBadge = $("#liveModeBadge");
    if (liveBadge) liveBadge.textContent = "Bridge-aware";
    const liveInput = $("#liveAgentInput");
    if (liveInput) {
      liveInput.placeholder = "直接说要做的声音目标，例如：这段爆炸太糊，帮我查峰值、标 marker，并同步到 REAPER";
    }

    Object.entries(quickPrompts).forEach(([key, prompt]) => {
      const button = $(`.prompt-bank [data-scenario="${key}"]`);
      if (button) {
        button.dataset.buddyPrompt = prompt;
      }
    });

    const buttonLabels = {
      variations: "脚步变体",
      qa: "听感 QA",
      prefs: "Bridge 体检",
      export: "交付整理",
      sfx: "占位音效"
    };
    Object.entries(buttonLabels).forEach(([key, label]) => {
      const button = $(`.prompt-bank [data-scenario="${key}"]`);
      if (button) button.textContent = label;
    });
  }

  function replaceInitialMessages() {
    const chatStream = $("#chatStream");
    if (chatStream && !chatStream.dataset.buddyTuned) {
      const agentMessages = $$("#chatStream .message.agent");
      if (agentMessages[0]) {
        agentMessages[0].textContent =
          "我在。当前演示项目我会按 6 条轨、14 个 item、3 个 region 的状态来理解：你说听感和交付目标，我判断是做变体、查峰值、整理命名，还是写入 REAPER。";
      }
      if (agentMessages[1]) {
        agentMessages[1].textContent =
          "先拿 stone footstep 当例子：你可以直接说“脚步有点软，做硬一点的石地变体”，我会给判断、计划，并更新项目视图。";
      }
      chatStream.dataset.buddyTuned = "1";
    }

    const liveStream = $("#liveChatStream");
    if (liveStream && !liveStream.dataset.buddyTuned) {
      const first = liveStream.querySelector(".live-message.agent");
      if (first) {
        first.textContent =
          "我在这儿。你可以像跟同事说话一样描述声音问题；我会先判断创作意图，再检测 bridge 和 REAPER companion，能执行就同步到真实项目。";
      }
      liveStream.dataset.buddyTuned = "1";
    }
  }

  function installBuddyContext() {
    const chatPanel = $(".chat-panel");
    const stream = $("#chatStream");
    if (chatPanel && stream && !$("#buddyContext")) {
      const context = document.createElement("div");
      context.id = "buddyContext";
      context.className = "buddy-context";
      context.innerHTML = `
        <div>
          <strong>接入 feishu-reaper-agent 人格</strong>
          <span id="buddyMood">先听你的声音目标，再决定建议、追问或执行。</span>
        </div>
        <span id="buddyPulse">ready</span>
      `;
      chatPanel.insertBefore(context, stream);
    }

    const promptBank = $(".prompt-bank");
    if (promptBank && !$("#buddySuggestions")) {
      const strip = document.createElement("div");
      strip.id = "buddySuggestions";
      strip.className = "buddy-suggestions";
      strip.setAttribute("aria-label", "自然语言示例");
      strip.innerHTML = suggestions.map((prompt) => `<button type="button">${prompt}</button>`).join("");
      promptBank.after(strip);
      strip.addEventListener("click", (event) => {
        const button = event.target.closest("button");
        if (!button) return;
        const input = $("#chatInput");
        const form = $("#chatForm");
        if (input) input.value = button.textContent.trim();
        form?.requestSubmit();
      });
    }

    const liveForm = $("#liveAgentForm");
    if (liveForm && !$("#liveBuddySuggestions")) {
      const strip = document.createElement("div");
      strip.id = "liveBuddySuggestions";
      strip.className = "buddy-suggestions live-buddy-suggestions";
      strip.setAttribute("aria-label", "Live Agent 自然语言示例");
      strip.innerHTML = liveSuggestions.map((prompt) => `<button type="button">${prompt}</button>`).join("");
      liveForm.before(strip);
      strip.addEventListener("click", (event) => {
        const button = event.target.closest("button");
        if (!button) return;
        const input = $("#liveAgentInput");
        if (input) {
          const prompt = button.textContent.trim();
          input.value = isBridgeDiagnosticQuestion(prompt) ? prompt : `${prompt}，如果 bridge 在线就同步到 REAPER`;
          input.dispatchEvent(new Event("input", { bubbles: true }));
          input.focus();
        }
      });
    }
  }

  function handleChatSubmit(event) {
    event.preventDefault();
    event.stopImmediatePropagation();

    const input = $("#chatInput");
    const prompt = input?.value.trim();
    if (!prompt) return;

    if (isBridgeDiagnosticQuestion(prompt)) {
      setBuddyMood("这是运行/排查问题，我会直接给检查步骤，不执行 REAPER 命令。");
      window.appendMessage?.("user", prompt);
      window.setPlan?.(bridgeDiagnosticPreview(prompt).checks);
      window.appendMessage?.("agent", composeBridgeDiagnosticAnswer());
      return;
    }

    if (isCorrectionPrompt(prompt)) {
      setBuddyMood("收到纠正，停止执行类推断。");
      window.appendMessage?.("user", prompt);
      window.appendMessage?.("agent", composeCorrectionAnswer());
      return;
    }

    const intent = classifyBuddyIntent(prompt);
    setBuddyMood(`听到「${intent.action}」意图，正在把它落成 REAPER 步骤。`);

    window.appendMessage?.("user", prompt);
    window.setScenario?.(intent.key, { runEffect: true });
    if (input) input.value = prompt;
    window.setPlan?.(intent.plan);
    window.appendMessage?.("agent", composeBuddyReply(prompt, intent));
  }

  function handlePromptBankClick(event) {
    const button = event.target.closest("[data-scenario]");
    if (!button || !button.closest(".prompt-bank")) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    const prompt = button.dataset.buddyPrompt || quickPrompts[button.dataset.scenario] || button.textContent.trim();
    const input = $("#chatInput");
    if (input) input.value = prompt;
    handleChatSubmit(event);
  }

  function enrichLiveCommand(command, intent) {
    command.agentMode = "feishu_core";
    command.agentProject = "local-agent/Feishu-to-REAPER-Agent-main";
    command.params.intentTitle = intent.title;
    command.params.agentPersona = "REAPER 音频搭子";
    command.params.reaperMove = intent.reaperMove;
    command.params.plan = intent.plan;
    return command;
  }

  async function sendFeishuLiveCommand(command) {
    window.updateLivePreview?.(command);
    const bridgeState = window.checkLiveBridge
      ? await window.checkLiveBridge({ silent: true })
      : await fetch(`${feishuBridgeUrl}/health`, { cache: "no-store" }).then((response) => response.json()).catch(() => ({ bridge: false }));

    if (!bridgeState?.bridge) {
      window.updateLiveResult?.("Bridge 离线", "网页已经封装真实 Feishu-to-REAPER Agent，但浏览器需要先连上本机 bridge 才能调用它。");
      window.appendLiveMessage?.(
        "agent",
        "我不在网页里硬编回答了。要调用真实 `Feishu-to-REAPER-Agent-main`，先运行 `bridge/start_live_bridge.bat`；bridge 在线后，这句话会交给本地 Agent CLI，再由它决定回答和 REAPER 执行。"
      );
      return;
    }

    try {
      const response = await fetch(`${feishuBridgeUrl}/command`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(command)
      });
      const data = await response.json();
      const agent = data.agent || {};
      const answer = agent.answer || agent.message || data.message || "本地 Agent 已处理，但没有返回文本。";
      window.updateLiveResult?.(
        data.accepted ? "Feishu Agent 已接管" : "Bridge 拒绝命令",
        agent.ok === false ? `Agent 内核返回异常：${agent.message || "请检查依赖、.env 或 API key。"}` : "回答来自 local-agent/Feishu-to-REAPER-Agent-main。"
      );
      window.appendLiveMessage?.("agent", answer);
      setTimeout(() => window.checkLiveBridge?.({ silent: true }), 900);
    } catch (error) {
      window.updateLiveResult?.("发送失败", "Bridge 连接中断，未能调用真实 Feishu-to-REAPER Agent。");
      window.appendLiveMessage?.("agent", "发送到本机 bridge 失败。请确认 `bridge/start_live_bridge.bat` 还在运行。");
    }
  }

  function handleLiveSubmit(event) {
    event.preventDefault();
    event.stopImmediatePropagation();

    const input = $("#liveAgentInput");
    const prompt = input?.value.trim();
    if (!prompt) return;

    window.appendLiveMessage?.("user", prompt);

    if (isBridgeDiagnosticQuestion(prompt)) {
      const preview = bridgeDiagnosticPreview(prompt);
      $("#liveModeBadge") && ($("#liveModeBadge").textContent = "diagnostic help");
      window.updateLivePreview?.(preview);
      window.updateLiveResult?.("说明类问题", "未发送 bridge 命令。这里直接回答如何验证本机链路。");
      window.appendLiveMessage?.("agent", composeBridgeDiagnosticAnswer());
      return;
    }

    if (isCorrectionPrompt(prompt)) {
      $("#liveModeBadge") && ($("#liveModeBadge").textContent = "已停止执行");
      window.updateLivePreview?.({
        type: "conversation_repair",
        sendsCommand: false,
        prompt
      });
      window.updateLiveResult?.("已停止", "这是对回答质量的纠正，不会发送 bridge 命令。");
      window.appendLiveMessage?.("agent", composeCorrectionAnswer());
      return;
    }

    const intent = classifyBuddyIntent(prompt);
    const command = enrichLiveCommand(window.buildLiveCommand(prompt), intent);
    $("#liveModeBadge") && ($("#liveModeBadge").textContent = "Feishu core");
    window.updateLivePreview?.(command);
    sendFeishuLiveCommand(command);
  }

  function overrideLiveReply() {
    window.liveActionLabel = (action) => actionLabels[action] || action;
    window.liveAgentReply = (command, bridgeState) => composeLiveReply(command, bridgeState);
  }

  function interceptForms() {
    const chatForm = $("#chatForm");
    if (chatForm && !chatForm.dataset.buddyIntercepted) {
      chatForm.dataset.buddyIntercepted = "1";
      chatForm.addEventListener("submit", handleChatSubmit, true);
    }

    const promptBank = $(".prompt-bank");
    if (promptBank && !promptBank.dataset.buddyIntercepted) {
      promptBank.dataset.buddyIntercepted = "1";
      promptBank.addEventListener("click", handlePromptBankClick, true);
    }

    const liveForm = $("#liveAgentForm");
    if (liveForm && !liveForm.dataset.buddyIntercepted) {
      liveForm.dataset.buddyIntercepted = "1";
      liveForm.addEventListener("submit", handleLiveSubmit, true);
    }

    const liveInput = $("#liveAgentInput");
    if (liveInput && !liveInput.dataset.buddyListening) {
      liveInput.dataset.buddyListening = "1";
      liveInput.addEventListener("input", () => {
        const prompt = liveInput.value.trim();
        if (!prompt) return;
        if (isBridgeDiagnosticQuestion(prompt)) {
          $("#liveModeBadge") && ($("#liveModeBadge").textContent = "diagnostic help");
          window.updateLivePreview?.(bridgeDiagnosticPreview(prompt));
          return;
        }
        const intent = classifyBuddyIntent(prompt);
        $("#liveModeBadge") && ($("#liveModeBadge").textContent = intent.title);
      });
    }
  }

  ready(() => {
    tuneCopy();
    installBuddyContext();
    replaceInitialMessages();
    overrideLiveReply();
    interceptForms();
  });
})();
