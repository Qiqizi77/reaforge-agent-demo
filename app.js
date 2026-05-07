const scenarios = {
  variations: {
    prompt: "把选中的 footstep 做 5 个变体，轻微随机音高和时间，并按 UCS 命名",
    title: "Footstep variation batch",
    scriptName: "reaforge_variations.lua",
    bridgeStatus: "Bridge healthy",
    metrics: ["节省 26 分钟", "命名错误 -80%"],
    reply:
      "我会基于当前选中的脚步素材创建 5 个非破坏式变体，轻微随机 pitch 与位置，并把 take 名称改成可交付的 UCS 风格。",
    plan: [
      "读取当前选中 media item 和 active take",
      "复制 item 并应用微小 pitch / position 随机扰动",
      "按 FS_Footstep_Stone_Play_## 写入 take 名称",
      "创建 region 标记并刷新 arrange 视图"
    ],
    code: `-- ReaForge Agent: footstep variation batch
reaper.Undo_BeginBlock()

local src = reaper.GetSelectedMediaItem(0, 0)
if not src then
  reaper.ShowMessageBox("Select one footstep item first.", "ReaForge Agent", 0)
  return
end

local src_pos = reaper.GetMediaItemInfo_Value(src, "D_POSITION")
local src_len = reaper.GetMediaItemInfo_Value(src, "D_LENGTH")
local track = reaper.GetMediaItemTrack(src)

math.randomseed(os.time())
for i = 1, 5 do
  local copy = reaper.AddMediaItemToTrack(track)
  reaper.SetMediaItemInfo_Value(copy, "D_POSITION", src_pos + (i * (src_len + 0.08)))
  reaper.SetMediaItemInfo_Value(copy, "D_LENGTH", src_len)

  local take = reaper.GetActiveTake(src)
  if take then
    local new_take = reaper.AddTakeToMediaItem(copy)
    reaper.SetMediaItemTakeInfo_Value(new_take, "D_PITCH", (math.random(-25, 25) / 100))
    reaper.GetSetMediaItemTakeInfo_String(
      new_take,
      "P_NAME",
      string.format("FS_Footstep_Stone_Play_%02d", i),
      true
    )
  end
end

reaper.AddProjectMarker2(0, true, src_pos, src_pos + 4.0, "FS_stone_variations_ready", -1, 0)
reaper.UpdateArrange()
reaper.Undo_EndBlock("ReaForge Agent - create footstep variations", -1)`,
    effect: "variations"
  },
  qa: {
    prompt: "扫描当前会话，找出爆炸音效峰值过高的素材并加标记",
    title: "Peak QA scan",
    scriptName: "reaforge_peak_qa.lua",
    bridgeStatus: "Analysis queued",
    metrics: ["节省 18 分钟", "返工风险 -65%"],
    reply:
      "我会把爆炸相关 item 放入 QA 队列，标记疑似过峰位置，并为每个问题点生成可点击 marker，方便音频设计师复听。",
    plan: [
      "遍历 Weapons 轨道中的 explosion / impact 素材",
      "调用本地分析器读取峰值与余量",
      "超过 -1 dBFS 的 item 写入红色 marker",
      "把结果摘要回填到 Agent 会话"
    ],
    code: `-- ReaForge Agent: peak QA markers
reaper.Undo_BeginBlock()

local project = 0
local qa_color = reaper.ColorToNative(235, 114, 90) | 0x1000000

for i = 0, reaper.CountMediaItems(project) - 1 do
  local item = reaper.GetMediaItem(project, i)
  local take = reaper.GetActiveTake(item)
  local _, take_name = reaper.GetSetMediaItemTakeInfo_String(take, "P_NAME", "", false)

  if take_name:lower():find("exp") then
    local pos = reaper.GetMediaItemInfo_Value(item, "D_POSITION")
    -- Demo uses an analysis service result. Live bridge would pass measured peak_db.
    local peak_db = -0.3
    if peak_db > -1.0 then
      reaper.AddProjectMarker2(project, false, pos, 0, "QA peak: " .. take_name, -1, qa_color)
    end
  end
end

reaper.UpdateArrange()
reaper.Undo_EndBlock("ReaForge Agent - mark peak QA issues", -1)`,
    effect: "qa"
  },
  prefs: {
    prompt: "打开 REAPER 的 ReaScript 设置，并准备 Bridge 健康检查",
    title: "Bridge preference check",
    scriptName: "reaforge_bridge_health.lua",
    bridgeStatus: "Prefs opened",
    metrics: ["排障 4 步合 1", "配置遗漏 -70%"],
    reply:
      "我会打开 REAPER 偏好设置中的 ReaScript 页面，并检查 Lua、扩展权限、脚本路径和 Bridge 心跳状态。",
    plan: [
      "调用 ViewPrefs 定位 ReaScript 设置页",
      "检查脚本路径与 bridge bootstrap 是否存在",
      "发送 heartbeat 并记录 REAPER 版本",
      "输出可复制的排障摘要"
    ],
    code: `-- ReaForge Agent: open REAPER ReaScript preferences
reaper.Undo_BeginBlock()

-- Open Preferences to the ReaScript page when bridge setup needs inspection.
reaper.ViewPrefs(-1, "Plug-ins/ReaScript")

local version = reaper.GetAppVersion()
reaper.ShowConsoleMsg("ReaForge Bridge heartbeat OK\\n")
reaper.ShowConsoleMsg("REAPER version: " .. version .. "\\n")

reaper.Undo_EndBlock("ReaForge Agent - open ReaScript preferences", -1)`,
    effect: "prefs"
  },
  export: {
    prompt: "把 UI 点击声整理成 Unity Addressables 导出队列，并生成交接表",
    title: "Unity handoff queue",
    scriptName: "reaforge_unity_handoff.lua",
    bridgeStatus: "Export staged",
    metrics: ["交接快 3 倍", "漏配风险 -75%"],
    reply:
      "我会整理 UI 点击声的命名、region、渲染目标和 Unity Addressables 表，导出前先展示队列，不直接覆盖文件。",
    plan: [
      "识别 UI 轨道上的 confirm / back / hover 事件",
      "按 UI_Click_Menu_Action_## 规范重命名",
      "创建渲染 region 与导出队列",
      "生成 Unity Addressables CSV 草案"
    ],
    code: `-- ReaForge Agent: Unity Addressables handoff
reaper.Undo_BeginBlock()

local rows = { "address,file,category,loop" }
local project = 0

for i = 0, reaper.CountMediaItems(project) - 1 do
  local item = reaper.GetMediaItem(project, i)
  local take = reaper.GetActiveTake(item)
  local _, name = reaper.GetSetMediaItemTakeInfo_String(take, "P_NAME", "", false)

  if name:lower():find("ui_") then
    local pos = reaper.GetMediaItemInfo_Value(item, "D_POSITION")
    local len = reaper.GetMediaItemInfo_Value(item, "D_LENGTH")
    local clean = name:gsub("%s+", "_")
    reaper.AddProjectMarker2(project, true, pos, pos + len, clean .. "_render", -1, 0)
    rows[#rows + 1] = "Audio/UI/" .. clean .. "," .. clean .. ".wav,UI,false"
  end
end

reaper.ShowConsoleMsg(table.concat(rows, "\\n") .. "\\n")
reaper.UpdateArrange()
reaper.Undo_EndBlock("ReaForge Agent - stage Unity handoff", -1)`,
    effect: "export"
  },
  sfx: {
    prompt: "生成 3 个科幻 UI 确认点击声，短促清脆，下载 WAV 并加入 REAPER 导入队列",
    title: "AI generated SFX import",
    scriptName: "reaforge_import_generated_sfx.lua",
    bridgeStatus: "SFX ready",
    metrics: ["从 20 分钟到 20 秒", "占位音效当天可用"],
    reply:
      "我会把需求转成合成参数，在本地生成可播放 WAV 变体，按游戏音频命名规范写入素材清单，并准备 REAPER 导入脚本。",
    plan: [
      "解析音效类型、时长、瞬态、音高包络与噪声层",
      "用本地 Web Audio 合成 3 个 WAV 变体",
      "按 SFX_UI_Confirm_SciFi_## 命名并生成下载链接",
      "把选中变体加入 REAPER import queue"
    ],
    code: `-- ReaForge Agent: import generated SFX into REAPER
reaper.Undo_BeginBlock()

local track = reaper.GetSelectedTrack(0, 0)
if not track then
  track = reaper.GetTrack(0, 0)
end

-- Live app writes the generated WAV to a local cache, then passes the path here.
local generated_wav = "C:/ReaForge/cache/SFX_UI_Confirm_SciFi_01.wav"
local cursor = reaper.GetCursorPosition()

reaper.InsertMedia(generated_wav, 0)
local item = reaper.GetSelectedMediaItem(0, 0)
if item then
  local take = reaper.GetActiveTake(item)
  if take then
    reaper.GetSetMediaItemTakeInfo_String(take, "P_NAME", "SFX_UI_Confirm_SciFi_01", true)
  end
  reaper.AddProjectMarker2(0, true, cursor, cursor + 0.45, "generated_sfx_imported", -1, 0)
end

reaper.UpdateArrange()
reaper.Undo_EndBlock("ReaForge Agent - import generated SFX", -1)`,
    effect: "sfx"
  }
};

