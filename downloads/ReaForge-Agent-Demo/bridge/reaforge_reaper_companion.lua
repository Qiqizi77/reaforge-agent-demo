-- ReaForge Live Agent companion for REAPER.
--
-- How it works:
-- 1. Run bridge/reaforge_http_bridge.py on the local machine.
-- 2. Load and run this script in REAPER Actions > ReaScript.
-- 3. The script writes heartbeat.txt, polls command.txt, executes ReaScript
--    operations, and writes result.txt for the browser bridge.

local sep = package.config:sub(1, 1)
local script_path = debug.getinfo(1, "S").source:sub(2)
local script_dir = script_path:match("^(.*)[/\\][^/\\]+$") or "."
local runtime_dir = script_dir .. sep .. "runtime"
local command_path = runtime_dir .. sep .. "command.txt"
local heartbeat_path = runtime_dir .. sep .. "heartbeat.txt"
local result_path = runtime_dir .. sep .. "result.txt"

local last_command_id = ""
local last_heartbeat = 0

local function quote(path)
  return '"' .. path:gsub('"', '\\"') .. '"'
end

local function ensure_runtime_dir()
  if sep == "\\" then
    os.execute('if not exist ' .. quote(runtime_dir) .. ' mkdir ' .. quote(runtime_dir))
  else
    os.execute('mkdir -p ' .. quote(runtime_dir))
  end
end

local function read_kv(path)
  local file = io.open(path, "r")
  if not file then return {} end
  local data = {}
  for line in file:lines() do
    local key, value = line:match("^([^=]+)=(.*)$")
    if key then data[key] = value end
  end
  file:close()
  return data
end

local function write_kv(path, data)
  local tmp = path .. ".tmp"
  local file = io.open(tmp, "w")
  if not file then return false end
  for key, value in pairs(data) do
    file:write(tostring(key), "=", tostring(value or ""):gsub("[\r\n]", " "), "\n")
  end
  file:close()
  os.remove(path)
  os.rename(tmp, path)
  return true
end

local function now_ms()
  -- Must use epoch time because the Python bridge compares this value with time.time().
  -- reaper.time_precise() is only a local monotonic timer and makes the bridge think
  -- the heartbeat is ancient.
  return math.floor(os.time() * 1000)
end

local function project_name()
  local _, path = reaper.EnumProjects(-1, "")
  if not path or path == "" then return "Unsaved REAPER Project" end
  return path:match("[^/\\]+$") or path
end

local function safe_name(name)
  name = tostring(name or "SFX_Agent_Generated")
  name = name:gsub("[\\/:*?\"<>|]", "_")
  if #name > 72 then name = name:sub(1, 72) end
  return name
end

local function get_or_create_track(name)
  for i = 0, reaper.CountTracks(0) - 1 do
    local track = reaper.GetTrack(0, i)
    local _, current = reaper.GetSetMediaTrackInfo_String(track, "P_NAME", "", false)
    if current == name then return track end
  end
  local index = reaper.CountTracks(0)
  reaper.InsertTrackAtIndex(index, true)
  local track = reaper.GetTrack(0, index)
  reaper.GetSetMediaTrackInfo_String(track, "P_NAME", name, true)
  return track
end

local function track_for_category(category)
  local names = {
    footstep = "Agent Footstep Variations",
    weapon = "Agent Weapon SFX",
    explosion = "Agent Explosion QA",
    ambience = "Agent Ambience Beds",
    ui = "Agent UI SFX",
    sfx = "Agent Generated SFX"
  }
  return get_or_create_track(names[category] or names.sfx)
end

local function add_placeholder_item(track, name, position, length)
  local item = reaper.AddMediaItemToTrack(track)
  reaper.SetMediaItemInfo_Value(item, "D_POSITION", position)
  reaper.SetMediaItemInfo_Value(item, "D_LENGTH", length)
  local take = reaper.AddTakeToMediaItem(item)
  if take then
    reaper.GetSetMediaItemTakeInfo_String(take, "P_NAME", safe_name(name), true)
  end
  return item
end

local function file_exists(path)
  if not path or path == "" then return false end
  local file = io.open(path, "rb")
  if file then
    file:close()
    return true
  end
  return false
end

local function add_audio_or_placeholder(track, media_path, name, position, length)
  if file_exists(media_path) then
    reaper.SetOnlyTrackSelected(track)
    reaper.SetEditCurPos(position, false, false)
    reaper.InsertMedia(media_path, 0)
    local item = reaper.GetSelectedMediaItem(0, 0)
    if item then
      reaper.SetMediaItemInfo_Value(item, "D_POSITION", position)
      if length and length > 0 then reaper.SetMediaItemInfo_Value(item, "D_LENGTH", length) end
      local take = reaper.GetActiveTake(item)
      if take then reaper.GetSetMediaItemTakeInfo_String(take, "P_NAME", safe_name(name), true) end
      return item
    end
  end
  return add_placeholder_item(track, name, position, length)
