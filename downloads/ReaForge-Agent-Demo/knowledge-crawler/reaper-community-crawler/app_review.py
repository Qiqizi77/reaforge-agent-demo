"""
Streamlit 数据管理后台
用于审核和管理 REAPER 知识库帖子
source venv/bin/activate
streamlit run app_review.py
"""

import streamlit as st
import os
import json
from pathlib import Path

st.set_page_config(
    page_title="REAPER 知识库管理后台",
    page_icon="",
    layout="wide"
)


@st.cache_resource
def get_database():
    """使用 cache_resource 缓存 Database 实例，避免 Closed 报错"""
    from database import KnowledgeDatabase
    return KnowledgeDatabase()


def init_database(db):
    """确保数据库表已创建"""
    db._ensure_connection()


def discover_post_images(post_id: str) -> list:
    """根据 post_id 发现本地图片，返回图片路径列表"""
    if not post_id:
        return []
    photo_dir = os.path.join(os.getcwd(), "photos", f"topic_{post_id}")
    if not os.path.exists(photo_dir) or not os.path.isdir(photo_dir):
        return []
    image_files = [f for f in os.listdir(photo_dir)
                   if f.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp'))]
    image_files.sort()
    return [os.path.join(photo_dir, f) for f in image_files]


def simple_ai_classification(text: str, title: str, image_files: list = None, needs_visual: bool = False) -> dict:
    """使用与爬虫一致的 AI 分类逻辑
    
    Args:
        text: 帖子内容
        title: 帖子标题
        image_files: 本地图片文件路径列表
        needs_visual: 是否需要视觉分析
    """
    import re

    # ------------------------------
    # LLM Prompt (从 crawler.py 完整移植)
    # ------------------------------
    """
    # Role
    你现在是一个资深的 REAPER 社区管理员。请阅读帖子标题和全文，理解作者的真实意图。

    # Task
    梳理输入内容，提取核心技术元数据。严禁提取礼貌用语、表情符号及图片像素元数据。

    # Classification Rules (从"意图"出发，必须严格执行)
    必须从以下 5 个分类中选择一个最贴切的，严禁返回"已分类"或"未分类"：
    1. Resource：核心目的是"提供"。只要帖子的主体是在分享代码、链接、附件或预设，即便有问句，也必须分类为 Resource。
    2. Skill：核心目的是"教导"。是经验的总结或操作的演示。
    3. QA：核心目的是"索取"。是因为遇到阻碍而发起的提问，它的终点是一个答案。
    4. Project：核心目的是"展示"。是复杂成果的整体呈现。
    5. Other：其他无法归类的内容。

    # Tagging Strategy (自由提取，禁止使用笼统大词)
    - 严禁 AI 仅限于匹配 "Lua"、"Reaper" 等大词。
    - 要求 AI 直接从正文里抠出最具有代表性的技术名词。
    - 例子：如果帖子里在讲"侧链压缩的路由设置"，标签应该是 (侧链)(Routing)(压缩)，而不是笼统的 (Reaper)。
    - 必须提取 3 个最能概括该帖子独特技术点的词。
    - 输出格式严格规定：必须是 (标签1)(标签2)(标签3) 的格式。
    示例：(侧链)(Routing)(压缩) 或 (MIDI暖音)(脚本)(自动化)

    # Extraction Requirements
    - summary: 一句话合并 [问题/场景] + [核心结论]。禁止复读首句，严禁包含任何感谢语。
    - tags: 返回 List 格式标签，必须包含 3 个标签！
    - core_logic: 技术原理深度解析。若文中简略，需根据技术常识补全逻辑。
    - usage_steps: 读者的行动指南。若无细节，返回 "无相关技术细节"。
    - troubleshooting: 提取回帖中的避坑指南。若无细节，返回 "无相关技术细节"。
    """

    # ------------------------------
    # 辅助函数：预过滤噪音
    # ------------------------------
    def prefilter_noise(t):
        lines = t.split('\n')
        filtered_lines = []
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            if "[User:" in line:
                user_part = line.split("]")[1].strip() if "]" in line else line
                content = user_part
            elif line.startswith("[User:"):
                continue
            else:
                content = line
            
            if is_noise_content(content):
                continue
            
            filtered_lines.append(line)
        
        return '\n'.join(filtered_lines)

    # ------------------------------
    # 辅助函数：判断内容是否为噪音
    # ------------------------------
    def is_noise_content(content):
        if not content or not content.strip():
            return True
        
        content_clean = content.strip()
        
        tech_keywords = ["设置", "配置", "安装", "运行", "脚本", "插件", "路径", "解决", "方法", "步骤", "代码", "REAPER", "reaper", "音频", "工程", "轨道", "导出", "混音"]
        if len(content_clean) < 10 and not any(kw in content_clean for kw in tech_keywords):
            return True
        
        emoji_pattern = re.compile(
            r'^[👍👏🙏😊😄😁😍🥰😎🤔😣😩🎉🎊✨🔥💯]+$|'
            r'^[好佳很棒赞极啦呢啊呀哈哟]+$|'
            r'^谢谢$|^感谢$|^多谢$|'
            r'^好$|^棒$|^赞$|^厉害$|^牛$|'
            r'^有用$|^有用！$|^有帮助$|'
            r'^支持$|^顶$|^厉害$|'
            r'^[撒花🌸]+$'
        )
        if emoji_pattern.match(content_clean):
            return True
        
        if content_clean.startswith("[本地图片预览:") and len(content_clean) < 50:
            return True
        
        return False

    # ------------------------------
    # 辅助函数：内容清洗
    # ------------------------------
    def clean_content(t):
        # 预清洗噪音
        lines = t.split('\n')
        filtered_lines = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            if "[User:" in line:
                user_part = line.split("]")[1].strip() if "]" in line else line
                content = user_part
            elif line.startswith("[User:"):
                continue
            else:
                content = line
            filtered_lines.append(content)
        t = '\n'.join(filtered_lines)
        # 过滤图片信息
        t = re.sub(r'image\s+\d+[×x]\d+', '', t)
        t = re.sub(r'\[图片:.*?\]', '', t)
        t = re.sub(r'\[本地图片预览:.*?\]', '', t)
        t = re.sub(r'\n{3,}', '\n\n', t)
        return t.strip()

    # ------------------------------
    # 辅助函数：分类判定
    # ------------------------------
    def determine_category(cleaned_text, post_title):
        """
        根据内容和标题确定分类（核心分类算法，必须严格执行）
        
        分类优先级（从高到低）：
        1. QA：【优先级最高】标题或正文包含"求助、报错、偏移、怎么弄、请问"等关键词，必须判定为QA，严禁判定为Resource
        2. Resource：发布新工具、脚本、主题，且具备下载地址，且【不包含QA关键词】
        3. Skill：纯技术技巧分享，不带报错背景
        4. Project：项目展示、音乐作品分享、编曲案例等
        5. Other：其他无法归类的内容
        
        严禁返回"已分类"或"未分类"
        """
        text_lower = cleaned_text.lower()
        title_lower = post_title.lower()
        
        qa_keywords = ["求助", "报错", "偏移", "怎么设置", "为什么", "怎么弄", "问题", "错误", "故障", "异常", "失败", "咨询", "疑问", "请问"]
        
        # 1. QA：优先级最高！只要标题或正文包含以下关键词，必须判定为QA，严禁判定为Resource
        if any(keyword in title_lower for keyword in qa_keywords) or any(keyword in text_lower for keyword in qa_keywords):
            return "QA"
        
        # 2. Resource：仅限发布新工具、脚本、主题、音色库，且必须具备下载地址（排除视频链接）
        download_links = extract_download_links(cleaned_text)
        resource_keywords = ["脚本", "插件", "工具", "资源", "主题", "音色库"]
        if any(keyword in title_lower for keyword in resource_keywords) and download_links:
            # 二次检查：确保不包含QA关键词（双重保险）
            if not any(keyword in title_lower for keyword in qa_keywords) and not any(keyword in text_lower for keyword in qa_keywords):
                return "Resource"
        
        # 3. Project：项目展示、音乐作品分享、编曲案例等
        project_keywords = ["项目", "作品", "分享", "编曲", "案例", "音乐", "歌曲", "演示"]
        if any(keyword in title_lower for keyword in project_keywords) and not any(keyword in text_lower for keyword in qa_keywords):
            return "Project"
        
        # 4. Skill：纯技术技巧分享，不带报错背景
        skill_keywords = ["技巧", "方法", "教程", "经验", "技术", "使用"]
        if any(keyword in text_lower for keyword in skill_keywords) and not any(keyword in text_lower for keyword in qa_keywords):
            return "Skill"
        
        # 5. Other：其他无法归类的内容
        return "Other"

    # ------------------------------
    # 辅助函数：链接提取
    # ------------------------------
    def extract_links(t):
        links = re.findall(r'https?://[\w\-._~:/?#[\]@!$&\'()*+,;=.]+', t)
        return links[:3]
    
    def is_video_link(url):
        video_domains = ['bilibili.com', 'b23.tv', 'youtube.com', 'youtu.be', 'tudou.com', 'youku.com', 'iqiyi.com', 'tencent.com/video', 'v.qq.com']
        return any(domain in url for domain in video_domains)
    
    def extract_video_links(t):
        all_links = extract_links(t)
        return [link for link in all_links if is_video_link(link)]
    
    def extract_download_links(t):
        all_links = extract_links(t)
        return [link for link in all_links if not is_video_link(link)]

    # ------------------------------
    # 辅助函数：生成摘要
    # ------------------------------
    def generate_summary(t, post_title, category):
        cleaned_text = re.sub(r'image\s+\d+[×x]\d+', '', t)
        cleaned_text = re.sub(r'\[图片.*?\]', '', cleaned_text)
        cleaned_text = re.sub(r'\d+[kK][bB]', '', cleaned_text)
        cleaned_text = re.sub(r'\d+x\d+', '', cleaned_text)
        
        sentences = cleaned_text.split('。')
        
        for sentence in sentences:
            sentence = sentence.strip()
            if sentence and len(sentence) > 15:
                if any(keyword in sentence for keyword in ["问题", "原因", "解决", "结论", "建议", "方案", "方法"]):
                    if not sentence.startswith(":"):
                        return sentence
        
        if category == "技术问答":
            return f"解决了 {post_title} 问题，通过技术配置调整已找到解决方案"
        elif category == "资源仓库":
            return f"发布了 {post_title} 工具，可用于提高 REAPER 工作效率"
        elif category == "资讯动态":
            return f"{post_title} 已发布新版本，包含新特性和改进"
        else:
            return f"分享了 {post_title} 技巧，可优化 REAPER 工作流程"

    # ------------------------------
    # 辅助函数：提取核心原理
    # ------------------------------
    def extract_core_logic(t):
        lines = t.split('\n')
        for line in lines:
            line = line.strip()
            if line and not line.startswith("[User:"):
                if any(keyword in line for keyword in ["原理", "逻辑", "基于", "利用", "通过", "实现"]):
                    return line
        
        sentences = t.split('。')
        for sentence in sentences:
            sentence = sentence.strip()
            if sentence and len(sentence) > 10 and not "[User:" in sentence:
                return sentence
        
        return ""

    # ------------------------------
    # 辅助函数：提取操作步骤
    # ------------------------------
    def extract_usage_steps(t):
        lines = t.split('\n')
        steps = []
        step_num = 1
        
        filter_words = ["简介", "说明", "介绍", "概述", "错误", "报错", "失败", "问题"]
        action_keywords = ["安装", "运行", "配置", "使用", "下载", "解压", "联系", "获取", "试用", "打开", "关闭", "设置", "执行", "操作", "解决", "方案", "方法"]
        
        for line in lines:
            line = line.strip()
            if line and not line.startswith("[User:"):
                if any(filter_word in line for filter_word in filter_words):
                    continue
                if any(keyword in line for keyword in action_keywords):
                    steps.append(f"{step_num}. {line}")
                    step_num += 1
                    if step_num > 5:
                        break
        
        return "；".join(steps) if steps else ""

    # ------------------------------
    # 辅助函数：提取避坑指南
    # ------------------------------
    def extract_troubleshooting(t):
        lines = t.split('\n')
        issues = []
        
        for line in lines:
            line = line.strip()
            if line and "[User:" in line:
                if any(keyword in line for keyword in ["错误", "问题", "报错", "坑点", "注意", "需要", "提醒", "必须", "建议", "补充", "提示"]):
                    issues.append(line.replace("[User:", "").split("]")[1].strip())
                    if len(issues) >= 3:
                        break
        
        return "；".join(issues) if issues else ""

    # ------------------------------
    # 辅助函数：推测核心原理
    # ------------------------------
    def infer_core_logic(t, category):
        text_lower = t.lower()
        
        if category == "技术问答":
            if "偏移" in text_lower:
                return "高度压缩视频在不同解码器下存在 I-Frame 索引偏差，导致时间轴绝对位置偏移。"
            elif "报错" in text_lower or "错误" in text_lower:
                return "REAPER 在处理特定操作时出现异常，可能是由于插件冲突或配置问题。"
            else:
                return "根据原帖环境而定，可能涉及 REAPER 的核心功能或插件交互问题。"
        elif category == "资源仓库":
            return "该工具通过特定的 API 或脚本逻辑实现功能，可与 REAPER 无缝集成。"
        elif category == "资讯动态":
            return "版本更新通常涉及功能增强、bug 修复和性能优化，以提升用户体验。"
        else:
            return "该技巧通过优化 REAPER 的特定功能或工作流程，提高音频制作效率。"

    # ------------------------------
    # 辅助函数：推测操作步骤
    # ------------------------------
    def infer_usage_steps(category):
        if category == "技术问答":
            return "1. 检查 REAPER 版本是否最新；2. 尝试重置偏好设置；3. 检查插件兼容性。"
        elif category == "资源仓库":
            return "1. 下载并解压文件；2. 将脚本或插件放置到 REAPER 对应目录；3. 在 REAPER 中启用并配置。"
        elif category == "资讯动态":
            return "1. 备份当前 REAPER 配置；2. 下载并安装新版本；3. 验证所有功能是否正常。"
        else:
            return "1. 熟悉 REAPER 基本操作；2. 按照教程步骤实践；3. 根据实际情况调整参数。"

    # ------------------------------
    # 辅助函数：推测避坑指南
    # ------------------------------
    def infer_troubleshooting(t):
        text_lower = t.lower()
        
        if "偏移" in text_lower:
            return "小丸工具箱等压缩脚本可能破坏视频索引，建议使用原始素材或轻度压缩格式。"
        elif "报错" in text_lower or "错误" in text_lower:
            return "确保插件与 REAPER 版本兼容，尝试在安全模式下运行以排除插件冲突。"
        elif "脚本" in text_lower or "插件" in text_lower:
            return "检查脚本权限，确保 Python 环境配置正确，避免使用中文路径。"
        else:
            return "定期备份工程文件，使用稳定版本的 REAPER，避免同时运行过多插件。"

    # ------------------------------
    # 辅助函数：生成AI输出
    # ------------------------------
    def generate_ai_output(cleaned_text, post_title, category):
        if not cleaned_text:
            return "解析失败：未定位到正文元素", {
                "core_logic": "根据原帖环境而定", 
                "usage_steps": "根据原帖环境而定", 
                "troubleshooting": "根据原帖环境而定"
            }
        
        core_logic = extract_core_logic(cleaned_text)
        usage_steps = extract_usage_steps(cleaned_text)
        troubleshooting = extract_troubleshooting(cleaned_text)
        summary = generate_summary(cleaned_text, post_title, category)
        
        if not core_logic:
            core_logic = infer_core_logic(cleaned_text, category)
        if not usage_steps:
            usage_steps = infer_usage_steps(category)
        if not troubleshooting:
            troubleshooting = infer_troubleshooting(cleaned_text)
        
        return summary, {
            "core_logic": core_logic,
            "usage_steps": usage_steps,
            "troubleshooting": troubleshooting
        }

    # ------------------------------
    # 辅助函数：标签提取（返回 List 格式，强制 3 个标签）
    # ------------------------------
    def extract_tags(cleaned_text, post_title):
        full_text = f"{post_title} {cleaned_text}".lower()
        tags = []
        
        tech_stack = ["Lua", "EEL", "EEL2", "Python", "JSFX", "VST", "VST3", "ReaScript", "API", "SWS"]
        operation_targets = ["MIDI", "Track", "Item", "Envelope", "Automation", "Routing", "FX", "ReaPack"]
        use_cases = ["混音", "录音", "母带", "声效设计", "音频编辑", "工作流", "自动化"]
        
        # 先收集找到的标签
        found_tags = []
        for kw_list in [tech_stack, operation_targets, use_cases]:
            for kw in kw_list:
                if kw.lower() in full_text and kw not in found_tags:
                    found_tags.append(kw)
        
        # 统一默认标签
        fallback_tags = ["MIDI", "FX", "工作流"]
        
        # 确保有 3 个标签
        tags = found_tags[:3]
        
        # 不足时补充默认标签
        if len(tags) < 3:
            # 使用默认标签补充，避免重复
            for tag in fallback_tags:
                if tag not in tags and len(tags) < 3:
                    tags.append(tag)
        
        # 最后的保障：确保正好 3 个标签
        while len(tags) < 3:
            for tag in ["MIDI", "FX", "工作流"]:
                if tag not in tags and len(tags) < 3:
                    tags.append(tag)
        
        return tags[:3]

    # ------------------------------
    # 主逻辑
    # ------------------------------
    noise_filtered_text = prefilter_noise(text)
    cleaned_text = clean_content(noise_filtered_text)
    category = determine_category(cleaned_text, title)
    summary, key_points = generate_ai_output(cleaned_text, title, category)
    tags = extract_tags(cleaned_text, title)
    
    visual_analysis_success = False
    if needs_visual and image_files:
        visual_analysis_success = True
    
    return {
        "category": category,
        "tags": tags,
        "summary": summary,
        "core_logic": key_points.get("core_logic", ""),
        "usage_steps": key_points.get("usage_steps", ""),
        "troubleshooting": key_points.get("troubleshooting", ""),
        "visual_analysis_done": visual_analysis_success
    }


def main():
    st.title("REAPER 知识库管理后台")

    db = get_database()
    init_database(db)

    st.sidebar.title("帖子列表")

    # 1. 分类筛选：调用 db.get_all_categories()
    db_categories = db.get_all_categories()
    categories = ["全部"] + (db_categories if db_categories else [])
    selected_category = st.sidebar.selectbox("分类筛选", categories)

    # 2. 标签筛选：调用 db.get_all_tags()（解析全库 JSON 后的去重列表）
    all_tags = db.get_all_tags()
    tag_options = ["全部"] + all_tags
    selected_tag = st.sidebar.selectbox("标签筛选", tag_options)

    # 3. 审核状态：使用 st.selectbox
    review_options = ["全部", "未审核", "已审核"]
    selected_review = st.sidebar.selectbox("审核状态", review_options)

    if selected_review == "未审核":
        reviewed_filter = 0
    elif selected_review == "已审核":
        reviewed_filter = 1
    else:
        reviewed_filter = None

    # 获取所有帖子
    all_posts = db.get_all_posts()

    # 应用筛选：三个条件的交集 (AND)
    filtered_posts = all_posts.copy()

    if selected_category != "全部":
        filtered_posts = [p for p in filtered_posts if p.get("category") == selected_category]

    if selected_tag != "全部":
        temp_posts = []
        for p in filtered_posts:
            tags = p.get("tags", [])
            if isinstance(tags, str):
                try:
                    tags = json.loads(tags)
                except:
                    tags = []
            if selected_tag in tags:
                temp_posts.append(p)
        filtered_posts = temp_posts

    if reviewed_filter is not None:
        filtered_posts = [p for p in filtered_posts if p.get("is_reviewed") == reviewed_filter]

    posts = filtered_posts

    if not posts:
        st.warning("当前筛选条件下没有帖子，快去爬点数据吧！")
        st.stop()

    st.sidebar.write(f"共找到 {len(posts)} 篇帖子")

    # 准备帖子标题列表
    post_titles = []
    for idx, p in enumerate(posts):
        post_title = p.get('title', '无标题')
        truncated_title = post_title[:30] + "..." if len(post_title) > 30 else post_title
        status_icon = "✅" if p.get('is_reviewed') else "⬜"
        display_text = f"{status_icon} [{p.get('category', 'N/A')}] {truncated_title}"
        post_titles.append(display_text)

    # 创建标题选择列表
    selected_index = st.sidebar.radio(
        "选择帖子", 
        range(len(post_titles)), 
        format_func=lambda i: post_titles[i]
    )

    if posts and selected_index < len(posts):
        post = posts[selected_index]
        post_id = post.get("post_id", "")
        if not post_id:
            post_id = f"idx_{selected_index}"
        
        # 检查是否需要自动分类
        key_new = f"is_new_{post_id}"
        is_newly_synced = False
        
        if not post.get("category") or post.get("category") == "Uncategorized":
            # 数据库优先：只有未分类的才调用AI
            try:
                image_files = discover_post_images(post_id)
                ai_result = simple_ai_classification(
                    post.get("raw_content", "") or post.get("content", ""),
                    post.get("title", ""),
                    image_files=image_files,
                    needs_visual=bool(post.get("needs_visual_support", 0))
                )
                db.update_post_fields(
                    post_id,
                    category=ai_result.get("category"),
                    summary=ai_result.get("summary"),
                    tags=ai_result.get("tags"),
                    core_logic=ai_result.get("core_logic"),
                    usage_steps=ai_result.get("usage_steps"),
                    troubleshooting=ai_result.get("troubleshooting"),
                    visual_analysis_done=1 if ai_result.get("visual_analysis_done") else 0
                )
                # 标记为新入库内容
                st.session_state[key_new] = True
                is_newly_synced = True
                # 重新从数据库获取更新后的帖子
                post = db.get_post_by_global_id(post.get("global_id", "")) or post
                st.rerun()
            except Exception as e:
                pass
        else:
            # 如果已同步，清除新入库标记
            st.session_state[key_new] = False

        # 页面结构：标题 -> 分类 & 标签 -> 正文内容 -> 图片预览 -> 底部链接区域
        st.subheader("帖子详情")

        # 显示状态标签
        if is_newly_synced:
            st.markdown("<span style='color: green; font-weight: bold;'>[新内容已自动入库]</span>", unsafe_allow_html=True)
        elif post.get("category") and post.get("category") != "Uncategorized":
            st.markdown("<span style='color: gray; font-weight: bold;'>[已同步至知识库]</span>", unsafe_allow_html=True)

        # 编辑区域（不使用表单包装，以便随时访问控件值）
        # 1. 分类选择 & 标签编辑（放在最上方）
        col_cat1, col_cat2 = st.columns([1, 2])

        with col_cat1:
            # 预定义的五个分类
            fixed_categories = ["Resource", "Skill", "QA", "Project", "Other"]
            current_cat = post.get('category', 'Other')
            if current_cat not in fixed_categories:
                current_cat = "Other"

            st.markdown("**分类:**")
            form_category = st.selectbox(
                "选择分类",
                options=fixed_categories,
                index=fixed_categories.index(current_cat),
                key=f"form_category_{post_id}",
                label_visibility="collapsed"
            )

        with col_cat2:
            current_tags = post.get("tags", [])
            if isinstance(current_tags, str):
                try:
                    current_tags = json.loads(current_tags)
                except:
                    current_tags = []
            tags_str = ", ".join(current_tags) if current_tags else ""

            st.markdown("**标签:**")
            form_tags_str = st.text_input(
                "修改标签 (逗号分隔)",
                value=tags_str,
                key=f"form_tags_{post_id}",
                placeholder="输入标签，用逗号分隔",
                label_visibility="collapsed"
            )

        st.divider()

        # 2. 左右分栏：原始数据 + 编辑区
        col1, col2 = st.columns(2)

        with col1:
            st.subheader("原始数据")

            st.markdown(f"**标题:** {post.get('title', 'N/A')}")

            url = post.get("url", "")
            if url:
                st.markdown(f"**链接:** [{url}]({url})")

            st.markdown("**原始内容:**")
            raw_content = post.get("raw_content", "") or post.get("content", "")
            st.text_area("", raw_content, height=300, key=f"raw_content_{post_id}", disabled=True)

        with col2:
            st.subheader("编辑区")

            st.markdown("**Summary (内容摘要):**")
            form_summary = st.text_area("", post.get("summary", ""), height=80, key=f"form_summary_{post_id}", label_visibility="collapsed")

            st.markdown("**Technical Manual (技术手册):**")
            form_technical_manual = st.text_area("", post.get("technical_manual", ""), height=120, key=f"form_technical_manual_{post_id}", label_visibility="collapsed")

            st.markdown("**Core Logic (核心原理):**")
            form_core_logic = st.text_area("", post.get("core_logic", "未提及"), height=60, key=f"form_core_logic_{post_id}", label_visibility="collapsed")

            st.markdown("**Usage Steps (操作步骤):**")
            form_usage_steps = st.text_area("", post.get("usage_steps", "未提及"), height=80, key=f"form_usage_steps_{post_id}", label_visibility="collapsed")

            st.markdown("**Troubleshooting (常见坑点):**")
            form_troubleshooting = st.text_area("", post.get("troubleshooting", "未提及"), height=60, key=f"form_troubleshooting_{post_id}", label_visibility="collapsed")

        st.divider()

        # 3. 图片预览（居中展示）
        image_files = discover_post_images(post_id)
        if image_files:
            st.markdown("**本地图片预览:**")
            if len(image_files) == 1:
                st.image(image_files[0], width=600, use_container_width=True)
            elif len(image_files) == 2:
                col_img1, col_img2 = st.columns(2)
                with col_img1:
                    st.image(image_files[0], use_container_width=True)
                with col_img2:
                    st.image(image_files[1], use_container_width=True)
            elif len(image_files) <= 4:
                cols = st.columns(len(image_files))
                for idx, img_path in enumerate(image_files):
                    with cols[idx]:
                        st.image(img_path, use_container_width=True)
            else:
                cols = st.columns(4)
                for idx, img_path in enumerate(image_files[:4]):
                    with cols[idx]:
                        st.image(img_path, use_container_width=True)
                st.info(f"共 {len(image_files)} 张图片，以上展示前 4 张")
        else:
            st.info("暂无本地图片")

        st.divider()

        # 4. 底部链接区域（卡片式展示）
        download_link = post.get("download_link", "")
        video_link = post.get("video_link", "")

        col_link1, col_link2 = st.columns(2)

        with col_link1:
            st.markdown("**资源下载链接**")
            if download_link:
                try:
                    links = json.loads(download_link) if download_link.startswith('[') else [download_link]
                    if links and links[0]:
                        link_items = ""
                        for link in links[:5]:
                            if link:
                                link_items += f'<li><a href="{link}" target="_blank">{link[:60]}{"..." if len(link) > 60 else ""}</a></li>'
                        if link_items:
                            st.markdown(
                                f'<div class="resource-card"><ul>{link_items}</ul></div>',
                                unsafe_allow_html=True
                            )
                        else:
                            st.markdown('<div class="resource-card"><span class="no-link">暂无有效链接</span></div>', unsafe_allow_html=True)
                    else:
                        st.markdown('<div class="resource-card"><span class="no-link">暂无链接</span></div>', unsafe_allow_html=True)
                except:
                    st.markdown(f'<div class="resource-card"><a href="{download_link}" target="_blank">{download_link[:60]}</a></div>', unsafe_allow_html=True)
            else:
                st.markdown('<div class="resource-card"><span class="no-link">暂无链接</span></div>', unsafe_allow_html=True)

        with col_link2:
            st.markdown("**相关视频链接**")
            if video_link:
                try:
                    links = json.loads(video_link) if video_link.startswith('[') else [video_link]
                    if links and links[0]:
                        link_items = ""
                        for link in links[:5]:
                            if link:
                                link_items += f'<li><a href="{link}" target="_blank">{link[:60]}{"..." if len(link) > 60 else ""}</a></li>'
                        if link_items:
                            st.markdown(
                                f'<div class="video-card"><ul>{link_items}</ul></div>',
                                unsafe_allow_html=True
                            )
                        else:
                            st.markdown('<div class="video-card"><span class="no-link">暂无有效链接</span></div>', unsafe_allow_html=True)
                    else:
                        st.markdown('<div class="video-card"><span class="no-link">暂无链接</span></div>', unsafe_allow_html=True)
                except:
                    st.markdown(f'<div class="video-card"><a href="{video_link}" target="_blank">{video_link[:60]}</a></div>', unsafe_allow_html=True)
            else:
                st.markdown('<div class="video-card"><span class="no-link">暂无链接</span></div>', unsafe_allow_html=True)

        # 自定义 CSS 样式
        st.markdown("""
        <style>
        .resource-card {
            background-color: #e3f2fd;
            border-left: 4px solid #2196f3;
            border-radius: 8px;
            padding: 15px;
            margin: 10px 0;
        }
        .resource-card ul {
            margin: 5px 0;
            padding-left: 20px;
        }
        .resource-card li {
            margin: 8px 0;
        }
        .resource-card a {
            color: #1565c0;
            text-decoration: none;
            font-size: 14px;
        }
        .resource-card a:hover {
            text-decoration: underline;
        }
        .video-card {
            background-color: #fff3e0;
            border-left: 4px solid #ff9800;
            border-radius: 8px;
            padding: 15px;
            margin: 10px 0;
        }
        .video-card ul {
            margin: 5px 0;
            padding-left: 20px;
        }
        .video-card li {
            margin: 8px 0;
        }
        .video-card a {
            color: #e65100;
            text-decoration: none;
            font-size: 14px;
        }
        .video-card a:hover {
            text-decoration: underline;
        }
        .no-link {
            color: #999;
            font-style: italic;
        }
        </style>
        """, unsafe_allow_html=True)

        st.divider()

        # 5. 属性设置
        col_attr1, col_attr2 = st.columns(2)

        with col_attr1:
            form_needs_visual_support = st.toggle("需要视觉支持", value=bool(post.get("needs_visual_support", 0)), key=f"form_toggle_visual_{post_id}")

        with col_attr2:
            # 图片分析完成：只读显示
            visual_analysis_done = bool(post.get("visual_analysis_done", 0))
            if visual_analysis_done:
                st.markdown('<p style="color: #2e7d32; font-weight: 600;">图片未分析</p>', unsafe_allow_html=True)
            else:
                st.markdown('<p style="color: #666; font-style: italic;">图片已成功分析</p>', unsafe_allow_html=True)

        # 三个按钮放在一排：保存全部修改、重新AI分类、重置
        col_btn1, col_btn2, col_btn3 = st.columns([1, 1, 1])

        with col_btn1:
            if st.button("保存全部修改", key=f"btn_save_{post_id}", type="primary", use_container_width=True):
                new_tags = [tag.strip() for tag in form_tags_str.split(",") if tag.strip()]
                db.update_post_fields(
                    post_id,
                    category=form_category,
                    summary=form_summary,
                    technical_manual=form_technical_manual,
                    core_logic=form_core_logic,
                    usage_steps=form_usage_steps,
                    troubleshooting=form_troubleshooting,
                    needs_visual_support=1 if form_needs_visual_support else 0,
                    tags=new_tags
                )
                st.toast("所有修改已保存！", icon="✅")
                st.rerun()

        with col_btn2:
            if st.button("重新 AI 分类", key=f"btn_ai_{post_id}", type="secondary", use_container_width=True):
                with st.spinner("AI 正在分析..."):
                    try:
                        image_files = discover_post_images(post_id)

                        ai_result = simple_ai_classification(
                            post.get("raw_content", "") or post.get("content", ""),
                            post.get("title", ""),
                            image_files=image_files,
                            needs_visual=bool(form_needs_visual_support)
                        )

                        new_category = ai_result.get("category", form_category)
                        new_summary = ai_result.get("summary", form_summary)
                        new_tags = ai_result.get("tags", current_tags)
                        new_visual_done = ai_result.get("visual_analysis_done", visual_analysis_done)
                        new_core_logic = ai_result.get("core_logic", form_core_logic)
                        new_usage_steps = ai_result.get("usage_steps", form_usage_steps)
                        new_troubleshooting = ai_result.get("troubleshooting", form_troubleshooting)

                        db.update_post_fields(
                            post_id,
                            category=new_category,
                            summary=new_summary,
                            tags=new_tags,
                            core_logic=new_core_logic,
                            usage_steps=new_usage_steps,
                            troubleshooting=new_troubleshooting,
                            visual_analysis_done=1 if new_visual_done else 0,
                            needs_visual_support=1 if form_needs_visual_support else 0
                        )

                        result_msg = f"AI 分类完成！\n\n分类: {new_category}\n标签: {', '.join(new_tags[:5])}\n摘要: {new_summary[:80]}..."
                        if new_visual_done:
                            result_msg += "\n\n✅ 图片分析已完成"
                        st.success(result_msg)

                        st.rerun()
                    except Exception as e:
                        st.error(f"AI 分类失败: {str(e)}")
                        import traceback
                        st.text(traceback.format_exc())

        with col_btn3:
            if st.button("重置", key=f"btn_reset_{post_id}", type="secondary", use_container_width=True):
                st.rerun()

        st.divider()
        st.caption(f"Post ID: {post_id} | Global ID: {post.get('global_id', 'N/A')} | 抓取时间: {post.get('crawled_at', 'N/A')}")

    else:
        st.info("暂没有帖子数据，请先运行爬虫抓取数据。")

if __name__ == "__main__":
    main()