const initialMessages = [
  {
    who: "agent",
    text: "Bridge 已连接。已读取当前 REAPER 项目：6 条轨道、14 个 media items、3 个 region。"
  }
];

let activeScenario = "variations";

const projectAudioLibrary = {
  footstep: {
    src: "assets/audio/footstep_ejimas1.ogg",
    label: "Footstep stone / material sample",
    source: "OpenGameArt CC0 footstep"
  },
  weapon: {
    src: "assets/audio/weapon_swish.wav",
    label: "Weapon swish / blade movement",
    source: "OpenGameArt CC0 swish pack"
  },
  explosion: {
    src: "assets/audio/explosion_chunky.mp3",
    label: "Chunky explosion tail",
    source: "OpenGameArt CC0 explosion"
  },
  ambience: {
    src: "assets/audio/ambience_crickets_cc0.mp3",
    label: "Loopable night ambience",
    source: "OpenGameArt CC0 ambience"
  },
  ui: {
    src: "assets/audio/ui_click.wav",
    label: "UI confirm click",
    source: "OpenGameArt CC0 UI click"
  },
  generated: {
    src: "assets/audio/ui_click.wav",
    label: "Generated SFX import preview",
    source: "Demo cache / replaceable library asset"
  }
};

const gameAudioDesignerPack = {
  gameAudio: {
    title: "Game Audio Principles",
    scenario: "variations",
    source: "knowledge/GameAudioDesigner/game-audio/SKILL.md",
    bullets: [
      "把 Music / SFX / Ambient / UI / Voice 分成不同策略，避免所有声音抢同一优先级。",
      "用 Voice > Player SFX > Enemy SFX > Music > Ambient 的层级处理通道竞争。",
      "对脚步、武器、UI 这类高频素材至少准备 3-5 个变体，避免重复疲劳。",
      "按 Attack / Body / Tail / Sweetener 分层描述复杂音效，方便 Agent 生成拆解计划。"
    ],
    chat:
      "已加载 GameAudioDesigner 的 game-audio 原则。我会按音频类别、优先级、混音层级和反模式检查当前 REAPER 项目：脚步做 3-5 个变体，爆炸触发短暂 duck，UI 保持非 3D 且即时反馈。",
    plan: [
      "按 Music / SFX / Ambient / UI / Voice 分类当前轨道",
      "用优先级层级处理通道竞争和 ducking",
      "为高频 SFX 生成 3-5 个可交付变体",
      "按 Attack / Body / Tail / Sweetener 记录设计意图"
    ]
  },
  procedural: {
    title: "Procedural Audio",
    scenario: "sfx",
    source: "knowledge/GameAudioDesigner/procedural-audio/SKILL.md",
    bullets: [
      "用合成、噪声、包络、滤波和随机调制快速生成 UI、脚步、冲击、科幻类素材。",
      "参数映射要服务游戏输入，例如材质、速度、冲击力度、距离和状态。",
      "Web Audio / 引擎音频回调里避免阻塞 I/O、锁、热路径分配和不可控日志。",
      "验证生成结果时检查削波、DC offset、包络点击、走样和最坏情况 voice count。"
    ],
    chat:
      "已加载 procedural-audio 方法库。我会把自然语言需求拆成可控合成参数，并用 SFX Lab 的 envelope、frequency、modulation、filter、footstep dynamics 做可试听原型。",
    plan: [
      "读取需求中的素材角色、材质、速度和冲击力度",
      "选择 SFXR / Footsteppr 或混合采样策略",
      "暴露可解释参数而不是只给黑盒结果",
      "渲染后检查峰值、削波、时长和可重复随机种子"
    ]
  },
  wwise: {
    title: "Wwise Integration",
    scenario: "export",
    source: "knowledge/GameAudioDesigner/wwise/SKILL.md",
    bullets: [
      "Event 是游戏触发 Wwise 行为的契约，导出时必须保留名称或 ID 一致性。",
      "Init.bnk 需要先于其他 SoundBanks；包含 bus、States、Switches、RTPC 等全局信息。",
      "RTPC 用于连续参数，States 用于全局条件，Switches 用于材质、武器、天气等离散替换。",
      "WAAPI 适合编辑器内自动化，真实集成要区分 Authoring 操作和运行时操作。"
    ],
    chat:
      "已加载 Wwise 集成清单。我会把当前素材交付转换成 Event、SoundBank、Switch、RTPC 和 WAAPI 边界说明，避免只导出 WAV 而没有运行时契约。",
    plan: [
      "定义 Event 命名和 SoundBank 归属",
      "确认 Init.bnk 与内容 bank 的加载顺序",
      "为脚步材质使用 Switch，为强度/距离使用 RTPC",
      "生成 Unity/Wwise 交接表并列出 WAAPI 可自动化边界"
    ]
  }
};