end

local function add_marker(position, name)
  reaper.AddProjectMarker2(0, false, position, 0, safe_name(name), -1, 0)
end

local function add_region(start_pos, end_pos, name)
  reaper.AddProjectMarker2(0, true, start_pos, end_pos, safe_name(name), -1, 0)
end

local function count_value(command, fallback)
  local count = tonumber(command.count or fallback) or fallback
  if count < 1 then count = 1 end
  if count > 12 then count = 12 end
  return count
end

local function action_create_variations(command)
  local category = command.category or "footstep"
  local count = count_value(command, 5)
  local base = safe_name(command.nameBase or "FS_Footstep_Stone_Play")
  local track = track_for_category(category)
  local cursor = reaper.GetCursorPosition()
  local media_path = command.mediaPath or ""
  for i = 1, count do
    local name = string.format("%s_%02d", base, i)
    local item = add_audio_or_placeholder(track, media_path, name, cursor + (i - 1) * 0.48, 0.34)
    reaper.SetMediaItemInfo_Value(item, "D_VOL", 0.92 + (i % 3) * 0.03)
    local take = reaper.GetActiveTake(item)
    if take then reaper.SetMediaItemTakeInfo_Value(take, "D_PITCH", ((i % 5) - 2) * 0.08) end
  end
  add_region(cursor, cursor + count * 0.48, base .. "_ready")
  return string.format("Created %d %s variation items in REAPER.", count, category)
end

local function action_create_sfx_placeholder(command)
  local category = command.category or "sfx"
  local count = count_value(command, 3)
  local base = safe_name(command.nameBase or "SFX_Agent_Generated")
  local track = track_for_category(category)
  local cursor = reaper.GetCursorPosition()
  local media_path = command.mediaPath or ""
  for i = 1, count do
    add_audio_or_placeholder(track, media_path, string.format("%s_%02d", base, i), cursor + (i - 1) * 0.55, 0.42)
  end
  add_marker(cursor, "agent_generated_" .. category)
  add_region(cursor, cursor + count * 0.55, base .. "_import_queue")
  return string.format("Created %d generated %s placeholder items and import region.", count, category)
end

local function action_qa_markers(command)
  local cursor = reaper.GetCursorPosition()
  add_marker(cursor, "QA peak scan requested")
  add_marker(cursor + 0.8, "QA clipping review: " .. safe_name(command.category or "sfx"))
  return "Added QA markers for live Agent review."
end

local function action_unity_handoff(command)
  local cursor = reaper.GetCursorPosition()
  add_region(cursor, cursor + 1.0, "Unity_Addressables_Audio_Queue")
  add_marker(cursor + 1.1, "CSV draft: address,file,category,loop")
  return "Created Unity Addressables handoff region and CSV marker."
end

local function action_wwise_handoff(command)
  local cursor = reaper.GetCursorPosition()
  add_marker(cursor, "Wwise Event: Play_" .. safe_name(command.category or "SFX"))
  add_marker(cursor + 0.5, "SoundBank: " .. safe_name(command.category or "SFX") .. "_Gameplay")
  add_marker(cursor + 1.0, "RTPC/Switch review required")
  return "Created Wwise Event, SoundBank, RTPC/Switch handoff markers."
end

local function action_organize_project(command)
  local categories = {
    { "Music", 44, 88, 180 },
    { "SFX", 49, 198, 196 },
    { "Ambience", 118, 180, 130 },
    { "UI", 242, 173, 60 },
    { "Voice", 235, 114, 90 }
  }
  for _, item in ipairs(categories) do
    local track = get_or_create_track("Agent " .. item[1])
    reaper.SetTrackColor(track, reaper.ColorToNative(item[2], item[3], item[4]) | 0x1000000)
  end
  add_marker(reaper.GetCursorPosition(), "Agent organized project tracks")
  return "Created/colored Agent category tracks for game-audio organization."
end

local function action_agent_note(command)
  local note = command.prompt or "Live Agent request"
  if #note > 80 then note = note:sub(1, 80) end
  add_marker(reaper.GetCursorPosition(), "Agent note: " .. note)
  return "Added a REAPER marker containing the live Agent request."
end

local function action_transport_play()
  reaper.Main_OnCommand(1007, 0)
  return "Started REAPER playback."
end

local function action_transport_stop()
  reaper.Main_OnCommand(1016, 0)
  return "Stopped REAPER playback."
end

