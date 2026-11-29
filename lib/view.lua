-- VIEW
-- one instrument, three faces: what is heard, where from, what was understood.

local V = {}
local floor, abs, min, max, sin, cos, exp, sqrt, pi, rnd = math.floor, math.abs, math.min, math.max, math.sin, math.cos, math.exp, math.sqrt, math.pi, math.random
local S, N, M, A, L, W, Z, O
V.page, V.t, V.dt = 1, 0, 0
V.frozen, V.drift, V.cursor, V.scroll = false, false, 1, 0
V.word, V.sub, V.wt = "", nil, 0
V.mod, V.mt = nil, 0                     -- the value a hand has just touched
local flash, tear, lockt, emergt, fadein = 0, 0, 0, nil, 1

function V.init(o) S, N, M, A, L, W, Z, O = o.S, o.N, o.M, o.A, o.L, o.W, o.Z, o.O end
function V.say(w, s, t) V.word, V.sub, V.wt = w, s, t or 1.8 end
function V.touch(name, v, txt) V.mod, V.mt = { name, v, txt }, 1.4 end
function V.hit(x) tear = max(tear, x) end
function V.lock() lockt = 1.6 end
function V.emergency(d) emergt = { t = 0, d = d } end
function V.turn(p) if p ~= V.page then V.page, fadein, tear = p, 0, max(tear, .15) end end

local smooth = function(x) return S.smooth(x) end

