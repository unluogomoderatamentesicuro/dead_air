-- NET
-- the thread between this box and the receivers of the world (ether.py)
-- and the register of everything that is being broadcast (air.py)

local N = {}
local floor, min, max, abs, rnd = math.floor, math.min, math.max, math.abs, math.random
N.PORT = 57123
N.rx = {}
for i = 0, 2 do N.rx[i] = { state = 0, name = "", lat = 0, lon = 0, sm = -127, age = 0, f = 0 } end
N.sites = {}
N.rows, N.rown, N.ROWS = {}, 0, 64
N.hello, N.seen, N.rowt = false, -99, -99
N.F = 6000
N.id = { f = 0, name = "", lang = "", country = "", target = "", site = "", lat = 999, lon = 999, snr = 0, kind = -2, src = "", sure = 0 }
N.lists, N.air, N.scope = {}, { n = 0, on = 0, day = "" }, { "", "" }
N.trying = nil
N.net = true                  -- is there an internet
N.deaths = 0
N.stay = 0                    -- after how many stations the antenna moves
function N.setstay(n) N.stay = n if N.hello then N.send("/stay", n) end end
local code, data
local startt, patience = 0, 14
local to
local beat, linkt, alone = 9, 9, 0

-- how to listen at a frequency ---------------------------------------------------
local AM = { { 2300, 2495 }, { 3200, 3400 }, { 3900, 4000 }, { 4750, 5060 }, { 5800, 6325 }, { 7200, 7450 }, { 9250, 9995 }, { 11550, 12100 }, { 13560, 13870 },
  { 15030, 15830 }, { 17480, 17900 }, { 18900, 19020 }, { 21450, 21850 }, { 25670, 26100 }, { 26960, 27410 } }
local EXACT = { [2500] = 1, [3330] = 1, [5000] = 1, [7850] = 1, [10000] = 1, [14670] = 1, [15000] = 1, [20000] = 1 }
N.force = nil     -- a station knows how it wants to be heard
function N.mode(f)
  if N.force and abs(f - N.force[1]) < 1.6 then return N.force[2] end
  if EXACT[floor(f + .5)] then return "am" end
  for i = 1, #AM do if f >= AM[i][1] and f <= AM[i][2] then return "am" end end
  if (f >= 1800 and f < 2000) or (f >= 3500 and f < 3900) or (f >= 7000 and f < 7200) or (f >= 6860 and f < 6930) then return "lsb" end
  return "usb"
end
local BANDS = { { 2300, 2495, "120M" }, { 2495, 3200, "SEA" }, { 3200, 3400, "90M" }, { 3500, 3900, "80M HAMS" }, { 3900, 4000, "75M" }, { 4750, 5060, "60M" }, { 5450, 5730, "AIRCRAFT" }, { 5730, 6325, "49M" },
  { 6525, 6765, "AIRCRAFT" }, { 6860, 6930, "PIRATES" }, { 7000, 7200, "40M HAMS" }, { 7200, 7450, "41M" }, { 8195, 8815, "SEA" }, { 8815, 9040, "AIRCRAFT" }, { 9040, 9995, "31M" },
  { 11150, 11400, "MILITARY" }, { 11550, 12100, "25M" }, { 12230, 13200, "SEA" }, { 13560, 13870, "22M" }, { 14000, 14350, "20M HAMS" }, { 15030, 15830, "19M" }, { 17480, 17900, "16M" },
  { 18900, 19020, "15M" }, { 21000, 21450, "15M HAMS" }, { 21450, 21850, "13M" }, { 25670, 26100, "11M" }, { 26200, 27900, "CB TRUCKERS" }, { 28000, 29700, "10M HAMS" } }
function N.band(f)
  for i = 1, #BANDS do if f >= BANDS[i][1] and f <= BANDS[i][2] then return BANDS[i][3] end end
  return "NOWHERE"
end

-- the bridge -----------------------------------------------------------------------
local function send(path, ...) if osc and osc.send then osc.send(to, path, { ... }) end end
N.send = send

