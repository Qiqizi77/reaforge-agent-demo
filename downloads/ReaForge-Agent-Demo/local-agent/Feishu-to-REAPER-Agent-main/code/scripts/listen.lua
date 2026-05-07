-- Feishu Agent <-> REAPER bridge.
-- Runs as a persistent ReaScript and watches two channels:
-- 1. C:\Users\Public\reaper_cmd.txt for compact commands such as PLAY|1.
-- 2. C:\Users\Public\FeishuReaperBridge\agent_task.lua for validated Lua tasks.

reaper.set_action_options(3)

local file_path = "C:\\Users\\Public\\reaper_cmd.txt"
local bridge_dir = "C:\\Users\\Public\\FeishuReaperBridge"
local bridge_task_file = bridge_dir .. "\\agent_task.lua"
local bridge_result_file = bridge_dir .. "\\agent_result.txt"
local api_audit_result_file = bridge_dir .. "\\api_audit_result.json"
local default_api_db_path = "D:\\7_DesignerSoftware\\Feishu-to-REAPER-Agent-main\\data\\reaper_api_db.json"

if reaper.RecursiveCreateDirectory then
    reaper.RecursiveCreateDirectory(bridge_dir, 0)
end

local function trim(s)
    return tostring(s or ""):gsub("^%s*(.-)%s*$", "%1")
end

local function write_file(path, text)
    local file = io.open(path, "w")
    if not file then return false end
    file:write(text or "")
    file:close()
    return true
end

local function read_file(path)
    local file = io.open(path, "r")
    if not file then return nil end
    local data = file:read("*a")
    file:close()
    return data
end

local function write_bridge_result(text)
    write_file(bridge_result_file, text)
end

local function json_escape(s)
    s = tostring(s or "")
    s = s:gsub("\\", "\\\\")
    s = s:gsub('"', '\\"')
    s = s:gsub("\r", "\\r")
    s = s:gsub("\n", "\\n")
    s = s:gsub("\t", "\\t")
    return s
end