const laneAudioFallback = {
  footsteps: "footstep",
  weapons: "weapon",
  ambience: "ambience",
  ui: "ui",
  sfx: "generated"
};

const importedAudioUrls = [];

const projectAudition = {
  audio: new Audio(),
  key: "footstep",
  clip: null,
  isPlaying: false
};

projectAudition.audio.preload = "auto";

const qs = (selector) => document.querySelector(selector);
const qsa = (selector) => Array.from(document.querySelectorAll(selector));

function escapeHtml(value) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function appendMessage(who, text) {
  const stream = qs("#chatStream");
  const message = document.createElement("div");
  message.className = `message ${who}`;
  message.textContent = text;
  stream.append(message);
  stream.scrollTop = stream.scrollHeight;
}

function setPlan(plan) {
  qs("#planList").innerHTML = plan.map((step) => `<li>${escapeHtml(step)}</li>`).join("");
}

function renderKnowledgePack(key = "gameAudio") {
  const pack = gameAudioDesignerPack[key] || gameAudioDesignerPack.gameAudio;
  const title = qs("#knowledgeTitle");
  const bullets = qs("#knowledgeBullets");
  if (title) title.textContent = pack.title;
  if (bullets) bullets.innerHTML = pack.bullets.map((item) => `<li>${escapeHtml(item)}</li>`).join("");
  qsa("[data-knowledge]").forEach((button) => button.classList.toggle("active", button.dataset.knowledge === key));
}

function applyKnowledgePack(key) {
  const pack = gameAudioDesignerPack[key] || gameAudioDesignerPack.gameAudio;
  renderKnowledgePack(key);
  setScenario(pack.scenario, { runEffect: true });
  setPlan(pack.plan);
  appendMessage("user", `应用 GameAudioDesigner/${key} 到当前项目`);
  appendMessage("agent", `${pack.chat} 原始文档已封装在 ${pack.source}。`);
}

function clipAudioKey(clip) {
  if (!clip) return "footstep";
  const lane = clip.closest(".lane")?.dataset.lane;
  return clip.dataset.audio || laneAudioFallback[lane] || "ui";
}

function annotateClip(clip) {
  const asset = projectAudioLibrary[clipAudioKey(clip)];
  clip.tabIndex = 0;
  clip.setAttribute("role", "button");
  clip.title = asset ? `${clip.textContent.trim()} · ${asset.label} · click to audition` : "Click to audition";
}

function updateAuditionStatus(message) {
  const status = qs("#assetAuditionStatus");
  if (!status) return;
  const clipName = projectAudition.clip?.textContent?.trim() || "FS_stone_base_01";
  const asset = projectAudioLibrary[projectAudition.key];
  status.textContent = message || `Selected ${clipName} · ${asset?.label || "library asset"} · ${asset?.source || "local library"}`;
}

function setTransportPlaying(isPlaying) {
  projectAudition.isPlaying = isPlaying;
  qsa(".transport .play").forEach((button) => button.classList.toggle("is-playing", isPlaying));
  qsa(".timeline .clip.playing").forEach((clip) => clip.classList.remove("playing"));
  if (isPlaying && projectAudition.clip) projectAudition.clip.classList.add("playing");
}

function selectProjectClip(clip, options = {}) {
  if (!clip) return;
  qsa(".timeline .clip.selected").forEach((item) => item.classList.remove("selected"));
  clip.classList.add("selected");
  projectAudition.clip = clip;
  projectAudition.key = clipAudioKey(clip);
  updateAuditionStatus();
  if (options.play) playProjectAudio({ restart: true });
}

function playProjectAudio(options = {}) {
  const asset = projectAudioLibrary[projectAudition.key] || projectAudioLibrary.ui;
  if (!asset) return;
  if (projectAudition.audio.dataset.key !== projectAudition.key) {
    projectAudition.audio.src = asset.src;
    projectAudition.audio.dataset.key = projectAudition.key;
  }
  if (options.restart) {
    try {
      projectAudition.audio.currentTime = 0;
    } catch {}
  }
  projectAudition.audio
    .play()
    .then(() => {
      setTransportPlaying(true);
      updateAuditionStatus(`Playing ${projectAudition.clip?.textContent?.trim() || asset.label} · ${asset.label}`);
    })
    .catch(() => {
      updateAuditionStatus("Browser blocked autoplay. Click a clip once, then press Play again.");
    });
}

