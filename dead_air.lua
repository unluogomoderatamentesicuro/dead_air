-- DEAD AIR
-- real shortwave, from all over
-- the world. and something else.
--
-- v3.8
--
-- E1  page:
--     LISTEN / ATLAS / LOG
--
-- LISTEN
--  E2 tune      E3 corruption
--  K2 next station
--  K3 keep the last 6 seconds
--
-- ATLAS
--  E2 choose    E3 in / out
--  K2 scan this place
--
-- LOG
--  E2 choose    E3 scroll
--  K2 tune there   K3 play it
--
-- hold K2 drift   hold K3 freeze
--
-- K1 held, anywhere:
--  E1 mix  E2 fine tune
--  E3 ghosts
--  K2 back to the whole world,
--     then elsewhere
--  K3 madness (hold: EMERGENCY)
--
-- tune slowly. something is
-- already transmitting.

engine.name = "DeadAir"

local S = include("lib/story")
local N = include("lib/net")
local M = include("lib/mess")
local A = include("lib/log")
local Z = include("lib/ear")
local L = include("lib/lux")
local W = include("lib/map")
local V = include("lib/view")
local O = include("lib/open")
local SCENES = include("lib/scene")

local min, max, floor, abs, rnd = math.min, math.max, math.floor, math.abs, math.random
local clamp = S.clamp
local HOLD, EMERG = .5, 1.4

local ready, ticker = false, nil
local F = 6000
local receivers = 3
local k = { { down = false }, { down = false }, { down = false } }
local acc = { 0, 0, 0 }
local taps = {}
local emerg = 0
local dir = 1
local seeking, seekt = false, 0
local scan = { on = false, t = 0 }
local drift = { on = false, t = 0 }
local dwell = 14
local black = 0
local settle = nil            -- a station chosen in the atlas, about to be tuned
local place = false
local path
local stock, born = 2, 0
local rawn, note, cpu = 3, 0, 0
local lured = -99             -- when K2 last ended on something that is not there

-- the dial ------------------------------------------------------------------------
local function follow()
  N.F, S.F = F, F
  N.tune(0, F, Z.bw)
end
local function tune(f, quiet)
  f = clamp(f, 1800, 29900)
  if f == F then return end
  Z.vel = min(400, Z.vel + abs(f - F))
  if abs(f - F) > .3 then S.still = 0 end
  if N.force and abs(f - N.force[1]) > 1.6 then N.force = nil end
  F = f
  follow()
  if not quiet then params:set("da_freq", f, true) end
