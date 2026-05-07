(() => {
  "use strict";

  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => Array.from(document.querySelectorAll(selector));

  const posts = [
    {
      title: "脚步素材批量变体脚本分享",
      category: "Resource",
      tags: ["Lua", "Footstep", "Variation"],
      summary: "提供一个 Lua 脚本，用于把选中的脚步 item 批量复制成轻微 pitch/time 随机的可交付变体。",
      core: "保留原始 item，复制到同轨道或目标轨，随机扰动 pitch 与 start offset，并按 UCS 风格补齐序号。",
      steps: "选择素材 -> 运行 ReaScript -> 检查 region/命名 -> 导出到 Unity/Wwise 表。",
      trouble: "避免覆盖原始 take；随机范围过大会破坏材质一致性；批量操作需要 undo block。",
      answer: "先检索 Resource 帖中的脚步变体脚本，再把它转为当前 REAPER 项目可执行 payload：复制 5 个 item、pitch 控制在 ±3%、起点扰动小于 20ms、写 ready region。"
    },
    {
      title: "REAPER 侧链压缩路由设置教程",
      category: "Skill",
      tags: ["Routing", "ReaComp", "Sidechain"],
      summary: "讲解如何在 REAPER 中建立侧链路由，让爆炸尾音或 UI ducking 不遮挡关键反馈。",
      core: "利用 3/4 通道作为检测输入，ReaComp 监听 auxiliary input，保留主信号 1/2 输出。",
      steps: "建立发送 -> 设置 track channel 为 4 -> ReaComp detector input 选 Auxiliary -> 调 attack/release。",
      trouble: "最常见问题是未开启 4 通道、send 发送错通道、release 过长导致动作反馈被吞。",
      answer: "先确认 track channel 是 4，再让 ReaComp 监听 Aux Input；游戏 UI ducking 建议 attack 1-5ms，release 80-160ms，避免反馈被完全压没。"
    },
    {
      title: "求助：导出 region 后文件名丢失版本号",
      category: "QA",
      tags: ["Render Matrix", "Region", "Naming"],
      summary: "用户在批量导出 region 时遇到版本号丢失，核心原因是 render pattern 没有绑定 region wildcard。",
      core: "REAPER 渲染命名依赖 wildcard；region 名、track 名和项目名需要在 render pattern 中显式引用。",
      steps: "打开 Render -> File name 填入 $region_$track_v01 -> 检查 region 名 -> 再批量导出。",
      trouble: "不要手动改导出文件；先修 region/marker 命名，否则 Unity/Wwise 表会跟文件错位。",
      answer: "把 render pattern 改成 `$region_$track_v01`，并让 Agent 先扫描 region 名；如果缺版本号，先批量补齐再导出。"
    },
    {
      title: "大型动作游戏音频工程结构展示",
      category: "Project",
      tags: ["Project Template", "Wwise", "UCS"],
      summary: "展示一个动作游戏 REAPER 工程模板，包含武器、脚步、UI、环境声和 Wwise 交付分层。",
      core: "用轨道文件夹承载音频类别，用 region 定义导出边界，用 UCS 命名贯穿 REAPER 与中间件。",
      steps: "按类别建 folder track -> 统一命名 -> region 标注事件 -> 导出 CSV 给 Unity/Wwise。",
      trouble: "模板价值在一致性；如果团队成员随意改命名，自动导出和 QA 都会失效。",
      answer: "建议把工程拆成 Footstep、Weapon、UI、Ambience、Music 五类 folder，并把 region 名作为 Unity Addressables 或 Wwise Event 的共同来源。"
    }
  ];

  const stages = {
    fetch: {
      title: "Fetch community posts",
      active: ["fetch"],
      metrics: ["18", "7", "5"]
    },
    classify: {
      title: "AI classifies category, tags, summary and technical fields",
      active: ["fetch", "clean", "classify"],
      metrics: ["18", "12", "8"]
    },
    review: {
      title: "Human-in-the-loop review console",
      active: ["fetch", "clean", "classify", "review"],
      metrics: ["18", "15", "11"]
    },
    publish: {
      title: "Reviewed knowledge is published to Agent RAG",
      active: ["fetch", "clean", "classify", "review", "publish"],
      metrics: ["18", "15", "13"]
    }
  };

  let currentFilter = "all";
  let currentPost = posts[0];

  function setText(selector, text) {
    const node = $(selector);
    if (node) node.textContent = text;
  }

  function renderPost(post) {
    currentPost = post;
    setText("#knowledgePostTitle", post.title);
    setText("#knowledgePostBadge", post.category);
    setText("#knowledgeSummary", post.summary);
    setText("#knowledgeCore", post.core);
    setText("#knowledgeSteps", post.steps);
    setText("#knowledgeTrouble", post.trouble);
    setText("#knowledgeAgentAnswer", post.answer);
    const tags = $("#knowledgeTags");
    if (tags) {
      tags.innerHTML = post.tags.map((tag) => `<span>${tag}</span>`).join("");
    }
  }

  function setStage(stageKey) {
    const stage = stages[stageKey] || stages.fetch;
    setText("#knowledgeStageTitle", stage.title);
    setText("#knowledgeMetricPosts", stage.metrics[0]);
    setText("#knowledgeMetricReviewed", stage.metrics[1]);
    setText("#knowledgeMetricReady", stage.metrics[2]);
    $$("[data-pipeline-step]").forEach((step) => {
      step.classList.toggle("active", stage.active.includes(step.dataset.pipelineStep));
    });
    $$("[data-knowledge-stage]").forEach((button) => {
      button.classList.toggle("active", button.dataset.knowledgeStage === stageKey);
    });
    if (stageKey === "classify") renderPost(posts[1]);
    if (stageKey === "review") renderPost(posts[2]);
    if (stageKey === "publish") renderPost(posts[3]);
    if (stageKey === "fetch") renderPost(posts[0]);
  }

  function setFilter(filter) {
    currentFilter = filter;
    $$("[data-knowledge-filter]").forEach((button) => {
      button.classList.toggle("active", button.dataset.knowledgeFilter === filter);
    });
    const match = posts.find((post) => filter === "all" || post.category === filter) || currentPost;
    renderPost(match);
  }

  function install() {
    if (!$("#knowledge-ops")) return;
    $$("[data-knowledge-stage]").forEach((button) => {
      button.addEventListener("click", () => setStage(button.dataset.knowledgeStage));
    });
    $$("[data-knowledge-filter]").forEach((button) => {
      button.addEventListener("click", () => setFilter(button.dataset.knowledgeFilter));
    });
    renderPost(currentPost);
    setStage("fetch");
    setFilter(currentFilter);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", install);
  } else {
    install();
  }
})();