function stopProjectAudio(options = {}) {
  projectAudition.audio.pause();
  if (options.reset !== false) {
    try {
      projectAudition.audio.currentTime = 0;
    } catch {}
  }
  setTransportPlaying(false);
  updateAuditionStatus("Stopped. Select another clip or press Play to audition the current asset.");
}

function rewindProjectAudio() {
  try {
    projectAudition.audio.currentTime = 0;
  } catch {}
  updateAuditionStatus("Rewound current asset to start.");
  if (projectAudition.isPlaying) playProjectAudio({ restart: true });
}

function refreshProjectAudition() {
  qsa(".timeline .clip").forEach(annotateClip);
  if (!qs(".timeline .clip.selected")) {
    selectProjectClip(qs(".timeline .clip"));
  } else {
    projectAudition.clip = qs(".timeline .clip.selected");
    projectAudition.key = clipAudioKey(projectAudition.clip);
    updateAuditionStatus();
  }
}

function classifyAudioFile(filename) {
  const lower = filename.toLowerCase();
  if (/(foot|step|fs_|walk|run|脚步|脚步声)/i.test(lower)) return "footstep";
  if (/(swish|sword|blade|weapon|slash|hit|刀|剑|武器)/i.test(lower)) return "weapon";
  if (/(explosion|explode|boom|impact|exp_|爆炸)/i.test(lower)) return "explosion";
  if (/(amb|loop|forest|night|wind|rain|cricket|环境|氛围)/i.test(lower)) return "ambience";
  if (/(ui|click|confirm|select|button|菜单|点击)/i.test(lower)) return "ui";
  return "generated";
}

function importAudioLibrary(files) {
  const audioFiles = Array.from(files || []).filter((file) => file.type.startsWith("audio/") || /\.(wav|mp3|ogg|m4a|flac)$/i.test(file.name));
  if (!audioFiles.length) {
    updateAuditionStatus("No audio files selected. Import accepts WAV, MP3, OGG, M4A and browser-supported audio.");
    return;
  }
  const mapped = {};
  audioFiles.forEach((file) => {
    const key = classifyAudioFile(file.name);
    const objectUrl = URL.createObjectURL(file);
    importedAudioUrls.push(objectUrl);
    projectAudioLibrary[key] = {
      src: objectUrl,
      label: `Imported library asset: ${file.name}`,
      source: "Local user audio library"
    };
    mapped[key] = file.name;
  });
  refreshProjectAudition();
  const summary = Object.entries(mapped).map(([key, name]) => `${key}: ${name}`).join(" / ");
  updateAuditionStatus(`Imported ${audioFiles.length} audio file(s). Agent mapped ${summary}.`);
  appendMessage("agent", `已导入 ${audioFiles.length} 个本地音效，Agent 已按文件名映射到 Project View：${summary}`);
}

function initProjectAudition() {
  qs("#timeline")?.addEventListener("click", (event) => {
    const clip = event.target.closest(".clip");
    if (clip) selectProjectClip(clip, { play: true });
  });
  qs("#timeline")?.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" && event.key !== " ") return;
    const clip = event.target.closest(".clip");
    if (!clip) return;
    event.preventDefault();
    selectProjectClip(clip, { play: true });
  });
  qs('[data-transport="play"]')?.addEventListener("click", () => playProjectAudio({ restart: true }));
  qs('[data-transport="rewind"]')?.addEventListener("click", rewindProjectAudio);
  qs('[data-transport="stop"]')?.addEventListener("click", () => stopProjectAudio());
  qs("#importAudioLibrary")?.addEventListener("click", () => qs("#audioLibraryInput")?.click());
  qs("#audioLibraryInput")?.addEventListener("change", (event) => importAudioLibrary(event.target.files));
  projectAudition.audio.addEventListener("ended", () => {
    setTransportPlaying(false);
    updateAuditionStatus("Playback finished. The selected clip remains ready for another audition.");
  });
  refreshProjectAudition();
}

function setScenario(key, options = {}) {
  const scenario = scenarios[key] || scenarios.variations;
  activeScenario = key;
  document.querySelector(".product-shell").dataset.mode = key;
  qs("#intentTitle").textContent = scenario.title;
  qs("#scriptName").textContent = scenario.scriptName;
  qs("#scriptOutput").textContent = scenario.code;
  qs("#bridgeStatus").textContent = scenario.bridgeStatus;
  qs("#metricTime").textContent = scenario.metrics[0];
  qs("#metricRisk").textContent = scenario.metrics[1];
  qs("#chatInput").value = scenario.prompt;
  setPlan(scenario.plan);
  qsa("[data-scenario]").forEach((button) => {
    button.classList.toggle("active", button.dataset.scenario === key && button.classList.contains("tool-pill"));
  });
  if (options.runEffect) {
    runEffect(scenario.effect);
  }
}

function resetTimeline() {
  qsa(".clip.new").forEach((clip) => clip.remove());
  qsa(".clip.warning").forEach((clip) => clip.classList.remove("warning"));
  qs("#markerLayer").innerHTML = "";
  const modal = qs(".prefs-modal");
  if (modal) modal.remove();
}

function createClip(lane, className, left, width, text, audioKey) {
  const clip = document.createElement("span");
  clip.className = `clip ${className} new`;
  clip.style.setProperty("--left", left);
  clip.style.setProperty("--width", width);
  clip.dataset.audio = audioKey || laneAudioFallback[lane] || "ui";
  clip.textContent = text;
  annotateClip(clip);
  qs(`[data-lane="${lane}"]`).append(clip);
}

function addMarker(left, label) {
  const marker = document.createElement("span");
  marker.className = "marker";
  marker.style.left = left;
  marker.dataset.label = label;
  qs("#markerLayer").append(marker);
}

