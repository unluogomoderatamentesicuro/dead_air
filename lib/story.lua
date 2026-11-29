-- STORY
-- what is hidden on the dial. seventeen threads, told in episodes. seven at a
-- time have a place of their own on the air, where the next episode repeats
-- until it is heard. around them codes, machines, echoes, things that answer.

local S = {}
local floor, abs, min, max, exp, sin, pi, rnd = math.floor, math.abs, math.min, math.max, math.exp, math.sin, math.pi, math.random
local TAU = pi * 2
local function clamp(x, a, b) if x < a then return a elseif x > b then return b end return x end
local function smooth(x) if x <= 0 then return 0 elseif x >= 1 then return 1 end return x * x * (3 - 2 * x) end
S.clamp, S.smooth = clamp, smooth
local function hash(a, b, c)
  local h = a * 374761393 + b * 668265263 + (c or 0) * 974634281 + 1013
  h = (h ~ ((h >> 13) & 0x7ffffffff)) * 1274126177
  h = h ~ ((h >> 16) & 0xffffffff)
  h = h * 1103515245 + 12345
  h = h ~ ((h >> 15) & 0xffffffff)
  return (h & 0xffffff) / 0x1000000
end
S.hash = hash
function S.vnoise(seed, t)
  local i = floor(t)
  local f = t - i
  i = i % 1000003
  local a, b = hash(seed, i, 7), hash(seed, i + 1, 7)
  f = f * f * (3 - 2 * f)
  return a + (b - a) * f
end
local vnoise = S.vnoise

S.threads = { "SUMMIT", "LOVERS", "TRUCKERS", "BASE NINE", "THE OTHERS", "NUMBERS", "SECRETS",
  "THE BUREAU", "GARRISON", "VISITORS", "ORBIT", "THE DEEP", "DOCTOR", "SWITCHBOARD", "MACHINES", "RADIO NOBODY", "NIGHT TRAIN" }
-- these can be heard in any order: each episode stands on its own
S.loose = { NUMBERS = true, SECRETS = true, VISITORS = true, ["THE BUREAU"] = true }
local LOOSE, TOLD = {}, {}
local SEATS, HOLD = 7, 5      -- threads on the air at once; of these, the last ones listened to
S.scenes, S.by, S.next = {}, {}, {}
S.amount = .6
S.telling = 1                 -- stories told by: 1 voice, 2 morse, 3 both
function S.tell(v)
  if v == S.telling then return end
  S.telling = v
  -- what is waiting on the dial is told again, the new way
  for i = #S.all, 1, -1 do local o = S.all[i] if o.home then o.dead = true table.remove(S.all, i) end end
