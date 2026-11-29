-- EAR
-- puts the unreal on four slots, and makes room for it in the real

local Z = {}
local floor, abs, min, max, exp, rnd = math.floor, math.abs, math.min, math.max, math.exp, math.random
local NS, LOOK = 4, .35
local S, N, M
local slots, tick = {}, 0
local path = ""
Z.vel, Z.noise, Z.depth, Z.bw, Z.duck, Z.hush = 0, .4, .4, .5, 1, 0
Z.slots = slots

function Z.init(story, net, mess, p)
  S, N, M, path = story, net, mess, p
  for i = 1, NS do slots[i] = { i = i - 1 } end
end
local function release(s)
  if s.o then
    engine.source(s.i, -1, 0, 0, 0, 0)
    engine.chan(s.i, 0, 0, 0, 0, 0, 0, 0, 0, 3000)
    s.o.slot, s.o = nil, nil
  end
end
local function attach(s, o)
  release(s)
  s.o, o.slot, s.cur, s.loop = o, s, nil, nil
  if o.scene and not o.prog then return end
  if o.kind == S.KFRAG then engine.frag(s.i, o.frag, o.rate, o.p1 or .4, o.p2 or .4, o.p3 or .4)
  else engine.source(s.i, o.kind, o.hz, o.p1, o.p2, o.p3) end
end
local function schedule(s, o)
  local T = S.T - o.t0
  if not s.cur or T - s.base - s.at > 1.5 then
    s.base = floor(T / o.len) * o.len
    s.cur = 1
    while s.cur <= #o.prog and o.prog[s.cur][1] < T - s.base do s.cur = s.cur + 1 end
    if s.cur > #o.prog then s.cur, s.base = 1, s.base + o.len end
  end
  for guard = 1, 24 do
    local e = o.prog[s.cur]
    local d = s.base + e[1] - T
    s.at = T - s.base
    if d > LOOK then break end
    if e[2] == "k" then engine.key(s.i, d, 1) engine.key(s.i, d + e[3], 0)
    elseif e[2] == "n" then engine.chime(s.i, d, e[3], .4, .3 + e[4] * 2, e[5])
    else engine.say(s.i, d, o.tongue, e[3], o.vpitch, o.vrate, .04 + o.breath, .08, o.tract, .62) end
    s.cur = s.cur + 1
    if s.cur > #o.prog then s.cur, s.base = 1, s.base + o.len end
  end
end

local TRIM = { [-1] = 1.2, [0] = 1, .85, 1.1, .85, 1.1, 1, .9, 1.2, 1.05, 1, .75, .6, .95, .8, 1.35, 1, 1.15, 1.1, 1.3, 1.5 }
function Z.update(dt, frozen, emerg)
  tick = tick + 1
  local H = S.heard
  for i = 1, NS do if slots[i].o then slots[i].keep = false end end
  for j = 1, min(#H, NS + 1) do local o = H[j] if o.slot and o.slot.o == o then o.slot.keep = true end end
  for i = 1, NS do
    local s = slots[i]
    if s.o and not s.keep then
      s.fade = (s.fade or 0) + dt
      if s.fade > .5 or s.o.dead then release(s) end
    else s.fade = 0 end
  end
  for j = 1, min(NS, #H) do
    local o = H[j]
    if not (o.slot and o.slot.o == o) then
      for i = 1, NS do if not slots[i].o then attach(slots[i], o) slots[i].keep = true break end end
    end
  end
  local sum = 0
  for i = 1, NS do
    local s = slots[i]
    local o = s.o
    if o then
      if o.scene and not o.prog then
        local x, k = S.pos(o)
        if x and s.loop ~= k and o.dur - x > .3 then
          s.loop = k
          engine.scene(s.i, x, 1, M.amount * .8, o.scene.file or (path .. o.scene.id .. ".wav"))
        end
      elseif o.prog then schedule(s, o) end
      if s.keep then sum = sum + o.amp * (o.scene and not S.pos(o) and .2 or 1) end
      if (tick + i) % 2 == 0 then
        local amp = s.keep and o.amp or 0
        local d = o.f - S.F
        local near = exp(-(d / o.w) ^ 2)
        local a = M.amount + M.surge
        local k = o.scene and not o.prog and -1 or o.kind
        local off = d * 260 * (o.scene and 1 or .8)
        if off > 5500 then off = 5500 elseif off < -5500 then off = -5500 end
        if abs(d) < .25 then off = off * .2 end
        off = off + a * a * 60 * (S.vnoise(o.key % 999, S.T * .5) - .5)
        engine.chan(s.i, min(1.2, amp ^ .6 * TRIM[k]), off, (1 - near) * .6, .25 + a * .3, min(.8, .15 + a * .4), min(1, .08 + a * a * .5), o.pan * .6, (.1 + Z.depth * .5) * (o.scene and .7 or 1), 900 + near * 4200)
      end
    end
  end
  -- the real steps back when the unreal speaks, and while the dial is moving
  Z.vel = Z.vel * exp(-dt * 4)
  local live = N.live()
  local duck = (1 - .93 * min(1, sum * 2.2)) / (1 + Z.vel * .05)
  Z.duck = Z.duck + (duck - Z.duck) * min(1, dt * 4)
  if tick % 3 == 0 then
    engine.duck(Z.duck)
    local lone = live == 0 and 1 or 0
    local n = (.012 + Z.noise * .05) * (lone + (1 - Z.duck) * .6 * (1 - min(1, sum)) + .06) * (1 - min(1, sum) * .5)
    engine.bed(min(.12, n + min(.05, Z.vel * .0008)), .45, (.1 + M.amount * .5) * (.2 + Z.noise * .6), .05 + Z.depth * .2, .2 + M.amount * .5)
    engine.motion(min(1, Z.vel * .02), (S.F % 3000) / 3000)
  end
  if tick % 6 == 0 then
    local a = min(1, M.amount + M.surge)
    engine.band(90 + (1 - Z.bw) * 200, 1500 + Z.bw * 4500, .9)
    engine.front(0, max(0, a - .6) * .7, a * .25, .16, .4)
    engine.space(.06 + Z.depth * .6, .7 + Z.depth * .9, 1 + Z.depth ^ 2 * 9, .4, .15 + a * .6, .22 + Z.depth * .5)
    engine.place(.35 + Z.depth * .6, .05 + Z.depth * .35 + a * .15)
    engine.hush(Z.hush)
    for k = 1, 6 do
      local v = max(0, S.vnoise(900 + k, S.T * .06) - (.95 - a * .4)) * (.5 + a) * (k == 2 and .6 or 1)
      if v < .01 then v = 0 end
      if v ~= slots["x" .. k] then slots["x" .. k] = v engine.interf(k - 1, v * .6, .2 + .6 * S.vnoise(300 + k, S.T * .03)) end
    end
  end
end
return Z