function runEffect(effect) {
  resetTimeline();
  if (effect === "variations") {
    ["28%", "37%", "46%", "55%", "64%"].forEach((left, index) => {
      createClip("footsteps", index % 2 ? "teal" : "sage", left, "8.5%", `FS_stone_${String(index + 1).padStart(2, "0")}`, "footstep");
    });
    addMarker("9%", "ready");
  }
  if (effect === "qa") {
    qsa('[data-lane="weapons"] .clip').forEach((clip) => {
      if (clip.textContent.toLowerCase().includes("exp")) clip.classList.add("warning");
    });
    addMarker("62%", "peak -0.3dB");
  }
  if (effect === "prefs") {
    const modal = document.createElement("div");
    modal.className = "prefs-modal";
    modal.innerHTML = `<strong>Preferences / Plug-ins / ReaScript</strong><span>Lua enabled, script path detected, bridge heartbeat returned in 34 ms.</span>`;
    qs(".timeline").append(modal);
  }
  if (effect === "export") {
    createClip("ui", "amber", "45%", "13%", "UI_hover_01", "ui");
    createClip("ui", "sage", "29%", "13%", "UI_select_01", "ui");
    addMarker("29%", "Unity/UI");
    addMarker("63%", "Addressable");
    addMarker("79%", "Addressable");
  }
  if (effect === "sfx") {
    createClip("sfx", "teal", "30%", "10%", "SFX_UI_Confirm_01", "generated");
    createClip("sfx", "amber", "43%", "10%", "SFX_UI_Confirm_02", "generated");
    createClip("sfx", "sage", "56%", "10%", "SFX_UI_Confirm_03", "generated");
    addMarker("30%", "generated");
    addMarker("56%", "import queue");
  }
  refreshProjectAudition();
}

function inferScenario(prompt) {
  const lower = prompt.toLowerCase();
  if (/(qa|峰值|爆炸|peak|响度|过高)/i.test(lower)) return "qa";
  if (/(设置|preferences|prefs|viewprefs|bridge|桥接|reascript)/i.test(lower)) return "prefs";
  if (/(unity|wwise|address|导出|交接|整理|addressables)/i.test(lower)) return "export";
  if (/(生成|合成|sfx|音效|wav|刀剑|魔法)/i.test(lower)) return "sfx";
  return "variations";
}

function runConversation(prompt) {
  const scenarioKey = inferScenario(prompt);
  const scenario = scenarios[scenarioKey];
  appendMessage("user", prompt);
  setScenario(scenarioKey, { runEffect: true });
  appendMessage("agent", scenario.reply);
}

function copyScript() {
  const text = qs("#scriptOutput").textContent;
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(text);
  }
  qs("#copyScript").animate(
    [
      { transform: "scale(1)" },
      { transform: "scale(0.92)" },
      { transform: "scale(1)" }
    ],
    { duration: 180 }
  );
}

const sfxPresetPrompts = {
  ui: "生成一个科幻 UI 确认点击声，短促、清脆、适合背包按钮",
  footstep: "生成 3 个石板脚步声，轻微厚重，适合角色移动占位",
  sword: "生成一个刀剑挥砍音效，前段有空气切割感，尾部带一点金属亮度",
  magic: "生成一个魔法释放提示音，明亮、上扬、有粒子感，适合技能准备完成"
};

let sfxState = {
  assets: [],
  currentIndex: 0,
  objectUrl: "",
  audioContext: null
};

function inferSfxSpec(prompt, intensity) {
  const lower = prompt.toLowerCase();
  let type = "ui";
  if (/脚步|footstep|stone|石/.test(lower)) type = "footstep";
  if (/刀|剑|sword|slash|挥砍/.test(lower)) type = "sword";
  if (/魔法|magic|spell|技能|粒子/.test(lower)) type = "magic";

  const labels = {
    ui: ["UI micro interaction", "SFX_UI_Confirm_SciFi"],
    footstep: ["Footstep material variation", "SFX_Footstep_Stone"],
    sword: ["Weapon slash transient", "SFX_Weapon_Sword_Slash"],
    magic: ["Magic spell tonal shimmer", "SFX_Magic_Ready"]
  };

  return {
    type,
    intensity,
    intent: `${labels[type][0]} / intensity ${intensity}`,
    nameBase: labels[type][1]
  };
}

function envelopeAt(t, duration, attack = 0.012, release = 3.8) {
  const a = Math.min(1, t / attack);
  const d = Math.exp(-release * t / duration);
  return a * d;
}

function pseudoNoise(index, seed) {
  const value = Math.sin((index + 1) * (seed * 12.9898 + 78.233)) * 43758.5453;
  return (value - Math.floor(value)) * 2 - 1;
}

function synthesizeSfx(spec, variant) {
  const sampleRate = 44100;
  const intensity = spec.intensity / 100;
  const durations = { ui: 0.32, footstep: 0.48, sword: 0.62, magic: 0.86 };
  const duration = durations[spec.type] + variant * 0.035;
  const length = Math.floor(sampleRate * duration);
  const samples = new Float32Array(length);
  const seed = 17 + variant * 13 + Math.floor(spec.intensity);

  for (let i = 0; i < length; i += 1) {
    const t = i / sampleRate;
    const n = pseudoNoise(i, seed);
    let value = 0;

    if (spec.type === "ui") {
      const sweep = 980 + variant * 70 - t * 1350;
      const body = Math.sin(2 * Math.PI * Math.max(220, sweep) * t);
      const ping = Math.sin(2 * Math.PI * (1760 + variant * 90) * t) * Math.exp(-16 * t);
      value = body * envelopeAt(t, duration, 0.004, 7.4) + ping * 0.36 + n * Math.exp(-42 * t) * 0.2;
    }

    if (spec.type === "footstep") {
      const thump = Math.sin(2 * Math.PI * (72 - t * 35 + variant * 5) * t) * Math.exp(-11 * t);
      const grit = n * Math.exp(-7.2 * t) * (t < 0.22 ? 1 : 0.35);
      value = thump * 1.15 + grit * 0.42;
    }

    if (spec.type === "sword") {
      const sweep = n * Math.sin(Math.PI * Math.min(1, t / duration)) * Math.exp(-2.8 * t);
      const metal =
        Math.sin(2 * Math.PI * (1450 + variant * 110) * t) * Math.exp(-7.5 * t) +
        Math.sin(2 * Math.PI * (2650 + variant * 80) * t) * Math.exp(-10.5 * t);
      value = sweep * 0.72 + metal * 0.22;
    }

    if (spec.type === "magic") {
      const f1 = 330 + variant * 18 + t * 310;
      const shimmer =
        Math.sin(2 * Math.PI * f1 * t) * 0.48 +
        Math.sin(2 * Math.PI * (f1 * 1.5) * t) * 0.26 +
        Math.sin(2 * Math.PI * (f1 * 2.05) * t) * 0.13;
      const sparkle = n * Math.sin(2 * Math.PI * (18 + variant * 2) * t) * 0.16;
      value = shimmer * envelopeAt(t, duration, 0.04, 2.1) + sparkle * Math.exp(-1.8 * t);
    }

    samples[i] = value * (0.25 + intensity * 0.55);
  }

  let peak = 0.001;
  for (const sample of samples) {
    peak = Math.max(peak, Math.abs(sample));
  }
  const gain = 0.92 / peak;
  for (let i = 0; i < samples.length; i += 1) {
    samples[i] *= gain;
  }

  return { samples, sampleRate, duration };
}

