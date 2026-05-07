# AI 知识库采集模块 (Crawler Module)

## 1. 模块定位 (Module Positioning)

### 功能描述

**AI 知识库采集模块**是基于 Playwright 的 REAPER 社区数据自动化采集与 AI 结构化清洗模块。该模块独立运行于 `crawler.py`，负责从 REAPER 中文社区 (club.reaget.com) 抓取帖子内容，通过 AI 分类器进行结构化清洗，最终将数据持久化至 SQLite 数据库。

核心能力：
- **异步并发抓取**：使用 Playwright + asyncio 实现高效的异步 IO
- **流式处理**：Fetch → Clean → AI Categorize → Insert/Update，全链路无 JSON 中间文件
- **增量更新**：通过 `check_needs_update()` 机制跳过未更新的帖子
- **图片本地化**：自动下载帖子图片至 `photos/topic_{post_id}/` 目录

### 对接方式

本模块通过 **共享 SQLite 数据库** 与主系统解耦对接：

```
crawler.py → database.py → data/reaper_knowledge.db ← app_review.py (审核后台)
                                                    ← main.py (Agent 主框架)
```

所有数据通过 `KnowledgeDatabase` 单例写入 `data/reaper_knowledge.db`，主系统（`main.py`）直接读取数据库，无需感知爬虫实现细节。

---

## 2. 技术架构与数据流 (Architecture & Data Flow)

### 底层逻辑

`crawler.py` 采用**流式处理 (Streaming Pipeline)**架构，每个帖子从抓取到入库的完整链路如下：

```
┌─────────────────────────────────────────────────────────────────────┐
│                        F FETCH (抓取)                                │
├─────────────────────────────────────────────────────────────────────┤
│  1. crawl_forum() 遍历论坛列表页，获取帖子基础信息                        │
│  2. fetch_content() 深度抓取详情页                                     │
│  3. _process_content() 提取 HTML 内容，处理图片链接                     │
└─────────────────────────────────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────┐
│                        CLEAN (清洗)                                  │
├─────────────────────────────────────────────────────────────────────┤
│  1. _clean_raw_text() 清除图片元数据，获得纯文本                         │
│  2. 提取标题、作者、点赞数、最后回复时间                                   │
│  3. 识别并下载帖子内所有图片至 photos/topic_{post_id}/                   │
└─────────────────────────────────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────┐
│                      AI CATEGORIZE (AI 分类)                         │
├─────────────────────────────────────────────────────────────────────┤
│  1. _mock_ai_classification() 调用 LLM 进行结构化提取                  │ 
│  2. 分类 (category): 技术问答 | 资源仓库 | 实战技巧 | 资讯动态 | 社区事务  │
│  3. 标签 (tags): 从"技术栈、操作对象、应用场景"三维度提取 3-5 个           │
│  4. 摘要 (summary): 一句话合并 [问题场景] + [核心结论]                   │
│  5. 核心逻辑、使用步骤、常见坑点                                         │
│  ⚠️ 异常处理: AI 失败时跳过帖子，控制台输出错误日志                         │
└─────────────────────────────────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────┐
│                     INSERT/UPDATE (入库)                            │
├─────────────────────────────────────────────────────────────────────┤
│  1. check_needs_update() 检查是否需要新增或更新                         │
│  2. save_post() 执行 Upsert (INSERT OR REPLACE)                      │
│  3. 标签标准化: 去重、小写化、排序                                       │
│  ⚠️ 异常处理: 数据库写入失败时跳过帖子，控制台输出错误日志                   │
└─────────────────────────────────────────────────────────────────────┘
```

### "无 JSON 中间件"设计

传统爬虫架构：
```
Fetch → JSON File → Parse → AI → JSON File → DB Insert
         ↑ 磁盘 IO 瓶颈          ↑ 磁盘 IO 瓶颈
```
本模块架构：
```
Fetch → Clean → AI → DB Insert (流式处理，单线程零落盘)
```

优势：
- **零磁盘 IO**：数据不落地，直接内存处理
- **异常隔离**：单个帖子失败不影响整体流程
- **实时反馈**：AI 分类和入库结果即时可见

---

## 3. 数据库规约 (Database Schema)

### 核心表结构

