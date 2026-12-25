--!nonstrict
-- The live sky on the lock screen: a full-screen lockscreen widget showing the companion's second
-- stream (lock.sock), placed behind the clock and the login box in noctalia/config.toml.
local socket = (noctalia.getenv("XDG_RUNTIME_DIR") or "/tmp") .. "/sky/lock.sock"

local function size()
  local o = noctalia.outputs()[1]
  if o then
    return o.width, o.height
  end
  return 1920, 1080
end

local w, h = size()
desktopWidget.render(ui.pixelStream({ key = "sky", path = socket, width = w, height = h, fit = "cover" }))