function N.start(codepath, datapath)
  code, data = codepath, datapath
  to = { "127.0.0.1", N.PORT }
  local log = data .. "ether.log"
  os.execute("mv '" .. log .. "' '" .. data .. "ether.old.log' 2>/dev/null")
  startt = 0
  os.execute("python3 '" .. code .. "lib/ether.py' " .. N.PORT .. " 10111 '" .. data .. "' '" .. code .. "lib/sites.txt' > '" .. log .. "' 2>&1 &")
  N.load(code .. "lib/sites.txt")
end
function N.stop() send("/quit") end
-- the bridge is not there any more: lift it up again, where we were
local function revive()
  N.deaths = N.deaths + 1
  print("dead air: the bridge was gone, starting it again (" .. N.deaths .. ")")
  local r = N.rx[0]
  if r.lat ~= 0 or r.lon ~= 0 then r.want = { r.lat, r.lon } end
  N.trying, N.hello = nil, false
  os.execute("pkill -9 -f '[e]ther.py " .. N.PORT .. "'")
  N.start(code, data)
  patience = min(90, patience * 1.6)
end

function N.load(path)
  local f = io.open(path, "r")
  if not f then return end
  local L = {}
  for l in f:lines() do
    local host, port, lat, lon, snr, name = l:match("^([^\t]+)\t(%d+)\t([^\t]+)\t([^\t]+)\t([^\t]+)\t(.+)$")
    if host then L[#L + 1] = { lat = tonumber(lat), lon = tonumber(lon), name = name:gsub("%s*,%s*", ", "), snr = tonumber(snr) or 0 } end
  end
  f:close()
  if #L > 0 then N.sites = L end
end

function N.go(i, lat, lon) N.rx[i].want = { lat, lon } N.rx[i].state = 1 send("/go", i, lat + .0, lon + .0) end
function N.off(i) N.rx[i].want, N.rx[i].state = nil, 0 send("/off", i) end
function N.tune(i, f, bw)
  local m = N.mode(f)
  bw = bw or .5
  local lo, hi
  if m == "am" then hi = floor(1800 + bw * 5400) lo = -hi
  elseif m == "usb" then lo, hi = floor(400 - bw * 250), floor(1500 + bw * 2600)
  else hi, lo = -floor(400 - bw * 250), -floor(1500 + bw * 2600) end
  local k = string.format("%.2f %s %d", f, m, hi)
  if N.rx[i].told ~= k then
    N.rx[i].told, N.rx[i].f = k, f
    send("/tune", i, f + .0, m, lo, hi)
  end
end
function N.next(way, f) send("/next", f + .0, way) end
function N.hunt(i, place) send("/hunt", i, place and 1 or 0) end
function N.list(a, b) send("/list", a or "", b or "") end
function N.setscope(a, b)
  a, b = a or "", b or ""
  -- a search begun in the old place must not go on in the new one
  if a ~= N.scope[1] or b ~= N.scope[2] then N.trying = nil end
  N.scope = { a, b }
  send("/scope", a, b)
end
function N.stophunt() N.trying = nil send("/stop") end
function N.make(n) send("/make", n, "") end

function N.event(path, a)
  if path == "/da/wf" then
    N.rown = (N.rown + 1) % N.ROWS
    N.rows[N.rown] = { f0 = a[1], span = a[2], s = a[3] }
    N.rowt = N.now()
    if N.paint then N.paint(N.rows[N.rown]) end
  elseif path == "/da/rx" then
    local r = N.rx[floor(a[1])]
    if r then
      local was = r.state
      r.state, r.name, r.lat, r.lon, r.sm, r.age = floor(a[2]), a[3], a[4], a[5], a[6], a[7]
      if r.state == 2 and was ~= 2 and N.onlive then N.onlive(floor(a[1]), r) end
    end
    N.seen = N.now()
  elseif path == "/da/hello" then
    N.hello, N.told, N.trying = true, nil, nil
    send("/stay", N.stay)
    linkt, N.seen = 9, N.now()
    for i = 1, 2 do local r = N.rx[i] r.told, r.want, r.state = nil, nil, 0 end
    local r = N.rx[0]
    r.told = nil
    if r.want then N.go(0, r.want[1], r.want[2]) end
  elseif path == "/da/id" then
    local d = N.id
    d.f, d.name, d.lang, d.country, d.target, d.site, d.lat, d.lon, d.snr, d.kind, d.src, d.sure = a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[8], a[9], floor(a[10]), a[11], floor(a[12] or 0)
  elseif path == "/da/set" then
    N.trying = nil
    N.force = a[2] ~= "" and { a[1], a[2] == "cw" and "usb" or a[2] } or nil
    if N.onset then N.onset(a[1]) end
  elseif path == "/da/try" then
    N.trying, N.tryt = { a[1], floor(a[2]) }, N.now()
    N.rx[0].name, N.rx[0].state = a[1], 1
  elseif path == "/da/found" then
    N.trying = nil
    if N.onfound then N.onfound(a[1], a[2]) end
  elseif path == "/da/wrap" then if N.onset then N.force = nil N.onset(a[1]) end
  elseif path == "/da/net" then N.net = a[1] > 0 if not N.net then N.trying = nil end
  elseif path == "/da/say" then if N.onsay then N.onsay(a[1], a[2]) end
  elseif path == "/da/census" then N.census = { name = a[1], n = floor(a[2]), t = N.now() } if N.oncensus then N.oncensus() end
  elseif path == "/da/air" then N.air = { n = floor(a[1]), on = floor(a[2]), day = a[3] }
  elseif path == "/da/wander" then
    local r = N.rx[floor(a[1])]
    if r then r.f, r.what, r.told = a[2], a[3], string.format("%.2f", a[2]) r.spot = a[2] end
  elseif path == "/da/lb" then N.lists[a[1]] = { n = floor(a[2]), t = N.now(), item = (N.lists[a[1]] or {}).item or {}, new = {} }
  elseif path == "/da/li" then
    local l = N.lists[a[1]]
    if l and l.new then l.new[floor(a[2])] = { key = a[3], name = a[4], sub = a[5], n = floor(a[6]), lat = a[7], lon = a[8], snr = a[9] } end
  elseif path == "/da/le" then
    local l = N.lists[a[1]]
    if l and l.new then
      local ok = true
      for i = 1, l.n do if not l.new[i] then ok = false break end end
      if ok then l.item, l.new, l.ready = l.new, nil, true else l.new, l.t = nil, -99 end
    end
  elseif path == "/da/made" then if N.onmade then N.onmade(floor(a[1]), a[2], a[3], a[4], a[5], a[6]) end
  elseif path == "/da/dir" then N.load(a[1])
  else return false end
  return true
end

function N.alive() return abs(N.now() - N.seen) < 4 end
function N.live() local n = 0 for i = 0, 2 do if N.rx[i].state == 2 then n = n + 1 end end return N.alive() and n or 0 end

function N.step(dt)
  beat, linkt, alone = beat + dt, linkt + dt, N.alive() and 0 or alone + dt
  startt = startt + dt
  if alone > 8 and startt > patience then revive() alone = 0 elseif alone == 0 and startt > 60 then patience = 14 end
  if beat > 2 then beat = 0 send("/alive") end
  if N.trying and N.now() - (N.tryt or 0) > 45 then N.trying = nil end
  if linkt > 5 then linkt = 0 engine.link(N.PORT) end
  -- when nobody answers the picture continues, made of nothing
  if N.rowt > N.now() + 2 then N.rowt = N.now() end
  if N.now() - N.rowt > .9 then
    N.rowt = N.rowt < 0 and N.now() or N.rowt + .2
    local t = {}
    for i = 1, 128 do local v = rnd() t[i] = string.char(65 + floor(v * v * v * 5)) end
    N.rown = (N.rown + 1) % N.ROWS
    N.rows[N.rown] = { f0 = N.F - 234.4, span = 468.75, s = table.concat(t), none = true }
    if N.paint then N.paint(N.rows[N.rown]) end
  end
end

return N