function encodeWav(samples, sampleRate) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const writeString = (offset, text) => {
    for (let i = 0; i < text.length; i += 1) view.setUint8(offset + i, text.charCodeAt(i));
  };

  writeString(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  writeString(8, "WAVE");
  writeString(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeString(36, "data");
  view.setUint32(40, samples.length * 2, true);

  let offset = 44;
  for (const sample of samples) {
    const clamped = Math.max(-1, Math.min(1, sample));
    view.setInt16(offset, clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff, true);
    offset += 2;
  }

  return new Blob([buffer], { type: "audio/wav" });
}

function drawWaveform(asset) {
  const canvas = qs("#sfxWaveform");
  if (!canvas || !asset) return;
  const ctx = canvas.getContext("2d");
  const { width, height } = canvas;
  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = "#111312";
  ctx.fillRect(0, 0, width, height);

  ctx.strokeStyle = "rgba(246, 241, 232, 0.08)";
  ctx.lineWidth = 1;
  for (let x = 0; x < width; x += 48) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, height);
    ctx.stroke();
  }

  ctx.strokeStyle = "#31c6c4";
  ctx.lineWidth = 2;
  ctx.beginPath();
  const step = Math.max(1, Math.floor(asset.samples.length / width));
  for (let x = 0; x < width; x += 1) {
    let min = 1;
    let max = -1;
    for (let j = 0; j < step; j += 1) {
      const sample = asset.samples[x * step + j] || 0;
      min = Math.min(min, sample);
      max = Math.max(max, sample);
    }
    ctx.moveTo(x, height / 2 + min * height * 0.42);
    ctx.lineTo(x, height / 2 + max * height * 0.42);
  }
  ctx.stroke();

  ctx.fillStyle = "rgba(242, 173, 60, 0.86)";
  ctx.font = "700 14px sans-serif";
  ctx.fillText(`${asset.name}.wav`, 18, 28);
}

function setCurrentSfx(index) {
  const asset = sfxState.assets[index];
  if (!asset) return;
  sfxState.currentIndex = index;
  drawWaveform(asset);

  if (sfxState.objectUrl) URL.revokeObjectURL(sfxState.objectUrl);
  sfxState.objectUrl = URL.createObjectURL(asset.blob);
  const download = qs("#downloadSfx");
  download.href = sfxState.objectUrl;
  download.download = `${asset.name}.wav`;

  qsa(".asset-item").forEach((item, itemIndex) => item.classList.toggle("active", itemIndex === index));
}

function renderSfxAssets() {
  const list = qs("#sfxAssetList");
  list.innerHTML = sfxState.assets
    .map(
      (asset, index) => `
        <div class="asset-item ${index === sfxState.currentIndex ? "active" : ""}">
          <div>
            <strong>${escapeHtml(asset.name)}</strong>
            <span>${asset.type} / ${asset.duration.toFixed(2)}s / WAV</span>
          </div>
          <button type="button" data-sfx-index="${index}" aria-label="试听 ${escapeHtml(asset.name)}">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7Z" /></svg>
          </button>
        </div>`
    )
    .join("");

  qsa("[data-sfx-index]").forEach((button) => {
    button.addEventListener("click", () => {
      setCurrentSfx(Number(button.dataset.sfxIndex));
      playCurrentSfx();
    });
  });
}

function updateSfxHandoff(spec) {
  qs("#sfxIntent").textContent = spec.intent;
  qs("#sfxHandoff").innerHTML = [
    `AI 将需求归类为 ${spec.type}，选择对应合成器策略`,
    `生成 ${sfxState.assets.length} 个变体，统一命名为 ${spec.nameBase}_##`,
    "当前变体可下载为 WAV，也可加入 REAPER 导入队列"
  ]
    .map((item) => `<li>${escapeHtml(item)}</li>`)
    .join("");
}

function generateSfxAssets() {
  const prompt = qs("#sfxPrompt").value.trim();
  const intensity = Number(qs("#sfxIntensity").value);
  const variations = Number(qs("#sfxVariations").value);
  const spec = inferSfxSpec(prompt, intensity);
  const assets = [];

  for (let i = 0; i < variations; i += 1) {
    const audio = synthesizeSfx(spec, i + 1);
    const blob = encodeWav(audio.samples, audio.sampleRate);
    assets.push({
      ...audio,
      blob,
      type: spec.type,
      name: `${spec.nameBase}_${String(i + 1).padStart(2, "0")}`
    });
  }

  sfxState.assets = assets;
  sfxState.currentIndex = 0;
  updateSfxHandoff(spec);
  renderSfxAssets();
  setCurrentSfx(0);
  appendMessage("agent", `SFX Lab 已生成 ${assets.length} 个 ${spec.type} WAV 变体，可播放、下载或加入 REAPER 队列。`);
}

function playCurrentSfx() {
  const asset = sfxState.assets[sfxState.currentIndex];
  if (!asset) return;
  const AudioContextClass = window.AudioContext || window.webkitAudioContext;
  if (!AudioContextClass) return;
  sfxState.audioContext ||= new AudioContextClass();
  const buffer = sfxState.audioContext.createBuffer(1, asset.samples.length, asset.sampleRate);
  buffer.copyToChannel(asset.samples, 0);
  const source = sfxState.audioContext.createBufferSource();
  source.buffer = buffer;
  source.connect(sfxState.audioContext.destination);
  source.start();
}

