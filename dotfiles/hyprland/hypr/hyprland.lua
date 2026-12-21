-- Keiko Linux Lab - Hyprland 0.55+ Lua configuration
-- Reviewed against 0.57 documentation (December 2026).
-- Install in the standard ~/.config/hypr directory.

hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })
hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")
hl.env("KEIKO_HYPRLAND_LUA", "1")

hl.config({
    general = {
        gaps_in = 6,
        gaps_out = 12,
        border_size = 2,
        col = {
            active_border = 0xff807dfe,
            inactive_border = 0xff2f343f,
        },
        layout = "dwindle",
        resize_on_border = true,
        allow_tearing = false,
    },
    decoration = {
        rounding = 6,
        active_opacity = 1.0,
        inactive_opacity = 1.0,
        blur = { enabled = false },
        shadow = { enabled = false },
    },
    animations = { enabled = true },
    dwindle = { preserve_split = true },
    input = {
        kb_layout = "us", -- Set hu in a local override if desired.
        follow_mouse = 1,
        sensitivity = 0,
        touchpad = { natural_scroll = false },
    },
    misc = { disable_hyprland_logo = true },
})

hl.animation({ leaf = "windows", enabled = true, speed = 4, bezier = "default" })
hl.animation({ leaf = "workspaces", enabled = true, speed = 3, bezier = "default" })

-- Optional local overrides: copy local.lua.example to local.lua,
-- then uncomment the following line. The file is intentionally untracked.
-- require("local")

hl.on("hyprland.start", function()
    hl.exec_cmd('bash "$HOME/.config/hypr/scripts/session-start"')
end)

-- Commands are only executed by explicit keypresses, not during config load.
local function launch(key, command, options)
    hl.bind(key, hl.dsp.exec_cmd(command), options or {})
end
local helper = 'bash "$HOME/.config/hypr/scripts/'
launch("SUPER + Return", "alacritty")
launch("SUPER + B", "firefox")
launch("SUPER + T", "thunar")
launch("SUPER + M", "thunar")
launch("SUPER + D", "rofi -show drun")
launch("SUPER + W", "rofi -show window")
launch("SUPER + X", helper .. 'shutdown.sh"')
launch("SUPER + SHIFT + E", helper .. 'shutdown.sh"')
launch("SUPER + L", helper .. 'lock.sh"')
launch("SUPER + SHIFT + R", "hyprctl reload")
launch("Print", helper .. 'watershot.sh"')
launch("SHIFT + Print", helper .. 'watershot.sh" --save')
launch("SUPER + SHIFT + P", helper .. 'watershot.sh" --save')
hl.bind("SUPER + Q", hl.dsp.window.close())
hl.bind("SUPER + V", hl.dsp.window.float({ action = "toggle" }))
hl.bind("SUPER + F", hl.dsp.window.fullscreen({ mode = "fullscreen", action = "toggle" }))
hl.bind("SUPER + P", hl.dsp.window.pseudo())
hl.bind("SUPER + J", hl.dsp.layout("togglesplit"))

for _, direction in ipairs({ "left", "right", "up", "down" }) do
    hl.bind("SUPER + " .. direction, hl.dsp.focus({ direction = direction }))
    hl.bind("SUPER + SHIFT + " .. direction, hl.dsp.window.move({ direction = direction }))
end
for n = 1, 10 do
    local key = tostring(n % 10)
    hl.bind("SUPER + " .. key, hl.dsp.focus({ workspace = n }))
    hl.bind("SUPER + SHIFT + " .. key, hl.dsp.window.move({ workspace = n, follow = true }))
end
hl.bind("SUPER + mouse_down", hl.dsp.focus({ workspace = "e+1" }))
hl.bind("SUPER + mouse_up", hl.dsp.focus({ workspace = "e-1" }))
hl.bind("SUPER + mouse:272", hl.dsp.window.drag(), { mouse = true })
hl.bind("SUPER + mouse:273", hl.dsp.window.resize(), { mouse = true })

launch("XF86AudioRaiseVolume", helper .. 'volume-brightness.sh" volume_up', { locked = true, repeating = true })
launch("XF86AudioLowerVolume", helper .. 'volume-brightness.sh" volume_down', { locked = true, repeating = true })
launch("XF86AudioMute", helper .. 'volume-brightness.sh" volume_mute', { locked = true })
launch("XF86MonBrightnessUp", helper .. 'volume-brightness.sh" brightness_up', { locked = true, repeating = true })
launch("XF86MonBrightnessDown", helper .. 'volume-brightness.sh" brightness_down', { locked = true, repeating = true })
launch("XF86AudioPlay", "playerctl play-pause", { locked = true })
launch("XF86AudioNext", "playerctl next", { locked = true })
launch("XF86AudioPrev", "playerctl previous", { locked = true })
