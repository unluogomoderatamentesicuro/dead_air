-- LUX
-- the tube. a buffer of light with sixteen levels behind it.
-- the screen has no colour, so colours became behaviours:
--   phosphor green  light that decays slowly           (begin with decay)
--   cold cyan       hairlines, one pixel, no halo      (line, px)
--   muted amber     halftone, dithered, breathing      (glow, add)
--   pale white      the top two levels, used rarely
--   ultraviolet     light present on alternate frames  (uv)

local L = {}
local floor, abs, min, max, sqrt, sin, cos, pi, rnd = math.floor, math.abs, math.min, math.max, math.sqrt, math.sin, math.cos, math.pi, math.random
local char, concat, unpack = string.char, table.concat, table.unpack
local B = {}
for i = 1, 8192 do B[i] = 0 end
L.B = B
L.frame = 0

-- in a picture that persists, light that is added every frame piles up:
-- ak keeps the sum where it would have been
local ak = 1
function L.begin(decay)
  L.frame = L.frame + 1
  ak = decay and (1 - decay) ^ .8 or 1
  if decay and decay > 0 then
    for i = 1, 8192 do local v = B[i] if v > .25 then B[i] = v * decay else B[i] = 0 end end
  else
    for i = 1, 8192 do B[i] = 0 end
  end
end

function L.px(x, y, v)
  x, y = floor(x), floor(y)
  if x >= 0 and x < 128 and y >= 0 and y < 64 then
    local i = y * 128 + x + 1
    if v > B[i] then B[i] = v end
  end
end
local px = L.px

function L.add(x, y, v)
  x, y = floor(x), floor(y)
  if x >= 0 and x < 128 and y >= 0 and y < 64 then
    local i = y * 128 + x + 1
    local w = B[i] + v * ak
    B[i] = w > 18 and 18 or (w < 0 and 0 or w)
  end
end
local add = L.add

-- visible on alternate frames only
function L.uv(x, y, v) if (L.frame + floor(x) + floor(y)) % 2 == 0 then add(x, y, v) end end

-- a soft point, position finer than a pixel
function L.dot(x, y, v)
  local ix, iy = floor(x), floor(y)
  local fx, fy = x - ix, y - iy
  px(ix, iy, v * (1 - fx) * (1 - fy)) px(ix + 1, iy, v * fx * (1 - fy))
  px(ix, iy + 1, v * (1 - fx) * fy) px(ix + 1, iy + 1, v * fx * fy)
end

function L.line(x0, y0, x1, y1, v0, v1)
  v1 = v1 or v0
  local dx, dy = x1 - x0, y1 - y0
  local n = max(abs(dx), abs(dy))
  if n > 400 then return end
  n = floor(n + .999)
  if n < 1 then px(x0, y0, v0) return end
  local sx, sy, sv = dx / n, dy / n, (v1 - v0) / n
  if abs(dx) >= abs(dy) then
    for i = 0, n do
      local x, y = floor(x0 + .5), y0
      if x >= 0 and x < 128 then
        local iy = floor(y)
        local f = y - iy
        if iy >= 0 and iy < 64 then local k = iy * 128 + x + 1 local w = v0 * (1 - f) if w > B[k] then B[k] = w end end
        if iy >= -1 and iy < 63 then local k = iy * 128 + x + 129 local w = v0 * f if w > B[k] then B[k] = w end end
      end
      x0, y0, v0 = x0 + sx, y0 + sy, v0 + sv
    end
  else
    for i = 0, n do
      local y = floor(y0 + .5)
      if y >= 0 and y < 64 then
        local ix = floor(x0)
        local f = x0 - ix
        if ix >= 0 and ix < 128 then local k = y * 128 + ix + 1 local w = v0 * (1 - f) if w > B[k] then B[k] = w end end
        if ix >= -1 and ix < 127 then local k = y * 128 + ix + 2 local w = v0 * f if w > B[k] then B[k] = w end end
      end
      x0, y0, v0 = x0 + sx, y0 + sy, v0 + sv
    end
  end
end

function L.h(x0, x1, y, v)
  if y < 0 or y > 63 then return end
  x0, x1 = max(0, floor(x0)), min(127, floor(x1))
  local o = floor(y) * 128 + 1
  for x = x0, x1 do if v > B[o + x] then B[o + x] = v end end
end
function L.v(x, y0, y1, v)
  if x < 0 or x > 127 then return end
  y0, y1 = max(0, floor(y0)), min(63, floor(y1))
  x = floor(x)
  for y = y0, y1 do local i = y * 128 + x + 1 if v > B[i] then B[i] = v end end