end
local function same(i)
  local r = N.rx[i]
  local s = N.sites[1 + floor(rnd() * max(1, #N.sites))]
  r.spot, r.what = nil, nil
  if s then N.go(i, s.lat, s.lon) end
  N.tune(i, F, Z.bw)
end
-- the other two ears listen to something real, elsewhere. only when they are needed.
local function staff()
  local need = (M.blend > .01 or M.auto > .01 or M.amount > .25) and receivers or 1
  for i = 1, 2 do
    local r = N.rx[i]
    if i >= need then
      if r.want then r.off = (r.off or 0) + 1 if r.off > 20 then N.off(i) r.off = 0 end end
    else
      r.off = 0
      if not r.want then
        r.want = { 0, 0 }
        r.left = 90 + rnd() * 120
        if rnd() < .75 then N.send("/wander", i) else same(i) end
      end
    end
  end
end
local function elsewhere()
  local s = N.sites[1 + floor(rnd() * max(1, #N.sites))]
  if not s then return end
  N.stophunt()
  N.force = nil
  N.go(0, s.lat, s.lon)
  N.rx[0].told = nil
  follow()
  V.hit(.5)
  V.say("ELSEWHERE", s.name, 1.8)
  seeking, seekt = true, -2.5
end

-- searching --------------------------------------------------------------------------
-- the next thing on the dial: a station that is really arriving, or something else
local function nextone(d)
  dir = d or dir
  local u
  for i = 1, #S.all do
    local o = S.all[i]
    local x = (o.f - F) * dir
    if x > 3 and x < 160 and o.lvl > .22 and (o.scene or o.prog or rnd() < .5) and (not u or x < (u.f - F) * dir) then u = o end
  end
  -- the unreal is found too, but it must not hide the world
  if u and N.scope[1] == "" and rnd() < .02 + .2 * S.amount ^ 2 and not (u.seen and u.seen > S.T - 40) and S.T - lured > 30 then
    u.seen, lured = S.T, S.T
    N.force = nil
    N.stophunt()
    tune(u.f)
    V.lock()
    return
  end
  if not N.alive() then V.say("RADIO RESTARTING", "A FEW SECONDS", 1.6) return end
  seeking, seekt = true, 0
  N.next(dir, F)
end

-- gestures ----------------------------------------------------------------------------
local function freeze(on)
  if on == nil then on = not V.frozen end
  if on == V.frozen then return end
  V.frozen = on
  engine.freeze(on and 1 or 0)
  params:set("da_freeze", on and 1 or 0, true)
end
local function here() return N.rx[0].state == 2 and N.rx[0].name or "" end
local function entry(o)
  local sc = o.scene
  return { id = sc and sc.id, story = sc and sc.story or o.story, ep = sc and sc.id and sc.ep or nil, title = sc and sc.title or o.name, f = S.F, place = here(), kind = o.name,
    text = o.text, where = sc and sc.where, lines = sc and not sc.id and sc.lines or nil }
end
local function capture()
  local o = S.best
  local e
  if o and o.amp > .25 then
    for _, q in ipairs(A.list) do if o.entry == q or (o.scene and o.scene.id and q.id == o.scene.id) then e = q end end
    e = e or A.add(entry(o))
    o.entry = e
  else
    local id = N.id
    local nm = id.name ~= "" and id.sure == 2 and abs(id.f - F) < 3 and id.name
    e = A.add{ title = nm or string.format("%.1f KHZ", F), kind = nm and "RADIO" or "UNKNOWN", f = F, place = here(), mess = M.now ~= "CLEAN" and M.now or nil,
      what = nm and (id.name .. (id.lang ~= "" and ", " .. id.lang or "") .. (id.country ~= "" and ", " .. id.country or "")) or nil }
  end
  A.tape(e, true)
  -- the same seconds, as the antenna sent them (data folder: raw0 .. raw3)
  rawn = (rawn + 1) % 4
  N.send("/raw", "raw" .. rawn .. ".wav")
  for i = 1, #A.list do if A.list[i] == e then A.cur = i end end
  V.say("KEPT IN THE LOG", V.cut("6 SEC OF " .. e.title, 112), 2.6)
end
local replay
function replay(e)
  if not e then return end
  if not e.frag and e.file and not e.id then
    -- it is on the disk: a moment
    A.recall(e)
    V.say("FROM THE DISK", e.title, 1.2)
    taps[#taps + 1] = { t = .5, f = function() if e.frag then replay(e) end end }
    return
  end
  if e.frag then
    tune(e.f)
    local o = S.put_echo(F, e, { rate = 1, life = 12, base = 1, p1 = .15, p2 = .04, p3 = .1 })
    o.logged, o.attack, o.name = true, .03, e.title
  elseif e.id and S.by[e.id] then
    tune(S.by[e.id].f)
    local o = S.put_scene(S.by[e.id], F, S.by[e.id].dur + 1.5)
    o.logged, o.attack = true, .02
  else V.say("NO SOUND KEPT", e.title, 1.6) return end
  V.say("ON AIR", e.title, 1.6)
end
local function madness()
  M.surge = min(1, M.surge + .8)
  M.event(nil, 2 + rnd() * 4)
  V.hit(.8)
  local r = rnd()
  if r < .4 then engine.bloom(.4, 140 * 2 ^ (rnd() * 2.4), 12 + rnd() * 8)
  elseif r < .7 then engine.sweep(.16, 200 + rnd() * 600, 2500 + rnd() * 2000, 2 + rnd() * 2, rnd() - .5, .8)
  else engine.burst(.35, 700 + rnd() * 1800, .8, 0, .4) end
end
local function emergency()
  if emerg > 0 then return end
  emerg = 16
  M.surge = 1
  if V.frozen then freeze(false) end
  engine.emergency(.74, 150 * 2 ^ (rnd() * .9), 16)
  V.emergency(16)
end
local function blackout() black = 5 V.say("BLACKOUT", nil, 1.2) end
local function set_scan(on)
  if on == scan.on then return end
  scan.on, scan.t = on, 0
  V.scan = on
  if on then drift.on, V.drift = false, false params:set("da_drift", 0, true) end
  params:set("da_scan", on and 1 or 0, true)
end
local function set_drift(on)
  drift.on, drift.t = on, 2
  V.drift = on
  if on then set_scan(false) end
  params:set("da_drift", on and 1 or 0, true)
  V.say(on and "DRIFTING" or "BY HAND", nil, 1.2)
end
local function hands()
  if drift.on then set_drift(false) end
  if scan.on then set_scan(false) end
  seeking = false
  N.stophunt()
end

-- the atlas ----------------------------------------------------------------------------
local function ask() N.list(V.at.path[1] and V.at.path[1].key, V.at.path[2] and V.at.path[2].key) end
local function scope()
  local p = V.at.path
  N.setscope(p[1] and p[1].key, p[2] and p[2].key)
  V.scopename = p[#p] and p[#p].name
end
local function enter()
  local at = V.at
  local it = V.atitem()
  if not it or #at.path >= 2 then return end
  at.path[#at.path + 1] = { key = it.key, name = it.name }
  at.sel[#at.path + 1] = 1
  at.y = 1
  at.hint = true
  ask()
  scope()
  settle = nil
  at.fresh = #at.path == 2
end
local function leave()
  local at = V.at
  if #at.path == 0 then return end
  at.path[#at.path] = nil
  at.y = at.sel[#at.path + 1]
  settle = nil
  ask()
  scope()
end

-- out of the country, back to the whole world. what is heard stays.
local function world()
  if #V.at.path == 0 and N.scope[1] == "" then return false end
  V.at.path, V.at.y, V.at.fresh = {}, V.at.sel[1], false
  settle, seeking = nil, false
  N.stophunt()
  scope()
  ask()
  scan.t = clamp(scan.t, 2, 4)
  V.say("THE WHOLE WORLD", scan.on and "SCANNING EVERYWHERE" or "K2 SEARCHES EVERYWHERE", 2)
  return true
end

-- what happens on the dial
local function event(kind, o)
  if kind == "heard" then
    local e
    if o.scene then
      local id = o.scene.id
      if id then
        for _, q in ipairs(A.list) do if q.id == id then e = q end end
        A.done[id] = true
      end
      if not e then
        e = A.add(entry(o))
        o.entry = e
        V.say("INTERCEPTED", o.scene.title, 2.2)
        V.lock()
      end
    elseif o.text then
      e = A.add{ title = "MORSE", kind = "TELEGRAPH", f = S.F, place = here(), text = o.text }
    elseif o.kind ~= S.KFRAG and rnd() < .4 then
      e = A.add{ title = o.name, kind = "SIGNAL", f = S.F, place = here(), what = o.name }
    end
    if e and not e.frag then A.tape(e, false) end
  elseif kind == "emerge" then V.hit(.12)
  end
end

-- encoders and keys ---------------------------------------------------------------------
local rate, lastenc = 0, 0
local function turn(d, fine)
  local now = util.time()
  local gap = clamp(now - lastenc, .004, .5)
  lastenc = now
  rate = rate * max(0, 1 - gap * 6) + (abs(d) / gap - rate) * .12
  dir = d > 0 and 1 or -1
  if fine then tune(F + d * .05) return end
  local am = N.mode(F) == "am"
  local step = (am and 1 or .5) * (1 + (clamp(rate, 0, 160) / 14) ^ 1.8)
  if S.level > .25 and step < 2 then step = step * .4 end
  local f = F + d * min(step, 90)
  if am and step < 4 and abs(f - floor(f + .5)) < .5 then f = floor(f + .5) end
  tune(f == F and F + d or f)
end
local function stepper(i, d, n)
  acc[i] = acc[i] + d
  if abs(acc[i]) >= n then local s = acc[i] > 0 and 1 or -1 acc[i] = 0 return s end
end

function enc(n, d)
  if not ready then return end
  if O.on then O.skip() return end
  if k[1].down then
    if n == 1 then params:delta("da_blend", d) V.touch("MIX WITH OTHER RADIOS", M.blend, floor(M.blend * 100 + .5) .. "")
    elseif n == 2 then hands() turn(d, true)
    else params:delta("da_ghosts", d) V.touch("GHOSTS", S.amount, floor(S.amount * 100 + .5) .. "") end
    return
  end
  if n == 1 then
    local s = stepper(1, d, 3)
    if s then params:set("da_page", clamp(V.page + s, 1, 3)) end
  elseif V.page == 1 then
    if n == 2 then hands() turn(d)
    else params:delta("da_mess", d) V.touch("CORRUPTION", M.amount, floor(M.amount * 100 + .5) .. "") end
  elseif V.page == 2 then
    local at = V.at
    local depth = #at.path
    if n == 2 then
      local s = stepper(2, d, 2)
      local l = V.atlist()
      if s and l and #l.item > 0 then
        at.sel[depth + 1] = clamp(at.sel[depth + 1] + s, 1, #l.item)
        if depth == 2 then hands() settle, place = .35, false end
      end
    else
      local s = stepper(3, d, 3)
      if s == 1 then enter() elseif s == -1 then leave() end
    end
  else
    if n == 2 then local s = stepper(2, d, 2) if s then A.move(s) V.scroll = 0 end
    else V.scroll = max(0, V.scroll + d * .34) end
  end
end

function key(n, z)
  if not ready then return end
  if O.on then if z == 1 then O.skip() end return end
  local now = util.time()
  local me = k[n]
  if z == 1 then
    me.down, me.t, me.done = true, now, false
    if n == 1 then me.layer = "one"
    elseif k[1].down then me.layer = "one"
    else me.layer = "free" end
    return
  end
  if not me.down then return end
  me.down = false
  if n == 2 and not me.done then
    if me.layer == "one" then if not world() then hands() elsewhere() end
    elseif drift.on then set_drift(false)
    elseif V.page == 2 then
      if scan.on then set_scan(false) V.say("SCAN STOPPED", nil, 1)
      else set_scan(true) V.say("SCANNING", V.at.path[#V.at.path] and V.at.path[#V.at.path].name or "THE WHOLE WORLD", 1.6) end
    elseif V.page == 3 then
      local e = A.sel()
      if e then hands() N.force = nil tune(e.f) V.say("TUNED", string.format("%.1f KHZ", e.f), 1.4) end
    else
      if scan.on then set_scan(false) else nextone() end
    end
  elseif n == 3 and not me.done then
    if me.layer == "one" then madness()
    elseif V.page == 3 then replay(A.sel())
    else capture() end
  end
  me.layer = nil
end
local function release() for i = 1, 3 do k[i].down, k[i].layer = false, nil end end

-- time ------------------------------------------------------------------------------------
local lastt, frame, cost, skip, awake, sec = 0, 0, .02, 2, 0, 0
local function tick()
  local now = util.time()
  local dt = clamp(now - lastt, .012, .08)
  lastt = now
  local ok, menu = pcall(function() return norns.menu.status() end)
  menu = ok and menu
  if menu and (k[1].down or k[2].down or k[3].down) then release() end

  if k[2].down and not k[2].done and k[2].layer == "free" and now - k[2].t > HOLD then k[2].done = true set_drift(not drift.on) end
  if k[3].down and not k[3].done then
    local h = now - k[3].t
    if k[3].layer == "free" and h > HOLD and V.page ~= 3 then k[3].done = true freeze()
    elseif k[3].layer == "one" and h > EMERG then k[3].done = true emergency() end
  end
  for i = #taps, 1, -1 do local p = taps[i] p.t = p.t - dt if p.t <= 0 then table.remove(taps, i) p.f() end end

  -- a station under the finger for a moment is a station chosen
  if settle then
    settle = settle - dt
    if settle <= 0 then
      settle = nil
      local it = V.atitem()
      if it and #V.at.path == 2 then
        local i = tonumber(it.key)
        if i and i >= 0 then N.force = nil N.hunt(i, place) place = false V.lock() end
      end
    end
  end
  -- entering a country tunes its first station
  if V.at.fresh then
    local l = V.atlist()
    if l and l.ready and #l.item > 0 then V.at.fresh = false if not scan.on then hands() settle, place = .05, true end end
  end
  sec = sec + dt
  if sec > 1 then
    sec = 0
    local l = V.atlist()
    if N.alive() and (not l or now - l.t > (V.page == 2 and 12 or 40)) then ask() end
    if N.alive() and N.told ~= V.atkey() then N.told = V.atkey() scope() end
    staff()
    if N.rx[0].state == 0 and not N.rx[0].want and not N.trying and now - born > 14 then
      local s = N.sites[1 + floor(rnd() * max(1, #N.sites))]
      if s then N.go(0, s.lat, s.lon) end
    end
  end
  if seeking then seekt = seekt + dt if seekt > 0 and seekt - dt < 0 then N.next(dir, F) elseif seekt > 18 then seeking = false end end

  for i = 1, 2 do
    local r = N.rx[i]
    if r.want and r.left then
      r.left = r.left - dt
      if not r.spot and r.state == 2 and abs(r.f - F) > .02 then N.tune(i, F, Z.bw) end
      if r.left < 0 and M.w[i + 1] < .5 then r.left = 90 + rnd() * 120 if rnd() < .8 then N.send("/wander", i) else same(i) end
      elseif r.left < -120 then r.left = 20 end
    end
  end

  if emerg <= 0 and not V.frozen then
    if scan.on and not N.trying then
      scan.t = scan.t - dt
      if scan.t <= 0 then
        scan.t = dwell * (.8 + rnd() * .5)
        nextone(1)
      end
    end
    if drift.on and not N.trying then
      drift.t = drift.t - dt
      if drift.t <= 0 then
        local r = rnd()
        if r < .6 then drift.t = 14 + rnd() * 24 nextone(rnd() < .75 and dir or -dir)
        elseif r < .74 then
          local o = S.all[1 + floor(rnd() * max(1, #S.all))]
          if o then N.force = nil tune(o.f) end
          drift.t = 16 + rnd() * 22
        elseif r < .92 then
          -- somewhere, somebody is speaking
          -- (in the chosen place, if one was chosen)
          if N.scope[1] == "" then N.send("/surprise") else nextone() end
          drift.t = 24 + rnd() * 30
        else madness() drift.t = 8 + rnd() * 12 end
      end
    end
  end

  if black > 0 then black = black - dt end
  Z.hush = Z.hush + ((black > 0 and .9 or 0) - Z.hush) * min(1, dt * (black > 0 and 6 or 1))
  if emerg > 0 then emerg = emerg - dt M.surge = max(M.surge, emerg > 2 and .9 or 0) end

  N.step(dt)
  note = note + dt
  if note > 10 then
    note = 0
    N.send("/note", string.format("cpu %.0f draw %.0f ms corruption %.2f %s ghosts %.2f mix %.2f scan %s drift %s ghost %s", cpu, cost * 1000, M.amount + M.surge, M.now, S.amount, M.blend, tostring(scan.on), tostring(drift.on), S.best and S.best.amp > .1 and S.best.name or "-"))
  end
  S.F = F
  S.step(dt, now)
  stock = stock - dt
  if stock <= 0 and S.babel and S.amount > .02 and N.alive() then stock = 2.5 S.stock(N.make) end
  M.step(dt)
  Z.update(dt)
  A.step(dt)
  V.tick(dt)
  O.step(dt)

  frame = frame + 1
  if frame % skip == 0 and not menu then
    local t0 = util.time()
    V.draw()
    cost = cost + ((util.time() - t0) - cost) * .08
    if skip == 1 and cost > .017 then skip = 2
    elseif skip == 2 and cost > .036 then skip = 3
    elseif skip == 2 and cost < .010 then skip = 1
    elseif skip == 3 and cost < .025 then skip = 2 end
  end
  awake = awake + dt
  if awake > 30 then awake = 0 if params:get("da_awake") == 2 and screen.ping then screen.ping() end end
end
function redraw() if ready then V.draw() end end

-- parameters -------------------------------------------------------------------------------
local function ctl(id, name, v, f)
  params:add_control(id, name, controlspec.new(0, 1, "lin", 0, v, "", .01))
  params:set_action(id, f)
end
local function add_params()
  params:add_separator("da_title", "DEAD AIR")
  params:add_option("da_page", "page", { "listen", "atlas", "log" }, 1)
  params:set_action("da_page", function(v) if ready then V.turn(v) settle = nil if v == 2 then ask() end end end)
  params:add_control("da_freq", "frequency", controlspec.new(1800, 29900, "lin", 0, 6000, "kHz", .00002))
  params:set_action("da_freq", function(v) if ready and abs(v - F) > .02 then hands() tune(v, true) end end)
  ctl("da_mess", "corruption", .1, function(v) M.amount = v end)
  ctl("da_ghosts", "ghosts", .5, function(v) S.amount = v end)
  params:add_option("da_tell", "stories told by", { "voice", "morse", "both" }, 1)
  params:set_action("da_tell", function(v) S.tell(v) end)
  ctl("da_blend", "mix with other radios", 0, function(v) M.blend = v end)
  ctl("da_auto", "mix by itself", 0, function(v) M.auto = v end)
  params:add_group("da_g1", "receiver", 7)
  params:add_number("da_move", "antenna moves after (0 = only if needed)", 0, 30, 0)
  params:set_action("da_move", function(v) N.setstay(v) end)
  ctl("da_bw", "bandwidth", .5, function(v) Z.bw = v if ready then follow() end end)
  ctl("da_noise", "noise", .4, function(v) Z.noise = v end)
  ctl("da_depth", "depth", .4, function(v) Z.depth = v end)
  params:add_option("da_rx", "ears in the world", { "one", "two", "three" }, 3)
  params:set_action("da_rx", function(v) receivers = v end)
  params:add_number("da_dwell", "scan stays (seconds)", 4, 90, 14)
  params:set_action("da_dwell", function(v) dwell = v end)
  params:add_control("da_level", "level", controlspec.new(0, 1.5, "lin", 0, 1, "", .01))
  params:set_action("da_level", function(v) engine.level(v) end)
  params:add_group("da_g2", "gestures", 13)
  local function trig(id, name, f) params:add_trigger(id, name) params:set_action(id, function() if ready then f() end end) end
  trig("da_up", "next station", function() nextone(1) end)
  trig("da_down", "previous station", function() nextone(-1) end)
  trig("da_world", "the whole world", world)
  trig("da_else", "elsewhere", function() world() hands() elsewhere() end)
  trig("da_surprise", "surprise me", function() world() hands() N.send("/surprise") end)
  trig("da_capture", "keep last 6 seconds", capture)
  trig("da_replay", "play log entry", function() replay(A.sel()) end)
  trig("da_mad", "madness", madness)
  trig("da_black", "blackout", blackout)
  trig("da_emerg", "EMERGENCY", emergency)
  params:add_binary("da_scan", "scan", "toggle", 0)
  params:set_action("da_scan", function(v) if ready then set_scan(v == 1) end end)
  params:add_binary("da_drift", "drift", "toggle", 0)
  params:set_action("da_drift", function(v) if ready and (v == 1) ~= drift.on then set_drift(v == 1) end end)
  params:add_binary("da_freeze", "freeze", "toggle", 0)
  params:set_action("da_freeze", function(v) if ready then freeze(v == 1) end end)
  params:add_group("da_g3", "log & screen", 3)
  params:add_option("da_open", "opening", { "no", "yes" }, 2)
  params:add_option("da_awake", "keep screen awake", { "no", "yes" }, 2)
  params:add_trigger("da_forget", "forget the stories")
  params:set_action("da_forget", function()
    if not ready then return end
    A.done, A.list, A.cur = {}, {}, 1
    S.forget(A.done)
    for i = #S.all, 1, -1 do if S.all[i].home then S.all[i].dead = true table.remove(S.all, i) end end
    A.save()
    V.say("FORGOTTEN", nil, 1.6)
  end)
end

function init()
  math.randomseed(floor(util.time() * 1000) % 2147483647)
  path = (norns.state and norns.state.path) or "/home/we/dust/code/dead_air/"
  if path:sub(-1) ~= "/" then path = path .. "/" end
  local data = (norns.state and norns.state.data) or "/home/we/dust/data/dead_air/"
  util.make_dir(data)
  N.now = util.time
  N.paint = V.paint
  N.onset = function(f)
    seeking = false
    if rnd() > .25 * S.amount then S.clear(f) end
    tune(f) V.lock()
  end
  N.onsay = function(a, b) V.say(a, b ~= "" and b or nil, 2) end
  N.onfound = function(name, snr) if name == "" then V.say("NOBODY ANSWERS", nil, 1.6) elseif snr < 8 then V.say("VERY WEAK TODAY", name, 2) else V.lock() end if V.page == 2 then ask() end end
  N.oncensus = function() if V.page == 2 then ask() end end
  N.onmade = S.made
  N.onlive = function(i, r)
    if i == 0 then V.lock() r.told = nil follow()
    elseif not r.spot then r.told = nil N.tune(i, F, .5) end
  end
  A.init(data, (_path and _path.audio or "/home/we/dust/audio/") .. "dead_air/")
  local last = {}
  for i = 1, #A.list do if A.list[i].id then last[#last + 1] = A.list[i].story end end
  S.init(SCENES, path, A.done, last)
  S.fragment = A.fragment
  S.listen(event)
  M.init(S, N)
  Z.init(S, N, M, path .. "lib/voci/")
  V.init{ S = S, N = N, M = M, A = A, L = L, W = W, Z = Z, O = O }
  O.init{ L = L, W = W, S = S, N = N, V = V }
  if osc then
    osc.event = function(p, a, from) if ready then local ok, err = pcall(N.event, p, a) if not ok then print("dead air: " .. p .. " " .. tostring(err)) end end end
  end
  -- how tired the sound engine is, for the diary
  pcall(function() local p = poll.set("cpu_peak", function(v) cpu = v end) p.time = 2 p:start() end)
  add_params()
  params:bang()
  F = 9420
  params:set("da_freq", F, true)
  N.start(path, data)
  follow()
  engine.shut(1)
  lastt = util.time()
  born = lastt
  ready = true
  if params:get("da_open") == 2 then
    S.T, S.F = born, F
    local o = S.put_call(F, "DEAD AIR", O.DIT, .7)
    O.start(S.morse("DEAD AIR", O.DIT))
  else V.say("DEAD AIR", "TUNE SLOWLY", 3.5) end
  -- never begin on nothing: somewhere somebody is speaking right now
  taps[#taps + 1] = { t = 2.5, f = function() N.send("/surprise") end }
  ticker = metro.init(tick, 1 / 30, -1)
  ticker:start()
end

function cleanup()
  if ticker then ticker:stop() end
  ready = false
  N.stop()
  A.save()
end
