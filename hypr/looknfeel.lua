-- Change the default Omarchy look'n'feel.

-- https://wiki.hypr.land/Configuring/Basics/Variables/#general
-- hl.config({
--   general = {
--     -- No gaps between windows or borders.
--     gaps_in = 0,
--     gaps_out = 0,
--     border_size = 0,
--
--     -- Change to niri-like side-scrolling layout.
--     layout = "scrolling",
--   },
-- })

-- https://wiki.hypr.land/Configuring/Basics/Variables/#decoration
-- hl.config({
--   decoration = {
--     -- Use round window corners.
--     rounding = 8,
--
--     -- Dim unfocused windows (0.0 = no dim, 1.0 = fully dimmed).
--     dim_inactive = true,
--     dim_strength = 0.15,
--   },
-- })

-- https://wiki.hypr.land/Configuring/Basics/Variables/#animations
-- hl.config({
--   animations = {
--     -- Disable all animations.
--     enabled = false,
--   },
-- })

-- https://wiki.hypr.land/Configuring/Basics/Variables/#layout
-- hl.config({
--   layout = {
--     -- Avoid overly wide single-window layouts on wide screens.
--     single_window_aspect_ratio = { 1, 1 },
--   },
-- })

-- https://wiki.hypr.land/Configuring/Layouts/Scrolling-Layout/
-- hl.config({
--   scrolling = {
--     -- See only one column per screen instead of two.
--     column_width = 0.97,
--   },
-- })

-- T3 draws translucent backgrounds. Keep the wallpaper sharp and glyphs solid.
o.window("^com\\.t3tools\\.T3Code$", {
  no_blur = true,
  opacity = "1 override 1 override 1 override",
})

-- The media-aware shader owns Brave background transparency in every focus state.
-- Keep text and media at full opacity instead of fading the whole inactive pane.
o.window("^brave-browser$", {
  opacity = "1 override 1 override 1 override",
})

-- Keep glyphs and media solid. Only the app backgrounds supply alpha.
-- Codex uses the chatgpt class. Discord launches as an Omarchy web app.
o.window("^(grok-bot|chatgpt|(chrome|brave)-discord\\.com__.*)$", {
  no_blur = true,
  opacity = "1 override 1 override 1 override",
})

-- Opt another application in to Omarchy's standard transparency.
-- Find its class with: hyprctl clients
-- o.transparent_window("my-app")
-- o.transparent_window("my-app", "0.9 0.85") -- Custom active/inactive opacity.
