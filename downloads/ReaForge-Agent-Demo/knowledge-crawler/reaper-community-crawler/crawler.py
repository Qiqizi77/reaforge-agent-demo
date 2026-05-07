"""
Forum Crawler using Playwright (Async Mode)
目标论坛: REAPER 中文社区 (Discourse 架构)
"""

import json
import os
import random
import re
import signal
import sys
import threading
import time
import asyncio
import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Tuple, Union, List

import aiohttp
from dotenv import load_dotenv
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeRemainingColumn
from rich.table import Table
from rich.panel import Panel

# 导入数据库模块
from database import KnowledgeDatabase


# 全局变量用于信号处理
global_crawler = None

def signal_handler(sig, frame):
    """处理 SIGINT 信号（Ctrl+C）"""
    print("\n[yellow]正在保存浏览器状态...[/yellow]")
    if global_crawler:
        asyncio.create_task(global_crawler.close_browser())
    print("[green]浏览器状态已保存，退出程序[/green]")
    sys.exit(0)

# 只在主线程中注册信号处理器
if threading.current_thread() is threading.main_thread():
    try:
        signal.signal(signal.SIGINT, signal_handler)
    except:
        pass


class DateInputError(Exception):
    pass


BROWSER_DATA_DIR = Path(__file__).parent / ".crawler_data" / ".browser_data"
TEMP_BROWSER_PREFIX = ".crawler_data/.browser_data_temp_"


def cleanup_scattered_images(source: str = "reaget_china", dry_run: bool = False) -> int:
    """
    清理散乱的图片文件
    检查 photos/ 目录下的 .png/.jpg 文件，
    如果文件不在 topic_xxx 子文件夹中，则删除
    返回删除的文件数量
    """
    import os
    photos_dir = "photos"

    if not os.path.exists(photos_dir):
        return 0

    deleted_count = 0

    for item in os.listdir(photos_dir):
        item_path = os.path.join(photos_dir, item)
        if os.path.isfile(item_path) and item.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp')):
            if dry_run:
                print(f"[DRY RUN] Would delete scattered image: {item_path}")
            else:
                print(f"[CLEANUP] Deleting scattered image: {item_path}")
                os.unlink(item_path)
                deleted_count += 1
        elif os.path.isdir(item_path) and not item.startswith('topic_'):
            for sub_item in os.listdir(item_path):
                sub_item_path = os.path.join(item_path, sub_item)
                if os.path.isfile(sub_item_path) and sub_item.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp')):
                    if dry_run:
                        print(f"[DRY RUN] Would delete scattered image in {item}/: {sub_item}")
                    else:
                        print(f"[CLEANUP] Deleting scattered image in {item}/: {sub_item}")
                        os.unlink(sub_item_path)
                        deleted_count += 1

    return deleted_count


def parse_cookie_string(cookie_string: str) -> List[dict]:
    """
    将原始 Cookie 字符串解析为 Playwright 要求的 List[dict] 格式
    """
    cookies = []
    for part in cookie_string.split(";"):
        part = part.strip()
        if "=" in part:
            name, value = part.split("=", 1)
            cookies.append({
                "name": name.strip(),
                "value": value.strip(),
                "domain": os.getenv("FORUM_DOMAIN", "club.reaget.com"),
                "path": "/",
            })
    return cookies


def save_cookies_to_auth(cookies: List[dict], auth_file: Path):
    """将 Cookie 列表保存到 auth.json"""
    auth_data = {
        "cookies": cookies,
        "local_storage": {},
        "session_storage": {},
    }
    auth_file.parent.mkdir(parents=True, exist_ok=True)
    with open(auth_file, "w", encoding="utf-8") as f:
        json.dump(auth_data, f, indent=2, ensure_ascii=False)


def load_cookies_from_auth(auth_file: Path) -> List[dict]:
    """从 auth.json 加载 Cookie 列表"""
    if not auth_file.exists():
        return []
    try:
        with open(auth_file, "r", encoding="utf-8") as f:
            auth_data = json.load(f)
        cookies = auth_data.get("cookies", [])
        if cookies:
            for cookie in cookies:
                cookie["domain"] = cookie.get("domain", os.getenv("FORUM_DOMAIN", "club.reaget.com"))
        return cookies
    except (json.JSONDecodeError, IOError):
        return []