-- words that arrive damaged --------------------------------------------------------
local NOISE = "ABCDEFGHILMNOPRSTUVZ0123456789-/=+*#"
local function damaged(text, q, seed)
  if q > .985 then return text end
  local out = {}
  for i = 1, #text do
    local c = text:sub(i, i)
    if c ~= " " and S.hash(seed, i, floor(V.t * 2.5) // (1 + i % 3)) > q then
      local r = S.hash(seed, i, floor(V.t * 9))
      c = r < .4 and " " or NOISE:sub(1 + floor(r * #NOISE) % #NOISE, 1 + floor(r * #NOISE) % #NOISE)
    end
    out[i] = c
  end
  return table.concat(out)
end
-- cut a sentence into lines that fit
local function wrap(text, w)
  local out, line = {}, ""
  for word in text:gmatch("%S+") do
    local try = line == "" and word or line .. " " .. word
    if L.width(try) > w and line ~= "" then out[#out + 1] = line line = word else line = try end
  end
  if line ~= "" then out[#out + 1] = line end
  return out
end
V.wrap = wrap

local function digits(f, x, y, v)
  local s = string.format("%08.2f", f)
  if f < 10000 then s = " " .. s:sub(2) end
  for i = 1, #s do
    local c = s:sub(i, i)
    if c == "." then L.px(x - 1, y + 10, v) L.px(x - 1, y + 9, v * .6) x = x + 2
    else
      local small = i > #s - 2
      if c ~= " " then
        if small then L.digit(c, x, y + 4, 3, 6, v * .7) else L.digit(c, x, y, 5, 10, v) end
      end
      x = x + (small and 6 or 8)
    end
  end
  return x
end

-- THE GLOBE -------------------------------------------------------------------------
-- the planet, seen from above whatever we are listening to. around it, where
-- the atmosphere would be, the real spectrum: the dial is the sky. the tuned
-- frequency is always at the top.
local CX, CY, R = 97, 31, 21
local disk, shade_ = {}, {}
for dy = -R, R do
  for dx = -R, R do
    local d = dx * dx + dy * dy
    if d <= R * R + 4 then
      local z = sqrt(max(0, 1 - d / (R * R)))
      disk[#disk + 1] = { dx, dy, dx / R, -dy / R, z, d > (R - 1.2) ^ 2 }
    end
  end
end
local glat, glon, cached = 20, 10, nil
local landpx = {}
local atan, asin, ceil = math.atan, math.asin, math.ceil
local function vec(lat, lon)
  local a, b = lat * pi / 180, (lon - glon) * pi / 180
  local ca = cos(a)
  local x, y, z = ca * sin(b), sin(a), ca * cos(b)
  local p = glat * pi / 180
  return x, y * cos(p) - z * sin(p), y * sin(p) + z * cos(p)
end
local goal = { 20, 10 }
function V.eye() return glat, glon end
function V.look(lat, lon) goal[1], goal[2] = max(-65, min(65, lat)), lon end
local function globe(dt, a)
  -- it turns to face what matters
  local d = (goal[2] - glon + 540) % 360 - 180
  local e = goal[1] - glat
  local k = min(1, dt * 2.2)
  glon = (glon + d * k + 540) % 360 - 180
  glat = glat + e * k
  local B = L.B
  local moving = abs(d) > .5 or abs(e) > .5
  if not cached or moving or V.t2 - cached > 20 then
    cached = V.t2
    local p = glat * pi / 180
    local sp, cp = sin(p), cos(p)
    for i = 1, #disk do
      local q = disk[i]
      local x, y, z = q[3], q[4], q[5]
      local yy = y * cp + z * sp
      local zz = -y * sp + z * cp
      if yy > 1 then yy = 1 elseif yy < -1 then yy = -1 end
      local lat = asin(yy) * 57.29578
      local lon = glon + atan(x, zz) * 57.29578
      local row = floor((82 - lat) * .325)
      local col = floor((lon + 540) % 360 * .355556)
      local l = W.land[row]
      landpx[i] = l and l[col] and 1 or 0
    end
  end
  local dec, sunlon = W.sun(os.time())
  local sx, sy, sz = vec(dec, sunlon)
  local fr = L.frame
  for i = 1, #disk do
    local q = disk[i]
    local dx, dy = q[1], q[2]
    local lit = q[3] * sx + q[4] * sy + q[5] * sz
    local X = CX + dx
    -- when things go wrong the continents tear
    if a > .3 then
      local h = S.hash(dy // 2, floor(V.t * 3), 5)
      if h < (a - .3) * .6 then X = X + floor((h * 40) % 9 - 4) end
    end
    local v
    if landpx[i] == 1 then
      if lit > .05 then v = 2.8 + 5.8 * lit
      elseif (dx + dy) % 2 == 0 then v = 2.5 else v = 0 end
    elseif q[6] then v = lit > 0 and 4.4 or 1.6
    elseif lit > .2 and (dx % 4 == 0 and dy % 4 == 0) then v = 1.1
    else v = 0 end
    local j = (CY + dy) * 128 + X + 1
    if j > 0 and j <= 8192 and X < 128 and v > B[j] then B[j] = v end
  end
end
local function spot(lat, lon, lift)
  local x, y, z = vec(lat, lon)
  lift = lift or 1
  local vis = z > 0 or x * x + y * y > .97 / (lift * lift)
  return CX + x * R * lift, CY - y * R * lift, vis, z
end
-- the way a wave really takes: the short way round, bouncing
local function path(la0, lo0, la1, lo1, v, sp)
  local p = pi / 180
  local x0, y0, z0 = cos(la0 * p) * cos(lo0 * p), cos(la0 * p) * sin(lo0 * p), sin(la0 * p)
  local x1, y1, z1 = cos(la1 * p) * cos(lo1 * p), cos(la1 * p) * sin(lo1 * p), sin(la1 * p)
  local w = math.acos(max(-1, min(1, x0 * x1 + y0 * y1 + z0 * z1)))
  if w < .02 then return end
  local hops = max(1, floor(w / .55 + .5))
  local n = max(10, floor(w * 34))
  local px, py, pv
  for i = 0, n do
    local u = i / n
    local a, b = sin((1 - u) * w) / sin(w), sin(u * w) / sin(w)
    local x, y, z = x0 * a + x1 * b, y0 * a + y1 * b, z0 * a + z1 * b
    local lift = 1 + .13 * abs(sin(u * hops * pi))
    local X, Y, vis = spot(asin(max(-1, min(1, z))) / p, atan(y, x) / p, lift)
    if vis then
      local ph = (u * n - V.t * sp) % 11
      local k = ph < 3 and 1 or .28
      L.px(X, Y, v * k) 
    end
  end
end
-- the corona
local cor = {}
for i = 0, 95 do cor[i] = 0 end
local function corona(dt, a, v0)
  local row = N.rows[N.rown]
  if not row then return end
  local kb = row.span / 128
  local span = 190
  for i = 0, 95 do
    local f = S.F + (i - 48) / 48 * span / 2
    local x = (f - row.f0) / kb + 1
    local k = floor(x)
    local v = 0
    local c = row.s:byte(k)
    if c then v = max(0, (c - 65)) end
    if row.p and row.p[k] then v = min(15, v + row.p[k]) end
    v = v / 15
    cor[i] = max(v, cor[i] * (1 - min(1, dt * 3.5)))
    local q = cor[i]
    if q > .04 then
      local an = -pi / 2 + (i - 48) / 48 * pi * .93
      if a > .5 then an = an + (S.hash(i, floor(V.t * 6), 1) - .5) * (a - .5) * .3 end
      local ca, sa = cos(an), sin(an)
      local r0, len = R + 2, 1 + q * 8
      local b = (2.5 + 11 * q) * v0
      for r = 0, len do L.px(CX + ca * (r0 + r) + .5, CY + sa * (r0 + r) + .5, b * (1 - r / (len + 3) * .6)) end
    end
  end
  -- where we stand: a notch in the sky
  local lv = (6 + 8 * smooth(lockt)) * v0
  L.v(CX, 0, 2, lv) L.px(CX - 1, 0, lv * .6) L.px(CX + 1, 0, lv * .6)
end

local function cut(s, w)
  if L.width(s) <= w then return s end
  while L.width(s) > w and #s > 1 do s = s:sub(1, #s - 1) end
  local whole = s:match("^(.+) [^ ]*$")
  if whole and #whole > #s * .6 then s = whole end
  return (s:gsub("[%s,.-]+$", ""))
end
V.cut = cut

-- what the planet shows on every page
local function planet(dt, quiet)
  local a = min(1, M.amount + M.surge)
  globe(dt, a)
  corona(dt, a, quiet and .5 or 1)
  local r, id = N.rx[0], N.id
  local live = r.state == 2
  local tx = id.name ~= "" and id.lat < 900 and abs(id.f - S.F) < 3
  if tx then
    local X, Y, vis = spot(id.lat, id.lon)
    if live and id.sure == 2 then path(id.lat, id.lon, r.lat, r.lon, 5 + 9 * min(1, id.snr / 30), 9 + 14 * min(1, id.snr / 30)) end
    if vis and id.sure < 2 then L.ring(X, Y, 2, 6)
    elseif vis then
      L.dot(X, Y, 15)
      local ph = (V.t * 1.3) % 1
      L.ring(X, Y, 1 + ph * 6, 11 * (1 - ph))
    end
  end
  if r.state > 0 and r.name ~= "" then
    local X, Y, vis = spot(r.lat, r.lon)
    if vis then
      if live then L.px(X, Y, 15) L.px(X + 1, Y, 10) L.px(X, Y + 1, 10) L.px(X - 1, Y, 10) L.px(X, Y - 1, 10)
      else L.ring(X, Y, 2 + (V.t * 5) % 3, 9) end
    end
  end
  for i = 1, 2 do
    local q = N.rx[i]
    if q.state == 2 and M.w[i + 1] > .04 then
      local X, Y, vis = spot(q.lat, q.lon)
      if vis then L.dot(X, Y, 4 + 11 * M.w[i + 1]) end
      if live then path(q.lat, q.lon, r.lat, r.lon, 7 * M.w[i + 1], 5) end
    end
  end
end

-- 1 LISTEN -----------------------------------------------------------------------------
local told, typed = nil, 0
local ear, eart = "", 9           -- the antenna, and since when it is this one
local named, namet = "", 0
local function listen(dt)
  local F = S.F
  local a = min(1, M.amount + M.surge)
  local r, id = N.rx[0], N.id
  local live = r.state == 2
  if id.name ~= "" and id.lat < 900 and live and abs(id.f - F) < 3 then
    -- look at the sea between the one who speaks and the one who hears
    local d = (r.lon - id.lon + 540) % 360 - 180
    V.look((id.lat + r.lat) / 2, (id.lon + d / 2 + 540) % 360 - 180)
  elseif r.name ~= "" and (r.lat ~= 0 or r.lon ~= 0) then V.look(r.lat, r.lon) end
  planet(dt)

  -- from where
  local from
  if not N.alive() then from = N.deaths > 0 and "RADIO RESTARTING" or "WAKING UP"
  elseif not N.net then from = "NO INTERNET"
  elseif N.trying then from = cut("TRYING " .. N.trying[1], 78)
  elseif live then from = cut("HEARD AT " .. r.name, 82)
  elseif r.state == 0 then from = "WAKING UP"
  else from = cut("CALLING " .. r.name, 78) end
  -- when the antenna really changes, its name lights up
  if live and r.name ~= ear then ear, eart = r.name, 0 end
  eart = eart + dt
  L.text(from, 1, 1, live and 5 + 10 * max(0, 1 - eart / 4) or 5 + 3 * sin(V.t * 6))
  digits(F, 1, 9, 9 + 5 * smooth(lockt))
  -- signal
  local sig = live and max(0, min(1, (id.snr - 4) / 34)) or 0
  sig = max(sig, S.level * .8)
  L.hd(1, 61, 22, 1.8, 1, 2)
  L.h(1, 1 + sig * 60, 22, 5 + 5 * sig)
  L.px(1 + sig * 60, 21, 13) L.px(1 + sig * 60, 22, 14)
  L.text("SW", 1, 25, 8)
  L.text(cut(N.band(F), 34), 12, 25, 5)
  L.textr(N.mode(F):upper(), 61, 25, 4)

  -- who
  local o = S.best
  local ghost = o and o.amp > .2
  local name, l1, l2, l3 = "", nil, nil, nil
  if ghost and not o.home and o.scene then name, l1, l2 = o.name, o.scene.where ~= "" and o.scene.where or o.story, nil
  elseif ghost and o.scene then name, l1 = o.name, o.story
  elseif ghost then name, l1 = o.name, o.story or "UNIDENTIFIED"
  elseif id.name ~= "" and abs(id.f - F) < 3 then
    name = id.name
    local land = id.country ~= "" and "FROM " .. id.country or nil
    if land and L.width(land) > 74 then land = id.country end
    if id.sure == 2 then
      l1 = id.lang ~= "" and id.lang or land
      l2 = id.lang ~= "" and land or ""
      if id.target ~= "" and id.target ~= id.country then l3 = "> " .. id.target end
    else
      -- on the timetable, but this antenna has not confirmed it
      l1 = (N.trying or not live) and "LOOKING FOR IT" or id.snr < 6 and "NOT HEARD HERE" or "MAYBE, VERY WEAK"
      l2 = land
    end
  end
  if name ~= named then named, namet = name, 0 end
  namet = namet + dt
  if name ~= "" then
    local w = wrap(name, 62)
    for i = 1, min(2, #w) do L.cipher(cut(w[i], 62), 1, 33 + (i - 1) * 7, (ghost or id.sure == 2) and 13 or 6, namet * 22 - (i - 1) * 12) end
    local y = #w > 1 and 46 or 40
    if l1 then L.text(cut(l1, 74), 1, y, 6) y = y + 6 end
    if l2 and l2 ~= "" and y < 54 then L.text(cut(l2, 74), 1, y, 4) y = y + 6 end
    if l3 and y < 53 then L.text(cut(l3, 62), 1, y, 4) end
  elseif live and not N.trying and Z.vel < 4 then
    if id.snr > 14 and abs(id.f - F) < 3 then L.text("UNKNOWN SIGNAL", 1, 33, 7) L.text("NOBODY KNOWN", 1, 40, 4)
    else L.text(S.still > 4 and "NOBODY" or "...", 1, 33, 4) end
  end

  -- the teleprinter: what is being said, when somebody knows
  local txt, prog, who, idx
  if ghost then txt, prog, who, idx = S.line(o) end
  if txt then
    L.shade(0, 52, 127, 63, .08)
    local vis = txt:sub(1, max(floor(prog * #txt * 1.15) + 1, 1))
    vis = damaged(vis, min(1, o.amp * 2.6) - a * a * .28, o.id)
    local lines = wrap(vis, 124)
    local n0 = max(1, #lines - 1)
    for i = n0, #lines do L.text(lines[i], who == 2 and 6 or 1, 52 + (i - n0) * 6, (i == #lines and 13 or 6) * (.4 + .6 * min(1, o.amp * 2))) end
  else
    local sc = N.scope[1] == "" and "WORLD" or (V.scopename or N.scope[1])
    if V.scan then L.text("SCAN " .. cut(sc, 80), 1, 58, 7 + 3 * sin(V.t * 5))
    elseif V.drift then L.text("DRIFTING", 1, 58, 7 + 3 * sin(V.t * 2))
    elseif M.w[2] > .12 or M.w[3] > .12 then
      local q = M.w[2] > M.w[3] and N.rx[1] or N.rx[2]
      L.text(cut("+ " .. (q.what and q.what ~= "" and q.what or q.name), 62), 1, 58, 4 + 7 * max(M.w[2], M.w[3]))
    elseif N.scope[1] ~= "" then
      -- the search is fenced, and how to open the fence
      L.text(cut("ONLY " .. sc, 81), 1, 58, 8)
      L.textr("K1+K2 WORLD", 127, 58, 5)
    elseif a > .05 then L.text(M.now, 1, 58, 2.5 + 5 * a) end
    if N.scope[1] ~= "" and (V.scan or V.drift) then L.textr("K1+K2 WORLD", 127, 58, 5) end
  end
  if a > .02 then L.h(1, 1 + a * 60, 63, 2 + 8 * a) end
end

function V.paint(row)
  local kb = row.span / 128
  local p
  for i = 1, #S.all do
    local o = S.all[i]
    local x = (o.f - row.f0) / kb + 1
    if x > 1 and x < 128 and o.lvl > .03 then
      p = p or {}
      local i0 = floor(x)
      p[i0] = (p[i0] or 0) + o.lvl * (.25 + .75 * o.puls) * 13
    end
  end
  row.p = p
end

-- 2 ATLAS --------------------------------------------------------------------------------
V.at = { path = {}, sel = { 1, 1, 1 }, y = 1 }
function V.atkey() local p = V.at.path return (p[1] and p[1].key or "") .. "/" .. (p[2] and p[2].key or "") end
function V.atlist() return N.lists[V.atkey()] end
function V.atitem()
  local l = V.atlist()
  return l and l.item[V.at.sel[#V.at.path + 1]]
end
local function atlas(dt)
  local at = V.at
  local depth = #at.path
  local l = V.atlist()
  local it = V.atitem()
  if it and it.lat < 900 and (it.lat ~= 0 or it.lon ~= 0) then V.look(it.lat, it.lon)
  elseif depth == 0 and it then
    local c = ({ EUROPE = { 50, 12 }, ASIA = { 32, 95 }, AFRICA = { 4, 20 }, ["NORTH AMERICA"] = { 42, -98 }, ["SOUTH AMERICA"] = { -18, -60 }, OCEANIA = { -24, 145 }, ANTARCTICA = { -64, 0 } })[it.key]
    if c then V.look(c[1], c[2]) end
  end
  planet(dt, true)
  local head = depth == 0 and "ON AIR NOW" or at.path[depth].name
  L.text(cut(head, 62), 1, 1, 8)
  L.h(0, 61, 7, 2)
  if not l or #l.item == 0 then
    L.text(N.alive() and (not N.net and "NO INTERNET" or l and l.ready and "NOTHING NOW" or "LOOKING...") or "WAKING UP", 1, 24, 5 + 3 * sin(V.t * 5))
  else
    local sel = at.sel[depth + 1]
    at.y = at.y + (sel - at.y) * min(1, dt * 12)
    local top = max(1, min(at.y - 2, #l.item - 4))
    for i = floor(top), min(#l.item, floor(top) + 6) do
      local q = l.item[i]
      local y = 10 + (i - top) * 7
      if q and y > 8 and y < 44 then
        local on = i == sel
        local v = on and 14 or (depth == 2 and q.snr > 11 and 7 or 4.5)
        local x = 4
        if depth == 2 then
          -- how strong it is here, if we know
          local h = q.snr > 11 and 1 + min(4, floor((q.snr - 11) / 6)) or 0
          for b = 0, h - 1 do L.h(0, 1, y + 4 - b, on and 13 or 7) end
          L.text(cut(q.name, 58), x, y, v)
        else
          local n = tostring(q.n)
          L.text(cut(q.name, 54 - L.width(n)), x, y, v)
          L.textr(n, 61, y, v * .5)
        end
        if on then L.px(1, y + 2, depth < 2 and 14 or 0) L.px(2, y + 2, depth < 2 and 8 or 0) end
      end
    end
    L.shade(0, 48, 62, 63, 0)
    local q = l.item[sel]
    if depth == 2 and q then
      L.h(0, 61, 49, 2)
      L.text(tostring(q.n) .. " KHZ", 1, 52, 9)
      if N.trying then L.text(cut("TRYING " .. N.trying[1], 124), 1, 58, 6 + 3 * sin(V.t * 6))
      else L.text(cut(q.sub, 62), 1, 58, 5) end
      if N.id.name ~= "" and abs(N.id.f - q.n) < 2 and N.id.snr > 11 then L.textr(floor(N.id.snr) .. "DB", 61, 52, 9) end
    else
      L.h(0, 61, 49, 2)
      L.text("E3 OPEN", 1, 52, V.at.hint and 3 or 6)
      L.text(V.scan and "K2 STOP" or depth == 0 and "K2 SCAN ALL" or "K2 SCAN IT", 1, 58, 4)
    end
  end
  if depth > 0 and not (depth == 2 and N.trying) then L.textr("K1+K2 WORLD", 127, 58, 5) end
  if V.scan then L.textr("SCAN", 61, 1, 8 + 5 * sin(V.t * 6)) end
end

-- 3 LOG ------------------------------------------------------------------------------------
local ypos = 1
local function ago(t)
  local d = os.time() - (t or 0)
  if d < 60 then return "NOW" elseif d < 3600 then return floor(d / 60) .. " MIN" elseif d < 86400 then return floor(d / 3600) .. " H" end
  return floor(d / 86400) .. " DAYS"
end
local function stories()
  local n, all = 0, 0
  for _, t in ipairs(S.threads) do
    all = all + S.count(t)
    for k = 1, S.count(t) do if S.by[t][k] and A.done[S.by[t][k].id] then n = n + 1 end end
  end
  return n, all
end
local function register(dt)
  local n, all = stories()
  L.text("LOG", 1, 1, 12)
  L.text(A.kept() .. " KEPT", 22, 1, 6)
  L.textr("STORIES " .. n .. "/" .. all, 127, 1, 6)
  L.h(0, 127, 7, 2)
  L.h(0, 127 * n / max(1, all), 7, 9)
  if #A.list == 0 then
    L.textc("THE NOTEBOOK IS EMPTY", 64, 17, 9, 1)
    L.textc("K3 ON THE OTHER PAGES KEEPS", 64, 30, 5)
    L.textc("THE LAST 6 SECONDS HERE", 64, 37, 5)
    L.textc("STORIES YOU HEAR", 64, 49, 5)
    L.textc("ARE WRITTEN BY THEMSELVES", 64, 56, 5)
    return
  end
  ypos = ypos + (A.cur - ypos) * min(1, dt * 10)
  local e = A.sel()
  for d = -4, 4 do
    local i = A.cur + d
    local q = A.list[i]
    local y = 33 + (i - ypos) * 7
    if q and y > 6 and y < 60 then
      local v = (d == 0) and 14 or max(1.5, 6 - abs(i - ypos) * 1.2)
      L.text(cut(q.title, 44), 8, y, v)
      -- a triangle can be played; hollow marks are only words
      if q.frag or q.file then L.v(1, y, y + 4, v) L.v(2, y + 1, y + 3, v) L.px(3, y + 2, v)
      elseif q.id then L.h(1, 3, y + 1, v * .6) L.h(1, 3, y + 3, v * .6)
      else L.px(2, y + 2, v * .6) end
    end
  end
  L.shade(0, 58, 52, 63, 0)
  L.v(54, 10, 61, 2.5)
  local x0 = 58
  L.text(cut(e.story or e.kind or "", 50), x0, 10, 5)
  if e.ep and S.by[e.story] and not S.loose[e.story] then L.textr(e.ep .. "/" .. S.count(e.story), 127, 10, 5) end
  local lines = {}
  local src = e.id and S.by[e.id] and S.by[e.id].lines or e.lines
  if src then
    if e.where and e.where ~= "" then for _, s in ipairs(wrap("IN " .. e.where, 62)) do lines[#lines + 1] = { s, 2 } end end
    for _, l in ipairs(src) do for _, s in ipairs(wrap(l[4], l[3] % 2 == 0 and 62 or 66)) do lines[#lines + 1] = { s, l[3] } end end
    local nx = e.id and S.pending(e.story)
    if nx and nx.ep == (e.ep or 0) + 1 then
      local hint = string.format("%.0f", nx.f)
      lines[#lines + 1] = { "", 1 }
      lines[#lines + 1] = { "NEXT: " .. hint:sub(1, #hint - 2) .. "?? KHZ", 1 }
      if not S.seat[e.story] then lines[#lines + 1] = { "NOT ON AIR THIS HOUR", 2 } end
    end
  elseif e.text then for _, s in ipairs(wrap(e.text, 66)) do lines[#lines + 1] = { s, 1 } end
  else
    if e.what then for _, s in ipairs(wrap(e.what, 66)) do lines[#lines + 1] = { s, 1 } end end
    if e.place and e.place ~= "" then for _, s in ipairs(wrap("HEARD AT " .. e.place, 62)) do lines[#lines + 1] = { s, 2 } end end
    if e.mess then lines[#lines + 1] = { e.mess, 2 } end
  end
  local when = string.format("%.0f KHZ", e.f) .. ", " .. (ago(e.t) == "NOW" and "NOW" or ago(e.t) .. " AGO")
  if #lines > 0 then lines[#lines + 1] = { "", 1 } end
  for _, s in ipairs(wrap(when, 66)) do lines[#lines + 1] = { s, 2 } end
  V.scroll = max(0, min(V.scroll, max(0, #lines - 5)))
  for k = 1, 5 do
    local l = lines[k + floor(V.scroll)]
    if l then L.text(l[1], x0 + (l[2] % 2 == 0 and 5 or 0), 11 + k * 7, l[2] % 2 == 0 and 8 or 11) end
  end
  if #lines > 5 then local k = V.scroll / (#lines - 5) L.v(127, 17 + k * 28, 22 + k * 28, 6) end
  L.text("K2 TUNE", x0, 59, 5)
  if e.frag or e.file or e.id then L.textr("K3 PLAY", 127, 59, 9 + 3 * sin(V.t * 3)) end
end

-- over the glass ---------------------------------------------------------------------
local function over(dt)
  if V.mt > 0 then
    V.mt = V.mt - dt
    local k = smooth(V.mt / .3)
    local m = V.mod
    L.shade(0, 52, 127, 63, 1 - k)
    L.text(m[1], 2, 54, 10 * k) L.textr(m[3], 125, 54, 13 * k)
    L.hd(2, 125, 61, 2.5 * k, 1, 2) L.h(2, 2 + 123 * m[2], 61, 12 * k)
  end
  if V.wt > 0 then
    V.wt = V.wt - dt
    local k = smooth(V.wt / .4)
    -- on the lower edge: the planet is never covered
    local sub = V.sub and cut(V.sub, 122)
    local top = sub and 49 or 55
    L.shade(0, top, 127, 63, 1 - .96 * k)
    L.h(0, 127, top, 4 * k)
    L.textc(V.word, 64, sub and 51 or 57, 14 * k, 2)
    if sub then L.textc(sub, 64, 58, 8 * k) end
  end
  if V.frozen then
    local v = 6 + 4 * sin(V.t2 * 2.4)
    L.v(0, 0, 63, v) L.v(127, 0, 63, v)
    L.shade(49, 0, 79, 6, 0) L.textc("FROZEN", 64, 1, v + 3, 1)
  end
end

local function suffer(dt)
  local a = min(1, M.amount + M.surge)
  tear = max(0, tear - dt * .9)
  local s = max(tear, (M.level or 0) * .16 * a + max(0, a - .6) * .4)
  if s > .04 then
    for q = 1, floor(s * 5 + rnd()) do
      local y, h, k = rnd(0, 51), floor(1 + rnd() * rnd() * 8), floor((rnd() - .5) * s * 34)
      for z = y, min(63, y + h) do L.shift[z] = L.shift[z] + k end
    end
  end
  if flash > 0 then flash = max(0, flash - dt * 4) L.gain = 1 + flash end
  if lockt > 0 then lockt = max(0, lockt - dt) end
  if fadein < 1 then
    fadein = min(1, fadein + dt * 3.2)
    L.gain = fadein
    for y = 0, 63 do L.shift[y] = L.shift[y] + floor((1 - fadein) ^ 2 * 30 * (S.hash(y // 4, 9, 2) - .5)) end
  end
  if Z.hush > .05 then for i = 1, 8192 do L.B[i] = L.B[i] * (1 - Z.hush * .92) end end
end

local function emergency(dt)
  local e = emergt
  if not e then return end
  e.t = e.t + dt
  if e.t > e.d then emergt = nil tear = .5 return end
  if e.t < 1.6 then
    local k = (e.t / 1.6) ^ 3
    local sq = 1 / max(.015, 1 - k)
    for y = 0, 63 do L.rowmap[y] = floor(31.5 + (y - 31.5) * sq + .5) L.shift[y] = floor((rnd() - .5) * 50 * k) end
    L.gain = 1 + k
    return
  end
  local b = e.t - 1.6
  local beat = (b * (2.2 + b * .35)) % 1 < .6 and 1 or .2
  local k = smooth((e.d - e.t) / 2.5)
  if b < .12 then L.invert = 1 end
  for i = 1, 8192 do L.B[i] = L.B[i] * (1 - .75 * k) end
  for q = 0, 6 do
    local r = (b * (9 + b) + q * 18) % 126
    L.ring(64, 32, r, 14 * (1 - r / 126) * beat * k, 3, 1, floor(b * 20))
  end
  L.shade(8, 24, 119, 42, .1)
  L.h(8, 119, 23, 9 * k) L.h(8, 119, 43, 9 * k)
  L.cipher("EMERGENCY", 37, 28, 15 * k, b * 14, 3)
  L.cipher("TRANSMISSION", 25, 35, 15 * k * (.4 + .6 * beat), b * 14 - 8, 3)
  for q = 1, 4 do
    local yy, s = rnd(0, 63), floor((rnd() - .5) * 40 * beat * k)
    for z = yy, min(63, yy + 4) do if z < 26 or z > 40 then L.shift[z] = L.shift[z] + s end end
  end
end

V.t2 = 0
local last = 0
function V.tick(dt)
  V.t2 = V.t2 + dt
  if not V.frozen then V.t = V.t + dt end
end
function V.draw()
  local dt = min(.2, V.t2 - last)
  last, V.dt = V.t2, dt
  L.clean()
  L.begin(0)
  if O and O.on then O.draw(function() listen(dt) end) L.present() return end
  if V.page == 1 then listen(dt) elseif V.page == 2 then atlas(dt) else register(dt) end
  suffer(dt)
  over(dt)
  emergency(dt)
  L.present()
end

return V