end
function L.hd(x0, x1, y, v, on, off, ph)
  local p = on + off
  for x = floor(x0), floor(x1) do if (x + (ph or 0)) % p < on then px(x, y, v) end end
end
function L.vd(x, y0, y1, v, on, off, ph)
  local p = on + off
  for y = floor(y0), floor(y1) do if (y + (ph or 0)) % p < on then px(x, y, v) end end
end

-- an arc in pixels of its own circumference
function L.arc(cx, cy, r, a0, a1, v, on, off, ph)
  if r < .4 then px(cx, cy, v) return end
  local n = floor(abs(a1 - a0) * r * 1.05) + 1
  if n > 900 then n = 900 end
  local s = (a1 - a0) / n
  local p = on and (on + off)
  for i = 0, n do
    if not p or (i + (ph or 0)) % p < on then
      local a = a0 + i * s
      local x, y = cx + cos(a) * r, cy + sin(a) * r
      local ix, iy = floor(x), floor(y)
      local f = y - iy
      px(ix, iy, v * (1 - f * .6)) px(ix, iy + 1, v * f * .6)
    end
  end
end
function L.ring(cx, cy, r, v, on, off, ph) L.arc(cx, cy, r, 0, pi * 2, v, on, off, ph) end

function L.glow(cx, cy, r, v)
  v = v * ak
  local r2 = r * r
  for y = max(0, floor(cy - r)), min(63, floor(cy + r)) do
    for x = max(0, floor(cx - r)), min(127, floor(cx + r)) do
      local d = ((x - cx) ^ 2 + (y - cy) ^ 2) / r2
      if d < 1 then
        local i = y * 128 + x + 1
        local w = B[i] + v * (1 - d) * (1 - d)
        B[i] = w > 18 and 18 or w
      end
    end
  end
end

function L.shade(x0, y0, x1, y1, k)
  x0, y0, x1, y1 = max(0, floor(x0)), max(0, floor(y0)), min(127, floor(x1)), min(63, floor(y1))
  for y = y0, y1 do
    local o = y * 128 + 1
    for x = x0, x1 do B[o + x] = B[o + x] * k end
  end
end

