--!nonstrict
-- One card: where, then the Moon, the Sun and the weather.
local r = require("./lib/readout.luau")

local function twilight(alt)
  if alt > 0 then
    return "daylight"
  elseif alt > -6 then
    return "civil twilight"
  elseif alt > -12 then
    return "nautical twilight"
  elseif alt > -18 then
    return "astro twilight"
  end
  return "night"
end

function update()
  noctalia.setUpdateInterval(5000)
  local s = r.state()
  if not s then
    desktopWidget.render(r.card("SKY", "", { r.stat("moon-stars", "STATUS", "…", "waiting for sky") }))
    return
  end

  local moonNote = (s.waxing and "waxing" or "waning")
    .. " · " .. (s.moon_alt > 0 and (math.floor(s.moon_alt + 0.5) .. "° up") or "set")
  local stats = {
    r.stat("moon", "MOON", math.floor(s.moon_illum * 100 + 0.5) .. "%", moonNote),
    r.stat("sun", "SUN", r.deg(s.sun_alt), twilight(s.sun_alt)),
  }
  local w = s.weather
  if w then
    table.insert(stats, r.stat("cloud", "WEATHER", r.deg(w.temp), w.sky ~= "" and w.sky or (w.cloud .. "% cloud")))
  end

  local coords = string.format("%.2f° N   %.2f° E", s.lat, s.lon)
  desktopWidget.render(r.card(string.upper(s.place or ""), coords, stats))
end