function sendSfxToReaperQueue() {
  const asset = sfxState.assets[sfxState.currentIndex];
  if (!asset) return;
  setScenario("sfx", { runEffect: true });
  appendMessage("user", `把 ${asset.name}.wav 加入 REAPER 导入队列`);
  appendMessage("agent", `${asset.name}.wav 已进入 import queue。真实客户端会把 WAV 缓存路径传给 reaper.InsertMedia。`);
  qs("#demo").scrollIntoView({ behavior: "smooth", block: "start" });
}

function initSfxLab() {
  if (!qs("#generateSfx")) return;
  qsa("[data-sfx-preset]").forEach((button) => {
    button.addEventListener("click", () => {
      const preset = button.dataset.sfxPreset;
      qs("#sfxPrompt").value = sfxPresetPrompts[preset];
      qsa("[data-sfx-preset]").forEach((item) => item.classList.toggle("active", item === button));
    });
  });

  qs("#sfxIntensity").addEventListener("input", (event) => {
    qs("#sfxIntensityValue").textContent = event.target.value;
  });
  qs("#sfxVariations").addEventListener("input", (event) => {
    qs("#sfxVariationsValue").textContent = event.target.value;
  });
  qs("#generateSfx").addEventListener("click", generateSfxAssets);
  qs("#playSfx").addEventListener("click", playCurrentSfx);
  qs("#sendSfxToReaper").addEventListener("click", sendSfxToReaperQueue);

  qsa('[data-sfx-preset="ui"]').forEach((button) => button.classList.add("active"));
  generateSfxAssets();
}

const liveBridgeUrl = "http://127.0.0.1:8765";
let liveBridgeTimer = null;

function appendLiveMessage(who, text) {
  const stream = qs("#liveChatStream");
  if (!stream) return;
  const message = document.createElement("div");
  message.className = `live-message ${who}`;
  message.textContent = text;
  stream.append(message);
  stream.scrollTop = stream.scrollHeight;
}

function liveCategoryFromPrompt(prompt) {
  const lower = prompt.toLowerCase();
  if (/(footstep|脚步|走路|跑步|stone|grass|snow|gravel|地面|材质)/i.test(lower)) return "footstep";
  if (/(weapon|sword|blade|slash|hit|impact|刀|剑|武器|挥砍|受击)/i.test(lower)) return "weapon";
  if (/(explosion|boom|爆炸|冲击|炸裂)/i.test(lower)) return "explosion";
  if (/(ambience|ambient|wind|rain|forest|cricket|环境|氛围|风|雨|森林)/i.test(lower)) return "ambience";
  if (/(ui|click|button|confirm|select|菜单|按钮|点击|确认|选择)/i.test(lower)) return "ui";
  return "sfx";
}

function liveClassifyPrompt(prompt) {
  const lower = prompt.toLowerCase();
  if (/(wwise|soundbank|rtpc|switch|state|waapi|event|bank|事件|声音银行|切换|开关)/i.test(lower)) return "wwise_handoff";
  if (/(unity|addressable|addressables|导出|交付|handoff|csv)/i.test(lower)) return "unity_handoff";
  if (/(qa|peak|clip|clipping|峰值|削波|检查|扫描|过载)/i.test(lower)) return "qa_markers";
  if (/(变体|variation|random|随机|复制|duplicate|多版本)/i.test(lower)) return "create_variations";
  if (/(整理|organize|命名|rename|轨道|track|分类|归类)/i.test(lower)) return "organize_project";
  if (/(生成|合成|sfx|音效|声音|占位|placeholder|wav|ui|脚步|武器|爆炸|环境)/i.test(lower)) return "create_sfx_placeholder";
  return "agent_note";
}

function liveCountFromPrompt(prompt, fallback) {
  const match = prompt.match(/(\d+)\s*(个|条|种|variants?|items?)?/i);
  if (!match) return fallback;
  return Math.max(1, Math.min(12, Number(match[1])));
}

function liveNameBase(category) {
  const names = {
    footstep: "FS_Footstep_Stone_Play",
    weapon: "WP_Sword_Slash_Agent",
    explosion: "EXP_Impact_Agent",
    ambience: "AMB_Loop_Agent",
    ui: "UI_Click_Agent",
    sfx: "SFX_Agent_Generated"
  };
  return names[category] || names.sfx;
}

function buildLiveCommand(prompt) {
  const action = liveClassifyPrompt(prompt);
  const category = liveCategoryFromPrompt(prompt);
  const fallbackCount = action === "create_variations" ? 5 : 3;
  return {
    id: `cmd-${Date.now()}`,
    prompt,
    action,
    params: {
      category,
      count: liveCountFromPrompt(prompt, fallbackCount),
      nameBase: liveNameBase(category),
      source: "ReaForge Live Agent",
      marker: action === "agent_note" ? "Agent request note" : "agent_generated"
    },
    createdAt: new Date().toISOString()
  };
}

function liveActionLabel(action) {
  const labels = {
    create_variations: "创建游戏音效变体",
    create_sfx_placeholder: "创建游戏音效占位素材",
    qa_markers: "写入 QA marker",
    unity_handoff: "生成 Unity 交付标记",
    wwise_handoff: "生成 Wwise 交付标记",
    organize_project: "整理轨道与命名",
    agent_note: "记录 Agent 需求 marker"
  };
  return labels[action] || action;
}

function liveAgentReply(command, bridgeState) {
  const connected = bridgeState?.reaperConnected;
  const bridge = bridgeState?.bridge;
  const status = connected ? "我会立刻同步到 REAPER。" : bridge ? "Bridge 在线，但 REAPER companion 还没有心跳；命令会先进入本地队列。" : "Bridge 未连接；我先给出计划，等 bridge 启动后可一键执行。";
  return [
    `你刚才输入：${command.prompt}`,
    `Agent 理解为：${liveActionLabel(command.action)}，素材类型 ${command.params.category}，数量 ${command.params.count}。`,
    status
  ].join("\n");
}

function updateLivePreview(command) {
  const preview = qs("#liveCommandPreview");
  if (!preview) return;
  preview.textContent = JSON.stringify(command, null, 2);
}