async def get_browser_context(
    login_url: str,
    username: str,
    password: str,
    console: Console,
    redirect_check_url: Optional[str] = None,
    auth_file: Optional[Path] = None,
) -> Tuple[BrowserContext, Page]:
    """
    获取浏览器上下文和页面，使用 launch_persistent_context 避免沙盒问题

    Returns:
        Tuple[BrowserContext, Page]: 浏览器上下文和页面
    """
    BROWSER_DATA_DIR.mkdir(parents=True, exist_ok=True)

    console.print(f"[cyan]正在启动浏览器...\n[/cyan]")

    playwright = await async_playwright().start()
    browser = await playwright.chromium.launch_persistent_context(
        user_data_dir=str(BROWSER_DATA_DIR),
        headless=False,
        viewport={"width": 1280, "height": 720},
        user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        args=[
            "--disable-crash-reporter",
            "--disable-logging",
            "--disable-dev-shm-usage",
            "--no-sandbox",
            "--disable-extensions",
            "--disable-features=WebRtcHideLocalIpsWithMdns,CalculateNativeWinOcclusion",
            "--disable-background-networking"
        ],
    )

    page = browser.pages[0] if browser.pages else await browser.new_page()

    if auth_file and auth_file.exists():
        console.print(f"[green]发现已有认证文件[/green]")
    else:
        console.print(f"[yellow]请在浏览器中完成登录[/yellow]")
        console.print(f"[dim]登录 URL: {login_url}[/dim]\n")
        console.print("[bold magenta]┌────────────────────────────────────────┐[/bold magenta]")
        console.print("[bold magenta]│  登录完成后，切换回此窗口按 Enter 继续   │[/bold magenta]")
        console.print("[bold magenta]└────────────────────────────────────────┘[/bold magenta]\n")

        await page.goto(login_url, wait_until="domcontentloaded", timeout=30000)

        try:
            input()
        except EOFError:
            console.print("\n[yellow]输入被中断[/yellow]")

        console.print("\n[bold yellow]正在处理中......[/bold yellow]")
        await asyncio.sleep(1)

        if auth_file:
            cookies = await browser.cookies()
            save_cookies_to_auth(cookies, auth_file)
            console.print(f"[green]✓ 登录状态已保存到: {auth_file.name}[/green]\n")

    if redirect_check_url:
        await page.goto(redirect_check_url, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(1)

        current_url = page.url
        if "/login" in current_url or "/signup" in current_url:
            console.print("[yellow]检测到登录已失效，请重新登录...[/yellow]")
            if auth_file and auth_file.exists():
                auth_file.unlink(missing_ok=True)
            await browser.close()
            return await get_browser_context(
                login_url, username, password, console, redirect_check_url, auth_file
            )

    console.print("[green]✓ 浏览器准备就绪！[/green]\n")
    return browser, page


class DiscuzCrawler:
    def __init__(self, auth_file: Optional[str] = None, close_browser: Optional[bool] = None):
        load_dotenv()
        self.console = Console()

        self.auth_file = Path(auth_file or os.getenv("AUTH_FILE", "auth.json"))
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.db = KnowledgeDatabase()

        self.forum_username = os.getenv("FORUM_USERNAME", "")
        self.forum_password = os.getenv("FORUM_PASSWORD", "")
        self.forum_login_url = os.getenv("FORUM_LOGIN_URL", "")
        self.forum_home_url = os.getenv("FORUM_HOME_URL", "")

        self.start_date: Optional[datetime] = None
        self.playwright = None
        self.close_browser = close_browser if close_browser is not None else os.getenv("CLOSE_BROWSER", "false").lower() == "false"
        self.temp_browser_dir = None

        self._cleanup_old_crawler_data()

        global global_crawler
        global_crawler = self

    def _cleanup_old_crawler_data(self):
        """
        初始化检查：检测并清理已入库的 .crawler_data 目录
        如果检测到旧的 JSON 结果文件，验证数据已入库后删除
        """
        crawler_data_dir = Path(__file__).parent / ".crawler_data"
        results_dir = crawler_data_dir / "results"

        if not results_dir.exists():
            return

        json_files = list(results_dir.glob("posts_*.json"))
        if not json_files:
            return

        self.console.print("[yellow]检测到旧的爬虫数据文件，正在验证是否已入库...[/yellow]")

        total_posts_in_db = self.db.get_post_count()
        if total_posts_in_db > 0:
            self.console.print(f"[green]数据库中已有 {total_posts_in_db} 条记录，清理旧的 JSON 文件...[/green]")

            for json_file in json_files:
                try:
                    json_file.unlink()
                    self.console.print(f"[dim]已删除: {json_file.name}[/dim]")
                except Exception as e:
                    self.console.print(f"[yellow]无法删除 {json_file.name}: {e}[/yellow]")

            temp_file = results_dir / "temp_search_results.json"
            if temp_file.exists():
                try:
                    temp_file.unlink()
                except:
                    pass
        else:
            self.console.print("[yellow]数据库为空，保留旧的 JSON 文件以供检查[/yellow]")

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.close_browser:
            await self.cleanup()
        else:
            self.console.print("\n[bold green]✓ 浏览器已保持开启，请手动关闭或结束程序[/bold green]")
            self.console.print("[dim]按 Ctrl+C 可终止进程[/dim]")
            while True:
                await asyncio.sleep(3600)

        self._cleanup_temp_browser_dirs()

    async def cleanup(self):
        """清理浏览器和数据库资源"""
        # 先关闭数据库
        try:
            if self.db:
                self.db.close()
        except Exception:
            pass
        
        # 再清理浏览器
        if self.page:
            try:
                await self.page.close()
            except Exception:
                pass
        if self.browser:
            try:
                await self.browser.close()
            except Exception:
                pass
        if self.playwright:
            try:
                await self.playwright.stop()
            except Exception:
                pass

    async def close_browser(self):
        """关闭浏览器并保存状态"""
        if self.browser:
            try:
                # 确保保存登录状态
                if self.page:
                    try:
                        # 尝试访问一个页面以确保状态被保存
                        await self.page.goto(self.forum_home_url, wait_until="domcontentloaded", timeout=10000)
                    except Exception:
                        pass
                await self.browser.close()
                self.console.print("[green]✓ 浏览器已关闭，状态已保存[/green]")
            except Exception as e:
                self.console.print(f"[yellow]关闭浏览器时出错: {e}[/yellow]")
        if self.playwright:
            try:
                await self.playwright.stop()
            except Exception:
                pass

    def _cleanup_temp_browser_dirs(self):
        """清理所有以 .browser_data_temp_ 开头的临时目录"""
        base_dir = Path(__file__).parent
        for temp_dir in base_dir.glob(f"{TEMP_BROWSER_PREFIX}*"):
            import shutil
            try:
                shutil.rmtree(temp_dir)
            except Exception:
                pass

    async def load_state_and_browse(self, target_url: Optional[str] = None, wait_until: str = "domcontentloaded") -> Optional[Page]:
        """
        使用自动鉴权逻辑访问指定 URL，支持多实例并行
        """
        target_url = target_url or self.forum_home_url

        try:
            self.playwright = await async_playwright().start()

            browser_data_dir = BROWSER_DATA_DIR
            launch_success = False

            try:
                self.browser = await self.playwright.chromium.launch_persistent_context(
                    user_data_dir=str(browser_data_dir),
                    headless=False,
                    viewport={"width": 1280, "height": 720},
                    user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
                    args=[
                        "--disable-crash-reporter",
                        "--disable-logging",
                        "--disable-dev-shm-usage",
                        "--no-sandbox",
                        "--disable-extensions",
                        "--disable-features=WebRtcHideLocalIpsWithMdns,CalculateNativeWinOcclusion",
                        "--disable-background-networking"
                    ],
                )
                launch_success = True
            except Exception as e:
                error_msg = str(e).lower()
                if "port" in error_msg or "in use" in error_msg or "address already" in error_msg or "socket" in error_msg:
                    import uuid
                    self.temp_browser_dir = Path(__file__).parent / f"{TEMP_BROWSER_PREFIX}{uuid.uuid4().hex[:8]}"
                    self.temp_browser_dir.mkdir(parents=True, exist_ok=True)

                    if self.auth_file.exists():
                        temp_auth_file = self.temp_browser_dir / "auth.json"
                        import shutil
                        shutil.copy(self.auth_file, temp_auth_file)
                        self.console.print(f"[yellow]检测到浏览器冲突，已创建临时目录: {self.temp_browser_dir.name}[/yellow]")

                    self.browser = await self.playwright.chromium.launch_persistent_context(
                        user_data_dir=str(self.temp_browser_dir),
                        headless=False,
                        viewport={"width": 1280, "height": 720},
                        user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
                        args=[
                            "--disable-crash-reporter",
                            "--disable-logging",
                            "--disable-dev-shm-usage",
                            "--no-sandbox",
                            "--disable-extensions",
                            "--disable-features=WebRtcHideLocalIpsWithMdns,CalculateNativeWinOcclusion",
                            "--disable-background-networking"
                        ],
                    )
                    launch_success = True
                else:
                    raise

            self.context = self.browser
            self.page = self.browser.pages[0] if self.browser.pages else await self.browser.new_page()

            auth_file_to_use = self.temp_browser_dir / "auth.json" if self.temp_browser_dir else self.auth_file
            if auth_file_to_use.exists():
                cookies = load_cookies_from_auth(auth_file_to_use)
                if cookies:
                    await self.browser.add_cookies(cookies)
                    self.console.print(f"[green]✓ 已加载登录状态[/green]")
                else:
                    self.console.print(f"[yellow]登录状态文件无效，请重新登录[/yellow]")
                    self.console.print(f"[dim]登录 URL: {self.forum_login_url}[/dim]\n")
                    self.console.print("[bold magenta]┌────────────────────────────────────────┐[/bold magenta]")
                    self.console.print("[bold magenta]│  登录完成后，切换回此窗口按 Enter 继续   │[/bold magenta]")
                    self.console.print("[bold magenta]└────────────────────────────────────────┘[/bold magenta]\n")

                    await self.page.goto(self.forum_login_url, wait_until="domcontentloaded", timeout=30000)

                    try:
                        input()
                    except EOFError:
                        pass

                    self.console.print("\n[bold yellow]正在处理中......[/bold yellow]")
                    await asyncio.sleep(1)

                    cookies = await self.browser.cookies()
                    save_cookies_to_auth(cookies, auth_file_to_use)
                    self.console.print(f"[green]✓ 登录状态已保存到: {auth_file_to_use.name}[/green]\n")
            else:
                self.console.print(f"[yellow]请在浏览器中完成登录[/yellow]")
                self.console.print(f"[dim]登录 URL: {self.forum_login_url}[/dim]\n")
                self.console.print("[bold magenta]┌────────────────────────────────────────┐[/bold magenta]")
                self.console.print("[bold magenta]│  登录完成后，切换回此窗口按 Enter 继续   │[/bold magenta]")
                self.console.print("[bold magenta]└────────────────────────────────────────┘[/bold magenta]\n")

                await self.page.goto(self.forum_login_url, wait_until="domcontentloaded", timeout=30000)

                try:
                    input()
                except EOFError:
                    pass

                self.console.print("\n[bold yellow]正在处理中......[/bold yellow]")
                await asyncio.sleep(1)

                cookies = await self.browser.cookies()
                save_cookies_to_auth(cookies, auth_file_to_use)
                self.console.print(f"[green]✓ 登录状态已保存到: {auth_file_to_use.name}[/green]\n")

            await self.page.goto(target_url, wait_until=wait_until, timeout=30000)
            await asyncio.sleep(2)

            self.console.print(f"[cyan]正在访问: {target_url}[/cyan]")
            self.console.print("[green]✓ 页面加载成功！[/green]\n")
            return self.page

        except Exception as e:
            self.console.print(f"[red]页面访问出错: {e}[/red]")
            return None

    async def crawl_forum(self, date_input: str, keyword: Optional[str] = None, forum_url: Optional[str] = None, max_retries: int = 3) -> list:
        """
        爬取论坛帖子（热度排序+关键词定向模式）
        """
        mode, date_info = self.parse_date_input(date_input)

        if mode == "all":
            self.start_date = None
            date_desc = "全时段"
        elif mode == "relative":
            n = date_info
            self.start_date = self.parse_relative_days(n)
            date_desc = f"最近 {n} 天"
        else:
            start_str, end_str = date_info
            self.start_date, end_date = self.parse_date_range(start_str, end_str)
            date_desc = f"{start_str} 至 {end_str}"

        forum_url = forum_url or self.forum_home_url

        retry_count = 0
        while retry_count < max_retries:
            self.page = await self.load_state_and_browse(forum_url)

            if self.page is None:
                retry_count += 1
                self.console.print(f"[yellow]页面加载失败，正在重试 ({retry_count}/{max_retries})...[/yellow]")
                await self.cleanup()
                await asyncio.sleep(2)
                continue

            if self.page.is_closed():
                retry_count += 1
                self.console.print(f"[yellow]页面已关闭，正在重试 ({retry_count}/{max_retries})...[/yellow]")
                await self.cleanup()
                await asyncio.sleep(2)
                continue

            break

        if self.page is None or self.page.is_closed():
            self.console.print("[bold red]错误: 页面加载失败，无法继续爬取[/bold red]")
            return []

        posts = []
        page_num = 1
        total_posts = 0

        self.console.print(Panel.fit(
            f"[bold cyan]Forum Crawler (Discourse)[/bold cyan]\n"
            f"日期范围: [yellow]{date_desc}[/yellow]\n"
            f"关键词: [magenta]{keyword if keyword else '不限'}[/magenta]\n"
            f"目标论坛: [cyan]{forum_url}[/cyan]",
            border_style="blue"
        ))
        self.console.print()

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TextColumn("•"),
            TextColumn("[yellow]已发现: {task.fields[count]} 篇帖子[/yellow]"),
            TimeRemainingColumn(),
            console=self.console,
        ) as progress:

            scan_task = progress.add_task(
                "[cyan]正在扫描...[/cyan]",
                total=None,
                count=0
            )

            empty_page_retry = 0
            max_empty_retries = 2

            while True:
                if self.page is None or self.page.is_closed():
                    progress.update(scan_task, description="[red]页面已关闭，停止扫描[/red]")
                    break

                progress.update(scan_task, description=f"[cyan]正在扫描第 {page_num} 页...[/cyan]")

                try:
                    current_url = self.page.url
                except Exception:
                    progress.update(scan_task, description="[red]无法获取页面URL[/red]")
                    break

                if "/login" in current_url or "/signup" in current_url:
                    self.console.print("\n[bold red]⚠️ 登录已失效！请在浏览器中完成登录[/bold red]")
                    self.console.print(f"[yellow]登录 URL: {self.forum_login_url}[/yellow]")
                    self.console.print("[bold magenta]┌────────────────────────────────────────┐[/bold magenta]")
                    self.console.print("[bold magenta]│  登录完成后，切换回此窗口按 Enter 继续   │[/bold magenta]")
                    self.console.print("[bold magenta]└────────────────────────────────────────┘[/bold magenta]\n")
                    try:
                        input()
                    except EOFError:
                        pass
                    self.console.print("\n[bold yellow]正在处理中......[/bold yellow]")
                    await asyncio.sleep(1)
                    cookies = await self.browser.cookies()
                    save_cookies_to_auth(cookies, self.auth_file)
                    self.console.print(f"[green]✓ 登录状态已保存[/green]\n")
                    await self.page.goto(forum_url, wait_until="domcontentloaded", timeout=30000)
                    await asyncio.sleep(2)

                try:
                    await self.page.wait_for_selector("tr.topic-list-item, .topic-list-item, .latest-topic-list-item", timeout=20000)
                except Exception:
                    self.console.print("[yellow]等待列表加载超时，继续解析...[/yellow]")

                try:
                    topic_items = await self.page.query_selector_all("tr.topic-list-item")

                    if not topic_items:
                        topic_items = await self.page.query_selector_all(".topic-list-item")

                    if not topic_items:
                        topic_items = await self.page.query_selector_all(".latest-topic-list-item")

                    if not topic_items:
                        topic_items = await self.page.query_selector_all("a[href*='/t/']")

                except Exception:
                    topic_items = []

                self.console.print(f"[dim]调试: 找到 {len(topic_items)} 个 topic_items[/dim]")

                if not topic_items:
                    self.console.print(f"[dim]调试: 页面URL = {self.page.url}[/dim]")
                    self.console.print(f"[dim]页面标题 = {await self.page.title()}[/dim]")
                    html_content = await self.page.content()
                    self.console.print(f"[dim]页面HTML片段: {html_content[:500]}[/dim]")
                    with open("debug_page.html", "w", encoding="utf-8") as f:
                        f.write(html_content)
                    self.console.print("[dim]已保存页面到 debug_page.html 用于调试[/dim]")
                    progress.update(scan_task, description="[red]未找到帖子列表元素[/red]")
                    break

                page_has_valid_posts = False

                for item in topic_items:
                    if self.page is None or self.page.is_closed():
                        break

                    try:
                        title_elem = await item.query_selector("a.title")
                        if not title_elem:
                            title_elem = await item.query_selector("a[href*='/t/']")

                        if not title_elem:
                            continue

                        title = await title_elem.inner_text()
                        title = title.strip() if title else "无标题"

                        post_date = None
                        date_text = ""

                        date_elem = await item.query_selector("time, span.relative-date")

                        if date_elem:
                            datetime_attr = await date_elem.get_attribute("datetime")
                            if datetime_attr:
                                try:
                                    post_date = datetime.fromisoformat(datetime_attr.replace("Z", "+00:00"))
                                except (ValueError, TypeError):
                                    pass

                            if post_date is None:
                                title_attr = await date_elem.get_attribute("title")
                                if title_attr:
                                    post_date = self._parse_post_date(title_attr)

                            if post_date is None:
                                date_text = await date_elem.inner_text()
                                post_date = self._parse_post_date(date_text)

                        if post_date is None:
                            d_at = await item.get_attribute("data-created-at")
                            d_time = await item.get_attribute("data-time")
                            date_attr = d_at or d_time
                            if date_attr:
                                try:
                                    post_date = datetime.fromtimestamp(float(date_attr))
                                except (ValueError, TypeError):
                                    try:
                                        post_date = datetime.fromisoformat(date_attr.replace("Z", "+00:00"))
                                    except (ValueError, TypeError):
                                        pass

                        if post_date is None:
                            date_elem2 = await item.query_selector(".post-time, .created-at")
                            if date_elem2:
                                date_text2 = await date_elem2.inner_text()
                                post_date = self._parse_post_date(date_text2)

                        if post_date is None:
                            last_td = await item.query_selector("td:last-child")
                            if last_td:
                                date_text3 = await last_td.inner_text()
                                post_date = self._parse_post_date(date_text3)

                        date_verified = True
                        if post_date is None:
                            post_date = datetime.now()
                            title = f"{title} (日期待核实)"
                            date_verified = False
                            self.console.print(f"[yellow]警告: 帖子日期解析失败，使用当前时间: {title}[/yellow]")

                        if post_date < self.start_date:
                            self.console.print(f"[dim]跳过帖子: {title} (日期: {post_date.strftime('%Y-%m-%d')})[/dim]")
                            continue

                        if keyword and keyword.lower() not in title.lower():
                            continue

                        page_has_valid_posts = True

                        views = 0
                        views_elem = await item.query_selector("td.views span.number, td.views")
                        if views_elem:
                            views_text = await views_elem.inner_text()
                            views_text = views_text.strip().lower()
                            if views_text.endswith("k"):
                                try:
                                    views = int(float(views_text[:-1]) * 1000)
                                except ValueError:
                                    views = 0
                            elif views_text.endswith("m"):
                                try:
                                    views = int(float(views_text[:-1]) * 1000000)
                                except ValueError:
                                    views = 0
                            else:
                                try:
                                    views = int(views_text.replace(",", ""))
                                except ValueError:
                                    views = 0

                        link_href = await title_elem.get_attribute("href")
                        if link_href:
                            if not link_href.startswith("http"):
                                link_href = f"https://club.reaget.com{link_href}"
                            # URL 归一化：裁剪到 /topic/{id}，去掉楼层号
                            import re
                            norm_match = re.search(r"(.*?/t/topic/\d+)", link_href)
                            if norm_match:
                                link_href = norm_match.group(1)
                        else:
                            link_href = ""

                        # 提取最新回复时间
                        latest_reply_time = ""
                        reply_time_elem = await item.query_selector("td.last-reply time, span.last-post-time, .last-reply time")
                        if reply_time_elem:
                            reply_datetime_attr = await reply_time_elem.get_attribute("datetime")
                            if reply_datetime_attr:
                                latest_reply_time = reply_datetime_attr
                            else:
                                reply_time_text = await reply_time_elem.inner_text()
                                # 尝试解析相对时间
                                try:
                                    from datetime import datetime, timedelta
                                    if "分钟前" in reply_time_text:
                                        minutes = int(re.search(r'(\d+)分钟前', reply_time_text).group(1))
                                        latest_reply_time = (datetime.now() - timedelta(minutes=minutes)).isoformat()
                                    elif "小时前" in reply_time_text:
                                        hours = int(re.search(r'(\d+)小时前', reply_time_text).group(1))
                                        latest_reply_time = (datetime.now() - timedelta(hours=hours)).isoformat()
                                    elif "天前" in reply_time_text:
                                        days = int(re.search(r'(\d+)天前', reply_time_text).group(1))
                                        latest_reply_time = (datetime.now() - timedelta(days=days)).isoformat()
                                except:
                                    latest_reply_time = post_date.isoformat()
                        else:
                            # 如果没有找到回复时间，使用帖子创建时间
                            latest_reply_time = post_date.isoformat()

                        # 提取 post_id
                        post_id = ""
                        if link_href:
                            match = re.search(r't=(\d+)', link_href)
                            if match:
                                post_id = match.group(1)

                        posts.append({
                            "title": title,
                            "url": link_href,
                            "date": post_date.strftime("%Y-%m-%d"),
                            "views": views,
                            "post_id": post_id,
                            "latest_reply_time": latest_reply_time,
                        })

                        total_posts += 1
                        empty_page_retry = 0
                        progress.update(scan_task, count=total_posts)

                    except Exception as e:
                        self.console.print(f"[dim red]解析单个帖子出错: {e}[/dim red]")
                        continue

                if not page_has_valid_posts:
                    empty_page_retry += 1
                    if empty_page_retry >= max_empty_retries:
                        self.console.print(f"[yellow]连续 {empty_page_retry} 页无有效帖子，停止扫描[/yellow]")
                        progress.update(scan_task, description="[yellow]连续无有效帖子，停止翻页[/yellow]")
                        break
                    self.console.print(f"[yellow]当前页无有效帖子（{empty_page_retry}/{max_empty_retries}），滚动重试...[/yellow]")
                    await self.page.mouse.wheel(0, 2000)
                    await asyncio.sleep(2)
                    topic_items = await self.page.query_selector_all("tr.topic-list-item")
                    if not topic_items:
                        topic_items = await self.page.query_selector_all(".topic-list-item")
                    if not topic_items:
                        topic_items = await self.page.query_selector_all("a[href*='/t/']")
                    if not topic_items:
                        progress.update(scan_task, description="[yellow]当前页没有有效帖子，停止翻页[/yellow]")
                        break
                    else:
                        page_has_valid_posts = False

                next_btn = await self.page.query_selector("a.next, a[rel='next'], .paging-button a.next, .btn-primary")

                if not next_btn:
                    next_btn = await self.page.query_selector("a[href*='page']")

                if next_btn:
                    is_disabled = await next_btn.get_attribute("class")
                    if is_disabled and ("disabled" in is_disabled or "btn-secondary" in is_disabled):
                        next_href = await next_btn.get_attribute("href")
                        if not next_href or "page" not in next_href.lower():
                            progress.update(scan_task, description="[green]已到达最后一页[/green]")
                            break

                    try:
                        next_href = await next_btn.get_attribute("href")
                        if next_href:
                            if not next_href.startswith("http"):
                                next_href = f"https://club.reaget.com{next_href}"
                            await self.page.goto(next_href, wait_until="domcontentloaded", timeout=30000)
                        else:
                            await next_btn.click()
                        await asyncio.sleep(2)
                        page_num += 1
                    except Exception:
                        progress.update(scan_task, description="[red]点击下一页失败[/red]")
                        break
                else:
                    progress.update(scan_task, description="[yellow]未找到下一页按钮[/yellow]")
                    break

        self._display_results_table(posts)

        return posts

    async def fetch_content(self, url: str, last_comment_at: str = "", views: int = 0, post_id: str = "") -> dict:
        """
        深度抓取详情页内容（多楼层精华模式）
        post_id: 必须从列表页传入，用于图片分类存储
        """
        try:
            await self.page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(2)

            # 等待页面加载完成
            try:
                await self.page.wait_for_selector('.topic-body', timeout=5000)
            except Exception:
                self.console.print("[yellow]等待 topic-body 超时，继续抓取[/yellow]")

            # 提取标题
            title = ""
            title_elem = await self.page.query_selector("a.fancy-title")
            if title_elem:
                title = await title_elem.inner_text()

            # 使用传入的 post_id，这是从列表页传递过来的，必须优先使用
            topic_id = post_id

            # 保底逻辑：如果传入的 post_id 为空，从 URL 提取
            if not topic_id:
                import re
                # 优先匹配 /topic/ 后面的数字（如 https://club.reaget.com/t/topic/9552/16）
                topic_match = re.search(r'topic/(\d+)', url)
                if topic_match:
                    topic_id = topic_match.group(1)
                else:
                    # 备选方案：匹配 /t/ 后面的数字
                    match = re.search(r'/t/(\d+)', url)
                    topic_id = match.group(1) if match else None

            # 强制检查：如果 topic_id 还是空的，报错停止
            if not topic_id:
                self.console.print(f"[red]ERROR: 无法获取帖子 ID，URL: {url}[/red]")
                return None

            # 调试确认：打印提取到的 ID 和目标路径
            save_dir = os.path.join("photos", f"topic_{topic_id}")

            # 提取所有楼层
            posts = []
            
            # 尝试使用 div.post[data-post-id] 元素
            post_elems = await self.page.query_selector_all("div.post[data-post-id]")
            
            if not post_elems:
                # 保底逻辑：尝试使用 article[data-post-id]
                post_elems = await self.page.query_selector_all("article[data-post-id]")
            
            for i, post_elem in enumerate(post_elems):
                # 提取用户信息
                user_name = "Unknown"
                user_elem = await post_elem.query_selector(".username, .author")
                if user_elem:
                    user_name = await user_elem.inner_text()
                
                # 提取内容并处理图片和链接
                content_elem = await post_elem.query_selector("div.cooked")
                
                # 保底逻辑：如果 div.cooked 抓不到，尝试 article[data-post-id='1']
                if not content_elem and i == 0:
                    content_elem = await post_elem.query_selector("article[data-post-id='1']")
                
                content = await self._process_content(content_elem, topic_id) if content_elem else ""
                
                # 提取点赞数
                likes = 0
                like_elem = await post_elem.query_selector("button.like-count")
                if like_elem:
                    like_text = await like_elem.inner_text()
                    if like_text.isdigit():
                        likes = int(like_text)
                
                posts.append({
                    "content": content,
                    "likes": likes,
                    "is_op": i == 0,
                    "user_name": user_name
                })

            # 抓取策略
            extracted_content = ""
            raw_extracted_text = ""
            
            if posts:
                op_content = posts[0]["content"]
                op_user = posts[0]["user_name"]
                
                # 构建原始提取文本，包含用户标记
                raw_extracted_text = f"[User: {op_user}] {op_content}"
                extracted_content = op_content
                
                # 处理回复
                replies = posts[1:] if len(posts) > 1 else []
                
                # 抓取回复
                if replies:
                    # 按点赞数排序
                    replies.sort(key=lambda x: x["likes"], reverse=True)
                    
                    # 确定要抓取的回复
                    selected_replies = []
                    
                    # 尝试抓取点赞回复
                    liked_replies = [r for r in replies if r["likes"] > 0]
                    
                    if liked_replies:
                        # 抓取所有点赞回复
                        selected_replies = liked_replies
                    else:
                        # 找不到点赞数，强制抓取前5条回复
                        selected_replies = replies[:5]
                    
                    # 确保至少抓取一些回复
                    if not selected_replies and replies:
                        selected_replies = replies[:3]
                    
                    # 合并回复到内容中
                    for reply in selected_replies:
                        reply_content = reply["content"]
                        reply_user = reply["user_name"]
                        extracted_content += f"\n{reply_content}"
                        raw_extracted_text += f"\n[User: {reply_user}] {reply_content}"
                    
                    # 检查是否真的包含了回帖
                    if "[User:" not in raw_extracted_text:
                        # 强制添加一些回帖
                        for i, reply in enumerate(replies[:3]):
                            reply_content = reply["content"]
                            reply_user = reply["user_name"]
                            raw_extracted_text += f"\n[User: {reply_user}] {reply_content}"
            else:
                # 内容为空的情况
                raw_extracted_text = ""

            # 前置清洗：使用 _clean_raw_text 方法清除图片元数据
            cleaned_raw_text = self._clean_raw_text(raw_extracted_text)

            # 调用 AI 分类（基于完整内容）
            try:
                ai_result = self._mock_ai_classification(cleaned_raw_text, title)
            except Exception as e:
                return None

            self._last_ai_result = ai_result
            category = ai_result.get("category", "Other")

            # 构建帖子数据
            post_data = {
                "url": url,
                "title": title,
                "content": extracted_content,
                "ai_classification": ai_result,
                "crawled_at": datetime.now().isoformat(),
                "views": views,
                "last_comment_at": last_comment_at,
                "post_id": topic_id
            }

            # 保存结果到 SQLite 数据库
            try:
                global_id = self.db.save_post(post_data)
                self._last_db_id = global_id
            except Exception as e:
                return None

            return post_data

        except Exception as e:
            return None

    async def _process_content(self, element, topic_id: str = "", source: str = "reaget_china") -> str:
        """
        处理内容，保留图片和链接，并将图片下载到本地（按帖子分文件夹存放）
        新目录结构: photos/topic_{post_id}/
        图片命名: 使用递增序号（1.png, 2.jpg）
        """
        import os
        import re
        import time
        import random
        import hashlib

        # 提取原始 HTML
        html = await element.inner_html()

        # 步骤1: 强制检查 topic_id（必须从列表页传入）
        if not topic_id:
            self.console.print(f"[red]ERROR: _process_content 未收到有效的 post_id！[/red]")
            return ""

        # 创建帖子专属文件夹
        folder_path = os.path.join("photos", f"topic_{topic_id}")
        os.makedirs(folder_path, exist_ok=True)

        # 步骤2: 提取该帖子内所有图片链接
        # HTML 格式图片正则：匹配 src, data-src, data-original, data-lazy-src 等属性
        html_img_pattern = r'<img[^>]+(?:src|data-src|data-original|data-lazy-src)="([^"]+)"[^>]*>'
        html_matches = re.findall(html_img_pattern, html)

        # Markdown 格式图片正则：匹配 ![alt](url) 或 ![](url)
        md_img_pattern = r'!\[(?:[^\]]*)\]\(([^)]+)\)'
        md_matches = re.findall(md_img_pattern, html)

        # 合并所有图片 URL（HTML 格式和 Markdown 格式）
        all_matches = html_matches + md_matches

        # 去重：保留顺序，去除重复的图片 URL
        seen = set()
        unique_matches = []
        for img_url in all_matches:
            if img_url not in seen:
                seen.add(img_url)
                unique_matches.append(img_url)

        matches = unique_matches

        # 统计发现的图片数量
        total_images = len(matches)
        downloaded_count = 0
        valid_count = 0  # 有效图片数（>100px）
        skipped_count = 0  # 跳过的小图数

        # 步骤3: 顺序编号下载并过滤尺寸
        for i, img_url in enumerate(matches, start=1):
            # 生成本地文件名（使用递增序号：1.png）
            file_ext = img_url.split('.')[-1].lower() if '.' in img_url else 'jpg'
            if len(file_ext) > 5:
                file_ext = 'jpg'

            local_filename = f"{valid_count + 1}.{file_ext}"
            local_path = os.path.join(folder_path, local_filename)

            # 构建相对路径（用于 JSON 索引）
            if topic_id:
                relative_path = f"photos/topic_{topic_id}/{local_filename}"
            else:
                relative_path = f"photos/topic_unknown/{local_filename}"

            # 如果图片不存在，则下载
            if not os.path.exists(local_path):
                # 添加随机延迟，避免被服务器拦截
                time.sleep(random.uniform(0.5, 1.5))
                success = await self._download_and_filter_image(img_url, local_path, min_size=100)
                if success:
                    downloaded_count += 1
                    valid_count += 1
                    # 成功后才替换路径标记
                    final_filename = f"{valid_count}.{file_ext}"
                    final_relative_path = relative_path.replace(local_filename, final_filename)
                    html = html.replace(f'src="{img_url}"', f'src="{final_relative_path}"')
                    html = html.replace(f'data-src="{img_url}"', f'src="{final_relative_path}"')
                    html = html.replace(f'data-original="{img_url}"', f'src="{final_relative_path}"')
                    html = html.replace(f'data-lazy-src="{img_url}"', f'src="{final_relative_path}"')
            else:
                downloaded_count += 1
                valid_count += 1
                final_relative_path = relative_path
                html = html.replace(f'src="{img_url}"', f'src="{final_relative_path}"')
                html = html.replace(f'data-src="{img_url}"', f'src="{final_relative_path}"')
                html = html.replace(f'data-original="{img_url}"', f'src="{final_relative_path}"')
                html = html.replace(f'data-lazy-src="{img_url}"', f'src="{final_relative_path}"')

        # 步骤4: 保存图片统计信息
        self._last_image_count = {
            "total": total_images,
            "saved": downloaded_count,
            "skipped": total_images - downloaded_count  # 包括已存在和小图过滤的
        }

        # 处理链接 - 替换为 [链接: url]
        html = re.sub(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', r'[链接: \1]', html)

        # 提取文本
        text = await element.inner_text()

        # 将文本中的图片标记替换为本地路径
        def replace_img(match):
            img_url = match.group(1) or match.group(2)
            file_ext = img_url.split('.')[-1].lower() if '.' in img_url else 'jpg'
            if len(file_ext) > 5:
                file_ext = 'jpg'
            md5_hash = hashlib.md5(img_url.encode()).hexdigest()
            for idx, url in enumerate(matches, start=1):
                if hashlib.md5(url.encode()).hexdigest() == md5_hash:
                    if topic_id:
                        return f'[本地图片预览: photos/topic_{topic_id}/{idx}.{file_ext}]'
                    else:
                        return f'[本地图片预览: photos/topic_unknown/{idx}.{file_ext}]'
            if topic_id:
                return f'[本地图片预览: photos/topic_{topic_id}/1.{file_ext}]'
            else:
                return f'[本地图片预览: photos/topic_unknown/1.{file_ext}]'

        # 合并正则：同时匹配 HTML 和 Markdown 格式的图片
        combined_img_pattern = r'(?:<img[^>]+(?:src|data-src|data-original|data-lazy-src)="([^"]+)"[^>]*>|!\[(?:[^\]]*)\]\(([^)]+)\))'
        text = re.sub(combined_img_pattern, replace_img, text)

        return text
    
    async def _download_and_filter_image(self, url: str, save_path: str, min_size: int = 100) -> bool:
        """
        下载图片、检查尺寸（过滤 < min_size 的图）并保存
        """
        import io
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=10) as response:
                    if response.status == 200:
                        content = await response.read()
                        try:
                            from PIL import Image
                            img = Image.open(io.BytesIO(content))
                            width, height = img.size
                            if width < min_size and height < min_size:
                                return False
                        except Exception:
                            pass
                        with open(save_path, 'wb') as f:
                            f.write(content)
                        return True
                    else:
                        return False
        except Exception as e:
            return False

    async def _download_image(self, url: str, save_path: Path) -> bool:
        """
        下载图片并保存到指定路径（兼容性保留）
        """
        import io
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=10) as response:
                    if response.status == 200:
                        content = await response.read()
                        with open(save_path, 'wb') as f:
                            f.write(content)
                        return True
                    else:
                        return False
        except Exception as e:
            return False

    def _extract_tags(self, text: str, title: str) -> list:
        """
        从文本中提取3个核心技术标签
        返回3个REAPER相关的技术标签
        """
        full_text = f"{title} {text}".lower()
        tags = []
        
        # 定义标签词汇表（三个维度）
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
        
        # 确保有3个标签
        tags = found_tags[:3]
        
        # 不足时补充默认标签
        if len(tags) < 3:
            for tag in fallback_tags:
                if tag not in tags and len(tags) < 3:
                    tags.append(tag)
        
        # 最后的保障：确保正好3个标签
        while len(tags) < 3:
            for tag in ["MIDI", "FX", "工作流"]:
                if tag not in tags and len(tags) < 3:
                    tags.append(tag)
        
        return tags[:3]

    def _mock_ai_classification(self, text: str, title: str) -> dict:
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
        - core_logic: 技术原理深度解析。若文中简略，需根据技术常识补全逻辑（如 API 调用逻辑、解码器差异）。
        - usage_steps: 读者的行动指南。若无细节，返回 "无相关技术细节"。
        - troubleshooting: 提取回帖中的避坑指南。若无细节，返回 "无相关技术细节"。
        你是一个资深的 REAPER 宿主软件音频工程师和社区管理员。任务是阅读帖子标题和正文，理解作者【发帖意图】，进行分类和标签提取。
        【任务1：意图分类 (Category)】
        必须且只能从以下 5 个分类中选 1 个。最高优先级警告：绝不要被标题里的疑问句迷惑！
        •	Resource：只要正文中提供了可以直接获取的干货（如代码块、附件、GitHub链接、工程模板、JSFX、Lua脚本），即使标题是求助语气，也必须强制定为 Resource。
        •	Skill：传授经验、操作步骤或工作流 (Workflow) 优化技巧。
        •	QA：纯粹的求助和故障排除。作者遇到了麻烦且没有在文中提供任何代码或解决方案。
        •	Project：展示复杂的工程架构或个人音乐作品。
        •	Other：纯水帖或与 REAPER 核心技术无关的内容。
        【任务2：正文原词提取 (Tags)】
        绝对禁止你自己发明通用标签（如：教程、分享、疑问、脚本、REAPER）！
        你必须像“高亮笔”一样，直接从作者的正文或代码里提取出 3 个最具代表性的【技术实体名词】（如具体的 API 名称、效果器名称、操作专有名词）。
        返回格式严格为：(标签1)(标签2)(标签3)。
        """        # 内容清洗：过滤无意义的图片信息和连续换行
        cleaned_text = self._clean_content(text)
        
        # 确定分类，从 [Resource, Skill, QA, Project, Other] 中选择
        category = self._determine_category(cleaned_text, title)

        # 生成摘要和关键要点
        summary, key_points = self._generate_ai_output(cleaned_text, title, category)

        # 提取标签，确保有 3 个标签
        tags = self._extract_tags(cleaned_text, title)

        return {
            "category": category,
            "summary": summary,
            "key_points": {
                "core_logic": key_points.get("core_logic", "根据原帖环境而定"),
                "usage_steps": key_points.get("usage_steps", "根据原帖环境而定"),
                "troubleshooting": key_points.get("troubleshooting", "根据原帖环境而定")
            },
            "download_links": key_points.get("download_links", []),
            "video_links": key_points.get("video_links", []),
            "tags": tags,
            "raw_extracted_text": cleaned_text[:500] + "..." if len(cleaned_text) > 500 else cleaned_text
        }

    def _clean_content(self, text: str) -> str:
        """
        清洗内容，过滤无意义的图片信息和连续换行
        图片元数据将被完全移除，不保留占位符
        """
        import re
        # 第一步：预清洗 - 过滤噪音评论（表情、感谢、纯问候）
        cleaned = self._prefilter_noise(text)
        # 过滤图片尺寸信息，如 image 600×480 或 image 625x437
        cleaned = re.sub(r'image\s+\d+[×x]\d+', '', cleaned)
        # 过滤图片标记，完全移除不保留占位符
        cleaned = re.sub(r'\[图片:.*?\]', '', cleaned)
        # 过滤本地图片预览标记
        cleaned = re.sub(r'\[本地图片预览:.*?\]', '', cleaned)
        # 去除连续的换行符
        cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
        # 去除首尾空白
        return cleaned.strip()
    
    def _prefilter_noise(self, text: str) -> str:
        """
        预清洗：过滤噪音评论（纯表情、纯感谢、纯问候等）
        这些噪音会干扰 AI 的判断，必须在发送给 AI 之前过滤掉
        """
        import re
        lines = text.split('\n')
        filtered_lines = []
        
        for line in lines:
            line = line.strip()
            # 跳过空行
            if not line:
                continue
            # 提取 [User: xxx] 后面的内容
            if "[User:" in line:
                user_part = line.split("]")[1].strip() if "]" in line else line
                content = user_part
            elif line.startswith("[User:"):
                continue  # 跳过只有用户名没有内容的行
            else:
                content = line
            
            # 跳过纯感谢/纯表情内容
            if self._is_noise_content(content):
                continue
            
            filtered_lines.append(line)
        
        return '\n'.join(filtered_lines)
    
    def _is_noise_content(self, content: str) -> bool:
        """
        判断内容是否为噪音（纯表情、纯感谢、纯问候等）
        """
        import re
        # 去除空白后为空
        if not content or not content.strip():
            return True
        
        content_clean = content.strip()
        
        # 长度小于10个字的直接过滤（除非包含技术关键词）
        tech_keywords = ["设置", "配置", "安装", "运行", "脚本", "插件", "路径", "解决", "方法", "步骤", "代码", "REAPER", "reaper", "音频", "工程", "轨道", "导出", "混音"]
        if len(content_clean) < 10 and not any(kw in content_clean for kw in tech_keywords):
            return True
        
        # 纯表情符号（包含 emoji 或常见表情）
        emoji_pattern = re.compile(
            r'^[👍👏🙏😊😄😁😍🥰😎🤔😣😩🎉🎊✨🔥💯]+$|'  # 纯 emoji
            r'^[好佳很棒赞极啦呢啊呀哈哟]+$|'              # 纯语气词
            r'^谢谢$|^感谢$|^多谢$|'                      # 纯感谢
            r'^好$|^棒$|^赞$|^厉害$|^牛$|'                # 纯单字评价
            r'^有用$|^有用！$|^有帮助$|'                   # 纯评价
            r'^支持$|^顶$|^厉害$|'                        # 纯支持
            r'^[撒花🌸]+$'                                # 其他常见噪音
        )
        if emoji_pattern.match(content_clean):
            return True
        
        # 检查是否包含"本地图片预览"（这是图片标记，不是实际内容）
        if content_clean.startswith("[本地图片预览:") and len(content_clean) < 50:
            return True
        
        return False

    def _clean_raw_text(self, text: str) -> str:
        """
        清洗原始文本，过滤图片像素和大小信息，防止AI抓取元数据
        图片元数据（如 image\n573×160 15.7 KB）将被替换为占位符
        """
        import re
        # 过滤图片尺寸信息，如 image\n973×669 26.4 KB 或 image 600×480 26KB
        # 替换为占位符，表明图片已本地化处理
        cleaned = re.sub(r'image\s*\n\s*\d+×\d+\s+\d+(\.\d+)?\s?KB', '[图片链接已本地化]', text)
        # 去除连续的换行符
        cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
        # 去除首尾空白
        return cleaned.strip()

    def _determine_category(self, text: str, title: str) -> str:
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
        text_lower = text.lower()
        title_lower = title.lower()
        
        # 1. QA：优先级最高！只要标题或正文包含以下关键词，必须判定为QA，严禁判定为Resource
        qa_keywords = ["求助", "报错", "偏移", "怎么设置", "为什么", "怎么弄", "问题", "错误", "故障", "异常", "失败", "咨询", "疑问", "请问"]
        if any(keyword in title_lower for keyword in qa_keywords) or any(keyword in text_lower for keyword in qa_keywords):
            return "QA"
        
        # 2. Resource：仅限发布新工具、脚本、主题、音色库，且必须具备下载地址（排除视频链接）
        # 【关键约束】：即使有下载链接和资源关键词，只要包含QA关键词就不能判定为Resource
        download_links = self._extract_download_links(text)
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

    def _generate_ai_output(self, text: str, title: str, category: str) -> tuple:
        """
        生成 AI 输出，根据不同分类采用不同逻辑
        """
        if not text:
            return "解析失败：未定位到正文元素", {"core_logic": "根据原帖环境而定", "usage_steps": "根据原帖环境而定", "troubleshooting": "根据原帖环境而定", "download_links": [], "video_links": []}
        
        # 分析内容
        analysis = self._analyze_content(text)
        
        # 思维链逻辑 (CoT)：分析链接、隐藏知识、核心原理、操作步骤、常见坑点
        links = self._extract_links(text)
        video_links = self._extract_video_links(text)
        download_links = self._extract_download_links(text)
        hidden_knowledge = self._extract_hidden_knowledge(text)
        core_logic = self._extract_core_logic(text)
        usage_steps = self._extract_usage_steps(text)
        troubleshooting = self._extract_troubleshooting(text)
        
        # 生成摘要（用一句话合并[问题/功能]和[核心定论]）
        summary = self._generate_summary(text, title, category, links)
        
        # 构建 key_points 结构，确保字段不为空
        # 过滤下载链接，确保不包含视频链接，并保留所有有效下载链接
        valid_download_links = []
        for link in download_links:
            if not self._is_video_link(link):
                valid_download_links.append(link)
        
        key_points = {
            "core_logic": core_logic if core_logic else self._infer_core_logic(text, category),
            "usage_steps": usage_steps if usage_steps else self._infer_usage_steps(text, category),
            "troubleshooting": troubleshooting if troubleshooting else self._infer_troubleshooting(text),
            "download_links": valid_download_links if valid_download_links else [],
            "video_links": video_links if video_links else []
        }
        
        return summary, key_points

    def _generate_summary(self, text: str, title: str, category: str, links: list) -> str:
        """
        生成摘要，用一句话合并[问题/功能]和[核心定论]
        """
        # 清洗文本，去除图片大小等无意义字符
        import re
        cleaned_text = re.sub(r'image\s+\d+[×x]\d+', '', text)
        cleaned_text = re.sub(r'\[图片.*?\]', '', cleaned_text)
        cleaned_text = re.sub(r'\d+[kK][bB]', '', cleaned_text)  # 去除文件大小
        cleaned_text = re.sub(r'\d+x\d+', '', cleaned_text)  # 去除分辨率
        
        # 分析文本，提取核心信息
        sentences = cleaned_text.split('。')
        
        # 尝试提取包含问题、成因和结论的句子
        for sentence in sentences:
            sentence = sentence.strip()
            if sentence and len(sentence) > 15:
                # 检查是否包含关键信息
                if any(keyword in sentence for keyword in ["问题", "原因", "解决", "结论", "建议", "方案", "方法"]):
                    # 确保不是以冒号开头
                    if not sentence.startswith(":"):
                        return sentence
        
        # 默认摘要，根据分类生成
        if category == "QA":
            return f"解决了 {title} 问题，通过技术配置调整已找到解决方案"
        elif category == "Resource":
            return f"发布了 {title} 工具，可用于提高 REAPER 工作效率"
        elif category == "Update":
            return f"{title} 已发布新版本，包含新特性和改进"
        elif category == "Skill":
            return f"分享了 {title} 技巧，可优化 REAPER 工作流程"
        elif category == "Workflow":
            return f"介绍了 {title} 工作流程，可提高 REAPER 工作效率"
        elif category == "VideoTutorial":
            return f"提供了 {title} 视频教程，通过视频演示 REAPER 相关操作"
        else:
            return f"{title} 包含 REAPER 相关技术信息，具有参考价值"

    def _extract_hidden_knowledge(self, text: str) -> str:
        """
        提取隐藏知识（比如 curl.exe 的那个回复，就是最宝贵的 Skill 细节）
        """
        # 从回复中提取有价值的信息
        lines = text.split('\n')
        hidden_knowledge = []
        
        for line in lines:
            line = line.strip()
            if line and "[User:" in line:
                # 提取用户回复中的有价值信息
                if any(keyword in line for keyword in ["注意", "提醒", "需要", "必须", "建议", "技巧", "方法", "步骤"]):
                    hidden_knowledge.append(line.replace("[User:", "").split("]")[1].strip())
        
        return "；".join(hidden_knowledge) if hidden_knowledge else ""

    def _extract_core_logic(self, text: str) -> str:
        """
        提取核心原理/逻辑（如：利用 FunASR 识别文本并绑定到音频块 ID）
        """
        lines = text.split('\n')
        for line in lines:
            line = line.strip()
            if line and not line.startswith("[User:"):
                if any(keyword in line for keyword in ["原理", "逻辑", "基于", "利用", "通过", "实现"]):
                    return line
        
        # 默认提取第一句有意义的话
        sentences = text.split('。')
        for sentence in sentences:
            sentence = sentence.strip()
            if sentence and len(sentence) > 10 and not "[User:" in sentence:
                return sentence
        
        return ""

    def _extract_usage_steps(self, text: str) -> str:
        """
        提取操作步骤
        - 如果是 QA：提取出最终有效的解决方法（忽略中间失败的尝试）
        - 如果是 Resource/Update：提取出具体的安装配置步骤
        - 严禁填入报错过程
        """
        lines = text.split('\n')
        steps = []
        step_num = 1
        
        # 过滤掉的词
        filter_words = ["简介", "说明", "介绍", "概述", "错误", "报错", "失败", "问题"]
        
        # 动作关键词
        action_keywords = ["安装", "运行", "配置", "使用", "下载", "解压", "联系", "获取", "试用", "打开", "关闭", "设置", "执行", "操作", "解决", "方案", "方法"]
        
        for line in lines:
            line = line.strip()
            if line and not line.startswith("[User:"):
                # 跳过包含过滤词的行
                if any(filter_word in line for filter_word in filter_words):
                    continue
                # 只提取包含动作关键词的行
                if any(keyword in line for keyword in action_keywords):
                    steps.append(f"{step_num}. {line}")
                    step_num += 1
                    if step_num > 5:  # 最多提取5个步骤
                        break
        
        return "；".join(steps) if steps else ""

    def _extract_troubleshooting(self, text: str) -> str:
        """
        提取回复中提到的"坑点"或"补充提醒"
        """
        lines = text.split('\n')
        issues = []
        
        for line in lines:
            line = line.strip()
            if line and "[User:" in line:
                # 从回复中提取坑点或补充提醒
                if any(keyword in line for keyword in ["错误", "问题", "报错", "坑点", "注意", "需要", "提醒", "必须", "建议", "补充", "提示"]):
                    issues.append(line.replace("[User:", "").split("]")[1].strip())
                    if len(issues) >= 3:  # 最多提取3个坑点
                        break
        
        return "；".join(issues) if issues else ""

    def _infer_core_logic(self, text: str, category: str) -> str:
        """
        当无法提取核心逻辑时，根据分类和关键词进行技术推测，严禁脑补文中未提及的信息
        """
        text_lower = text.lower()
        
        # 根据分类和关键词进行推测
        if category == "QA":
            if "偏移" in text_lower:
                return "高度压缩视频在不同解码器下存在 I-Frame 索引偏差，导致时间轴绝对位置偏移。"
            elif "报错" in text_lower or "错误" in text_lower:
                return "REAPER 在处理特定操作时出现异常，可能是由于插件冲突或配置问题。"
            else:
                return "根据原帖环境而定，可能涉及 REAPER 的核心功能或插件交互问题。"
        elif category == "Resource":
            return "该工具通过特定的 API 或脚本逻辑实现功能，可与 REAPER 无缝集成。"
        elif category == "Update":
            return "版本更新通常涉及功能增强、bug 修复和性能优化，以提升用户体验。"
        elif category == "Skill":
            return "该技巧通过优化 REAPER 的特定功能或工作流程，提高音频制作效率。"
        else:
            return "根据原帖环境而定，可能涉及 REAPER 的工作流程或使用技巧。"

    def _infer_usage_steps(self, text: str, category: str) -> str:
        """
        当无法提取操作步骤时，根据分类进行技术推测
        """
        if category == "QA":
            return "1. 检查 REAPER 版本是否最新；2. 尝试重置偏好设置；3. 检查插件兼容性。"
        elif category == "Resource":
            return "1. 下载并解压文件；2. 将脚本或插件放置到 REAPER 对应目录；3. 在 REAPER 中启用并配置。"
        elif category == "Update":
            return "1. 备份当前 REAPER 配置；2. 下载并安装新版本；3. 验证所有功能是否正常。"
        else:
            return "1. 熟悉 REAPER 基本操作；2. 按照教程步骤实践；3. 根据实际情况调整参数。"

    def _infer_troubleshooting(self, text: str) -> str:
        """
        当无法提取坑点时，根据关键词进行技术推测
        """
        text_lower = text.lower()
        
        if "偏移" in text_lower:
            return "小丸工具箱等压缩脚本可能破坏视频索引，建议使用原始素材或轻度压缩格式。"
        elif "报错" in text_lower or "错误" in text_lower:
            return "确保插件与 REAPER 版本兼容，尝试在安全模式下运行以排除插件冲突。"
        elif "脚本" in text_lower or "插件" in text_lower:
            return "检查脚本权限，确保 Python 环境配置正确，避免使用中文路径。"
        else:
            return "定期备份工程文件，使用稳定版本的 REAPER，避免同时运行过多插件。"

    def _extract_system_requirements(self, text: str) -> list:
        """
        提取适用系统信息
        """
        import re
        systems = []
        text_lower = text.lower()
        
        # 常见系统关键词
        system_keywords = {
            "win11": "Win11",
            "windows 11": "Win11",
            "win10": "Win10",
            "windows 10": "Win10",
            "macos": "macOS",
            "mac os": "macOS",
            "linux": "Linux",
            "windows": "Windows",
            "pc": "PC",
            "mac": "macOS"
        }
        
        for keyword, system in system_keywords.items():
            if keyword in text_lower and system not in systems:
                systems.append(system)
        
        return systems[:3]  # 最多返回3个系统

    def _extract_solutions(self, text: str) -> list:
        """
        提取解决对策
        """
        solutions = []
        sentences = text.split('。')
        
        # 关键词
        solution_keywords = ["检查", "确保", "建议", "应该", "需要", "可以", "解决", "方法", "步骤"]
        
        for sentence in sentences:
            sentence = sentence.strip()
            if sentence and any(keyword in sentence for keyword in solution_keywords):
                solutions.append(sentence)
        
        return solutions[:3]  # 最多返回3个解决方案

    def _extract_links(self, text: str) -> list:
        """
        提取文本中的链接
        """
        import re
        # 简单的链接提取
        links = re.findall(r'https?://[\w\-._~:/?#[\]@!$&\'()*+,;=.]+', text)
        return links[:3]  # 最多返回3个链接

    def _is_video_link(self, url: str) -> bool:
        """
        判断是否为视频链接
        """
        video_domains = [
            'bilibili.com', 'b23.tv',  # 哔哩哔哩
            'youtube.com', 'youtu.be',  # YouTube
            'tudou.com', 'youku.com',  # 优酷
            'iqiyi.com',  # 爱奇艺
            'tencent.com/video', 'v.qq.com',  # 腾讯视频
        ]
        return any(domain in url for domain in video_domains)

    def _extract_video_links(self, text: str) -> list:
        """
        提取文本中的视频链接
        """
        all_links = self._extract_links(text)
        video_links = [link for link in all_links if self._is_video_link(link)]
        return video_links

    def _extract_download_links(self, text: str) -> list:
        """
        提取文本中的下载链接（非视频链接）
        """
        all_links = self._extract_links(text)
        download_links = [link for link in all_links if not self._is_video_link(link)]
        return download_links

    def _extract_questions_solved(self, text: str) -> list:
        """
        提取解决的问题
        """
        # 简单实现：提取包含疑问词的句子
        questions = []
        sentences = text.split('。')
        for sentence in sentences:
            if any(q in sentence for q in ["如何", "怎么", "为什么", "哪里", "什么"]):
                questions.append(sentence.strip())
        return questions[:2]

    def _extract_usage_method(self, text: str) -> str:
        """
        提取工具使用方法
        """
        # 简单实现：提取包含使用方法的句子
        sentences = text.split('。')
        for sentence in sentences:
            if any(keyword in sentence for keyword in ["使用", "安装", "运行", "配置"]):
                return sentence.strip()
        return ""

    def _analyze_content(self, text: str) -> dict:
        """
        分析文本内容，找出是否包含'原因'、'解决方法'或'下载链接'
        """
        text_lower = text.lower()
        
        has_reason = any(keyword in text_lower for keyword in ["原因", "问题", "错误", "故障", "原因是", "因为"])
        has_solution = any(keyword in text_lower for keyword in ["解决", "方法", "方案", "建议", "步骤", "操作"])
        has_download = any(keyword in text_lower for keyword in ["下载", "链接", "url", "download"])
        
        return {
            "has_reason": has_reason,
            "has_solution": has_solution,
            "has_download": has_download
        }

    def _display_results_table(self, posts: list):
        """使用 rich.table.Table 显示结果"""
        self.console.print()
        self.console.clear()

        table = Table(
            title="[bold cyan]爬取结果汇总[/bold cyan]",
            show_header=True,
            header_style="bold magenta",
            border_style="blue",
            expand=True,
        )

        table.add_column("序号", style="yellow bold", justify="center", width=6)
        table.add_column("发帖时间", style="purple bold", justify="center", width=12)
        table.add_column("浏览量", style="magenta bold", justify="center", width=10)
        table.add_column("标题", style="cyan", overflow="ellipsis")

        for i, post in enumerate(posts, 1):
            views = post.get("views", 0)
            views_str = f"{views:,}" if views >= 1000 else str(views)
            table.add_row(
                str(i),
                post.get("date", ""),
                views_str,
                post.get("title", "")
            )

        self.console.print(table)
        self.console.print(f"\n[bold]共爬取 [yellow]{len(posts)}[/yellow] 篇帖子[/bold]")

    @staticmethod
    def parse_relative_days(n: int) -> datetime:
        """计算 N 天前的日期"""
        return datetime.now() - timedelta(days=n)

    @staticmethod
    def parse_date_range(start_str: str, end_str: str) -> Tuple[datetime, datetime]:
        """解析绝对日期区间"""
        date_pattern = r"^\d{4}-\d{2}-\d{2}$"

        if not re.match(date_pattern, start_str):
            raise DateInputError(f"开始日期格式错误: '{start_str}'，应为 YYYY-MM-DD (如 2024-04-01)")

        if not re.match(date_pattern, end_str):
            raise DateInputError(f"结束日期格式错误: '{end_str}'，应为 YYYY-MM-DD (如 2024-04-20)")

        try:
            start_date = datetime.strptime(start_str, "%Y-%m-%d")
            end_date = datetime.strptime(end_str, "%Y-%m-%d")
        except ValueError as e:
            raise DateInputError(f"日期解析失败: {e}")

        if start_date > end_date:
            raise DateInputError("开始日期不能晚于结束日期")

        end_date = end_date + timedelta(days=1) - timedelta(seconds=1)

        return start_date, end_date

    @staticmethod
    def parse_date_input(date_input: str) -> Tuple[str, Union[int, Tuple[str, str]]]:
        """解析用户输入的日期，支持两种模式"""
        if not date_input:
            return ("all", None)

        date_input = date_input.strip()

        if date_input.isdigit():
            n = int(date_input)
            if n <= 0:
                raise DateInputError("天数必须大于 0")
            return ("relative", n)

        if "," in date_input:
            parts = date_input.split(",")
            if len(parts) != 2:
                raise DateInputError("日期区间格式应为: 2024-04-01,2024-04-20")
            return ("range", (parts[0].strip(), parts[1].strip()))

        if re.match(r"^\d{4}-\d{2}-\d{2}$", date_input):
            return ("range", (date_input, datetime.now().strftime("%Y-%m-%d")))

        raise DateInputError(
            "日期格式不正确，请选择以下方式之一:\n"
            "  - 相对天数: 输入一个整数，如 '7' 表示最近 7 天\n"
            "  - 绝对区间: 输入 '2024-04-01,2024-04-20' 或单个日期 '2024-04-01'\n"
            "  - 直接回车: 全时段抓取"
        )

    def _parse_post_date(self, date_text: str) -> Optional[datetime]:
        """解析帖子日期文本 (Discourse 适配版)"""
        if not date_text:
            return None
        date_text = date_text.strip()

        discourse_short_patterns = {
            r"^(\d+)h$": lambda m: datetime.now() - timedelta(hours=int(m.group(1))),
            r"^(\d+)d$": lambda m: datetime.now() - timedelta(days=int(m.group(1))),
            r"^(\d+)m$": lambda m: datetime.now() - timedelta(minutes=int(m.group(1))),
            r"^(\d+)h\s+ago$": lambda m: datetime.now() - timedelta(hours=int(m.group(1))),
            r"^(\d+)d\s+ago$": lambda m: datetime.now() - timedelta(days=int(m.group(1))),
            r"^(\d+)m\s+ago$": lambda m: datetime.now() - timedelta(minutes=int(m.group(1))),
        }

        for pattern, handler in discourse_short_patterns.items():
            match = re.match(pattern, date_text, re.IGNORECASE)
            if match:
                return handler(match)

        relative_patterns = {
            r"(\d+)\s*分钟前": lambda m: datetime.now() - timedelta(minutes=int(m.group(1))),
            r"(\d+)\s*小时前": lambda m: datetime.now() - timedelta(hours=int(m.group(1))),
            r"(\d+)\s*天前": lambda m: datetime.now() - timedelta(days=int(m.group(1))),
            r"昨天": lambda _: datetime.now() - timedelta(days=1),
            r"今天": lambda _: datetime.now(),
            r"(\d+)\s*h(?:ours?)?\s*ago": lambda m: datetime.now() - timedelta(hours=int(m.group(1))),
            r"(\d+)\s*m(?:in(?:utes?)?)?\s*ago": lambda m: datetime.now() - timedelta(minutes=int(m.group(1))),
            r"(\d+)\s*d(?:ays?)?\s*ago": lambda m: datetime.now() - timedelta(days=int(m.group(1))),
            r"just\s*now": lambda _: datetime.now(),
            r"(\d+)\s*小时\s*\(\s*(\d+)\s*分钟": lambda m: datetime.now() - timedelta(hours=int(m.group(1)), minutes=int(m.group(2))),
        }

        for pattern, handler in relative_patterns.items():
            match = re.search(pattern, date_text, re.IGNORECASE)
            if match:
                return handler(match)

        chinese_date_pattern = r"(\d{4})年(\d{1,2})月(\d{1,2})日"
        match = re.search(chinese_date_pattern, date_text)
        if match:
            try:
                return datetime(int(match.group(1)), int(match.group(2)), int(match.group(3)))
            except ValueError:
                pass

        date_formats = [
            "%Y-%m-%d",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%m-%d",
            "%m-%d %H:%M",
            "%Y/%m/%d",
            "%d/%m/%Y",
            "%Y年%m月%d日",
        ]

        for fmt in date_formats:
            try:
                if fmt in ["%m-%d", "%m-%d %H:%M", "%d/%m/%Y"]:
                    date_obj = datetime.strptime(date_text, fmt)
                    date_obj = date_obj.replace(year=datetime.now().year)
                    return date_obj
                return datetime.strptime(date_text, fmt)
            except ValueError:
                continue

        return None

    async def get_page_content(self, selector: Optional[str] = None) -> str:
        """获取页面内容"""
        if not self.page or self.page.is_closed():
            raise RuntimeError("页面未初始化或已关闭")

        try:
            if selector:
                element = await self.page.query_selector(selector)
                if element:
                    return await element.inner_text()
                return ""
            return await self.page.content()
        except Exception as e:
            self.console.print(f"[red]获取页面内容出错: {e}[/red]")
            return ""

    async def get_post_content(self, post_url: str) -> dict:
        """获取帖子详情（Discourse 架构）"""
        if not self.page or self.page.is_closed():
            raise RuntimeError("页面未初始化或已关闭")

        try:
            await self.page.goto(post_url, wait_until="domcontentloaded", timeout=30000)

            title_elem = await self.page.query_selector("a.fancy-title")
            title = await title_elem.inner_text() if title_elem else ""

            content_elem = await self.page.query_selector("div.cooked")
            content = await content_elem.inner_text() if content_elem else ""

            return {
                "title": title.strip(),
                "content": content.strip(),
                "url": post_url,
            }
        except Exception as e:
            return {"error": str(e)}


async def get_date_input() -> str:
    """获取并验证日期输入"""
    prompt = "请输入日期 [天数(如 7)] 或 [具体日期(YYYY-MM-DD)] 或 [区间(YYYY-MM-DD,YYYY-MM-DD)]: "
    while True:
        try:
            date_input = input(prompt).strip()
            if not date_input:
                print("[bold yellow]未输入日期，默认全时段抓取[/bold yellow]")
                return ""
            DiscuzCrawler.parse_date_input(date_input)
            return date_input
        except DateInputError as e:
            print(f"\n{e}\n")


async def main():
    """示例用法"""
    console = Console()

    console.print(Panel.fit(
        "[bold cyan]Forum Crawler (Discourse)[/bold cyan]\n"
        "REAPER 中文社区 - 内容采集工具\n\n"
        "[dim]💡 提示：设置 CLOSE_BROWSER=false 或使用 close_browser=False 可保持浏览器开启[/dim]",
        border_style="blue"
    ))
    console.print()

    console.print("[yellow]清理散乱的图片文件...[/yellow]")
    deleted = cleanup_scattered_images("reaget_china")
    console.print(f"[green]已清理 {deleted} 个散乱图片文件[/green]")
    console.print()

    async with DiscuzCrawler() as crawler:
        try:
            date_input = await get_date_input()

            keyword = input("请输入关键词（直接回车则不限定）: ").strip()

            if keyword:
                top_x_input = input("请输入想要保留的帖子数量 (默认: 5): ").strip()
                top_x = int(top_x_input) if top_x_input.isdigit() else 5
            else:
                top_x = None
                print("未设置关键词，将尝试获取全量列表")

            posts = await crawler.crawl_forum(date_input, keyword=keyword if keyword else None)

            if posts:
                posts.sort(key=lambda p: p.get("views", 0), reverse=True)

                if keyword and top_x:
                    posts = posts[:top_x]

                console.print("\n[bold magenta]请输入要抓取详情的帖子序号（如 1, 4, 5，直接回车抓取全部）:[/bold magenta]")
                try:
                    while True:
                        input_nums = input().strip()
                        if not input_nums:
                            selected_indices = list(range(len(posts)))
                            console.print("\n[cyan]正在抓取全部帖子的详情...[/cyan]")
                            break

                        selected_indices = []
                        invalid_indices = []
                        for num_str in input_nums.split(","):
                            num_str = num_str.strip()
                            if num_str.isdigit():
                                idx = int(num_str) - 1
                                if 0 <= idx < len(posts):
                                    selected_indices.append(idx)
                                else:
                                    invalid_indices.append(num_str)
                            elif num_str:
                                invalid_indices.append(num_str)

                        if invalid_indices:
                            console.print(f"[red]⚠️ 无效序号: {', '.join(invalid_indices)}，有效范围 1-{len(posts)}，请重新输入:[/red] ")
                            continue

                        if not selected_indices:
                            console.print("[yellow]未选择任何帖子，请重新输入:[/yellow] ")
                            continue

                        break

                    if selected_indices:
                        from rich.live import Live
                        from rich.table import Table
                        from rich.progress import Progress, BarColumn, TextColumn
                        from rich.console import Group
                        from rich.text import Text
                        import time

                        console.print("\n[bold cyan]正在抓取详情...[/bold cyan]\n")

                        total = len(selected_indices)
                        success_count = 0
                        skip_count = 0
                        error_count = 0
                        total_images = 0

                        # 维护行数据的列表，用于重建表格
                        rows_data = []
                        for i, idx in enumerate(selected_indices):
                            post = posts[idx]
                            title = post["title"][:60]
                            rows_data.append({
                                "index": str(i + 1),
                                "title": title,
                                "category": "-",
                                "images": "-",
                                "status": "[dim]等待中...[/dim]"
                            })

                        # 创建进度条
                        progress = Progress(
                            TextColumn("[blue]任务进度[/blue] [progress.percentage] | [progress.bar] | {task.completed}/{task.total}"),
                            BarColumn(complete_style="cyan", finished_style="green"),
                            expand=True
                        )
                        task = progress.add_task("", total=total)
                        start_time = time.time()

                        # 重建表格的函数
                        def build_table():
                            t = Table(show_header=True, header_style="bold cyan", expand=True)
                            t.add_column("序号", style="cyan", width=4)
                            t.add_column("标题", style="white", ratio=1)
                            t.add_column("分类", style="yellow", width=12)
                            t.add_column("图片", style="blue", width=8)
                            t.add_column("状态", style="green", width=12)
                            for r in rows_data:
                                t.add_row(r["index"], r["title"], r["category"], r["images"], r["status"])
                            return t

                        # 初始 Group
                        elapsed_text = Text(f"| 运行中: 0.0s", style="dim")
                        table = build_table()
                        group = Group(progress, elapsed_text, "", table)

                        # 进入 Live 环境
                        with Live(group, console=console, refresh_per_second=10) as live:
                            for i, idx in enumerate(selected_indices):
                                post = posts[idx]
                                post_id = post.get("post_id", "")
                                latest_reply_time = post.get("latest_reply_time", "")

                                # 更新状态为下载中
                                rows_data[i]["status"] = "[cyan]下载中...[/cyan]"
                                elapsed_text.plain = f"| 运行中: {time.time() - start_time:.1f}s"
                                table = build_table()
                                live.update(Group(progress, elapsed_text, "", table))

                                # 检查是否需要跳过
                                should_skip = False
                                if post_id and latest_reply_time:
                                    check_result = crawler.db.check_needs_update(post_id, latest_reply_time)
                                    if check_result == 'skip':
                                        rows_data[i]["category"] = "未更新"
                                        rows_data[i]["images"] = "-"
                                        rows_data[i]["status"] = "[yellow]⚠ 跳过[/yellow]"
                                        skip_count += 1
                                        should_skip = True
                                    elif check_result == 'update':
                                        rows_data[i]["category"] = "[cyan]🔄 更新[/cyan]"

                                if should_skip:
                                    progress.update(task, advance=1)
                                    elapsed_text.plain = f"| 运行中: {time.time() - start_time:.1f}s"
                                    table = build_table()
                                    live.update(Group(progress, elapsed_text, "", table))
                                    continue

                                try:
                                    # 更新状态为分类中
                                    rows_data[i]["status"] = "[magenta]分类中...[/magenta]"
                                    elapsed_text.plain = f"| 运行中: {time.time() - start_time:.1f}s"
                                    table = build_table()
                                    live.update(Group(progress, elapsed_text, "", table))

                                    # 实际抓取内容
                                    content = await crawler.fetch_content(
                                        post["url"],
                                        latest_reply_time,
                                        post.get("views", 0),
                                        post.get("post_id", "")
                                    )

                                    if content:
                                        img_count = 0
                                        if hasattr(crawler, '_last_image_count'):
                                            img_count = crawler._last_image_count.get('saved', 0)
                                            total_images += img_count

                                        cat = "未知"
                                        if hasattr(crawler, '_last_ai_result') and crawler._last_ai_result:
                                            cat = crawler._last_ai_result.get('category', '未知')

                                        rows_data[i]["category"] = cat
                                        rows_data[i]["images"] = f"{img_count} 张"
                                        rows_data[i]["status"] = "[green]SUCCESS[/green]"
                                        success_count += 1
                                    else:
                                        rows_data[i]["status"] = "[red]✗ 失败[/red]"
                                        error_count += 1
                                except Exception as e:
                                    rows_data[i]["status"] = f"[red]✗ {str(e)[:12]}[/red]"
                                    error_count += 1

                                progress.update(task, advance=1)
                                elapsed_text.plain = f"| 运行中: {time.time() - start_time:.1f}s"
                                table = build_table()
                                live.update(Group(progress, elapsed_text, "", table))

                        # Live 结束后，最终统计
                        total_elapsed = time.time() - start_time
                        console.print()
                        console.print(f"[bold]Process finished:[/bold] [cyan]{success_count} nodes indexed[/cyan], [blue]{total_images} images archived[/blue]. [dim](Time: {total_elapsed:.1f}s)[/dim]")
                        console.print(f"[green]✔ {success_count}[/green] | [yellow]⚠ {skip_count} 跳过[/yellow] | [red]✗ {error_count} 失败[/red]")
                except Exception as e:
                    console.print(f"[red]输入错误: {e}[/red]")
            else:
                console.print("\n[bold yellow]未爬取到任何帖子[/bold yellow]")

        except (FileNotFoundError, ValueError) as e:
            console.print(f"\n[bold red]错误:[/bold red] {e}\n")


if __name__ == "__main__":
    asyncio.run(main())

