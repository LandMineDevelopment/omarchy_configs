-- Run with wpexec. WirePlumber saves channelVolumes even if the browser
-- closes its stream mid-recording. softVolumes affect only the live mix.
local args = ...
local cleanup = args and args:parse(1).cleanup
local gain = 0.2 ^ 3  -- PulseAudio's 20% slider in linear amplitude
local recording = false
local applied = {}

-- Keep both managers reachable for the lifetime of wpexec.
playback = ObjectManager {
  Interest {
    type = "node",
    Constraint { "media.class", "=", "Stream/Output/Audio" },
  },
}
capture = ObjectManager {
  Interest {
    type = "node",
    Constraint { "media.class", "=", "Stream/Input/Audio" },
    Constraint { "node.name", "=", "superwhisper-capture" },
  },
}

local function matches(values, channels, scale)
  if not values or #values ~= #channels then return false end
  for i, volume in ipairs(channels) do
    if math.abs(values[i] - volume * scale) > 1e-7 then return false end
  end
  return true
end

local function update(node)
  local props = node.properties
  local serial = props["object.serial"]
  -- Skip dictation cues and the output side of filters and loopbacks.
  if props["application.name"] == "Superwhisper" or props["node.link-group"]
      or props["node.virtual"] == "true" then return end

  for param in node:iterate_params("Props") do
    local p = param:parse().properties
    local channels = p.channelVolumes
    if not channels or #channels == 0 then return end
    -- Setting software gain on a muted stream can make it audible. A
    -- subsequent unmute reapplies the user's levels and emits Props.
    if p.mute or p.softMute then
      applied[serial] = nil
      return
    end

    if recording then
      -- Ignore our own Props event. Recalculate when the mixer changes
      -- the channel levels, including balance changes during dictation.
      if matches(applied[serial], channels, 1) then return end
      applied[serial] = channels
    elseif cleanup then
      -- After an interrupted service only undo our exact attenuation.
      if not matches(p.softVolumes, channels, gain) then return end
    elseif applied[serial] then
      applied[serial] = nil
    else
      return
    end

    local volumes = { "Spa:Float" }
    for _, volume in ipairs(channels) do
      table.insert(volumes, volume * (recording and gain or 1))
    end
    node:set_param("Props", Pod.Object {
      "Spa:Pod:Object:Param:Props", "Props", softVolumes = Pod.Array(volumes),
    })
  end
end

if cleanup then
  playback:connect("installed", function()
    for node in playback:iterate() do update(node) end
    Core.sync(function() Core.quit() end)
  end)
else
  playback:connect("object-added", function(_, node)
    node:connect("params-changed", function(n, name)
      if recording and name == "Props" then update(n) end
    end)
    if recording then update(node) end
  end)
  playback:connect("object-removed", function(_, node)
    applied[node.properties["object.serial"]] = nil
  end)
  capture:connect("objects-changed", function(om)
    local active = om:get_n_objects() > 0
    if active == recording then return end
    recording = active
    for node in playback:iterate() do update(node) end
  end)
  capture:activate()
end
playback:activate()