local function json_string_array(items)
    local parts = {}
    for i = 1, #items do
        parts[#parts + 1] = '"' .. json_escape(items[i]) .. '"'
    end
    return "[" .. table.concat(parts, ",") .. "]"
end

local function normalize_api_name(name)
    name = tostring(name or "")
    name = name:gsub("\\+_", "_")
    name = name:gsub("\\\\", "\\")
    name = name:gsub("[、,;；%s]+$", "")
    return name
end

local function is_doc_only_api(name)
    return name:match("^lua_") ~= nil or name:match("^gfx") ~= nil
end

local function audit_api_database(db_path)
    db_path = trim(db_path)
    if db_path == "" then
        db_path = default_api_db_path
    end

    local content = read_file(db_path)
    if not content then
        return false, "API database not found: " .. db_path
    end

    local seen = {}
    local duplicate_seen = {}
    local available = {}
    local missing = {}
    local doc_only = {}
    local duplicates = {}
    local total_entries = 0

    for raw_name in content:gmatch('%"name%"%s*:%s*%"([^"]+)%"') do
        total_entries = total_entries + 1
        local name = normalize_api_name(raw_name)

        if seen[name] then
            if not duplicate_seen[name] then
                duplicates[#duplicates + 1] = name
                duplicate_seen[name] = true
            end
        else
            seen[name] = true

            if is_doc_only_api(name) then
                doc_only[#doc_only + 1] = name
            elseif reaper.APIExists and reaper.APIExists(name) then
                available[#available + 1] = name
            else
                missing[#missing + 1] = name
            end
        end
    end

    table.sort(available)
    table.sort(missing)
    table.sort(doc_only)
    table.sort(duplicates)

    local report = table.concat({
        "{",
        '"schema_version":1,',
        '"generated_at":"' .. json_escape(os.date("%Y-%m-%d %H:%M:%S")) .. '",',
        '"reaper_version":"' .. json_escape(reaper.GetAppVersion and reaper.GetAppVersion() or "unknown") .. '",',
        '"db_path":"' .. json_escape(db_path) .. '",',
        '"result_path":"' .. json_escape(api_audit_result_file) .. '",',
        '"totals":{',
        '"db_entries":' .. tostring(total_entries) .. ",",
        '"unique_names":' .. tostring(#available + #missing + #doc_only) .. ",",
        '"runtime_available":' .. tostring(#available) .. ",",
        '"runtime_missing":' .. tostring(#missing) .. ",",
        '"doc_only":' .. tostring(#doc_only) .. ",",
        '"duplicates":' .. tostring(#duplicates),
        "},",
        '"available":' .. json_string_array(available) .. ",",
        '"missing":' .. json_string_array(missing) .. ",",
        '"doc_only":' .. json_string_array(doc_only) .. ",",
        '"duplicates":' .. json_string_array(duplicates),
        "}"
    }, "")

    if not write_file(api_audit_result_file, report) then
        return false, "Cannot write audit report: " .. api_audit_result_file
    end

    local summary = "api_audit total=" .. tostring(total_entries)
        .. " available=" .. tostring(#available)
        .. " missing=" .. tostring(#missing)
        .. " doc_only=" .. tostring(#doc_only)
        .. " duplicates=" .. tostring(#duplicates)
        .. " report=" .. api_audit_result_file

    return true, summary
end

function ProcessCommand(data)
    local raw_action, raw_value = data:match("([^|]+)|?(.*)")
    if not raw_action then return end

    local action = trim(raw_action)
    local value = trim(raw_value)

    reaper.ShowConsoleMsg("=> [Feishu Agent] command: [" .. action .. "] value: [" .. value .. "]\n")

    if action == "API_AUDIT" then
        local ok, summary = audit_api_database(value)
        write_bridge_result((ok and "OK|" or "ERROR|") .. summary)
        reaper.ShowConsoleMsg("=> [Feishu Agent] " .. summary .. "\n")

    elseif action == "PLAY" then
        reaper.CSurf_OnPlay()
        reaper.ShowConsoleMsg("=> [Feishu Agent] Play\n")

    elseif action == "PAUSE" then
        reaper.CSurf_OnPause()
        reaper.ShowConsoleMsg("=> [Feishu Agent] Pause\n")

    elseif action == "STOP" then
        reaper.CSurf_OnStop()
        reaper.ShowConsoleMsg("=> [Feishu Agent] Stop\n")

    elseif action == "RECORD" then
        reaper.CSurf_OnRecord()
        reaper.ShowConsoleMsg("=> [Feishu Agent] Record\n")

    elseif action == "NEW_TRACK" then
        local index = reaper.CountTracks(0)
        reaper.InsertTrackAtIndex(index, true)
        local track = reaper.GetTrack(0, index)
        if track then reaper.SetOnlyTrackSelected(track) end
        reaper.UpdateArrange()
        reaper.ShowConsoleMsg("=> [Feishu Agent] New track\n")

    elseif action == "MUTE_SELECTED" then
        local track = reaper.GetSelectedTrack(0, 0)
        if track then
            local current = reaper.GetMediaTrackInfo_Value(track, "B_MUTE")
            reaper.SetMediaTrackInfo_Value(track, "B_MUTE", current == 0 and 1 or 0)
            reaper.UpdateArrange()
        end

    elseif action == "SOLO_SELECTED" then
        local track = reaper.GetSelectedTrack(0, 0)
        if track then
            local current = reaper.GetMediaTrackInfo_Value(track, "I_SOLO")
            reaper.SetMediaTrackInfo_Value(track, "I_SOLO", current == 0 and 1 or 0)
            reaper.UpdateArrange()
        end

    elseif action == "ACTION" then
        local action_id = tonumber(value)
        if action_id then
            reaper.Main_OnCommand(action_id, 0)
        end

    elseif action == "GAIN" then
        local track = reaper.GetSelectedTrack(0, 0)
        local db = tonumber(value) or 0
        if track then
            local vol = math.exp(db * 0.115129254)
            reaper.SetMediaTrackInfo_Value(track, "D_VOL", vol)
            reaper.UpdateArrange()
        end

    elseif action == "DENOISE" then
        local track = reaper.GetSelectedTrack(0, 0)
        if track then
            local fx_index = reaper.TrackFX_AddByName(track, "ReaFir", false, 1)
            reaper.TrackFX_Show(track, fx_index, 3)
        end

    elseif action == "EXPORT" then
        reaper.Main_OnCommand(40162, 0)

    else
        reaper.ShowConsoleMsg("=> [Feishu Agent] unknown command: " .. action .. "\n")
    end
end

local function ProcessBridgeTask()
    local lua_code = read_file(bridge_task_file)
    if not lua_code then return end

    os.remove(bridge_task_file)

    if lua_code == "" then
        write_bridge_result("ERROR|empty lua task")
        return
    end

    local fn, load_err = load(lua_code)
    if not fn then
        write_bridge_result("ERROR|" .. tostring(load_err))
        return
    end

    local ok, result = pcall(fn)
    if ok then
        write_bridge_result("OK|" .. tostring(result or "done"))
        reaper.ShowConsoleMsg("=> [Feishu Agent] Lua bridge task executed\n")
    else
        write_bridge_result("ERROR|" .. tostring(result))
        reaper.ShowConsoleMsg("=> [Feishu Agent] Lua bridge task failed: " .. tostring(result) .. "\n")
    end
end

function MainLoop()
    ProcessBridgeTask()

    local data = read_file(file_path)
    if data and data ~= "" then
        ProcessCommand(data)
        write_file(file_path, "")
    end

    reaper.defer(MainLoop)
end

reaper.ShowConsoleMsg("==================================================\n")
reaper.ShowConsoleMsg("Feishu Agent REAPER bridge started\n")
reaper.ShowConsoleMsg("Command file: " .. file_path .. "\n")
reaper.ShowConsoleMsg("Bridge dir: " .. bridge_dir .. "\n")
reaper.ShowConsoleMsg("API audit command: API_AUDIT|" .. default_api_db_path .. "\n")
reaper.ShowConsoleMsg("==================================================\n")

MainLoop()