function updateLiveStatus(data) {
  const bridgeStatus = qs("#liveBridgeStatus");
  const bridgeDetail = qs("#liveBridgeDetail");
  const reaperStatus = qs("#liveReaperStatus");
  const reaperDetail = qs("#liveReaperDetail");
  if (!bridgeStatus || !reaperStatus) return;

  if (!data?.bridge) {
    bridgeStatus.textContent = "Offline";
    bridgeDetail.textContent = "未检测到本地 bridge。运行 bridge/start_live_bridge.ps1 后再检测。";
    reaperStatus.textContent = "Unknown";
    reaperDetail.textContent = "等待 bridge 在线后读取 REAPER 心跳。";
    return;
  }

  bridgeStatus.textContent = "Online";
  bridgeDetail.textContent = `HTTP bridge 已连接：${liveBridgeUrl}`;
  reaperStatus.textContent = data.reaperConnected ? "Connected" : "Offline";
  reaperDetail.textContent = data.reaperConnected
    ? `REAPER ${data.reaperVersion || ""} 心跳正常，项目：${data.project || "Untitled"}`
    : "Bridge 在线，但 REAPER companion Lua 未运行或心跳超时。";
}

function updateLiveResult(title, body) {
  const resultTitle = qs("#liveResultTitle");
  const resultBody = qs("#liveResultBody");
  if (resultTitle) resultTitle.textContent = title;
  if (resultBody) resultBody.textContent = body;
}

async function checkLiveBridge(options = {}) {
  try {
    const response = await fetch(`${liveBridgeUrl}/health`, { cache: "no-store" });
    const data = await response.json();
    updateLiveStatus(data);
    if (data.lastResult) {
      updateLiveResult(data.lastResult.ok ? "REAPER 已回执" : "REAPER 执行失败", data.lastResult.message || "No message");
    }
    if (!options.silent) {
      appendLiveMessage("agent", data.reaperConnected ? "Bridge 与 REAPER companion 都已连接，可以执行真实 ReaScript 命令。" : "Bridge 在线，但 REAPER companion 未连接。请在 REAPER 中运行 bridge/reaforge_reaper_companion.lua。");
    }
    return data;
  } catch {
    const data = { bridge: false, reaperConnected: false };
    updateLiveStatus(data);
    if (!options.silent) appendLiveMessage("agent", "没有检测到本地 bridge。请运行 bridge/start_live_bridge.ps1，再点击检测。");
    return data;
  }
}

async function sendLiveCommand(command) {
  updateLivePreview(command);
  const bridgeState = await checkLiveBridge({ silent: true });
  appendLiveMessage("agent", liveAgentReply(command, bridgeState));
  if (!bridgeState.bridge) {
    updateLiveResult("未发送", "Bridge 离线。命令已在右侧生成，启动本地 bridge 后可重新发送。");
    return;
  }

  try {
    const response = await fetch(`${liveBridgeUrl}/command`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(command)
    });
    const data = await response.json();
    updateLiveResult(data.accepted ? "已发送到 Bridge" : "Bridge 拒绝命令", data.message || "等待 REAPER companion 轮询执行。");
    appendLiveMessage("agent", data.message || "命令已写入本地 bridge 队列。");
    setTimeout(() => checkLiveBridge({ silent: true }), 900);
  } catch {
    updateLiveResult("发送失败", "Bridge 连接中断，命令未写入。");
    appendLiveMessage("agent", "发送到 bridge 失败。请确认本地 bridge 仍在运行。");
  }
}

function initLiveAgent() {
  if (!qs("#liveAgentForm")) return;
  const input = qs("#liveAgentInput");
  const seed = input.value.trim() || input.placeholder;
  updateLivePreview(buildLiveCommand(seed));
  appendLiveMessage("agent", "Live Agent 就绪。我会先回答你的自然语言输入，再尝试通过本机 bridge 同步到真实 REAPER。");

  input.addEventListener("input", () => {
    const prompt = input.value.trim() || input.placeholder;
    updateLivePreview(buildLiveCommand(prompt));
  });

  qs("#liveAgentForm").addEventListener("submit", (event) => {
    event.preventDefault();
    const prompt = input.value.trim();
    if (!prompt) return;
    const command = buildLiveCommand(prompt);
    appendLiveMessage("user", prompt);
    sendLiveCommand(command);
  });

  qs("#checkLiveBridge").addEventListener("click", () => checkLiveBridge());
  qs("#openBridgeDocs").addEventListener("click", () => {
    appendLiveMessage("agent", "运行步骤：1. 双击 bridge/start_live_bridge.ps1 启动本地 HTTP bridge。2. 在 REAPER Actions 里运行 bridge/reaforge_reaper_companion.lua。3. 回到页面点击“检测 Bridge”。");
    updateLiveResult("运行说明", "Bridge 使用 127.0.0.1:8765；Lua companion 通过 bridge/runtime 文件夹与 Python bridge 交换命令和心跳。");
  });

  checkLiveBridge({ silent: true });
  liveBridgeTimer = setInterval(() => checkLiveBridge({ silent: true }), 5000);
}

function boot() {
  initialMessages.forEach((message) => appendMessage(message.who, message.text));
  setScenario(activeScenario);
  runEffect("variations");
  initProjectAudition();
  initLiveAgent();
  initSfxLab();

  qsa("[data-scenario]").forEach((button) => {
    button.addEventListener("click", () => {
      const key = button.dataset.scenario;
      setScenario(key, { runEffect: true });
      if (!button.classList.contains("tool-pill")) {
        appendMessage("user", scenarios[key].prompt);
        appendMessage("agent", scenarios[key].reply);
      }
    });
  });

  qsa("[data-knowledge]").forEach((button) => {
    button.addEventListener("click", () => applyKnowledgePack(button.dataset.knowledge));
  });
  renderKnowledgePack("gameAudio");

  qs("#chatForm").addEventListener("submit", (event) => {
    event.preventDefault();
    const input = qs("#chatInput");
    const prompt = input.value.trim();
    if (!prompt) return;
    runConversation(prompt);
  });

  qs("#runScript").addEventListener("click", () => {
    runEffect(scenarios[activeScenario].effect);
    appendMessage("agent", `已在演示项目中模拟执行 ${scenarios[activeScenario].scriptName}，REAPER 视图已更新。`);
  });

  qs("#copyScript").addEventListener("click", copyScript);
}

document.addEventListener("DOMContentLoaded", boot);
