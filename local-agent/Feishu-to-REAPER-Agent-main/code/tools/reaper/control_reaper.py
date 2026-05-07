"""Direct REAPER control tool."""
import json
import os
import re
import time
from typing import Dict, Any, Optional

from tools.base_tool import BaseTool
from integrations.reaper_controller.reaper_bridge import ReaperBridge
from integrations.reaper_controller.reaper_controller import ReaperController
from integrations.reaper_controller.instruction_parser import ReaperInstructionParser


class ControlReaperTool(BaseTool):
    tool_id = "reaper.control"
    name = "control_reaper"
    description = "Send common transport, track, volume, render, and utility commands to REAPER via listen.lua."
    keywords = [
        "reaper", "播放", "暂停", "停止", "录音", "轨道", "音轨", "音量",
        "增益", "导出", "渲染", "静音", "独奏", "降噪", "声像", "均衡",
        "插件", "fx", "eq", "pan", "play", "pause", "stop", "record",
        "track", "volume", "render", "export", "mute", "solo",
    ]
    parameters = {
        "command": {
            "type": "string",
            "required": True,
            "description": "Natural-language REAPER command to execute."
        }
    }

    def __init__(self):
        self.parser = ReaperInstructionParser()
        self.controller = ReaperController()
        self.bridge = ReaperBridge()

    def parse_intent(self, user_input: str, **context) -> Optional[Dict[str, Any]]:
        if not user_input or not isinstance(user_input, str):
            return None

        lowered = user_input.lower()
        if self.parser.is_reaper_command(user_input) or self._is_api_audit_request(user_input):
            return {"command": user_input}

        return None

    def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        command_text = params.get("command", "")
        if not command_text:
            return {"success": False, "message": "缺少 REAPER 指令内容"}

        if self._is_destructive(command_text):
            return {
                "success": False,
                "message": "为避免误删工程内容，删除/清空类 REAPER 操作暂不自动执行。"
            }

        if self._is_api_audit_request(command_text):
            return self._run_api_audit()

        bridge_action = self._direct_bridge_action(command_text)
        if bridge_action:
            lua_script, used_apis, label = bridge_action
            bridge_result = self.bridge.execute_lua(lua_script, used_apis)
            success = bridge_result.startswith("✅")
            return {
                "success": success,
                "message": bridge_result if success else f"{bridge_result}\n请确认已在当前 REAPER 工程中运行最新版 listen.lua。",
                "command": label,
                "raw_result": {"bridge_result": bridge_result}
            }

        direct_command = self._direct_command(command_text)
        if direct_command:
            success, message = self.controller.communicator.send_command(direct_command)
            result = {
                "success": success,
                "command": direct_command,
                "message": message,
            }
        else:
            result = self.controller.process_command_with_fallback(command_text)

        success = bool(result.get("success"))
        sent_command = result.get("command")

        if success:
            consumed = self._wait_for_listener(sent_command)
            if consumed:
                message = f"✅ REAPER 已读取指令：{sent_command}"
            else:
                message = (
                    f"⚠️ 已写入指令但 REAPER 尚未读取：{sent_command}\n"
                    f"请在 REAPER 中运行最新版 listen.lua，并确认监听文件路径为 "
                    f"{self.controller.communicator.file_path}"
                )
        else:
            message = result.get("error") or result.get("message") or "REAPER 指令发送失败"
            suggestion = result.get("suggestion")
            if suggestion:
                message = f"{message}\n{suggestion}"

        return {
            "success": success,
            "message": message,
            "command": sent_command,
            "raw_result": result,
        }

    def _is_destructive(self, command_text: str) -> bool:
        lowered = command_text.lower()
        destructive_keywords = ["删除", "删掉", "清空", "delete", "remove", "clear all"]
        return any(keyword in lowered for keyword in destructive_keywords)

    def _is_api_audit_request(self, command_text: str) -> bool:
        lowered = command_text.lower()
        audit_words = ["检测", "审计", "验证", "检查", "可用", "能力", "audit", "check", "verify"]
        return "api" in lowered and any(word in lowered for word in audit_words)

    def _run_api_audit(self) -> Dict[str, Any]:
        report_path = r"C:\Users\Public\FeishuReaperBridge\api_audit_result.json"
        db_path = r"D:\7_DesignerSoftware\Feishu-to-REAPER-Agent-main\data\reaper_api_db.json"

        # Ask the currently running listener to refresh the report when possible.
        lua_script = (
            'reaper.Undo_BeginBlock()\n'
            'if ProcessCommand then\n'
            f'  ProcessCommand([[API_AUDIT|{db_path}]])\n'
            'end\n'
            'reaper.Undo_EndBlock("Feishu Agent API Audit", -1)\n'
            'return "api_audit_requested"'
        )
        try:
            self.bridge.execute_lua(
                lua_script,
                ["reaper.Undo_BeginBlock", "reaper.Undo_EndBlock"]
            )
        except Exception:
            pass

        data = None
        deadline = time.time() + 2.0
        while time.time() < deadline:
            if os.path.exists(report_path):
                try:
                    with open(report_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    break
                except Exception:
                    pass
            time.sleep(0.1)

        if not data:
            repo_report = r"D:\7_DesignerSoftware\Feishu-to-REAPER-Agent-main\data\reaper_api_audit_result.json"
            if os.path.exists(repo_report):
                with open(repo_report, "r", encoding="utf-8") as f:
                    data = json.load(f)
                report_path = repo_report

        if not data:
            return {
                "success": False,
                "message": "未找到 REAPER API 审计报告，请先运行最新版 listen.lua。",
                "command": "API_AUDIT",
            }

        totals = data.get("totals", {})
        message = (
            "✅ REAPER API 能力审计完成："
            f"数据库 {totals.get('db_entries', 0)} 条，"
            f"运行时可用 {totals.get('runtime_available', 0)} 个，"
            f"缺失 {totals.get('runtime_missing', 0)} 个，"
            f"文档型 {totals.get('doc_only', 0)} 个，"
            f"重复 {totals.get('duplicates', 0)} 个。"
            f"\n报告：{report_path}"
        )

        missing = data.get("missing") or []
        if missing:
            message += "\n缺失项：" + ", ".join(missing[:20])

        return {
            "success": totals.get("runtime_missing", 1) == 0,
            "message": message,
            "command": "API_AUDIT",
            "raw_result": totals,
        }

    def _direct_command(self, command_text: str) -> Optional[str]:
        lowered = command_text.lower()

        if any(word in lowered for word in ["停止录音", "停止播放", "停止", "stop"]):
            return "STOP|1"
        if any(word in lowered for word in ["暂停", "pause"]):
            return "PAUSE|1"
        if any(word in lowered for word in ["开始录音", "录音", "record"]):
            return "RECORD|1"
        if any(word in lowered for word in ["播放", "开始播放", "继续播放", "play"]):
            return "PLAY|1"
        if self._wants_new_track(lowered):
            return "NEW_TRACK|1"
        if any(word in lowered for word in ["导出", "渲染", "export", "render"]):
            return "EXPORT|1"
        if any(word in lowered for word in ["降噪", "去噪", "denoise"]):
            return "DENOISE|1"
        if any(word in lowered for word in ["静音", "mute"]):
            return "MUTE_SELECTED|1"
        if any(word in lowered for word in ["独奏", "solo"]):
            return "SOLO_SELECTED|1"

        if any(word in lowered for word in ["音量", "增益", "gain", "volume"]):
            match = re.search(r"([+-]?\d+(?:\.\d+)?)\s*(?:db|dB|分贝)?", command_text)
            db = float(match.group(1)) if match else 3.0
            if any(word in lowered for word in ["调小", "降低", "减小", "小声", "down", "lower"]):
                db = -abs(db)
            return f"GAIN|{db:g}"

        return None

    def _direct_bridge_action(self, command_text: str) -> Optional[tuple[str, list[str], str]]:
        lowered = command_text.lower()

        if any(word in lowered for word in ["停止录音", "停止播放", "停止", "stop"]):
            return (
                'reaper.Undo_BeginBlock()\nreaper.CSurf_OnStop()\nreaper.Undo_EndBlock("Feishu Agent Stop", -1)\nreturn "stopped"',
                ["reaper.Undo_BeginBlock", "reaper.CSurf_OnStop", "reaper.Undo_EndBlock"],
                "STOP"
            )

        if any(word in lowered for word in ["暂停", "pause"]):
            return (
                'reaper.Undo_BeginBlock()\nreaper.CSurf_OnPause()\nreaper.Undo_EndBlock("Feishu Agent Pause", -1)\nreturn "paused"',
                ["reaper.Undo_BeginBlock", "reaper.CSurf_OnPause", "reaper.Undo_EndBlock"],
                "PAUSE"
            )

        if any(word in lowered for word in ["开始录音", "录音", "record"]):
            return (
                'reaper.Undo_BeginBlock()\nreaper.CSurf_OnRecord()\nreaper.Undo_EndBlock("Feishu Agent Record", -1)\nreturn "recording"',
                ["reaper.Undo_BeginBlock", "reaper.CSurf_OnRecord", "reaper.Undo_EndBlock"],
                "RECORD"
            )

        if any(word in lowered for word in ["播放", "开始播放", "继续播放", "play"]):
            return (
                'reaper.Undo_BeginBlock()\nreaper.CSurf_OnPlay()\nreaper.Undo_EndBlock("Feishu Agent Play", -1)\nreturn "playing"',
                ["reaper.Undo_BeginBlock", "reaper.CSurf_OnPlay", "reaper.Undo_EndBlock"],
                "PLAY"
            )

        if self._wants_new_track(lowered):
            return (
                'reaper.Undo_BeginBlock()\n'
                'local index = reaper.CountTracks(0)\n'
                'reaper.InsertTrackAtIndex(index, true)\n'
                'local track = reaper.GetTrack(0, index)\n'
                'if track then reaper.SetOnlyTrackSelected(track) end\n'
                'reaper.UpdateArrange()\n'
                'reaper.Undo_EndBlock("Feishu Agent New Track", -1)\n'
                'return "track_count=" .. tostring(reaper.CountTracks(0))',
                [
                    "reaper.Undo_BeginBlock", "reaper.CountTracks", "reaper.InsertTrackAtIndex",
                    "reaper.GetTrack", "reaper.SetOnlyTrackSelected", "reaper.UpdateArrange",
                    "reaper.Undo_EndBlock"
                ],
                "NEW_TRACK"
            )

        if any(word in lowered for word in ["静音", "mute"]):
            return (
                'reaper.Undo_BeginBlock()\n'
                'local track = reaper.GetSelectedTrack(0, 0)\n'
                'if track then\n'
                '  local current = reaper.GetMediaTrackInfo_Value(track, "B_MUTE")\n'
                '  reaper.SetMediaTrackInfo_Value(track, "B_MUTE", current == 0 and 1 or 0)\n'
                '  reaper.UpdateArrange()\n'
                '  reaper.Undo_EndBlock("Feishu Agent Toggle Mute", -1)\n'
                '  return "mute toggled"\n'
                'end\n'
                'reaper.Undo_EndBlock("Feishu Agent Toggle Mute", -1)\n'
                'return "no selected track"',
                [
                    "reaper.Undo_BeginBlock", "reaper.GetSelectedTrack", "reaper.GetMediaTrackInfo_Value",
                    "reaper.SetMediaTrackInfo_Value", "reaper.UpdateArrange", "reaper.Undo_EndBlock"
                ],
                "MUTE_SELECTED"
            )

        if any(word in lowered for word in ["独奏", "solo"]):
            return (
                'reaper.Undo_BeginBlock()\n'
                'local track = reaper.GetSelectedTrack(0, 0)\n'
                'if track then\n'
                '  local current = reaper.GetMediaTrackInfo_Value(track, "I_SOLO")\n'
                '  reaper.SetMediaTrackInfo_Value(track, "I_SOLO", current == 0 and 1 or 0)\n'
                '  reaper.UpdateArrange()\n'
                '  reaper.Undo_EndBlock("Feishu Agent Toggle Solo", -1)\n'
                '  return "solo toggled"\n'
                'end\n'
                'reaper.Undo_EndBlock("Feishu Agent Toggle Solo", -1)\n'
                'return "no selected track"',
                [
                    "reaper.Undo_BeginBlock", "reaper.GetSelectedTrack", "reaper.GetMediaTrackInfo_Value",
                    "reaper.SetMediaTrackInfo_Value", "reaper.UpdateArrange", "reaper.Undo_EndBlock"
                ],
                "SOLO_SELECTED"
            )

        if any(word in lowered for word in ["音量", "增益", "gain", "volume"]):
            match = re.search(r"([+-]?\d+(?:\.\d+)?)\s*(?:db|dB|分贝)?", command_text)
            db = float(match.group(1)) if match else 3.0
            if any(word in lowered for word in ["调小", "降低", "减小", "小声", "down", "lower"]):
                db = -abs(db)
            lua_script = (
                'reaper.Undo_BeginBlock()\n'
                'local track = reaper.GetSelectedTrack(0, 0)\n'
                'if track then\n'
                f'  local db = {db!r}\n'
                '  local vol = math.exp(db * 0.115129254)\n'
                '  reaper.SetMediaTrackInfo_Value(track, "D_VOL", vol)\n'
                '  reaper.UpdateArrange()\n'
                '  reaper.Undo_EndBlock("Feishu Agent Track Gain", -1)\n'
                '  return "gain_db=" .. tostring(db)\n'
                'end\n'
                'reaper.Undo_EndBlock("Feishu Agent Track Gain", -1)\n'
                'return "no selected track"'
            )
            return (
                lua_script,
                [
                    "reaper.Undo_BeginBlock", "reaper.GetSelectedTrack",
                    "reaper.SetMediaTrackInfo_Value", "reaper.UpdateArrange",
                    "reaper.Undo_EndBlock"
                ],
                f"GAIN {db:g}dB"
            )

        return None

    def _wants_new_track(self, lowered: str) -> bool:
        direct_phrases = ["新建轨道", "创建轨道", "添加轨道", "加个轨道", "加一条轨道",
                          "新建音轨", "创建音轨", "添加音轨", "加个音轨",
                          "add track", "new track", "create track"]
        if any(phrase in lowered for phrase in direct_phrases):
            return True

        create_words = ["新建", "创建", "添加", "新增", "加一个", "加一条", "加个"]
        track_words = ["轨道", "音轨", "track"]
        return any(word in lowered for word in create_words) and any(word in lowered for word in track_words)

    def _wait_for_listener(self, command: Optional[str], timeout_seconds: float = 1.2) -> bool:
        if not command:
            return False

        path = self.controller.communicator.file_path
        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            try:
                with open(path, "r", encoding="utf-8-sig") as f:
                    content = f.read().strip()
                if content == "":
                    return True
                if content != command:
                    return True
            except FileNotFoundError:
                return True
            except Exception:
                return False
            time.sleep(0.1)

        return False
