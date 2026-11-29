-- MESS
-- what happens to a signal between there and here. at zero: nothing, the
-- radio is true. then the stations lean on each other, dissolve, stammer,
-- multiply, freeze, until there is only one thing left and it is nobody's.

local M = {}
local floor, abs, min, max, sin, cos, pi, rnd = math.floor, math.abs, math.min, math.max, math.sin, math.cos, math.pi, math.random
M.amount, M.blend, M.auto, M.depth = .15, 0, 0, .4
M.x = 0                       -- where the crossfade really is, 0..2
M.w = { 1, 0, 0 }
M.surge = 0                   -- a moment of madness
M.now = "CLEAN"
local S, N
local t, tick = 0, 0
local ev, evt, evd = nil, 0, 0
local hold = 0
local out = {}
function M.init(story, net) S, N = story, net end

local KIND = { "spec", "ring", "shift", "stut", "crush", "ice", "scram", "back", "rev", "feed" }
local WORD = { spec = "DISSOLVING", ring = "INTERMODULATION", shift = "SLIPPING", stut = "STAMMER", crush = "PACKETS LOST", ice = "ICE", scram = "SCRAMBLED", back = "DELAYED", rev = "BACKWARDS", feed = "PLANET ECHO" }
M.WORD = WORD

function M.event(k, d) ev, evt, evd = k or KIND[1 + floor(rnd() * #KIND)], 0, d or (1 + rnd() * 5) M.now = WORD[ev] end

function M.step(dt)
  t = t + dt
  tick = tick + 1
  local a = min(1, M.amount + M.surge)
  M.surge = max(0, M.surge - dt * .12)
  -- now and then one thing goes wrong on its own
  if ev then
    evt = evt + dt
    if evt > evd then ev = nil hold = 1 + rnd() * (14 - 11 * a) M.now = a < .06 and "CLEAN" or (a < .35 and "UNSTABLE" or (a < .7 and "CORRUPTED" or "ADRIFT")) end
  else
    hold = hold - dt
    if hold <= 0 and a > .04 then M.event() end
  end
  -- where we are between the receivers
  local x = M.blend * 2 + (S.vnoise(11, t * (.03 + M.auto * .09)) - .5) * 3.2 * M.auto + (S.vnoise(12, t * .9) - .5) * 1.4 * max(0, a - .5)
  x = max(0, min(2, x))
  M.x = M.x + (x - M.x) * min(1, dt * 2.5)
  local w1, w2, w3 = 0, 0, 0
  if M.x < 1 then w1, w2 = cos(M.x * pi / 2), sin(M.x * pi / 2) else w2, w3 = cos((M.x - 1) * pi / 2), sin((M.x - 1) * pi / 2) end
  -- a receiver that is not there gives its place to the others
  local L = { N.rx[0].state == 2, N.rx[1].state == 2, N.rx[2].state == 2 }
  local W = { w1, w2, w3 }
  for i = 1, 3 do
    if not L[i] then
      for q = 1, 3 do if L[q] then W[q] = min(1, W[q] + W[i]) break end end
      W[i] = 0
    end
  end
  -- the others are never completely silent when things are messy
  for i = 1, 3 do if L[i] then W[i] = min(1, max(W[i], a * .55 * S.vnoise(20 + i, t * .35))) end M.w[i] = M.w[i] + (W[i] - M.w[i]) * min(1, dt * 4) end

  if tick % 4 ~= 0 then return end
  local function slow(seed, sp, th) local v = S.vnoise(seed, t * sp) return max(0, v - th) / (1 - th) end
  local e = ev and sin(min(1, evt / min(1, evd * .3)) * pi / 2) * (evt > evd - .4 and max(0, (evd - evt) / .4) or 1) * (.35 + .65 * a) or 0
  local function is(k) return ev == k and e or 0 end
  local deep = max(0, a - .45) / .55
  local spec = max(is("spec"), is("ice"), is("scram"), a > .3 and slow(31, .11, .45) * a or 0, deep * .5)
  local wipe = .5 + .5 * sin(t * (.13 + a * .5)) * (.4 + .6 * a)
  out[1] = min(1, spec)
  out[2] = wipe
  out[3] = min(1, is("spec") * .5 + deep * slow(32, .2, .4))
  out[4] = min(1, is("scram") * .9 + deep * .35 * slow(33, .3, .5))
  out[5] = min(1, is("ice") + deep * .25 * slow(34, .2, .6))
  out[6] = min(1, is("ring") + a * a * .6 * slow(35, .15, .4))
  out[7] = (is("shift") * 320 * sin(t * .7) + a * a * 160 * (S.vnoise(36, t * .2) - .5) + a * 14 * (S.vnoise(37, t) - .5))
  out[8] = min(1, is("crush") * .8 + deep * .4 * slow(38, .25, .5))
  out[9] = min(1, is("crush") * .7 + a * .25 * slow(39, .4, .5))
  out[10] = min(.9, is("feed") * .9 + a * .4 * slow(40, .1, .4) + deep * .2)
  engine.blend(M.w[1], M.w[2], M.w[3])
  engine.mess(out[1], out[2], out[3], out[4], out[5], out[6], out[7], out[8], out[9], out[10])
  local i = floor(tick / 4) % 3
  engine.head(i, min(1, is("stut") * .8 + is("rev") * .7 + deep * .22), min(1, is("rev") + a * .15), min(1, is("back") + deep * .4 * slow(41, .1, .4)), .03 + a * .5)
  M.level = e
end

return M