end
S.all, S.heard = {}, {}
S.F, S.T, S.still = 6000, 0, 0
S.best, S.level = nil, 0
local ears, path = {}, ""
function S.listen(f) ears[#ears + 1] = f end
local function emit(k, a, b) for i = 1, #ears do ears[i](k, a, b) end end
S.emit = emit

local done, recent = {}, {}
local function follow(t)      -- what was being listened to keeps its place
  for i = #recent, 1, -1 do if recent[i] == t then table.remove(recent, i) end end
  table.insert(recent, 1, t)
end
local function advance(t)
  local n = S.next[t] or 1
  while S.by[t][n] and done[S.by[t][n].id] do n = n + 1 end
  S.next[t] = n
end
function S.forget(d)
  done, recent = d, {}
  for _, t in ipairs(S.threads) do S.next[t] = 1 end
end
function S.init(scenes, p, was, last)
  S.scenes, path, done = scenes, p, was
  local function there(f) local h = io.open(path .. f, "r") if h then h:close() return true end end
  S.voices, S.babel = there("lib/voci/" .. scenes[1].id .. ".wav"), there("lib/babel/index.json")
  for _, t in ipairs(S.threads) do S.by[t] = {} end
  for _, s in ipairs(scenes) do S.by[s.story][s.ep] = s S.by[s.id] = s end
  for _, t in ipairs(S.threads) do S.next[t] = 1 advance(t)
    local L = S.loose[t] and LOOSE or TOLD
    if #S.by[t] > 0 then L[#L + 1] = t end
  end
  for _, t in ipairs(last or {}) do if S.by[t] and recent[1] ~= t then follow(t) end end
end
function S.count(t) return #S.by[t] end

-- morse that says something ---------------------------------------------------------
local CODE = { A = ".-", B = "-...", C = "-.-.", D = "-..", E = ".", F = "..-.", G = "--.", H = "....", I = "..", J = ".---", K = "-.-", L = ".-..", M = "--", N = "-.", O = "---", P = ".--.", Q = "--.-", R = ".-.", S = "...", T = "-", U = "..-", V = "...-", W = ".--", X = "-..-", Y = "-.--", Z = "--..",
  ["1"] = ".----", ["2"] = "..---", ["3"] = "...--", ["4"] = "....-", ["5"] = ".....", ["6"] = "-....", ["7"] = "--...", ["8"] = "---..", ["9"] = "----.", ["0"] = "-----" }
local WIRES = { "CQ CQ WHO ARE YOU", "DO NOT OPEN THE DOOR TO THE SEA", "THE PARCEL ARRIVED IT WAS NOT A PARCEL", "THIS IS THE LIGHTHOUSE THE LIGHT IS NOT MINE", "BLACK FALCON CALLING HOME", "I LOVE YOU STOP NO SIGNATURE STOP", "WE ARE SEVEN WE ARE SEVEN", "MERIDIAN 12 CANCELLED",
  "BURN AFTER LISTENING", "THE WHALE HAS ANSWERED", "KEEP THE TRUMPET AWAY FROM THE ICE", "MARTA WAIT MARTA", "THE THREE OCLOCK TRAIN NO LONGER STOPS", "WHOEVER LISTENS IS ALREADY INSIDE", "WITHDRAW THE MEN LEAVE THE COATS", "HOW MANY ARE YOU", "TELL THE SUMMIT WE KNOW", "SNOW ON SNOW", "I AM STILL AWAKE",
  "THE CLOCK IS LYING", "SEND MORE DARK", "LIGHT SEEN UNDER THE ICE DO NOT REPLY", "WE KEPT YOUR CHAIR", "AGENT ALDER THE FRUIT IS RIPE", "SEA SOLD DETAILS FOLLOW", "BRING THE SALAMI", "ALL THE BELLS AT ONCE",
  "IT LEARNED THE WORD HOME", "CAPSULE THREE STILL CIRCLING", "PLEASE STOP COUNTING", "THE BRIDGE HAS LEFT", "NOTHING TO REPORT STOP NOTHING AT ALL STOP", "WHO TOOK THE TUESDAY", "ONE MORE STEP IN THE HOUSE",
  "RAIN EXPECTED IN THE CITY THAT DOES NOT EXIST", "THEY WAVED", "MEDUSA CALLING MEDUSA", "PLATFORM FOUR DOES NOT EXIST", "THE LAMP ASKS ABOUT YOU", "DO NOT LOOK DOWN BETWEEN THREE AND FOUR", "THE TABLE IS LAID FOR SEVEN",
  "YOUR LETTER ARRIVED BEFORE YOU WROTE IT", "THE PIANO ANSWERED", "TWO MOONS ONE IS OURS", "CHECKMATE PUT THE COFFEE ON", "THE SOUP NEEDS SALT", "KEEP THE LIGHT ON IT HELPS US SLEEP", "THERE ARE FEWER OF YOU THAN YOU THINK",
  "CQ CQ CQ DE NOBODY", "LEAVE THE WINDOW OPEN FOR THE RADIO", "GOOD NIGHT GRANITE", "THE COWS ARE LOOKING NORTH" }
local WHO = { "THE AUNT", "THE CAPTAIN", "THE CAT", "MY BROTHER", "THE KEEPER", "THE MINISTER", "THE CHILD", "THE STRANGER", "NUMBER NINE", "THE DOCTOR", "YOUR WIFE", "THE PIANIST",
  "AGENT ROWAN", "THE INTERPRETER", "THE BARBER", "THE BAKER", "MEDUSA", "CAPSULE THREE", "THE STATIONMASTER", "THE PARROT", "THE DOCTOR ON WATCH", "THE ONE IN THE WELL", "YOUR DOUBLE", "THE LAST TRAM" }
local DOES = { "IS WAITING", "KNOWS", "NO LONGER SLEEPS", "HAS NO SHADOW", "COMES AT THREE", "IS NOT HOME", "SPEAKS WITH THE SEA", "REMEMBERS", "HAS CHANGED NAME", "SENDS REGARDS", "MUST NOT BE FOUND", "HAS CROSSED THE ICE",
  "IS ALREADY ON BOARD", "WAS NEVER BORN", "CALLS FROM THE BRIDGE", "HAS KEPT THE KEY", "ASKS WHAT YEAR IT IS", "DREAMS IN MORSE", "IS BEHIND THE CURTAIN", "WILL NOT BE ON THE TRAIN", "COUNTS BACKWARDS", "HAS LEARNED YOUR VOICE", "IS NOT WHO ANSWERED", "SLEEPS WITH THE RADIO ON" }
-- the opening keys its own name, on the dial, where we are
function S.put_call(f, text, dit, wait)
  local o = { f0 = f, f = f, kind = 3, hz = 620, name = "MORSE", text = text, w = 30, logged = true, attack = .001, base = 1, p1 = .2, p2 = .3, p3 = .2 }
  local ev, len = S.morse(text, dit)
  for i = 1, #ev do ev[i] = { ev[i][1] + wait, ev[i][2], ev[i][3], ev[i][4] } end
  o.prog, o.len, o.life = ev, len + wait + 30, len + wait + .6
  return S.new(o)
end
local function wire()
  local r = rnd()
  if r < .3 then return WIRES[1 + floor(rnd() * #WIRES)] end
  if r < .75 then return (rnd() < .4 and "STOP " or "") .. WHO[1 + floor(rnd() * #WHO)] .. " " .. DOES[1 + floor(rnd() * #DOES)] .. (rnd() < .4 and " STOP" or "") end
  local s = ""
  for g = 1, 3 + floor(rnd() * 4) do for i = 1, 5 do s = s .. (rnd() < .5 and string.char(65 + floor(rnd() * 26)) or tostring(floor(rnd() * 10))) end s = s .. " " end
  return s:sub(1, -2)
end
local function morse(text, dit)
  local ev, t = {}, 0
  for i = 1, #text do
    local c = text:sub(i, i)
    local m = CODE[c]
    if m then
      for k = 1, #m do
        local l = m:sub(k, k) == "." and 1 or 3
        ev[#ev + 1] = { t, "k", dit * l, i }
        t = t + dit * (l + 1)
      end
      t = t + dit * 2
    else t = t + dit * 4 end
  end
  return ev, t
end

S.morse = morse

-- the other voices of the dial: name, engine kind, pitch range, character
local CODES = {
  { "TELETYPE", 11, 700, 1200 }, { "THE HAMMER", 9, 260, 700 }, { "THE HORN", 12, 180, 360 }, { "COMPUTING ENGINE", 13, 260, 560 }, { "TWO TONES", 10, 380, 700 },
  { "UNKNOWN SIGNAL", 4, 320, 800 }, { "METAL", 5, 140, 460 }, { "SOMETHING TURNING", 16, 70, 220 }, { "SEA FLOOR", 15, 60, 260 }, { "MAGNETIC DAWN", 1, 420, 900 }, { "NEW YEAR'S DANCE", 14, 240, 430 }, { "FAR CHOIR", 8, 150, 300 }, { "MADNESS", 6, 160, 480 },
}
local OTHERS = { { "UNKNOWN TONGUE", 18, 260, 620 }, { "SOMEONE COUNTING", 19, 300, 700 } }
S.KFRAG = 17

local vid = 0
local function new(o)
  vid = vid + 1
  o.id, o.key = vid, o.key or floor(rnd() * 1e8)
  o.t0, o.lvl, o.puls, o.amp, o.held = o.t0 or S.T, 0, 1, 0, 0
  o.w = o.w or 2.4
  o.base = o.base or (.55 + rnd() * .45)
  o.p1, o.p2, o.p3 = o.p1 or hash(o.key, 5), o.p2 or hash(o.key, 6), o.p3 or hash(o.key, 7)
  o.pan = (hash(o.key, 8) - .5) * 1.2
  o.life = o.life or 60
  o.attack = o.attack or .06
  S.all[#S.all + 1] = o
  return o
end
S.new = new

local function near(a, b)
  local d = (a + rnd() * (b - a)) * (rnd() < .5 and -1 or 1)
  return clamp(S.F + d, 1800, 29600)
end
S.near = near

function S.put_scene(sc, f, life)
  local o = { scene = sc, f0 = f or sc.f, f = f or sc.f, dur = sc.dur, gap = 5 + rnd() * 6, life = life or (sc.dur + 9) * 3, name = sc.title, story = sc.story, pan = 0, w = 2.6, base = .95, kind = -1 }
  if not sc.file and (not S.voices or S.telling == 2 or S.telling == 3 and rnd() < .4) then
    local L = {}
    for i = 1, #sc.lines do L[i] = sc.lines[i][4] end
    o.kind, o.hz, o.text, o.lines = 3, 460 + rnd() * 400, table.concat(L, " = "):gsub("[^%w =]", ""), L
    o.prog, o.dur = S.morse(o.text, .042)
    o.len = o.dur + o.gap
    o.life = life and life >= 1e6 and life or o.len * 2
  end
  return new(o)
end
function S.put_code(f, o)
  local c = CODES[1 + floor(rnd() * #CODES)]
  return new{ f0 = f, f = f, kind = c[2], hz = c[3] * (c[4] / c[3]) ^ rnd(), name = c[1], life = 25 + rnd() * 70, w = 2 + rnd() * 3, glide = rnd() < .3 and (rnd() - .5) * .12 or 0, attack = o }
end
function S.put_other(f)
  local c = OTHERS[1 + floor(rnd() * #OTHERS)]
  return new{ f0 = f, f = f, kind = c[2], hz = c[3] * (c[4] / c[3]) ^ rnd(), name = c[1], story = "THE OTHERS", life = 20 + rnd() * 40, w = 3, glide = (rnd() - .5) * .2, attack = .2, other = true }
end
function S.put_morse(f)
  local text = wire()
  local o = new{ f0 = f, f = f, kind = 3, hz = 480 + rnd() * 560, name = "MORSE", text = text, w = 1.5, life = 70 }
  o.prog, o.len = morse(text, .048 + rnd() * .05)
  o.len = o.len + 2.5
  o.life = o.len * 2.2
  return o
end
-- a numbers station of the old school, spoken by the machine itself
local PENTA = { 0, 3, 5, 7, 10, 12, 15 }
function S.put_numbers(f)
  local o = new{ f0 = f, f = f, kind = 2, hz = 320 + rnd() * 300, name = "FIGURES", life = 80, w = 2.4 }
  local ev, t = {}, 0
  local nd = .24 + rnd() * .25
  local m = {}
  for i = 1, 4 + floor(rnd() * 4) do m[i] = PENTA[1 + floor(rnd() * #PENTA)] end
  for r = 1, 2 do for i = 1, #m do ev[#ev + 1] = { t, "n", o.hz * 2 ^ (m[i] / 12), nd, 0 } t = t + nd * (i == #m and 2.4 or 1) end end
  t = t + .9
  o.vrate = .85 + rnd() * .3
  for g = 1, 5 do
    local s = ""
    for i = 1, 5 do local d = floor(rnd() * 10) s = s .. d .. " " ev[#ev + 1] = { t, "w", d, .62, s } t = t + .68 / o.vrate end
    t = t + .9
  end
  o.prog, o.len = ev, t + 3
  o.tongue = floor(rnd() * 3)
  o.vpitch = rnd() < .5 and (92 + rnd() * 40) or (165 + rnd() * 55)
  o.breath, o.tract = rnd() ^ 2 * .4, o.vpitch > 150 and 1.1 or .97
  return o
end
-- a piece of what was really received, returning
function S.put_echo(f, e, o)
  o = o or {}
  local r = { -.5, .5, -1, .75, .25, -.25, 1 }
  return new{ f0 = f, f = f, kind = S.KFRAG, frag = e.frag, rate = o.rate or r[1 + floor(rnd() * #r)], name = "ECHO", of = e, life = o.life or (9 + rnd() * 14), w = 4, attack = .2, base = o.base or .7, p1 = o.p1, p2 = o.p2, p3 = o.p3 }
end

-- messages made now, for the first and only time (babel.py). eight places.
S.pool, S.want = {}, {}
for i = 0, 7 do S.want[i] = { state = 0 } end
function S.made(n, file, dur, title, where, text)
  local p = S.want[n]
  if not p then return end
  local w, story = where:match("^(.-)|(.*)$")
  local L = {}
  for a, b, who, t in text:gmatch("([%d.]+)|([%d.]+)|(%d+)|([^\n]*)") do L[#L + 1] = { tonumber(a), tonumber(b), tonumber(who), t } end
  p.state = 2
  p.scene = { live = n, file = file, dur = dur, title = title, story = story or "SECRETS", where = w or "", lines = L, f = 0 }
end
function S.stock(make)
  for n = 0, 7 do
    local p = S.want[n]
    if p.state == 0 or (p.state == 1 and S.T - p.t > 25) then
      p.state, p.t = 1, S.T
      make(n)
      return
    end
  end
end
local function fresh()
  for n = 0, 7 do if S.want[n].state == 2 then return S.want[n] end end
end
function S.put_live(f)
  local p = S.telling ~= 2 and fresh()
  if not p then return end
  p.state = 3
  local o = S.put_scene(p.scene, f, p.scene.dur * 2 + 8)
  o.gap, o.live = 4, p
  return o
end

-- who is on the air now: the threads listened to last, and others that take
-- turns, an hour each. never more than seven: more stories, not more crowd.
S.seat = {}
local stamp
local function seats()
  local h = floor(os.time() / 3600)
  local m = h .. (recent[1] or "") .. #recent
  for _, t in ipairs(S.threads) do m = m .. (S.next[t] or 0) .. "," end
  if m == stamp then return end
  stamp = m
  local seat, n = {}, 0
  for _, t in ipairs(recent) do if n < HOLD and not seat[t] and S.by[t][S.next[t]] then seat[t], n = true, n + 1 end end
  local rest = {}
  for _, t in ipairs(S.threads) do if not seat[t] and S.by[t][S.next[t]] then rest[#rest + 1] = t end end
  local free = min(SEATS - n, #rest)
  for k = 0, free - 1 do seat[rest[(h * max(1, free) + k) % #rest + 1]] = true end
  S.seat = seat
end
-- is the next episode of every thread on the air?
local seatt = 0
local function keep_threads()
  if S.T >= seatt or S.T < seatt - 5 then seatt = S.T + 1 seats() end
  for _, t in ipairs(S.threads) do
    local sc = S.seat[t] and S.by[t][S.next[t]]
    if sc then
      local on = false
      for i = 1, #S.all do if S.all[i].scene == sc and S.all[i].home then on = true break end end
      if not on then
        local o = S.put_scene(sc, sc.f, 1e6)
        o.home, o.gap, o.t0 = true, 7, S.T - rnd() * sc.dur
      end
    end
  end
end
function S.pending(t) return S.by[t][S.next[t]] end

-- where an object is in what it is saying
function S.pos(o)
  local L = o.dur + o.gap
  local x = (S.T - o.t0) % L
  return x < o.dur and x or nil, floor((S.T - o.t0) / L)
end
function S.line(o)
  if o.scene and not o.prog then
    local x = S.pos(o)
    if not x then return end
    local L = o.scene.lines
    for i = #L, 1, -1 do
      if x >= L[i][1] then
        if x < L[i][1] + L[i][2] + .5 then return L[i][4], clamp((x - L[i][1]) / L[i][2], 0, 1), L[i][3], i end
        return
      end
    end
  elseif o.text then
    local x = (S.T - o.t0) % o.len
    local c = 0
    for i = 1, #o.prog do if o.prog[i][1] <= x then c = o.prog[i][4] else break end end
    return o.text, c / #o.text, 1, 1
  elseif o.prog then
    local x = (S.T - o.t0) % o.len
    local s
    for i = 1, #o.prog do local e = o.prog[i] if e[1] <= x then s = e[2] == "w" and e[5] or "* * *" else break end end
    return s, 1, 1, 1
  end
end

function S.pulse(o)
  local T = S.T
  if o.scene and not o.prog then
    local x = S.pos(o)
    if not x then return 0 end
    local s, _, who = S.line(o)
    return s and (.35 + .65 * vnoise(o.key + (who or 0), T * 7)) or .25
  elseif o.prog then
    local x = (T - o.t0) % o.len
    local lo, hi = 1, #o.prog
    if x < o.prog[1][1] then return .05 end
    while lo < hi do local m = (lo + hi + 1) // 2 if o.prog[m][1] <= x then lo = m else hi = m - 1 end end
    local e = o.prog[lo]
    local d = e[2] == "k" and e[3] or e[4]
    return x - e[1] < d and 1 or (o.kind == 2 and .2 or .04)
  elseif o.kind == 9 then return (T * (5 + 9 * o.p1)) % 1 < .4 and 1 or .12
  elseif o.kind == 12 then local r = 3.4 - 1.7 * o.p1 return T % r < r * .42 and 1 or .06
  elseif o.kind == 16 then return .15 + .85 * exp(-((T * .31 * 7.1 ^ o.p1) % 1) * 5) end
  return .25 + .75 * vnoise(o.key, T * (o.kind == 18 and 8 or 3))
end

-- one of the many: any that was never heard, where the order does not matter
local function wandering()
  local L = (rnd() < .55 or #TOLD == 0) and LOOSE or TOLD
  if #L == 0 then return end
  local t = L[1 + floor(rnd() * #L)]
  if not S.loose[t] then return S.by[t][S.next[t]] end
  local c, n
  n = 0
  for _, sc in ipairs(S.by[t]) do if not done[sc.id] then n = n + 1 if rnd() < 1 / n then c = sc end end end
  return c
end
-- a place where a real station has just been found: whatever was hiding on it steps aside
function S.clear(f)
  for i = 1, #S.all do
    local o = S.all[i]
    if not o.home and o.w < 20 and abs(o.f - f) < 3 + o.w * 2 then o.f0 = o.f0 + (o.f0 < f and -1 or 1) * (11 + rnd() * 30) end
  end
end

-- a thread advances when an episode has really been listened to
local function heard(o)
  if o.scene and not o.logged then
    o.logged = true
    local t = o.scene.story
    if S.by[t] and S.by[t][S.next[t]] == o.scene then
      S.next[t] = S.next[t] + 1
    end
    if o.scene.id and S.by[t] then done[o.scene.id] = true follow(t) advance(t) seatt = 0 end
    emit("heard", o)
  elseif not o.logged then
    o.logged = true
    emit("heard", o)
  end
end

local spawn, lost = 6, 0
function S.step(dt, now)
  S.T = now
  S.still = S.still + dt
  if S.amount > .02 then keep_threads() end
  local A, H = S.all, S.heard
  for i = #H, 1, -1 do H[i] = nil end
  local tot, best = 0, nil
  for i = #A, 1, -1 do
    local o = A[i]
    local a = (now - o.t0) / o.life
    if a >= 1 and not o.home or (o.home and ((o.logged or not S.seat[o.story]) and o.amp < .01 or S.amount <= .02)) then
      o.dead = true
      if o.live then o.live.state = 0 end
      table.remove(A, i)
    else
      local e = o.home and 1 or smooth(a / o.attack) * smooth((1 - a) / .12)
      local fade = .72 + .28 * sin(now / (9 + 11 * o.p1) * TAU + o.p2 * 6) * sin(now / (3.7 + 3 * o.p2) * TAU)
      o.f = o.f0 + (o.glide or 0) * (now - o.t0) + sin(now / (30 + 60 * o.p1) * TAU) * .18
      local l = o.base * e * fade * (.35 + .65 * min(1, S.amount * 1.6))
      if o.scene and not S.pos(o) then l = l * .12 end
      o.lvl = o.lvl + (l - o.lvl) * min(1, dt * 6)
      local d = abs(o.f - S.F)
      if d < 300 then o.puls = S.pulse(o) end
      local x = d / o.w
      o.amp = o.lvl * exp(-x * x * .8)
      if o.amp > .015 then
        H[#H + 1] = o
        tot = tot + o.amp
        if not best or o.amp > best.amp then best = o end
        if o.amp > .34 and (not o.scene or S.pos(o)) then
          o.held = o.held + dt
          if o.held > (o.scene and min(9, o.scene.dur * .6) or 7) then heard(o) end
        end
      end
    end
  end
  table.sort(H, function(a, b) return a.amp > b.amp end)
  S.best = best
  S.level = S.level + (min(1, tot) - S.level) * min(1, dt * 5)

  -- the dial is inhabited
  spawn = spawn - dt * (.2 + S.amount * 1.5)
  if spawn <= 0 and S.amount > .02 then
    spawn = 5 + rnd() * 13
    local cnt = 0
    for i = 1, #A do if not A[i].home then cnt = cnt + 1 end end
    if cnt < 4 + 9 * S.amount then
      local here = rnd() < .03 + .1 * S.amount ^ 2 and S.still > 12 and S.level < .15
      local f = here and S.F + (rnd() - .5) * .8 or near(4, rnd() < .55 and 45 or 220)
      local r = rnd()
      local o
      if r < .5 then
        -- something said once, in some language
        o = S.put_live(f)
      elseif r < .58 then
        -- an episode wandering away from home
        local sc = wandering()
        if sc then o = S.put_scene(sc, f) end
      elseif r < .70 then o = S.put_morse(f)
      elseif r < .80 then o = S.put_code(f, here and .3 or nil)
      elseif r < .84 then o = S.put_numbers(f)
      elseif r < .93 then o = S.put_other(f)
      end
      if not o then
        local e = S.fragment and S.fragment()
        o = e and S.put_echo(f, e) or S.put_morse(f)
      end
      if here then o.attack = .2 emit("emerge", o) end
    end
  end
end

return S