local function action_transport_record()
  reaper.Main_OnCommand(1013, 0)
  return "Started REAPER recording."
end

local function action_create_track(command)
  local category = command.category or "sfx"
  local track = track_for_category(category)
  reaper.SetOnlyTrackSelected(track)
  add_marker(reaper.GetCursorPosition(), "Agent track ready: " .. category)
  return "Created or selected Agent track for " .. category .. "."
end

local function selected_or_category_track(command)
  local track = reaper.GetSelectedTrack(0, 0)
  if track then return track end
  return track_for_category(command.category or "sfx")
end

local function action_apply_eq(command)
  local track = selected_or_category_track(command)
  reaper.TrackFX_AddByName(track, "ReaEQ (Cockos)", false, -1)
  add_marker(reaper.GetCursorPosition(), "ReaEQ start: HPF 80-120Hz / trim mud or harshness")
  return "Added ReaEQ starting point to the selected/category track."
end

local function action_apply_compression(command)
  local track = selected_or_category_track(command)
  reaper.TrackFX_AddByName(track, "ReaComp (Cockos)", false, -1)
  add_marker(reaper.GetCursorPosition(), "ReaComp start: ratio 2:1-4:1 / attack 5-20ms / release 60-150ms")
  return "Added ReaComp starting point to the selected/category track."
end

local function action_apply_space(command)
  local track = selected_or_category_track(command)
  reaper.TrackFX_AddByName(track, "ReaVerbate (Cockos)", false, -1)
  add_marker(reaper.GetCursorPosition(), "Space start: short pre-delay / controlled decay / keep dry signal readable")
  return "Added a space-design starting point to the selected/category track."
end

local function action_render_queue(command)
  local cursor = reaper.GetCursorPosition()
  local base = safe_name(command.nameBase or "Agent_Render_Queue")
  add_region(cursor, cursor + 2.0, base .. "_render_queue")
  add_marker(cursor, "Render/export queue staged by Agent")
  return "Created render/export queue region."
end

local function execute_command(command)
  local action = command.action or "agent_note"
  reaper.Undo_BeginBlock()
  local message
  if action == "transport_play" then
    message = action_transport_play()
  elseif action == "transport_stop" then
    message = action_transport_stop()
  elseif action == "transport_record" then
    message = action_transport_record()
  elseif action == "create_track" then
    message = action_create_track(command)
  elseif action == "create_variations" then
    message = action_create_variations(command)
  elseif action == "create_sfx_placeholder" then
    message = action_create_sfx_placeholder(command)
  elseif action == "qa_markers" then
    message = action_qa_markers(command)
  elseif action == "apply_eq_starting_point" then
    message = action_apply_eq(command)
  elseif action == "apply_compression_starting_point" then
    message = action_apply_compression(command)
  elseif action == "space_design_starting_point" then
    message = action_apply_space(command)
  elseif action == "render_or_export_queue" then
    message = action_render_queue(command)
  elseif action == "unity_handoff" then
    message = action_unity_handoff(command)
  elseif action == "wwise_handoff" then
    message = action_wwise_handoff(command)
  elseif action == "organize_project" then
    message = action_organize_project(command)
  else
    message = action_agent_note(command)
  end
  reaper.UpdateArrange()
  reaper.Undo_EndBlock("ReaForge Live Agent - " .. action, -1)
  return message
end

local function write_heartbeat()
  write_kv(heartbeat_path, {
    timestampMs = now_ms(),
    version = reaper.GetAppVersion(),
    project = project_name(),
    status = "running"
  })
end

local function write_result(command, ok, message)
  write_kv(result_path, {
    id = command.id or "",
    action = command.action or "",
    ok = ok and "1" or "0",
    message = message or "",
    timestampMs = now_ms()
  })
end

local function poll_command()
  local command = read_kv(command_path)
  if not command.id or command.id == "" or command.id == last_command_id then return end
  last_command_id = command.id
  local ok, message = pcall(execute_command, command)
  if ok then
    write_result(command, true, message)
    reaper.ShowConsoleMsg("ReaForge Live Agent: " .. tostring(message) .. "\n")
  else
    write_result(command, false, tostring(message))
    reaper.ShowConsoleMsg("ReaForge Live Agent error: " .. tostring(message) .. "\n")
  end
end

local function loop()
  local now = reaper.time_precise()
  if now - last_heartbeat > 1.0 then
    write_heartbeat()
    last_heartbeat = now
  end
  poll_command()
  reaper.defer(loop)
end

ensure_runtime_dir()
last_command_id = read_kv(result_path).id or ""
write_heartbeat()
reaper.ShowConsoleMsg("ReaForge Live Agent companion running. Runtime: " .. runtime_dir .. "\n")
loop()