-- type ------------------------------------------------------------------------
local G = {}
local src = [[
A 25755 B 65656 C 34443 D 65556 E 74647 F 74644 G 34553 H 55755 I 72227 J 11152 K 55655 L 44447 M 57755 N 65555
O 25552 P 65644 Q 25563 R 65655 S 34216 T 72222 U 55557 V 55552 W 55775 X 55255 Y 55222 Z 71247
0 75557 1 26227 2 71747 3 71717 4 55711 5 74717 6 74757 7 71122 8 75757 9 75717
. 00002 , 00024 ! 22202 " 55000 - 00700 + 02720 : 02020 / 11244 ' 22000 ? 71302 % 51245 _ 00007 * 05250 ( 24442 ) 21112 < 12421 > 42124 = 07070 ^ 25000 # 57575 ~ 03600
]]
for c, d in src:gmatch("(%S) (%d%d%d%d%d)") do
  local t = {}
  for y = 0, 4 do
    local r = tonumber(d:sub(y + 1, y + 1))
    if r & 4 > 0 then t[#t + 1] = { 0, y } end
    if r & 2 > 0 then t[#t + 1] = { 1, y } end
    if r & 1 > 0 then t[#t + 1] = { 2, y } end
  end
  G[c] = t
end
-- three letters need more room than the others
local GW = { M = 5, W = 5, N = 4 }
local wide = { M = { 17, 27, 21, 17, 17 }, W = { 17, 17, 21, 21, 10 }, N = { 9, 13, 11, 9, 9 } }
for c, r in pairs(wide) do
  local t = {}
  for y = 1, 5 do for b = 0, GW[c] - 1 do if r[y] & (1 << b) > 0 then t[#t + 1] = { GW[c] - 1 - b, y - 1 } end end end
  G[c] = t
end

function L.text(s, x, y, v, track)
  x, y = floor(x), floor(y)
  track = track or 1
  for i = 1, #s do
    local c = s:sub(i, i)
    local g = G[c]
    if g then for k = 1, #g do px(x + g[k][1], y + g[k][2], v) end end
    x = x + (GW[c] or 3) + track
  end
  return x
end
function L.width(s, track)
  local w = 0
  track = track or 1
  for i = 1, #s do w = w + (GW[s:sub(i, i)] or 3) + track end
  return w - track
end
function L.textc(s, x, y, v, track) return L.text(s, floor(x - L.width(s, track) / 2 + .5), y, v, track) end
function L.textr(s, x, y, v, track) return L.text(s, floor(x - L.width(s, track)), y, v, track) end

-- text that is still being decoded: k of its characters are certain
local NOISE = "0123456789ABCDEFHKLNPRSTXYZ-/=+*"
function L.cipher(s, x, y, v, k, track)
  x, track = floor(x), track or 1
  local nx = x
  for i = 1, #s do
    local c = s:sub(i, i)
    x = nx
    nx = x + (GW[c] or 3) + track
    if i > k + 5 then break end
    if i > k then
      if c ~= " " then
        local r = rnd(#NOISE)
        L.text(NOISE:sub(r, r), x, y, v * (.25 + rnd() * .5))
      end
    else L.text(c, x, y, v) end
  end
end

-- tall thin numerals, strokes on a 4 x 8 cell
local S7 = { ["0"] = "abcdef", ["1"] = "bc", ["2"] = "abged", ["3"] = "abgcd", ["4"] = "fgbc", ["5"] = "afgcd", ["6"] = "afgedc", ["7"] = "abc", ["8"] = "abcdefg", ["9"] = "abcdfg" }
function L.digit(c, x, y, w, h, v)
  local s = S7[c]
  if c == "." then px(x, y + h, v) return end
  if not s then return end
  local m = floor(h / 2)
  if s:find("a") then L.h(x + 1, x + w - 1, y, v) end
  if s:find("g") then L.h(x + 1, x + w - 1, y + m, v) end
  if s:find("d") then L.h(x + 1, x + w - 1, y + h, v) end
  if s:find("f") then L.v(x, y + 1, y + m - 1, v) end
  if s:find("e") then L.v(x, y + m + 1, y + h - 1, v) end
  if s:find("b") then L.v(x + w, y + 1, y + m - 1, v) end
  if s:find("c") then L.v(x + w, y + m + 1, y + h - 1, v) end
end
function L.number(s, x, y, w, h, gap, v, ghost)
  for i = 1, #s do
    local c = s:sub(i, i)
    if c == "." then px(x - 1, y + h, v) px(x - 1, y + h - 1, v * .5) x = x + 2
    else
      if ghost then L.digit("8", x, y, w, h, ghost) end
      L.digit(c, x, y, w, h, v)
      x = x + w + gap
    end
  end
  return x
end

-- to the glass --------------------------------------------------------------------
local D = { 0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5 }
for i = 1, 16 do D[i] = (D[i] + .5) / 16 end
local shift, rowmap = {}, {}
for y = 0, 63 do shift[y] = 0 rowmap[y] = y end
L.shift, L.rowmap = shift, rowmap
L.gain, L.invert = 1, 0
local row, out = {}, {}

function L.clean()
  for y = 0, 63 do shift[y] = 0 rowmap[y] = y end
  L.gain, L.invert = 1, 0
end

local void = string.rep(char(0), 128)
function L.present()
  local g, inv = L.gain, L.invert
  for y = 0, 63 do
    local sy = rowmap[y]
    if sy < 0 or sy > 63 then out[y + 1] = void
    else
      local o = sy * 128
      local q = (y % 4) * 4
      local d1, d2, d3, d4 = D[q + 1], D[q + 2], D[q + 3], D[q + 4]
      local d = d1
      local p = 1
      for x = 1, 128 do
        local v = B[o + x] * g
        if v < .14 then v = 0
        else
          if v > 11 then v = 11 + (v - 11) * .6 end
          p = x % 4
          v = v + ((p == 1 and d1) or (p == 2 and d2) or (p == 3 and d3) or d4)
          if v >= 15 then v = 15 else v = v // 1 end
        end
        row[x] = v
      end
      if inv > 0 then for x = 1, 128 do local v = row[x] row[x] = (v + (15 - v - v) * inv) // 1 end end
      local s = char(unpack(row, 1, 128))
      local k = shift[y]
      if k ~= 0 then k = floor(k) % 128 if k ~= 0 then s = s:sub(k + 1) .. s:sub(1, k) end end
      out[y + 1] = s
    end
  end
  screen.poke(0, 0, 128, 64, concat(out, "", 1, 64))
  screen.update()
end

-- a photograph of the screen, used by transitions
local photo = {}
function L.snapshot() for i = 1, 8192 do photo[i] = B[i] end end
L.photo = photo

return L