表名：`posts`

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| `source` | TEXT | - | 来源站点 |
| `post_id` | TEXT | - | 论坛帖子 ID（非 PRIMARY KEY，可能重复） |
| `global_id` | TEXT | **PRIMARY KEY** | URL 哈希生成的全局唯一 ID |
| `url` | TEXT | **UNIQUE** | 帖子 URL |
| `title` | TEXT | - | 帖子标题 |
| `raw_content` | TEXT | - | 原始 HTML 内容（含本地图片路径） |
| `category` | TEXT | **INDEX** | AI 分类：Resource(资源仓库)/Skill(实战技巧)/QA(技术问答)/Project(工程/案例展示)/Other(其他动态) |
| `summary` | TEXT | - | 一句话摘要 |
| `core_logic` | TEXT | - | 核心原理/逻辑 |
| `usage_steps` | TEXT | - | 操作步骤 |
| `troubleshooting` | TEXT | - | 常见坑点 |
| `download_link` | TEXT | - | 下载链接 (JSON Array) |
| `video_link` | TEXT | - | 视频链接 (JSON Array) |
| `tags` | TEXT | **INDEX** | 标签列表 (JSON Array)，入库前经 `_normalize_tags()` 标准化 |
| `local_images` | TEXT | - | 本地图片文件夹路径 |
| `crawled_at` | TEXT | **INDEX** | 抓取时间 (ISO 8601) |
| `last_comment_at` | TEXT | - | 最后评论时间 |
| `views` | INTEGER | - | 浏览量 |
| `needs_visual_support` | INTEGER | **INDEX** | 是否需要多模态分析 (0/1) |
| `visual_analysis_done` | INTEGER | - | 多模态分析是否完成 (0/1) |
| `technical_manual` | TEXT | - | AI 生成的技术手册 |
| `is_reviewed` | INTEGER | **INDEX** | 是否经过人工审核 (0/1) |
| `is_skill` | INTEGER | - | 是否标记为技能帖 (0/1) |

### 数据库索引

| 索引名 | 字段 | 用途 |
|--------|------|------|
| `idx_category` | `category` | 按分类快速筛选 |
| `idx_post_id` | `post_id` | 按帖子 ID 快速查询 |
| `idx_is_reviewed` | `is_reviewed` | 按审核状态筛选 |
| `idx_crawled_at` | `crawled_at` | 按时间排序 |
| `idx_visual_support` | `needs_visual_support, visual_analysis_done` | 多模态分析状态筛选 |

### 并发控制：单例模式 + 线程锁

`KnowledgeDatabase` 采用 **Singleton Pattern** 确保全局只有一个数据库连接实例：

```python
class KnowledgeDatabase:
    _instance = None
    _lock = threading.Lock()  # 类级别锁

    def __new__(cls, db_path: str = "data/reaper_knowledge.db"):
        """双重检查锁定 (Double-Checked Locking)"""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
```

关键设计：
- **`_lock = threading.Lock()`**：类级别锁，保护实例创建过程
- **`check_same_thread=False`**：允许跨线程操作 SQLite
- **`PRAGMA journal_mode=WAL`**：WAL 模式减少写锁争用
- **`timeout=30.0`**：30 秒超时防止死锁

---

## 4. AI 增强逻辑 (AI Logic)

### 视觉支持 (Visual Support)

多模态分析开关逻辑：

```python
# needs_visual_support: 用户可通过 app_review.py 手动开启
# 触发条件：
#   1. 帖子包含图片 (local_images 非空)
#   2. 用户主动开启开关
#   3. AI 分类器判断需要视觉支持

# 视觉支持流程：
if needs_visual_support == 1 and visual_analysis_done == 0:
    # 调用多模态模型 (GPT-4o / Gemini-Pro-Vision)
    # 分析帖子内的图片内容
    # 生成 technical_manual 字段
    # 更新 visual_analysis_done = 1
```

### 分类策略 (Categorization Strategy)

分类判定采用 **优先级队列 (Priority Queue)**，输出严格限定为以下五个预定义分类：

| 分类 | 英文标识 | 定义 | 判定关键词 |
|------|----------|------|------------|
| 资源仓库 | Resource | 可直接下载或引用的成品 | 脚本、插件、下载、分享、GitHub、工程模板 |
| 实战技巧 | Skill | 教你怎么用、怎么调、怎么优化的"干货" | 技巧、教程、方法、步骤、工作流、路由 |
| 技术问答 | QA | 解决具体问题的求助帖或故障排除帖 | 求助、报错、怎么弄、请问、Help、崩溃 |
| 工程/案例展示 | Project | 展示完整的作品或深度定制的系统 | 展示、作品、案例、配置、架构、演示 |
| 其他动态 | Other | 不属于上述技术范畴的内容 | 更新、公告、新闻、讨论（兜底分类） |

```
优先级 1 (QA):      帖子包含"求助"、"报错"、"怎么弄"、"请问"、"Help"等关键词
优先级 2 (Resource): 帖子包含"脚本"、"插件"、"下载"、"分享"、"GitHub"等关键词
优先级 3 (Skill):    帖子包含"技巧"、"教程"、"方法"、"步骤"、"工作流"等关键词
优先级 4 (Project):  帖子包含"展示"、"作品"、"案例"、"配置"等关键词
优先级 5 (Other):    默认分类，涵盖官方更新、社区新闻等
```

---

## 5. 独立操作手册 (Operation Guide)

### 采集指令：运行爬虫

```bash
cd /Users/ye/Feishu-to-REAPER-Agent

# 标准运行（自动关闭浏览器）
python3 crawler.py

# 保持浏览器开启（调试用）
CLOSE_BROWSER=false python3 crawler.py
```

**交互流程**：

