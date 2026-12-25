--!nonstrict
-- Reads the companion's state.json and provides the card's building blocks.
-- Spacing follows an 8 px grid; type has three levels: label (small, dim), value (large), note (dim).
local M = {}

local path = (noctalia.getenv("XDG_RUNTIME_DIR") or "/tmp") .. "/sky/state.json"

M.COLUMN = 112 -- every stat column the same width, so values line up

function M.state()
  local raw = noctalia.readFile(path)
  if not raw then
    return nil
  end
  return noctalia.json.decode(raw)
end

-- Signed degrees with a real minus sign.
function M.deg(v)
  v = math.floor((v or 0) + 0.5)
  return (v < 0 and "−" or "+") .. math.abs(v) .. "°"
end

function M.stat(glyph, label, value, note)
  return ui.column({ gap = 4, width = M.COLUMN }, {
    ui.row({ gap = 6, align = "center" }, {
      ui.glyph({ name = glyph, size = 12, color = "primary" }),
      ui.label({ text = label, fontSize = 10, fontWeight = "semibold", color = "on_surface_variant" }),
    }),
    ui.label({ text = value, fontSize = 24, fontWeight = "medium", color = "on_surface" }),
    ui.label({ text = note, fontSize = 11, color = "on_surface_variant", maxLines = 1, maxWidth = M.COLUMN }),
  })
end

function M.divider()
  return ui.separator({ orientation = "vertical", thickness = 1, color = "outline_variant/0.5", spacing = 16 })
end

function M.card(title, subtitle, stats)
  local row = {}
  for i, s in ipairs(stats) do
    if i > 1 then
      table.insert(row, M.divider())
    end
    table.insert(row, s)
  end
  return ui.column({ gap = 16, paddingH = 24, paddingV = 16, radius = 16, fill = "surface/0.62" }, {
    ui.row({ gap = 16, align = "center" }, {
      ui.label({ text = title, fontSize = 13, fontWeight = "bold", color = "on_surface" }),
      ui.spacer({ flexGrow = 1 }),
      ui.label({ text = subtitle, fontSize = 11, color = "on_surface_variant" }),
    }),
    ui.separator({ thickness = 1, color = "outline_variant/0.5" }),
    ui.row({ gap = 0, align = "stretch" }, row),
  })
end

return M
