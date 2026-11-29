-- OPEN
-- how it begins: a carrier, a name in morse, the line breaks and becomes a
-- planet, the planet is full of ears. any key or encoder goes straight in.

local O = {}
local floor, abs, min, max, sin, cos, exp, sqrt, pi, rnd = math.floor, math.abs, math.min, math.max, math.sin, math.cos, math.exp, math.sqrt, math.pi, math.random
local L, W, S, N, V
local DIT = .062
local T_CODE, T_BREAK, T_TITLE, T_LEAVE, T_END = .7, nil, nil, nil, nil
local t, skipped, cues
local key, letters, ray, dust, ears, big = {}, {}, {}, {}, {}, nil
O.on = false

local function ease(x) if x <= 0 then return 0 elseif x >= 1 then return 1 end return x * x * (3 - 2 * x) end
local function out(x) if x <= 0 then return 0 elseif x >= 1 then return 1 end return 1 - (1 - x) ^ 3 end

-- the name, drawn with strokes on a 10 x 18 cell
local STROKE = {
  D = { { 0, 0, 0, 18 }, { 0, 0, 6, 0 }, { 6, 0, 10, 4 }, { 10, 4, 10, 14 }, { 10, 14, 6, 18 }, { 6, 18, 0, 18 } },
  E = { { 0, 0, 0, 18 }, { 0, 0, 10, 0 }, { 0, 9, 8, 9 }, { 0, 18, 10, 18 } },
  A = { { 0, 18, 0, 5 }, { 0, 5, 5, 0 }, { 5, 0, 10, 5 }, { 10, 5, 10, 18 }, { 0, 11, 10, 11 } },
  I = { { 0, 0, 0, 18 } },
  R = { { 0, 0, 0, 18 }, { 0, 0, 7, 0 }, { 7, 0, 10, 3 }, { 10, 3, 10, 6 }, { 10, 6, 7, 9 }, { 7, 9, 0, 9 }, { 5, 9, 10, 18 } },
}
local WIDE = { D = 10, E = 10, A = 10, I = 0, R = 10 }
local function title()
  local seen, list, x = {}, {}, 0
  local n = 0
  for c in ("DEAD AIR"):gmatch(".") do
    n = n + 1
    if c == " " then x = x + 7
    else
      for _, s in ipairs(STROKE[c]) do
        local d = max(abs(s[3] - s[1]), abs(s[4] - s[2]))
        for i = 0, d * 2 do
          local u = i / (d * 2)
          local px, py = floor(x + s[1] + (s[3] - s[1]) * u + .5), floor(s[2] + (s[4] - s[2]) * u + .5)
          for w = 0, 1 do
            local k = (px + w) * 100 + py
            if not seen[k] then seen[k] = true list[#list + 1] = { px + w, py, w == 0 and 15 or 8, S.hash(px, py, 3), n } end
          end
        end
      end
      x = x + WIDE[c] + 6
    end
  end
  local w = x - 6 + 2
  for i = 1, #list do list[i][1] = list[i][1] + floor(64 - w / 2) end
  return list
end

function O.init(o) L, W, S, N, V = o.L, o.W, o.S, o.N, o.V end

function O.start(code)
  -- what is keyed here is what is heard: the same events
  key, letters = {}, {}
  local last = 0
  for i = 1, #code do
    local e = code[i]
    key[i] = { e[1] + T_CODE, e[1] + e[3] + T_CODE }
    letters[e[4]] = key[i][2]
    last = key[i][2]
  end
  T_BREAK = last + .35
  T_TITLE = T_BREAK + 3.9
  T_LEAVE = T_TITLE + 3.9
  T_END = T_LEAVE + 1.5
  ray = {}
  for x = 0, 127 do ray[x] = 0 end
  -- the land, as dust on a sphere
  dust = {}
  local n = 4200
  for i = 0, n - 1 do
    local y = 1 - 2 * (i + .5) / n
    local r = sqrt(1 - y * y)
    local a = i * 2.39996323
    local lat, lon = math.asin(y) * 57.29578, (a * 57.29578 + 540) % 360 - 180
    local row = W.land[floor((82 - lat) * .325)]
    if row and row[floor((lon + 180) * .355556) % 128] then
      dust[#dust + 1] = { r * sin(lon / 57.29578), y, r * cos(lon / 57.29578), rnd(), rnd(), rnd() }
    end
  end
  ears = {}
  for i = 1, #N.sites, 2 do
    local s = N.sites[i]
    local la, lo = s.lat / 57.29578, s.lon / 57.29578
    ears[#ears + 1] = { cos(la) * sin(lo), sin(la), cos(la) * cos(lo), rnd() }
  end
  big = title()
  t, skipped, cues = 0, false, {}
  O.on = true
end
function O.skip() if O.on and not skipped and t < T_LEAVE then skipped = true t = T_LEAVE end end
local function cue(name, at, f) if not cues[name] and t >= at then cues[name] = true if not skipped then f() end end end

function O.step(dt)
  if not O.on then return end
  t = t + dt
  cue("break", T_BREAK - .1, function() engine.sweep(.16, 160, 3600, 2.6, -.6, .5) engine.burst(.22, 900, .5, 0, .3) end)
  cue("world", T_BREAK + 1.2, function() engine.sweep(.06, 2600, 420, 2.2, .7, .1) end)
  cue("title", T_TITLE, function() engine.burst(.36, 320, 1.1, 0, .2) engine.bloom(.2, 98, 6) end)
  cue("else", T_TITLE + 2.5, function() engine.packet(.05, 1180, .16, .4, 90) end)
  cue("leave", T_LEAVE, function() engine.sweep(.07, 1800, 240, 1.2, .4, .3) end)
  if t > T_END then O.on = false end
end

local code = { x = 0 }
local function keyed(at) for i = 1, #key do if at >= key[i][1] and at < key[i][2] then return 1 end end return 0 end

-- where a point of the planet is now
local cy, sy, cp, sp, X0, Y0, R0
local function turn(lon, lat, x, y, r)
  cy, sy, cp, sp = cos(lon / 57.29578), sin(lon / 57.29578), cos(lat / 57.29578), sin(lat / 57.29578)
  X0, Y0, R0 = x, y, r
end
local function spin(p)
  local x = p[1] * cy - p[3] * sy
  local z = p[3] * cy + p[1] * sy
  return x, p[2] * cp - z * sp, p[2] * sp + z * cp
end

local ROUTES = { { 39.7, 116.8, 41, -74 }, { 35, 33, 60, 10 }, { -19, 47, 39, 9 }, { 27, -81, 52, 5 }, { -38, 176, 35, 139 }, { 60, 30, -34, 18 } }
local function route(q, u, v)
  local p = pi / 180
  local a, b = { cos(q[1] * p) * sin(q[2] * p), sin(q[1] * p), cos(q[1] * p) * cos(q[2] * p) }, { cos(q[3] * p) * sin(q[4] * p), sin(q[3] * p), cos(q[3] * p) * cos(q[4] * p) }
  local w = math.acos(max(-1, min(1, a[1] * b[1] + a[2] * b[2] + a[3] * b[3])))
  local hops, m = max(2, floor(w / .5)), floor(w * 30)
  for i = 0, floor(m * min(1, u)) do
    local k = i / m
    local f, g = sin((1 - k) * w) / sin(w), sin(k * w) / sin(w)
    local x, y, z = spin{ a[1] * f + b[1] * g, a[2] * f + b[2] * g, a[3] * f + b[3] * g }
    local l = 1 + .16 * abs(sin(k * hops * pi))
    if z > 0 or x * x + y * y > .94 / (l * l) then
      local head = u * m - i
      L.dot(X0 + x * R0 * l, Y0 - y * R0 * l, v * (head < 4 and 1 or .16 + .3 * max(0, 1 - head / 22)))
    end
  end
end

local function wire()
  -- the carrier, and the name crossing it
  local live = ease(t / .5)
  local die = 1 - ease((t - T_BREAK) / .35)
  if die <= 0 then return end
  local py
  for x = 0, 127 do
    local at = t - (118 - x) / 62
    local k = x <= 118 and keyed(at) or 0
    local e = sin(max(0, min(1, (x + 6) / 60)) * pi / 2)
    local y = 31 + sin(x * .9 - t * 46) * 9 * k * e + (rnd() - .5) * (1.1 + 1.5 * (1 - e))
    if t > T_BREAK then y = y + (rnd() - .5) * 46 * ease((t - T_BREAK) / .35) end
    local v = (k > 0 and 12 or 3.6) * live * die * (.35 + .65 * e)
    if abs(x - 64) > live * 66 then v = 0 end
    if py and k > 0 then L.line(x - 1, py, x, y, v) else L.dot(x, y, v) end
    py = y
  end
  local now = keyed(t)
  if now > 0 and die > .5 then L.glow(118, 31, 13, 9) L.v(118, 22, 40, 8) end
  L.v(118, 28, 34, 5 * live * die)
  -- each letter, when it has been understood
  local s = "DEAD AIR"
  local x = 64 - 37
  for i = 1, #s do
    local at = letters[i]
    if at and t > at + .04 then L.text(s:sub(i, i), x, 53, (5 + 9 * exp(-(t - at) * 5)) * die) end
    x = x + 10
  end
end

local function world(k, lon, lat, x, y, r, dim)
  turn(lon, lat, x, y, r)
  local dec, sunlon = W.sun(os.time())
  local a, b = dec / 57.29578, sunlon / 57.29578
  local sx, sy_, sz = spin{ cos(a) * sin(b), sin(a), cos(a) * cos(b) }
  for i = 1, #dust do
    local p = dust[i]
    local u = out((k * 2.4 - p[4] * 1.15) / 1.15)
    if u > 0 then
      local X, Y, Z = spin(p)
      local lit = X * sx + Y * sy_ + Z * sz
      local v = Z > 0 and (lit > 0 and 2.6 + 4.6 * lit or 1.9) or (u < 1 and 2 or 0)
      local tx, ty = x + X * r, y - Y * r
      if u < 1 then
        -- from the broken line, turning, to its place on the ground
        local w = (1 - u)
        local an = p[5] * 6.283 + w * 2.4
        local fx, fy = p[6] * 127, 31 + (p[5] - .5) * 18
        tx = tx * u + fx * w + cos(an) * 24 * u * w
        ty = ty * u + fy * w + sin(an) * 24 * u * w
        v = max(v, 10 * w)
      end
      if v > 0 then if u < 1 then L.dot(tx, ty, v * dim * min(1, u * 5)) else L.px(tx + .5, ty + .5, v * dim) end end
    end
  end
  local rim = ease((k - .55) / .45)
  if rim > 0 then
    for i = 0, 127 do
      local an = i / 128 * 2 * pi
      local c, s = cos(an), sin(an)
      local l = c * sx + s * sy_
      L.dot(x + c * (r + .6), y - s * (r + .6), (l > 0 and 2 + 5 * l or 1.5) * rim * dim)
    end
  end
end

local function name(k, leave)
  local burn = 1 - ease((k - .9) / 1.1)
  local roll = floor(t * 21)
  for i = 1, #big do
    local p = big[i]
    local u = k * 1.6 - p[5] * .085 - p[4] * .4
    if u > 0 then
      local q = min(1, u * 2.4)
      local jolt = S.hash(p[2] // 2, roll, 9)
      local x = p[1]
      if q < 1 or jolt > .985 - .4 * leave then x = x + floor((S.hash(p[2], roll, 5) - .5) * (26 * (1 - q) + 5 + 60 * leave)) end
      local v = p[3] * (.3 + .7 * q) * (1 - leave)
      if burn > 0 and S.hash(p[1], p[2], roll) < burn * .3 then v = v * .3 end
      if leave > 0 and p[4] < leave * 1.2 then v = 0 end
      L.px(x, 22 + p[2], v)
    end
  end
end

-- the page is already alive underneath; it is given to the hands at the end
function O.draw(page)
  local leave = ease((t - T_LEAVE) / 1.1)
  if leave > 0 then
    page()
    local B, k = L.B, ease((t - T_LEAVE - .25) / 1.0)
    for i = 1, 8192 do B[i] = B[i] * k end
  end
  wire()
  local k = (t - T_BREAK) / 2.2
  if k > 0 then
    local glat, glon = V.eye()
    local free = 16 + (t - T_BREAK) * 17
    local lon = free + ((glon - free + 540) % 360 - 180) * leave
    local lat = 14 + (glat - 14) * leave
    local dark = ease((t - T_TITLE + .1) / .5)
    local dim = (1 - .42 * dark) * (1 - leave)
    if skipped then k = 2 end
    local x, y, r = 64 + 33 * leave, 31, 27 - 6 * leave
    world(min(1, k), lon, lat, x, y, r, skipped and 1 - leave or dim)
    if not skipped then
      local since = t - T_BREAK - 1.1
      -- every ear that exists, opening
      for i = 1, #ears do
        local p = ears[i]
        local a = since - p[4] * 1.5
        if a > 0 then
          local X, Y, Z = spin(p)
          if Z > .05 then L.dot(x + X * r, y - Y * r, (7 + 8 * exp(-a * 2.2) + 2 * sin(t * 5 + p[4] * 40)) * (1 - .45 * dark) * (1 - leave)) end
        end
      end
      for i = 1, #ROUTES do local u = (since - .1 - i * .42) / 1.2 if u > 0 then route(ROUTES[i], u, 12 * (1 - .5 * dark) * (1 - leave)) end end
      local tt = t - T_TITLE
      if tt > 0 then
        L.shade(0, 19, 127, 43, 1 - .8 * ease(tt / .5) * (1 - leave))
        name(tt, leave)
        L.shade(8, 46, 119, 55, 1 - .85 * ease((tt - .6) / .4) * (1 - leave))
        local a = "THE SHORTWAVES OF THE WORLD"
        if tt > .9 and tt < 2.5 then L.cipher(a, 64 - L.width(a) // 2, 48, 9, (tt - .9) * 34)
        elseif tt >= 2.5 then
          a = "AND SOMETHING ELSE"
          L.cipher(a, 64 - L.width(a, 2) // 2, 48, 13 * (1 - leave) * ((tt < 2.8 and rnd() < .5) and .3 or 1), (tt - 2.5) * 30, 2)
        end
        if tt < .14 then L.gain = 1.5 end
      end
    end
  end
  if t > T_BREAK and t < T_BREAK + .3 then for q = 1, 6 do local yy, sh = rnd(0, 63), floor((rnd() - .5) * 40) for z = yy, min(63, yy + 3) do L.shift[z] = sh end end end
  if t > T_TITLE and t < T_TITLE + .35 and not skipped then for q = 1, 5 do local yy, sh = rnd(14, 46), floor((rnd() - .5) * 50 * (1 - (t - T_TITLE) / .35)) for z = yy, min(63, yy + 4) do L.shift[z] = sh end end end
end
O.DIT = DIT
O.at = function() return t end
O.times = function() return T_CODE, T_BREAK, T_TITLE, T_LEAVE, T_END end
return O