```
1. 日期输入
   └─ 支持: 天数(如 7) / 具体日期(YYYY-MM-DD) / 区间(YYYY-MM-DD,YYYY-MM-DD)
   └─ 直接回车: 全时段抓取

2. 关键词输入
   └─ 直接回车: 不限定，获取全量列表
   └─ 输入关键词: 语义过滤，仅保留相关帖子

3. 数量限制（仅在设置关键词时询问）
   └─ 直接回车: 默认 5 篇
   └─ 输入数字: 自定义数量

4. 选择要抓取的帖子序号
   └─ 格式: 1, 4, 5（逗号分隔）
   └─ 直接回车: 抓取全部
   └─ 超范围序号会提示重新输入，不报错退出
```

**过滤逻辑说明**：

| 场景 | 行为 |
|------|------|
| 关键词为空 | 系统按时间倒序抓取，不受数量限制 |
| 关键词存在 | 系统应用语义过滤，仅保留前 N 个高相关度帖子 |

### 审核指令：启动 Streamlit 管理后台

```bash
cd /Users/ye/Feishu-to-REAPER-Agent

# 启动审核后台（默认端口 8501）
python3 app_review.py

# 指定端口
streamlit run app_review.py --server.port 8502
```

**功能**：

#### 侧边栏三维筛选器
- **分类筛选**：只显示属于五个预定义分类范围内的分类（Resource、Skill、QA、Project、Other）
- **标签筛选**：动态获取数据库中所有标签供筛选
- **审核状态筛选**：全部、未审核、已审核

#### 帖子详情页 - 表单式统一保存机制
- **分类选择器**：使用固定的五个预定义分类（Resource、Skill、QA、Project、Other）
- **标签编辑**：使用文本框输入，以逗号分隔
- **已审核复选框**：标记审核状态
- **所有编辑项都在 `st.form()` 表单内**
- **保存逻辑**：只有点击"保存全部修改"按钮时，才调用 `db.update_post_fields()` 统一保存更改

#### 其他功能
- 浏览所有帖子
- 人工修正 AI 分类结果
- 开启/关闭视觉支持开关
- 触发"重新 AI 分类"
- 标记技能帖

### 验证指令：数据库完整性自检

```bash
cd /Users/ye/Feishu-to-REAPER-Agent

# 运行检查脚本
python3 check_db.py

# 查看特定帖子详情
python3 check_db.py --post-id 12345

# 统计各分类数量
python3 check_db.py --stats

# 检查未审核帖子
python3 check_db.py --pending-review
```

**检查项**：
- 数据完整性（必填字段是否为空）
- 分类合法性（是否在允许的五类中）
- 标签格式（是否为有效 JSON Array）
- 增量更新正确性（时间比较逻辑）
- 多模态状态一致性（`needs_visual_support` vs `visual_analysis_done`）

### 清理散乱图片

```bash
# crawler.py 会在启动时自动清理 photos/ 下的散乱图片
# 如需手动清理：

python3 -c "
from crawler import cleanup_scattered_images
deleted = cleanup_scattered_images('reaget_china')
print(f'已清理 {deleted} 个散乱图片文件')
"
```

---

## 6. Agent 系统集成 (Integration Guide)

### 核心接口

`main.py` 只需 import `database.py`：

```python
from database import KnowledgeDatabase

db = KnowledgeDatabase()

# 硬过滤接口
posts = db.get_posts_by_metadata(
    category="资源仓库",
    tags=["Lua"],
    is_reviewed=1,
    limit=10
)

# 全量查询
all_posts = db.get_all_posts()
```

### 推荐集成流程

```
User Query
    ↓
┌─────────────────────────────────────┐
│  Intent Analysis (LLM)              │
│  - 提取 category & tags             │
│  - 识别用户意图类型                  │
└─────────────────────────────────────┘
    ↓
┌─────────────────────────────────────┐
│  Hard Filter (SQLite Index)          │
│  - get_posts_by_metadata()           │
│  - 利用 idx_category + idx_tags      │
│  - 过滤掉不相关类别                  │
└─────────────────────────────────────┘
    ↓
┌─────────────────────────────────────┐
│  Vector Search (RAG Retriever)      │
│  - embedding(user_query)             │
│  - similarity(candidates)            │
│  - rerank()                          │
└─────────────────────────────────────┘
    ↓
┌─────────────────────────────────────┐
│  Answer Generation (LLM)             │
│  - 构建 RAG Prompt                   │
│  - 生成最终回答                      │
└─────────────────────────────────────┘
    ↓
Response to User
```

### 低耦合设计保证

1. **数据库即契约 (Database as Contract)**：`reaper_knowledge.db` 是模块间唯一接口，任何语言/框架均可直接读写
2. **幂等性保证**：`save_post()` 使用 `INSERT OR REPLACE`，重复执行无副作用
3. **向后兼容**：数据库 schema 支持 `ALTER TABLE` 迁移，不破坏已有数据

---

## 📁 文件清单

| 文件 | 职责 |
|------|------|
| `crawler.py` | 爬虫主程序，流式处理核心 |
| `database.py` | SQLite 数据库单例封装 |
| `app_review.py` | Streamlit 人工审核后台 |
| `check_db.py` | 数据库完整性检查工具 |
| `data/reaper_knowledge.db` | SQLite 数据库文件 |
| `photos/topic_{id}/` | 本地图片存储目录 |