"""
SQLite 数据库管理模块
用于管理 REAPER 知识库数据存储
"""

import json
import sqlite3
from pathlib import Path
from typing import Optional, Dict, Any

class KnowledgeDatabase:
    _instance = None
    _lock = __import__("threading").Lock()
    
    def __new__(cls, db_path: str = "data/reaper_knowledge.db"):
        """单例模式，线程安全"""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, db_path: str = "data/reaper_knowledge.db"):
        """
        初始化数据库连接
        :param db_path: 数据库文件路径
        """
        if self._initialized:
            self._ensure_connection()
            return
        
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = None
        self._connect()
        self._create_tables()
        self._initialized = True
        self._ensure_connection()
    
    def _connect(self):
        """建立数据库连接，带自动重连机制"""
        # 检查现有连接是否有效
        if self.conn is not None:
            try:
                self.conn.execute("SELECT 1")
                return  # 连接仍然有效，直接返回
            except Exception:
                self.conn = None  # 连接失效
        
        # 创建新连接
        try:
            self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False, timeout=30.0)
            self.conn.execute("PRAGMA foreign_keys = ON")
            self.conn.execute("PRAGMA journal_mode = WAL")  # 启用 WAL 模式减少锁争用
        except Exception as e:
            self.conn = None
    
    def _ensure_connection(self):
        """确保数据库连接有效，无效则自动重连"""
        if self.conn is None:
            self._connect()
            return
        try:
            self.conn.execute("SELECT 1")
        except Exception:
            self._connect()
    
    def reconnect(self):
        """强制重新建立数据库连接"""
        if self.conn is not None:
            try:
                self.conn.close()
            except:
                pass
            self.conn = None
        self._connect()
        self._initialized = True
    
    def _create_tables(self):
        """创建 posts 表及索引"""
        self._ensure_connection()
        cursor = self.conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS posts (
                source TEXT,
                post_id TEXT,
                global_id TEXT PRIMARY KEY,
                url TEXT UNIQUE,
                title TEXT,
                raw_content TEXT,
                category TEXT,
                summary TEXT,
                core_logic TEXT,
                usage_steps TEXT,
                troubleshooting TEXT,
                download_link TEXT,
                video_link TEXT,
                tags TEXT,
                local_images TEXT,
                crawled_at TEXT,
                last_comment_at TEXT,
                views INTEGER DEFAULT 0,
                needs_visual_support INTEGER DEFAULT 0,
                visual_analysis_done INTEGER DEFAULT 0,
                technical_manual TEXT,
                is_reviewed INTEGER DEFAULT 0,
                is_skill INTEGER DEFAULT 0
            )
        ''')

        # 创建索引以提高检索速度
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_category ON posts(category)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_post_id ON posts(post_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_is_reviewed ON posts(is_reviewed)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_crawled_at ON posts(crawled_at)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_visual_support ON posts(needs_visual_support, visual_analysis_done)')

        self.conn.commit()

        # 数据库迁移：确保新增字段存在
        self._migrate_add_views_column()

    @staticmethod
    def _normalize_tags(tags):
        """
        标签标准化处理
        - 去重
        - 统一转为小写（不区分大小写）
        - 移除空值
        - 排序
        """
        if not tags:
            return []
        
        # 处理不同格式的输入
        if isinstance(tags, str):
            try:
                tags = json.loads(tags)
            except:
                # 尝试逗号分隔格式
                tags = [t.strip() for t in tags.split(',') if t.strip()]
        
        if not isinstance(tags, list):
            tags = [str(tags)]
        
        # 标准化处理
        normalized_tags = []
        seen = set()
        for tag in tags:
            t = str(tag).strip()
            if not t:
                continue
            t_lower = t.lower()
            if t_lower not in seen:
                seen.add(t_lower)
                normalized_tags.append(t)
        
        normalized_tags.sort()
        return normalized_tags

    def _migrate_add_views_column(self):
        """迁移：为旧数据库添加 views 字段"""
        try:
            cursor = self.conn.cursor()
            cursor.execute("PRAGMA table_info(posts)")
            columns = [row[1] for row in cursor.fetchall()]
            if 'views' not in columns:
                cursor.execute("ALTER TABLE posts ADD COLUMN views INTEGER DEFAULT 0")
                self.conn.commit()
        except Exception as e:
            pass
    
    def save_post(self, post_data: Dict[str, Any]) -> str:
        """
        保存帖子数据到数据库
        使用 INSERT OR REPLACE 逻辑，强制覆盖空壳数据
        使用事务保护确保数据完整性
        """
        self._ensure_connection()
        
        # 提取数据
        url = post_data.get("url", "")
        title = post_data.get("title", "")
        raw_content = post_data.get("content", "")
        crawled_at = post_data.get("crawled_at", "")
        
        # 从 ai_classification 提取数据
        ai_class = post_data.get("ai_classification", {})
        category = ai_class.get("category", "Other")
        summary = ai_class.get("summary", "")
        
        # 从 key_points 提取数据
        key_points = ai_class.get("key_points", {})
        core_logic = key_points.get("core_logic", "")
        usage_steps = key_points.get("usage_steps", "")
        troubleshooting = key_points.get("troubleshooting", "")
        
        # 提取下载链接和视频链接（转换为字符串）
        download_links = ai_class.get("download_links", [])
        download_link = json.dumps(download_links, ensure_ascii=False) if isinstance(download_links, list) else str(download_links)
        
        video_links = ai_class.get("video_links", [])
        video_link = json.dumps(video_links, ensure_ascii=False) if isinstance(video_links, list) else str(video_links)
        
        # 提取 tags（标准化后转换为 JSON 字符串）
        tags = ai_class.get("tags", [])
        normalized_tags = self._normalize_tags(tags)
        tags_json = json.dumps(normalized_tags, ensure_ascii=False)
        
        # 生成 global_id（使用 URL 的哈希值）
        global_id = str(hash(url)) if url else ""
        
        # 优先使用传入的 post_id（从列表页传递过来的）
        post_id = post_data.get("post_id", "")
        
        # 保底逻辑：如果传入的 post_id 为空，从 URL 提取
        if not post_id and url:
            import re
            match = re.search(r't=(\d+)', url)
            if match:
                post_id = match.group(1)
        
        # 获取本地图片文件夹路径
        source = post_data.get("source", "reaget_china")
        local_images_folder = post_data.get("local_images", "")
        if not local_images_folder:
            local_images_folder = self._extract_local_images(raw_content, post_id, source)
        
        # 提取新增字段
        last_comment_at = post_data.get("last_comment_at", "")
        views = post_data.get("views", 0)

        # 获取现有的 key_points（用于增量更新）
        existing_post = self.get_post_by_url(url)
        if existing_post:
            # 追加模式：保留原有有效信息
            core_logic = existing_post.get("core_logic", "") if not core_logic else core_logic
            usage_steps = existing_post.get("usage_steps", "") if not usage_steps else usage_steps
            troubleshooting = existing_post.get("troubleshooting", "") if not troubleshooting else troubleshooting
            technical_manual = existing_post.get("technical_manual", "")
            needs_visual_support = existing_post.get("needs_visual_support", 0)
            visual_analysis_done = existing_post.get("visual_analysis_done", 0)
        else:
            technical_manual = ""
            needs_visual_support = post_data.get("needs_visual_support", 0)
            visual_analysis_done = post_data.get("visual_analysis_done", 0)
        
        # 获取现有的审核状态（用于增量更新）
        is_reviewed = 0
        is_skill = 0
        if existing_post:
            is_reviewed = existing_post.get("is_reviewed", 0)
            is_skill = existing_post.get("is_skill", 0)
        
        # 使用事务保护，确保数据完整性
        try:
            with self.conn:
                cursor = self.conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO posts (
                        source, post_id, global_id, url, title, raw_content,
                        category, summary, core_logic, usage_steps, troubleshooting,
                        download_link, video_link, tags, local_images, crawled_at,
                        last_comment_at, views, needs_visual_support, visual_analysis_done, technical_manual,
                        is_reviewed, is_skill
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    "REAPER中文社区",
                    post_id,
                    global_id,
                    url,
                    title,
                    raw_content,
                    category,
                    summary,
                    core_logic,
                    usage_steps,
                    troubleshooting,
                    download_link,
                    video_link,
                    tags_json,
                    local_images_folder,
                    crawled_at,
                    last_comment_at,
                    views,
                    needs_visual_support,
                    visual_analysis_done,
                    technical_manual,
                    is_reviewed,
                    is_skill
                ))
            # 事务自动提交
            
            return global_id
            
        except Exception as e:
            return ""
    
    def _extract_local_images(self, content: str, post_id: str = "", source: str = "reaget_china") -> str:
        """
        从内容中提取本地图片文件夹路径
        返回格式: "photos/topic_{post_id}/"
        如果没有图片，返回空字符串（存储为 NULL）
        """
        import re
        pattern = r'\[本地图片预览: ([^\]]+)\]'
        matches = re.findall(pattern, content)

        if not matches:
            return ""

        folder_path = matches[0].strip()
        if folder_path and not folder_path.endswith('/'):
            folder_path += '/'

        return folder_path
    
    def get_post_by_post_id(self, post_id: str) -> Optional[Dict[str, Any]]:
        """
        根据 post_id 查询帖子
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM posts WHERE post_id = ?', (post_id,))
        row = cursor.fetchone()
        
        if row:
            columns = [desc[0] for desc in cursor.description]
            result = dict(zip(columns, row))
            
            # 解析 JSON 字段
            if result.get("tags"):
                result["tags"] = json.loads(result["tags"])
            # local_images 现在存储文件夹路径字符串，不再需要 JSON 解析
            # 保持原样（字符串）或空字符串
            if result.get("download_link"):
                try:
                    result["download_links"] = json.loads(result["download_link"])
                except:
                    result["download_links"] = result["download_link"]
            if result.get("video_link"):
                try:
                    result["video_links"] = json.loads(result["video_link"])
                except:
                    result["video_links"] = result["video_link"]
            
            return result
        return None
    
    def get_post_by_id(self, post_id: str) -> Optional[Dict[str, Any]]:
        """
        根据 post_id 精准获取单条帖子的所有最新字段
        """
        return self.get_post_by_post_id(post_id)
    
    def get_post_by_global_id(self, global_id: str) -> Optional[Dict[str, Any]]:
        """
        根据 global_id 查询帖子
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM posts WHERE global_id = ?', (global_id,))
        row = cursor.fetchone()
        
        if row:
            columns = [desc[0] for desc in cursor.description]
            result = dict(zip(columns, row))
            
            # 解析 JSON 字段
            if result.get("tags"):
                result["tags"] = json.loads(result["tags"])
            # local_images 存储文件夹路径字符串
            if result.get("download_link"):
                try:
                    result["download_links"] = json.loads(result["download_link"])
                except:
                    result["download_links"] = result["download_link"]
            if result.get("video_link"):
                try:
                    result["video_links"] = json.loads(result["video_link"])
                except:
                    result["video_links"] = result["video_link"]
            
            return result
        return None
    
    def get_post_by_url(self, url: str) -> Optional[Dict[str, Any]]:
        """
        根据 URL 查询帖子
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM posts WHERE url = ?', (url,))
        row = cursor.fetchone()
        
        if row:
            columns = [desc[0] for desc in cursor.description]
            result = dict(zip(columns, row))

            # 解析 JSON 字段
            if result.get("tags"):
                result["tags"] = json.loads(result["tags"])
            # local_images 存储文件夹路径字符串
            if result.get("download_link"):
                try:
                    result["download_links"] = json.loads(result["download_link"])
                except:
                    result["download_links"] = result["download_link"]
            if result.get("video_link"):
                try:
                    result["video_links"] = json.loads(result["video_link"])
                except:
                    result["video_links"] = result["video_link"]

            return result
        return None

    def get_all_posts(self) -> list:
        """
        获取所有帖子
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM posts ORDER BY crawled_at DESC')
        rows = cursor.fetchall()
        
        columns = [desc[0] for desc in cursor.description]
        results = []
        
        for row in rows:
            result = dict(zip(columns, row))

            # 解析 JSON 字段
            if result.get("tags"):
                result["tags"] = json.loads(result["tags"])
            # local_images 存储文件夹路径字符串
            if result.get("download_link"):
                try:
                    result["download_links"] = json.loads(result["download_link"])
                except:
                    result["download_links"] = result["download_link"]
            if result.get("video_link"):
                try:
                    result["video_links"] = json.loads(result["video_link"])
                except:
                    result["video_links"] = result["video_link"]

            results.append(result)

        return results
    
    def get_post_count(self) -> int:
        """
        获取帖子总数
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM posts')
        row = cursor.fetchone()
        return row[0] if row else 0

    def get_unique_categories(self) -> list:
        """
        获取数据库中所有唯一的分类
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        cursor.execute("SELECT DISTINCT category FROM posts WHERE category NOT IN ('已分类', '未分类', '') AND category IS NOT NULL ORDER BY category")
        rows = cursor.fetchall()
        return [row[0] for row in rows] if rows else []

    def get_all_categories(self) -> list:
        """
        获取数据库中所有唯一的分类（与 get_unique_categories 相同，兼容性方法）
        """
        return self.get_unique_categories()

    def get_all_tags(self) -> list:
        """
        从数据库的 tags 字段中解析出所有出现过的唯一标签
        tags 字段存储的是 JSON 字符串格式
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        cursor.execute('SELECT tags FROM posts WHERE tags IS NOT NULL AND tags != "[]"')
        rows = cursor.fetchall()
        
        all_tags = set()
        for row in rows:
            tags_json = row[0]
            try:
                tags = json.loads(tags_json)
                if isinstance(tags, list):
                    all_tags.update(tags)
            except:
                continue
        
        return sorted(list(all_tags))

    def check_needs_update(self, post_id: str, latest_reply_time: str) -> str:
        """
        检查帖子是否需要更新
        :param post_id: 帖子ID
        :param latest_reply_time: 最新回复时间
        :return: 'new' - 新帖子, 'update' - 需要更新, 'skip' - 跳过
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        cursor.execute('SELECT last_comment_at FROM posts WHERE post_id = ?', (post_id,))
        row = cursor.fetchone()
        
        if not row:
            # 数据库中不存在该帖子
            return 'new'
        
        db_time = row[0]
        if not db_time:
            # 数据库中有记录但没有评论时间，需要更新
            return 'update'
        
        # 比较时间
        if latest_reply_time > db_time:
            return 'update'
        else:
            return 'skip'
    
    def update_needs_visual_support(self, post_id: str, needs_support: bool):
        """
        更新帖子是否需要视觉支持
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        cursor.execute(
            'UPDATE posts SET needs_visual_support = ? WHERE post_id = ?',
            (1 if needs_support else 0, post_id)
        )
        self.conn.commit()
    
    def update_visual_analysis_done(self, post_id: str, done: bool):
        """
        更新图片分析完成状态
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        cursor.execute(
            'UPDATE posts SET visual_analysis_done = ? WHERE post_id = ?',
            (1 if done else 0, post_id)
        )
        self.conn.commit()
    
    def update_technical_manual(self, post_id: str, manual: str):
        """
        更新技术手册（追加模式）
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        cursor.execute('SELECT technical_manual FROM posts WHERE post_id = ?', (post_id,))
        row = cursor.fetchone()
        
        if row and row[0]:
            # 追加到现有内容
            new_manual = row[0] + "\n\n---\n\n" + manual
        else:
            new_manual = manual
        
        cursor.execute(
            'UPDATE posts SET technical_manual = ? WHERE post_id = ?',
            (new_manual, post_id)
        )
        self.conn.commit()
    
    def get_posts_needing_visual_analysis(self) -> list:
        """
        获取需要进行多模态图片分析的帖子
        条件：needs_visual_support == True 且 visual_analysis_done == False
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT * FROM posts 
            WHERE needs_visual_support = 1 AND visual_analysis_done = 0
        ''')
        rows = cursor.fetchall()
        
        columns = [desc[0] for desc in cursor.description]
        results = []
        
        for row in rows:
            result = dict(zip(columns, row))

            # 解析 JSON 字段
            if result.get("tags"):
                result["tags"] = json.loads(result["tags"])
            # local_images 存储文件夹路径字符串
            if result.get("download_link"):
                try:
                    result["download_links"] = json.loads(result["download_link"])
                except:
                    result["download_links"] = result["download_link"]
            if result.get("video_link"):
                try:
                    result["video_links"] = json.loads(result["video_link"])
                except:
                    result["video_links"] = result["video_link"]

            results.append(result)

        return results

    def mark_as_reviewed(self, post_id: str, summary: str = None, technical_manual: str = None):
        """
        标记帖子为已审核，并可选更新 summary 和 technical_manual
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        
        if summary is not None or technical_manual is not None:
            # 更新内容
            update_fields = []
            params = []
            if summary is not None:
                update_fields.append("summary = ?")
                params.append(summary)
            if technical_manual is not None:
                update_fields.append("technical_manual = ?")
                params.append(technical_manual)
            
            update_fields.append("is_reviewed = 1")
            params.append(post_id)
            
            sql = f"UPDATE posts SET {', '.join(update_fields)} WHERE post_id = ?"
            cursor.execute(sql, params)
        else:
            cursor.execute('UPDATE posts SET is_reviewed = 1 WHERE post_id = ?', (post_id,))
        
        self.conn.commit()
    
    def mark_as_skill(self, post_id: str):
        """
        标记帖子为可脚本化(Skill)
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        cursor.execute('UPDATE posts SET is_skill = 1, category = "Skill" WHERE post_id = ?', (post_id,))
        self.conn.commit()

    def update_post_fields(self, post_id: str, **fields):
        """
        更新帖子的指定字段
        支持的字段: category, tags, summary, core_logic, usage_steps, troubleshooting, 
                   summary, technical_manual, is_reviewed, is_skill, needs_visual_support, visual_analysis_done
        """
        self._ensure_connection()
        cursor = self.conn.cursor()

        update_fields = []
        params = []

        field_mapping = {
            'category': 'category',
            'summary': 'summary',
            'technical_manual': 'technical_manual',
            'core_logic': 'core_logic',
            'usage_steps': 'usage_steps',
            'troubleshooting': 'troubleshooting',
            'is_reviewed': 'is_reviewed',
            'is_skill': 'is_skill',
            'needs_visual_support': 'needs_visual_support',
            'visual_analysis_done': 'visual_analysis_done',
            'tags': 'tags',
        }

        for field, column in field_mapping.items():
            if field in fields:
                value = fields[field]
                if field == 'tags':
                    # 对 tags 进行标准化处理：支持列表或字符串输入
                    if isinstance(value, list):
                        normalized_tags = self._normalize_tags(value)
                        value = json.dumps(normalized_tags, ensure_ascii=False)
                    elif isinstance(value, str):
                        try:
                            tags_list = json.loads(value)
                            if isinstance(tags_list, list):
                                normalized_tags = self._normalize_tags(tags_list)
                                value = json.dumps(normalized_tags, ensure_ascii=False)
                            else:
                                normalized_tags = self._normalize_tags(value)
                                value = json.dumps(normalized_tags, ensure_ascii=False)
                        except:
                            normalized_tags = self._normalize_tags(value)
                            value = json.dumps(normalized_tags, ensure_ascii=False)
                    else:
                        normalized_tags = self._normalize_tags(value)
                        value = json.dumps(normalized_tags, ensure_ascii=False)
                update_fields.append(f"{column} = ?")
                params.append(value)

        if not update_fields:
            return

        params.append(post_id)
        sql = f"UPDATE posts SET {', '.join(update_fields)} WHERE post_id = ?"
        cursor.execute(sql, params)
        self.conn.commit()

    def get_posts_by_metadata(self, category=None, tags=None, is_reviewed=None, limit=None):
        """
        混合检索预留接口：根据元数据（分类、标签）过滤帖子
        这将作为 Agent 对话系统在向量检索之前的“硬过滤”步骤
        
        Args:
            category: 分类名称（如"资源仓库"）
            tags: 标签列表（如["Lua", "MIDI"]），支持部分匹配
            is_reviewed: 审核状态（0=未审核，1=已审核，None=不限）
            limit: 限制返回结果数量
        
        Returns:
            匹配的帖子列表
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        
        conditions = []
        params = []
        
        # 按分类过滤
        if category:
            conditions.append("category = ?")
            params.append(category)
        
        # 按标签过滤（JSON 数组中的部分匹配）
        if tags:
            # 标准化标签
            normalized_tags = self._normalize_tags(tags)
            if normalized_tags:
                # 构建多个 LIKE 条件（OR 关系）
                tag_conditions = []
                for tag in normalized_tags:
                    tag_lower = tag.lower()
                    # 匹配 JSON 数组中的标签（不区分大小写）
                    tag_conditions.append("LOWER(tags) LIKE ?")
                    params.append(f'%"{tag_lower}"%')
                    tag_conditions.append("LOWER(tags) LIKE ?")
                    params.append(f'%"{tag}"%')
                if tag_conditions:
                    conditions.append(f"({ ' OR '.join(tag_conditions) })")
        
        # 按审核状态过滤
        if is_reviewed is not None:
            conditions.append("is_reviewed = ?")
            params.append(is_reviewed)
        
        # 构建 SQL
        if conditions:
            sql = 'SELECT * FROM posts WHERE ' + ' AND '.join(conditions) + ' ORDER BY crawled_at DESC'
        else:
            sql = 'SELECT * FROM posts ORDER BY crawled_at DESC'
        
        # 添加 LIMIT
        if limit:
            sql += ' LIMIT ?'
            params.append(limit)
        
        cursor.execute(sql, params)
        rows = cursor.fetchall()
        
        columns = [desc[0] for desc in cursor.description]
        results = []
        
        for row in rows:
            result = dict(zip(columns, row))
            
            # 解析 JSON 字段
            if result.get("tags"):
                try:
                    result["tags"] = json.loads(result["tags"])
                except:
                    result["tags"] = []
            if result.get("download_link"):
                try:
                    result["download_links"] = json.loads(result["download_link"])
                except:
                    result["download_links"] = result["download_link"]
            if result.get("video_link"):
                try:
                    result["video_links"] = json.loads(result["video_link"])
                except:
                    result["video_links"] = result["video_link"]

            results.append(result)

        return results

    def get_posts_by_category(self, category: str = None, is_reviewed: int = None) -> list:
        """
        按分类或审核状态筛选帖子
        """
        self._ensure_connection()
        cursor = self.conn.cursor()
        
        conditions = []
        params = []
        
        if category:
            conditions.append("category = ?")
            params.append(category)
        
        if is_reviewed is not None:
            conditions.append("is_reviewed = ?")
            params.append(is_reviewed)
        
        if conditions:
            sql = 'SELECT * FROM posts WHERE ' + ' AND '.join(conditions) + ' ORDER BY crawled_at DESC'
        else:
            sql = 'SELECT * FROM posts ORDER BY crawled_at DESC'
        
        cursor.execute(sql, params)
        rows = cursor.fetchall()
        
        columns = [desc[0] for desc in cursor.description]
        results = []
        
        for row in rows:
            result = dict(zip(columns, row))
            
            # 解析 JSON 字段
            if result.get("tags"):
                result["tags"] = json.loads(result["tags"])
            # local_images 存储文件夹路径字符串
            if result.get("download_link"):
                try:
                    result["download_links"] = json.loads(result["download_link"])
                except:
                    result["download_links"] = result["download_link"]
            if result.get("video_link"):
                try:
                    result["video_links"] = json.loads(result["video_link"])
                except:
                    result["video_links"] = result["video_link"]

            results.append(result)

        return results

    @staticmethod
    def truncate_long_post(content: str, max_replies: int = 8) -> str:
        """
        截断长帖：保留楼主首帖 + 最后 N 条回复
        """
        if not content:
            return content
        
        # 尝试按 "-------------------------" 分割回复
        reply_sep = "-------------------------"
        if reply_sep not in content:
            return content
        
        parts = content.split(reply_sep)
        if len(parts) <= max_replies + 1:
            return content
        
        # 第一部分是楼主首帖
        first_post = parts[0]
        # 最后 N 条回复
        last_replies = parts[-max_replies:]
        
        # 组合
        truncated = f"{first_post}{reply_sep}\n\n[截断：保留最后 {max_replies} 条回复]\n\n{reply_sep}".join(last_replies)
        
        return truncated
    
    @staticmethod
    def check_has_images(local_images: list) -> tuple:
        """
        检查是否有本地图片，返回 (是否有图, 是否需要视觉支持)
        """
        if not local_images or len(local_images) == 0:
            return (False, False)  # 无图，不需要视觉支持
        return (True, True)  # 有图，可能需要视觉支持

    def close(self):
        """关闭数据库连接（仅显式调用）"""
        if self.conn:
            try:
                self.conn.close()
            except:
                pass
            self.conn = None


    def clean_dirty_data(self):
        """清理数据库中的脏数据：删除 post_id 为空或重复的记录"""
        self._ensure_connection()
        try:
            with self.conn:
                cursor = self.conn.cursor()

                # 统计清理前的记录数
                cursor.execute("SELECT COUNT(*) FROM posts")
                before_count = cursor.fetchone()[0]

                # 1. 删除 post_id 为空的记录
                cursor.execute("DELETE FROM posts WHERE post_id IS NULL OR post_id = ''")
                deleted_empty = cursor.rowcount

                # 2. 通过 URL 字段去重，保留最早的一条（MIN(rowid)）
                cursor.execute("DELETE FROM posts WHERE rowid NOT IN (SELECT MIN(rowid) FROM posts GROUP BY url)")
                deleted_duplicate = cursor.rowcount

                # 统计清理后的记录数
                cursor.execute("SELECT COUNT(*) FROM posts")
                after_count = cursor.fetchone()[0]

                return {"cleaned": deleted_empty + deleted_duplicate, "remaining": after_count}
        except Exception as e:
            return None

    TAG_NORMALIZATION_MAP = {
        "lua": "脚本",
        "eel2": "脚本",
        "python": "脚本",
        "jsfx": "插件",
        "vst": "插件",
        "vst3": "插件",
        "au": "插件",
        "track": "轨道",
        "midi": "MIDI",
        "envelope": "包络",
        "routing": "路由",
        "video": "视频",
        "reapack": "扩展",
        "混音": "混音",
        "录音": "录音",
        "声效设计": "声效设计",
        "工作流": "工作流",
        "automation": "自动化",
        "淡入淡出": "效果",
        "eq": "效果",
        "压缩": "效果",
        "混响": "效果",
    }

    def normalize_tags(self, tags: list) -> dict:
        """
        标签归一化：将技术词汇映射到通用标签
        返回: {"original": [...], "normalized": [...]}
        """
        original_tags = [t.strip() for t in tags if t.strip()]
        normalized_tags = []

        for tag in original_tags:
            tag_lower = tag.lower()
            if tag_lower in self.TAG_NORMALIZATION_MAP:
                normalized = self.TAG_NORMALIZATION_MAP[tag_lower]
                if normalized not in normalized_tags:
                    normalized_tags.append(normalized)
            else:
                if tag not in normalized_tags:
                    normalized_tags.append(tag)

        return {
            "original": original_tags,
            "normalized": normalized_tags
        }

    def hybrid_search_by_tags(
        self,
        query: str = None,
        tags: list = None,
        category: str = None,
        is_reviewed: int = None,
        limit: int = 50
    ) -> list:
        """
        混合检索：先用 SQL 过滤，再用向量匹配
        用于 Agent 检索时先按 category 和 tags 过滤

        Args:
            query: 向量检索的查询文本（可选）
            tags: 要过滤的标签列表（可选）
            category: 要过滤的分类（可选）
            is_reviewed: 审核状态过滤（可选）
            limit: 返回数量限制

        Returns:
            符合条件的帖子列表
        """
        self._ensure_connection()
        cursor = self.conn.cursor()

        where_clauses = []
        params = []

        if category:
            where_clauses.append("category = ?")
            params.append(category)

        if tags:
            placeholders = ",".join(["?" for _ in tags])
            where_clauses.append(f"tags LIKE ? OR tags LIKE ? OR tags LIKE ?")
            tags_patterns = [f"%{tag}%" for tag in tags]
            params.extend(tags_patterns)

        if is_reviewed is not None:
            where_clauses.append("is_reviewed = ?")
            params.append(is_reviewed)

        if where_clauses:
            sql = "SELECT * FROM posts WHERE " + " AND ".join(where_clauses) + " ORDER BY crawled_at DESC LIMIT ?"
        else:
            sql = "SELECT * FROM posts ORDER BY crawled_at DESC LIMIT ?"
        params.append(limit)

        cursor.execute(sql, params)
        rows = cursor.fetchall()

        columns = [desc[0] for desc in cursor.description]
        results = []

        for row in rows:
            result = dict(zip(columns, row))
            if result.get("tags"):
                try:
                    result["tags"] = json.loads(result["tags"])
                except:
                    result["tags"] = []
            results.append(result)

        return results

    def save_tags(self, post_id: str, tags: list):
        """保存标签到指定帖子（自动归一化）"""
        normalized = self.normalize_tags(tags)
        all_tags = normalized["original"] + normalized["normalized"]
        unique_tags = list(dict.fromkeys(all_tags))
        self.update_post_fields(post_id, tags=unique_tags)

    # 移除 __del__ 析构函数，保持连接持久化
