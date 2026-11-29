# DEAD AIR

Real shortwave from all over the world on monome norns. And something else hidden in it.

![opening](images/opening.gif)

Norns becomes a shortwave receiver with antennas on every continent. What you hear is really on the air: it arrives live from [KiwiSDR](http://kiwisdr.com) receivers, real radios left open by their owners. Then you can bend it, mix it with other places, corrupt it. Between the stations there are stories in episodes, telegrams in morse, machines, and things that answer. It is never the same twice: neither is the sky.

![screens](images/screens.png)

**Manual:** [MANUAL.pdf](MANUAL.pdf) (English), [MANUALE.pdf](MANUALE.pdf) (Italian).

## Install

Norns on wifi. In maiden:

    ;install https://github.com/unluogomoderatamentesicuro/dead_air

then **SYSTEM > RESTART** and **SELECT > DEAD AIR**. It needs only the Python 3 already on norns. The first station takes about fifteen seconds. Core SuperCollider objects only.

## Controls

E1 changes page.

| | E2 | E3 | K2 | K3 |
|---|---|---|---|---|
| **LISTEN** | tune | corruption | next station (hold: drift) | keep the last 6 seconds (hold: freeze) |
| **ATLAS** | choose, tunes by itself | in / out: continent > country > station | scan this place | keep |
| **LOG** | choose | scroll | tune back there | play |
| **K1 held** | fine tune | ghosts | the whole world, then elsewhere | madness (hold: EMERGENCY) |

K1+E1 mixes in other radios. Everything is also in the parameters, for MIDI.

- `HEARD AT` is where the antenna is, `FROM` where the station transmits. A name is bright only when that antenna really hears it.
- Opening a place in the ATLAS fences the search in it (`ONLY ITALY`). K1+K2 opens the fence, from any page.
- Kept sounds are WAV files in `dust/audio/dead_air`, usable by any script.

## Voices

67 recorded story episodes, and messages never sent before composed on the spot in 39 languages. The parameter *stories told by* chooses voice, morse or both.

All voices are made with [eSpeak NG](https://github.com/espeak-ng/espeak-ng) by `tools/voci_libere.py`. Hausa, Yoruba and Zulu have no voice of their own there and are read by the Swahili one.

## Manners

Only receivers whose owners allow external programs are used, never when full, at most three, one connection each, backing off after every failure. Please leave it that way. Rules on listening to, recording and republishing radio traffic differ by country.

## Thanks

KiwiSDR owners and project; schedules by EiBi (Eike Bierwirth), HFCC, Nagoya DX Circle (AOKI), ITU HFBC, shortwave.sbs; eSpeak NG; monome and the lines community.
