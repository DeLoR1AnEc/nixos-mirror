--!nonstrict
-- One instance per output: hide Noctalia's own wallpaper there and show the companion's frames.
local socket = (noctalia.getenv("XDG_RUNTIME_DIR") or "/tmp") .. "/sky/stream.sock"
local output = layer.outputName()

local function size()
  for _, o in ipairs(noctalia.outputs()) do
    if o.name == output then
      return o.width, o.height
    end
  end
  return 1920, 1080
end

if output then
  noctalia.setWallpaperEnabled(output, false)
end

local function draw()
  local w, h = size()
  layer.render(ui.column({ flexGrow = 1 }, {
    ui.pixelStream({ key = "sky", path = socket, width = w, height = h, fit = "cover" }),
  }))
end

draw()

function update()
  noctalia.setUpdateInterval(10000) -- only re-checks the output size
  draw()
end

function onExit()
  if output then
    noctalia.setWallpaperEnabled(output, true)
  end
end
