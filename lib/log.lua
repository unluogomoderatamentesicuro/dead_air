-- LOG
-- the operator's register: what was heard, where, when. some of it can speak.

local A = {}
local floor, min, max, rnd = math.floor, math.min, math.max, math.random
A.list, A.done, A.cur = {}, {}, 1
local dir
local kept, vol = 0, 0
local KEEP, TEMP = 24, 8      -- pieces in memory: kept ones, and only for tonight
local audio
local pending, dirty, wait = {}, false, 0

function A.init(path, sounds)
  dir, audio = path, sounds
  if audio then util.make_dir(audio) end
  if not dir then return end
  util.make_dir(dir)
  local ok, t = pcall(tab.load, dir .. "registro.data")
  if ok and type(t) == "table" and type(t.list) == "table" then
    A.list, A.done, kept = t.list, t.done or {}, t.kept or 0
    for _, e in ipairs(A.list) do
      if e.frag and not e.file and e.frag < 8 then e.file = dir .. "cattura" .. e.frag .. ".wav" end
      if not e.file or e.frag and e.frag >= KEEP then e.frag = nil
      elseif e.frag then engine.fragload(e.frag, e.file) end
    end
  end
  A.cur = max(1, #A.list)
end
function A.save()
  dirty = false
  if dir then pcall(tab.save, { list = A.list, done = A.done, kept = kept }, dir .. "registro.data") end
end
function A.add(e)
  e.t = os.time()
  A.list[#A.list + 1] = e
  while #A.list > 240 do
    local v = 1
    for i = 1, #A.list do if not A.list[i].file and not A.list[i].id then v = i break end end
    table.remove(A.list, v)
  end
  A.cur = #A.list
  dirty = true
  return e
end
-- the last six seconds become a piece of sound. kept ones are also written to
-- disk, one file each, for ever; the latest 24 stay in memory
function A.tape(e, keep)
  local i
  if keep then
    i = kept
    kept = (kept + 1) % KEEP
    e.file = string.format("%s%s_%05.0f.wav", audio or dir, os.date("%Y%m%d_%H%M%S"), e.f or 0)
    pending[#pending + 1] = { t = 1.2, i = i, file = e.file }
  else
    i = KEEP + vol
    vol = (vol + 1) % TEMP
  end
  for _, q in ipairs(A.list) do if q.frag == i and q ~= e then q.frag = nil end end
  engine.capture(i)
  e.frag = i
  dirty = true
end
-- an old one, back from the disk into memory
function A.recall(e)
  if e.frag or not e.file then return e.frag ~= nil end
  local i = KEEP + vol
  vol = (vol + 1) % TEMP
  for _, q in ipairs(A.list) do if q.frag == i then q.frag = nil end end
  engine.fragload(i, e.file)
  e.frag = i
  return true
end
function A.kept() local n = 0 for _, e in ipairs(A.list) do if e.file then n = n + 1 end end return n end
function A.fragment()
  local c, n = nil, 0
  for _, e in ipairs(A.list) do if e.frag then n = n + 1 if rnd() < 1 / n then c = e end end end
  return c
end
function A.move(d) A.cur = max(1, min(#A.list, A.cur + d)) end
function A.sel() return A.list[A.cur] end
function A.step(dt)
  for i = #pending, 1, -1 do
    local p = pending[i]
    p.t = p.t - dt
    if p.t <= 0 then
      if dir then engine.fragsave(p.i, p.file) end
      table.remove(pending, i)
    end
  end
  wait = wait + dt
  if dirty and wait > 15 then wait = 0 A.save() end
end
return A
