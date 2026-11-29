// DEAD AIR 2 - sound engine
//
// real    da_ring x3  ring buffers that ether.py keeps filling with what three
//                     receivers, somewhere in the world, are hearing now
//         da_mix      the three become one: crossfades, spectral wipes,
//                     intermodulation, and every way of going wrong
// unreal  four slots: source (or file) -> private bus -> da_chan -> receiver
//         da_s_*  codes, machines, others     da_s_file  an interception
// band    da_bed, da_x_*, da_burst, da_sweep, da_packet, da_bloom, da_emerg
// out     da_rx       overload -> passband -> AGC -> tape -> ionosphere
//         da_freeze   grains from the tape
//
// only core UGens are used: no sc3-plugins needed.

Engine_DeadAir : CroneEngine {

	classvar <numSlots = 4, <numRings = 3, <ringSize = 65536, <numFrags = 32, <fragDur = 6, <numIx = 6;

	var grpSrc, grpChan, grpIx, grpFx;
	var busSlot, busRx, busIx, busIm, busSp, busPos;
	var kiwi, busKiwi, busStat, rings, mixer, files;
	var ring, frags, srcs, chans, chAmp, chRun, ix, ixAmp, ixRun, bed, rx, frz, words;

	*new { arg context, doneCallback;
		^super.new(context, doneCallback);
	}

	// ---------------------------------------------------------------------
	// phonemes: f1 f2 f3 voice noise noiseFreq
	*phonemes {
		^(
			i: [280, 2250, 2900, 1, 0, 2000], I: [400, 1950, 2550, 1, 0, 2000],
			e: [460, 1950, 2500, 1, 0, 2000], E: [560, 1770, 2490, 1, 0, 2000],
			a: [760, 1250, 2500, 1, 0, 2000], V: [640, 1190, 2390, 1, 0, 2000],
			A: [590, 900, 2540, 1, 0, 2000], o: [470, 830, 2450, 1, 0, 2000],
			u: [310, 800, 2250, 0.95, 0, 2000], x: [500, 1500, 2500, 0.8, 0, 2000],
			r: [420, 1250, 1650, 0.8, 0, 2000], l: [380, 1050, 2600, 0.75, 0, 2000],
			w: [300, 650, 2200, 0.8, 0, 2000], y: [270, 2250, 3000, 0.8, 0, 2000],
			n: [280, 1500, 2300, 0.45, 0, 2000], m: [260, 1000, 2200, 0.42, 0, 2000],
			s: [320, 1700, 2600, 0, 0.8, 3600], z: [300, 1700, 2600, 0.45, 0.45, 3500],
			f: [320, 1200, 2300, 0, 0.4, 2500], v: [300, 1200, 2300, 0.5, 0.18, 2300],
			h: [520, 1500, 2500, 0, 0.35, 1400], c: [320, 1700, 2600, 0, 0.95, 2700],
			t: [350, 1800, 2700, 0, 1.0, 3300], k: [350, 1600, 2300, 0, 0.9, 1900],
			d: [320, 1700, 2600, 0.5, 0.4, 2900], b: [320, 900, 2300, 0.5, 0.15, 1000],
			q: [320, 1300, 2400, 0, 0, 2000]
		);
	}

	// three tongues: two known, one that belongs to nobody. q is a closure.
	*lexicon {
		^[
			[ "z7 I10 r7 o20", "w7 V16 n14", "t4 u25", "f7 r6 i22", "f8 o18 r11", "f8 a14 I9 v8",
				"s10 I10 q5 k3 s11", "s9 E11 v5 x6 n10", "e15 I7 q5 t4", "n8 a15 I8 n11" ],
			[ "z8 E14 r5 o18", "u15 n8 o19", "d4 u11 e18", "t4 r6 e24", "k4 w5 a12 q7 t3 r5 o15",
				"c7 i13 n8 k4 w5 e16", "s10 E15 i13", "s9 E12 q8 t3 e16", "o14 q9 t3 o19", "n8 o15 v7 e17" ],
			[ "k4 a18 l8 u14", "v7 e16 h9", "o13 r6 u20", "s9 i14 l7 x12", "m9 a24", "t4 a13 n9 o15",
				"e12 l6 i19", "z9 u24", "n8 o12 r6 A18", "h8 a15 i15" ]
		];
	}

	*parseWord { arg str;
		var p = Engine_DeadAir.phonemes;
		var toks = str.split($ );
		var n = 8;
		var seq = toks.collect({ arg t; [p[t[0].asSymbol], t.copyToEnd(1).asInteger * 0.01] });
		var ph = Array.fill(n, { arg i; if (i < seq.size) { seq[i][0] } { [400, 1400, 2400, 0, 0, 2000] } });
		var t = Array.fill(n, { arg i; if (i < seq.size) { seq[i][1] } { 0.002 } });
		^(
			t: t, dur: t.sum,
			f1: [ph[0][0]] ++ ph.collect(_[0]), f2: [ph[0][1]] ++ ph.collect(_[1]), f3: [ph[0][2]] ++ ph.collect(_[2]),
			vo: [0] ++ ph.collect(_[3]), no: [0] ++ ph.collect(_[4]), nf: [ph[0][5]] ++ ph.collect(_[5])
		);
	}

	// ---------------------------------------------------------------------
	*source { arg name, func;
		^SynthDef(name, {
			arg out = 0, gate = 1, hz = 400, p1 = 0.5, p2 = 0.5, p3 = 0.5;
			var e = EnvGen.kr(Env.asr(0.3, 1, 0.6), gate, doneAction: 2);
			Out.ar(out, LeakDC.ar(SynthDef.wrap(func, nil, [hz, p1, p2, p3])) * e);
		});
	}

	*defs {
		var s = { arg name, func; Engine_DeadAir.source(name, func) };
		^[
			// ---- 1 ATMOSPHERIC --------------------------------------------
			// auroral hiss: two curtains of noise drifting past each other
			s.(\da_s_hiss, { arg hz, p1, p2, p3;
				var n = PinkNoise.ar, f1, f2, a;
				f1 = LFNoise2.kr(0.07 + (p1 * 0.2)).exprange(240, 1700);
				f2 = LFNoise2.kr(0.05 + (p2 * 0.15)).exprange(700, 3200);
				a = LFNoise2.kr([0.13, 0.17]).range(0.1, 1);
				(BPF.ar(n, f1, 0.35, 6 * a[0]) + BPF.ar(n, f2, 0.12 + (p3 * 0.2), 5 * a[1])
					+ (Resonz.ar(n, hz * [1, 1.5, 2.25], 0.006) * [9, 7, 5] * LFNoise2.kr([0.11, 0.07, 0.09]).max(0)).sum) * 0.55;
			}),
			// dawn chorus: rising chirps and slow falling whistlers
			s.(\da_s_chorus, { arg hz, p1, p2, p3;
				var t, f, e, w, we, sig;
				t = Dust.kr([1.6, 2.3, 0.9] * (0.6 + (p1 * 1.6)));
				f = TExpRand.kr(hz * 0.9, hz * 2.4, t) * (1 + (EnvGen.kr(Env([0, 0, 1], [0.001, 0.22], 2), t) * TRand.kr(0.3, 1.1, t)));
				e = EnvGen.kr(Env([0, 1, 0], [0.05, 0.19], [2, -3]), t);
				sig = (SinOsc.ar(f, 0, e) * [0.5, 0.35, 0.4]).sum;
				w = Dust.kr(0.09 + (p2 * 0.1));
				we = EnvGen.kr(Env([0, 0, 1, 0], [0.001, 0.15, 1.6], [0, 1, -3]), w);
				sig = sig + (SinOsc.ar(EnvGen.kr(Env([3400, 3400, 260], [0.001, 1.7], -4.5), w)) * we * 0.5);
				sig = sig + (BPF.ar(WhiteNoise.ar, LFNoise2.kr(0.1).exprange(300, 1500), 0.4) * 0.32);
				sig + (HPF.ar(Dust2.ar(14 * p3), 800) * 0.4);
			}),

			// ---- 2 NUMBERS ------------------------------------------------
			// the open carrier a voice speaks over
			s.(\da_s_carrier, { arg hz, p1, p2, p3;
				var hum = (SinOsc.ar([100, 200, 300] * (1 + (p3 * 0.02)), 0, [0.05, 0.028, 0.02] * (0.3 + p1))).sum;
				(hum + (BPF.ar(PinkNoise.ar, 900, 1.2) * 0.12 * (0.3 + p2)) + SinOsc.ar(hz, 0, 0.008)) * LFNoise2.kr(0.7).range(0.6, 1);
			}),
			SynthDef(\da_say, {
				arg out = 0, f0 = 110, rate = 1, amp = 0.4, breath = 0.1, fall = 0.1, len = 1, tract = 1;
				var t, f1, f2, f3, vo, no, nf, g, n, sig, pitch, go;
				t = \t.kr(0.05 ! 8) / rate;
				#f1, f2, f3, vo, no, nf = [\f1.kr(400 ! 9), \f2.kr(1400 ! 9), \f3.kr(2400 ! 9), \vo.kr(0 ! 9), \no.kr(0 ! 9), \nf.kr(2000 ! 9)].collect({ arg a;
					EnvGen.kr(Env(a, t, \step));
				});
				go = Line.kr(0, 1, (len / rate) + 0.12, doneAction: 2);
				pitch = f0 * (1 + (0.1 * (1 - go))) * (1 - (go * fall)) * (1 + LFNoise2.kr(9, 0.012));
				g = LPF.ar(Saw.ar(pitch) + (Impulse.ar(pitch) * 1.2), 2100);
				n = WhiteNoise.ar;
				sig = g + (n * breath);
				sig = BPF.ar(sig, (Lag2.kr([f1, f2, f3], 0.032) * tract), [0.17, 0.09, 0.075], [1.0, 0.75, 0.42]).sum * Lag.kr(vo, 0.014) * 4.2;
				sig = sig + (BPF.ar(n, Lag.kr(nf, 0.01), 0.45) * Lag.kr(no, 0.008) * 0.55);
				Out.ar(out, sig * amp * EnvGen.kr(Env([1, 1, 0], [len / rate, 0.05])));
			}),
			SynthDef(\da_chime, {
				arg out = 0, hz = 600, amp = 0.3, dec = 0.8, kind = 0;
				var e = EnvGen.ar(Env.perc(0.002, dec, 1, -5), doneAction: 2), sig;
				sig = SinOsc.ar(hz * [1, 2.76, 5.4], 0, [1, 0.32 * e, 0.16 * e]).sum;
				sig = sig + (VarSaw.ar(hz * (1 + LFNoise2.kr(5, 0.004)), 0, 0.4) * kind * 0.7);
				Out.ar(out, sig * e * amp);
			}),

			// ---- 3 TELEGRAPH ----------------------------------------------
			SynthDef(\da_s_key, {
				arg out = 0, gate = 1, hz = 700, p1 = 0.2, p2 = 0.3, p3 = 0.3, key = 0;
				var e = EnvGen.kr(Env.asr(0.1, 1, 0.3), gate, doneAction: 2), k, f, sig;
				k = Lag.kr(key, 0.005 + (p2 * 0.012));
				f = hz * (1 - ((1 - Lag.kr(key, 0.04)) * p2 * 0.035)) * (1 + LFNoise2.kr(0.4, 0.003 * p3));
				sig = SinOsc.ar(f) + (Pulse.ar(f, 0.5, 0.45 * p1)) + (SinOsc.ar(f * 2.01, 0, 0.2 * p1));
				sig = sig * k * (1 - (p3 * 0.3 * LFPulse.kr(97, 0, 0.5)));
				sig = sig + (HPF.ar(Trig1.ar(K2A.ar(HPZ1.kr(key).abs) - 0.1, 0.001), 400) * 0.25);
				Out.ar(out, sig * e * 0.34);
			}),

			// ---- 4 UNKNOWN ------------------------------------------------
			// bursts whose modulation is redrawn every time
			s.(\da_s_unk1, { arg hz, p1, p2, p3;
				var t, r, car, idx, e, sig;
				t = TDuty.kr(Dseq([Dwhite(0.05, 0.16, 5), Dwhite(0.3, 1.5, 1)], inf) * (1.3 - (p1 * 0.6)));
				r = TRand.kr(0.2, 3.7, t);
				idx = TExpRand.kr(0.3, 9, t);
				e = Decay2.kr(t * TRand.kr(0.2, 1, t), 0.004, TRand.kr(0.05, 0.4, t));
				car = Lag.kr(TExpRand.kr(hz * 0.4, hz * 3, t), 0.02 + (p2 * 0.1));
				sig = SinOsc.ar(car + (SinOsc.ar(car * r) * car * idx * e));
				(sig * e * 0.5) + (SinOsc.ar(hz * 1.007 + LFNoise2.kr(0.6, 30 * p3), 0, 0.05));
			}),
			// metal under tension: ring products that never settle
			s.(\da_s_unk2, { arg hz, p1, p2, p3;
				var a, b, c, sw;
				sw = LFNoise2.kr(0.12 + (p1 * 0.3)).range(0.5, 2);
				a = SinOsc.ar(hz * [1, 1.4142 * sw]);
				b = SinOsc.ar(hz * [2.236, 0.618] * LFNoise1.kr(0.31).range(0.96, 1.05));
				c = SinOsc.ar(hz * 3.303 * (1 + SinOsc.kr(0.17, 0, 0.14 * p2)), b[1] * (1 + (p3 * 3)));
				((a[0] * b[0]) + (a[1] * c) + (b[1] * c * 0.6)) * LFNoise2.kr(0.6).range(0.05, 1).squared
					* (1 - (LFPulse.kr(LFNoise0.kr(0.4).exprange(3, 19), 0, 0.5) * p3 * 0.7)) * 0.34;
			}),
			// a system close to losing its mind
			s.(\da_s_unk3, { arg hz, p1, p2, p3;
				var j, f, fb, sig;
				j = LFNoise0.kr(LFNoise0.kr(0.5).exprange(0.4, 11));
				f = hz * (2 ** ((j * 1.2).round(0.25)));
				fb = LFNoise2.kr(0.4).range(0, 1.5 + (p1 * 1.2));
				sig = SinOscFB.ar(Lag.kr(f, 0.005 + (p2 * 0.25)), fb);
				sig = sig * Lag.kr(LFNoise0.kr(6 * (0.3 + p3)) > -0.1, 0.004);
				(sig * 0.28) + (Ringz.ar(Dust2.ar(7), f * 1.5, 0.12) * 0.06);
			}),

			// ---- 5 DISTANT VOICES ------------------------------------------
			s.(\da_s_voice, { arg hz, p1, p2, p3;
				var trig, vi, f1, f2, f3, phrase, pt, syl, f0, exc, sig, cons, breath, cut;
				trig = TDuty.kr(Dwhite(0.09, 0.27) * (1.5 - (p1 * 0.8)));
				vi = TIRand.kr(0, 7, trig);
				f1 = Select.kr(vi, [290, 400, 550, 740, 590, 480, 320, 500]);
				f2 = Select.kr(vi, [2200, 1950, 1750, 1250, 900, 830, 820, 1450]);
				f3 = Select.kr(vi, [2900, 2550, 2490, 2500, 2540, 2450, 2250, 2400]);
				pt = TDuty.kr(Dseq([Dwhite(0.9, 3.6, 1), Dwhite(0.35, 1.9, 1)], inf));
				phrase = ToggleFF.kr(pt);
				syl = Decay2.kr(trig * TRand.kr(0.35, 1, trig), 0.025, 0.17);
				f0 = hz * (1 + LFNoise2.kr(2.1, 0.13)) * (1 + (EnvGen.kr(Env([0.16, 0.16, -0.1], [0.001, 2.6]), pt)));
				breath = p2 * 0.8;
				exc = (LPF.ar(Saw.ar(f0) + (Impulse.ar(f0)), 1900) * (1 - breath)) + (WhiteNoise.ar * (0.05 + (breath * 0.5)));
				sig = BPF.ar(exc, Lag2.kr([f1, f2, f3], 0.05) * (0.92 + (p3 * 0.2)), [0.15, 0.09, 0.08], [1, 0.7, 0.4]).sum * syl * 5;
				cons = Decay2.kr(trig * (TRand.kr(0, 1, trig) > 0.45), 0.004, 0.05);
				sig = sig + (BPF.ar(WhiteNoise.ar, TExpRand.kr(1500, 3400, trig), 0.5) * cons * 0.5);
				// words go missing
				cut = Lag.kr(LFNoise0.kr(2.6) > (p3 * 0.9 - 1), 0.015);
				sig * Lag.kr(phrase, 0.05) * cut * 1.25;
			}),
			// a choir that may be one voice arriving by many paths
			s.(\da_s_choir, { arg hz, p1, p2, p3;
				var f, exc, v, sig;
				f = hz * [0.5, 1, 1.189, 1.498] * (1 + LFNoise2.kr([0.31, 0.27, 0.35, 0.22], 0.008 + (p1 * 0.02)));
				exc = (LPF.ar(Saw.ar(f), 1500) * LFNoise2.kr([0.21, 0.33, 0.17, 0.26]).range(0.05, 1)).sum + (PinkNoise.ar * 0.25 * p2);
				v = LFNoise2.kr(0.16).range(0, 1);
				sig = BPF.ar(exc, [v.linlin(0, 1, 320, 720), v.linlin(0, 1, 800, 1250), 2450], [0.2, 0.13, 0.1], [1, 0.8, 0.35]).sum;
				sig * LFNoise2.kr(0.35).range(0.25, 1) * 1.35;
			}),

			// ---- 6 MILITARY / INDUSTRIAL ------------------------------------
			// hammer: pulse train through a resonant hull
			s.(\da_s_mech1, { arg hz, p1, p2, p3;
				var r = p1.linlin(0, 1, 5, 14).round(0.5), t, sig;
				t = Impulse.ar(r) * (1 - (LFPulse.ar(r / 16, 0, p2 * 0.35)));
				sig = Ringz.ar(t, hz * [1, 2.71, 4.13], [0.03, 0.014, 0.008], [0.5, 0.35, 0.3]).sum;
				sig = sig + (BPF.ar(WhiteNoise.ar, hz * 2, 0.7) * Decay.ar(t, 0.02) * 0.6);
				(sig * 2.4).tanh * 0.8;
			}),
			// two tones that insist
			s.(\da_s_mech2, { arg hz, p1, p2, p3;
				var r = p1.linlin(0, 1, 0.7, 4.5), q, f, sig, g;
				q = LFPulse.kr(r);
				f = hz * (1 + (q * 0.189 * (0.5 + p2)));
				sig = VarSaw.ar(Lag.kr(f, 0.008), 0, 0.5) + (Pulse.ar(f * 0.5, 0.3) * 0.3);
				g = LFPulse.kr(r * 2, 0, 0.82) * LFPulse.kr(r / 12, 0, 0.72);
				LPF.ar(sig, 2400) * Lag.kr(g, 0.004) * 0.3;
			}),
			// teleprinter: mark and space
			s.(\da_s_mech3, { arg hz, p1, p2, p3;
				var baud = p1.linlin(0, 1, 31, 75), b, idle, f, sig;
				idle = LFNoise0.kr(0.5) > 0.35;
				b = Select.kr(idle, [LFNoise0.kr(baud) > 0, LFPulse.kr(baud * 0.25)]);
				f = hz + (Lag.kr(b, 0.0015) * (80 + (p2 * 380)));
				sig = SinOsc.ar(f) + (SinOsc.ar(f * 2, 0, 0.1));
				sig * 0.3 * (1 - (LFPulse.kr(0.09, 0, 0.12) * p3));
			}),
			// the horn: long, low, on schedule
			s.(\da_s_mech4, { arg hz, p1, p2, p3;
				var per = p1.linlin(0, 1, 3.4, 1.7), t, e, sig;
				t = Impulse.kr(1 / per);
				e = EnvGen.kr(Env([0, 1, 0.9, 0], [0.02, per * 0.42, 0.05]), t);
				sig = LFPulse.ar(hz * 0.25 * [1, 1.004], 0, 0.5).sum - 1;
				sig = RLPF.ar(sig, hz * (2 + (e * 2) + LFNoise2.kr(1.3, 0.6)), 0.4);
				(sig * e * 0.42) + (Ringz.ar(T2A.ar(t), hz * [3.1, 5.3], 0.5) * 0.05).sum;
			}),
			// many tones stepping like an engine that computes
			s.(\da_s_mech5, { arg hz, p1, p2, p3;
				var t, n, f, sig;
				t = Impulse.kr(p1.linlin(0, 1, 4, 13));
				n = [Dseq([0, 5, 2, 7, 3, 8, 5, 10], inf), Dxrand([0, 3, 4, 7, 9, 11, 14], inf), Dseq([12, 0, 7], inf)];
				f = hz * (2 ** (Demand.kr(t, 0, n) * (0.06 + (p2 * 0.05))));
				sig = SinOsc.ar(Lag.kr(f, 0.004), 0, [0.5, 0.35, 0.3] * LFNoise0.kr([0.7, 0.9, 1.1]).range(0.2, 1)).sum;
				sig * (0.6 + (Decay.kr(t, 0.08) * 0.5)) * 0.42;
			}),

			// ---- 7 GHOST BROADCAST ------------------------------------------
			// a programme that ended long ago (nobody has told it)
			s.(\da_s_lost, { arg hz, p1, p2, p3;
				var t, deg, wow, f, e, sig, bass;
				t = TDuty.kr(Dwrand([1, 2, 3, 0.5], [0.45, 0.25, 0.1, 0.2], inf) * p1.linlin(0, 1, 0.72, 0.3));
				wow = 1 + (LFNoise2.kr(0.8) * 0.012 * (0.4 + p2)) + SinOsc.kr(1.55, 0, 0.004 + (p2 * 0.006)) + (LFNoise2.kr(0.11) * 0.03 * p2);
				deg = Demand.kr(t, 0, Dxrand([0, 3, 5, 7, 8, 10, 12, 15, 7, 3], inf));
				f = hz * (2 ** (deg / 12)) * wow;
				e = Decay2.kr(t, 0.03, 1.1);
				sig = SinOsc.ar(f * [1, 2.003, 3.01], 0, [0.6, 0.22, 0.1]).sum * e;
				sig = sig + (LPF.ar(Saw.ar(f * [0.5, 0.749]), 900).sum * 0.16 * Lag.kr(e, 0.3));
				bass = SinOsc.ar(hz * 0.25 * wow * (2 ** (Demand.kr(PulseDivider.kr(t, 4), 0, Dseq([0, 5, 3, -2], inf)) / 12)), 0, 0.28);
				sig = (sig + bass) * LFNoise2.kr(1.4).range(0.35, 1);
				sig = sig * Lag.kr(LFNoise0.kr(3.1) > (p3 * 0.8 - 1), 0.02);
				BPF.ar(sig, 900, 1.6) * 0.62 + (Dust2.ar(22) * 0.1);
			}),
			// audio this receiver has really heard, coming back wrong
			SynthDef(\da_s_frag, {
				arg out = 0, gate = 1, hz = 400, p1 = 0.5, p2 = 0.5, p3 = 0.5, buf = 0, rate = 1;
				var e = EnvGen.kr(Env.asr(0.6, 1, 0.9), gate, doneAction: 2), t, pos, dur, sig, hold;
				dur = p1.linlin(0, 1, 0.6, 0.09);
				t = Impulse.kr(2.6 / dur);
				hold = LFNoise0.kr(0.35 + (p2 * 2));
				pos = ((Phasor.kr(0, ControlDur.ir / Engine_DeadAir.fragDur * rate * 0.8, 0, 1)) + (hold * p2 * 0.35) + LFNoise1.kr(9, 0.006)).wrap(0, 1);
				sig = GrainBuf.ar(1, t, dur, buf, rate * (1 + LFNoise2.kr(0.6, 0.02)), pos, 4);
				// the tape loses resolution
				sig = (sig * (1 - (p3 * 0.5))) + (Latch.ar(sig, Impulse.ar(p3.linexp(0, 1, 12000, 1400))) * p3 * 0.7);
				sig = LPF.ar(sig, p3.linexp(0, 1, 4200, 1500)) * Lag.kr(LFNoise0.kr(4) > (p2 * 0.7 - 1), 0.02);
				Out.ar(out, sig * e * 1.1);
			}),

			// ---- 8 DEEP SPACE ------------------------------------------------
			s.(\da_s_deep1, { arg hz, p1, p2, p3;
				var f = hz.clip(40, 900), sig, pul;
				sig = (SinOsc.ar(f * [0.25, 0.5, 0.7507, 1.0013, 1.4995, 2.2508] * (1 + LFNoise2.kr([0.05, 0.07, 0.04, 0.06, 0.05, 0.03], 0.006)))
					* LFNoise2.kr([0.05, 0.09, 0.07, 0.11, 0.06, 0.08]).range(0, 1).squared * [0.5, 0.5, 0.4, 0.4, 0.3, 0.22]).sum;
				sig = sig + (SinOsc.ar(f * 1.5 * (1 + (LFSaw.kr(0.031 + (p1 * 0.03)) * -0.06))) * 0.12 * LFNoise2.kr(0.13).max(0));
				sig + (BPF.ar(PinkNoise.ar, LFNoise2.kr(0.04).exprange(180, 900), 0.05 + (p2 * 0.1)) * 1.4);
			}),
			// something very heavy, turning
			s.(\da_s_deep2, { arg hz, p1, p2, p3;
				var r = p1.linexp(0, 1, 0.31, 2.2), t, sig, f = hz.clip(40, 900);
				t = Impulse.ar(r);
				sig = (Decay2.ar(t, 0.006, 0.12 + (p2 * 0.3)) * BPF.ar(WhiteNoise.ar, f * 2.2, 0.4) * 2.2);
				sig = sig + (SinOsc.ar(f * 0.25 * (1 + (Decay2.ar(t, 0.01, 0.5) * 0.15))) * (0.14 + Decay2.ar(t, 0.02, 0.8, 0.35)));
				sig = sig + (Ringz.ar(t, f * [1.5, 2.67], 1.6) * 0.03 * p3).sum;
				(sig * 1.9) + (SinOsc.ar(f * 0.5 * [1, 1.007], 0, LFNoise2.kr([0.08, 0.06]).range(0, 0.2)).sum);
			}),

			// ---- codes and others -----------------------------------------------
			// a language: syllables that bend, words of two to six, then listening
			s.(\da_s_alien1, { arg hz, p1, p2, p3;
				var t, w, f0, f1, e, f, sig;
				w = LFPulse.kr(LFNoise0.kr(0.6).range(0.25, 0.7), 0, 0.55);
				t = TDuty.kr(Dwrand([0.07, 0.11, 0.18, 0.34], [0.3, 0.35, 0.25, 0.1], inf) * (1.4 - (p1 * 0.6))) * w;
				f0 = TExpRand.kr(hz, hz * 4, t);
				f1 = Latch.kr(f0 * TChoose.kr(t, [0.5, 0.749, 1.335, 1.5, 2]), t);
				e = Decay2.kr(t, 0.008, 0.16);
				f = f1 + ((f0 - f1) * Decay.kr(t, 0.14).clip(0, 1));
				sig = SinOsc.ar(f, SinOsc.ar(f * TChoose.kr(t, [0.25, 0.5, 1.5, 2.01])) * e * (1 + (p2 * 4)));
				sig = sig + (SinOsc.ar(f * 2.003, 0, 0.3));
				sig = (sig * e) + CombC.ar(sig * e, 0.2, LFNoise2.kr(0.2).range(0.02, 0.18), 1.1, 0.35);
				sig * 0.36;
			}),
			// counting: 2, 3, 5, 7, 11, 13 - and a glass that sings between
			s.(\da_s_alien2, { arg hz, p1, p2, p3;
				var n, t, e, g, sig;
				n = Dseq([2, 3, 5, 7, 11, 13], inf);
				t = TDuty.kr(Dseq([Dseq([0.16], 2), 0.9, Dseq([0.16], 3), 0.9, Dseq([0.16], 5), 0.9, Dseq([0.16], 7), 0.9, Dseq([0.16], 11), 0.9, Dseq([0.16], 13), 2.4], inf));
				e = Decay2.kr(t, 0.003, 0.09);
				sig = SinOsc.ar(hz * 1.5 * (1 + (e * 0.06))) * e * 0.6;
				g = SinOsc.ar(hz * [0.5, 0.7501, 1.2599, 1.8877] * (1 + LFNoise2.kr([0.1, 0.13, 0.09, 0.15], 0.02)), 0, LFNoise2.kr([0.2, 0.17, 0.23, 0.15]).range(0, 0.2));
				sig + (g.sum * 0.7) + (Ringz.ar(T2A.ar(t), hz * [4.1, 6.3], 0.5) * 0.03).sum * 0.9;
			}),
			// an interception, read from disk
			SynthDef(\da_s_file, {
				arg out = 0, gate = 1, buf = 0, rate = 1, p3 = 0;
				var e = EnvGen.kr(Env.asr(0.25, 1, 0.5), gate, doneAction: 2), sig;
				sig = VDiskIn.ar(1, buf, rate * (12000 / SampleRate.ir) * (1 + LFNoise2.kr(0.7, 0.01 * p3)));
				sig = LPF.ar(sig, 5200);
				Out.ar(out, LeakDC.ar(sig) * e * 1.15);
			}),

			// ---- a receiver somewhere ---------------------------------------------
			// the writer is a network: it hurries, it stops. the reader follows.
			SynthDef(\da_ring, {
				arg out = 0, buf = 0, st = 0, target = 0.55, stut = 0, rev = 0, back = 0, wow = 0.1, amp = 1;
				var w, sr, n, fb, fill, play, rate, ph, t, sig, loop, lp, rph, echo, so;
				w = In.kr(st, 1); sr = In.kr(st + 1, 1).clip(8000, 24000);
				n = BufFrames.ir(buf);
				fb = LocalIn.kr(1);
				fill = (w - fb).wrap(0, n);
				fill = fill * (fill < (n * 0.75));
				play = Schmidt.kr(fill, 250, sr * 0.4);
				t = fill > (sr * 2.4);
				rate = play * (sr / SampleRate.ir) * (1 + (((fill / sr) - target) * 0.06).clip(-0.03, 0.08));
				ph = Phasor.ar(K2A.ar(t), K2A.ar(rate), 0, n, K2A.ar((w - (target * sr)).wrap(0, n)));
				LocalOut.kr(A2K.kr(ph));
				sig = BufRd.ar(1, buf, (ph - K2A.ar((LFNoise2.kr(0.6) * 0.5 + 0.5) * Lag.kr(wow, 0.5) * sr * 0.03)).wrap(0, n), 1, 4);
				// the same second again, forwards or backwards
				so = Lag.kr(LFNoise0.kr(LFNoise0.kr(1).range(1.5, 5)) < (stut * 2 - 1), 0.012);
				loop = Latch.kr(LFNoise0.kr(9).exprange(0.04, 0.34), so) * sr;
				lp = Latch.ar(ph, K2A.ar(so));
				rph = Phasor.ar(K2A.ar(so), sr / SampleRate.ir, 0, loop.max(64));
				rph = Select.ar(LFNoise0.kr(1.7) < (rev * 2 - 1), [rph, loop - rph]);
				sig = (sig * (1 - so)) + (BufRd.ar(1, buf, (lp - loop + rph).wrap(0, n), 1, 2) * so);
				// the world, some seconds ago
				echo = BufRd.ar(1, buf, (ph - K2A.ar(Lag2.kr(LFNoise0.kr(0.11).range(0.9, 2.6), 2) * sr)).wrap(0, n), 1, 2);
				sig = sig + (echo * Lag.kr(back, 0.5) * 0.8);
				sig = LPF.ar(LeakDC.ar(sig), 5600) * Lag.kr(play * (w > 0), 0.06) * Lag2.kr(amp, 0.25);
				Out.ar(out, sig);
			}),

			SynthDef(\da_mix, {
				arg a = 0, b = 0, c = 0, out = 0, im = 0, sp = 0, wa = 1, wb = 0, wc = 0, duck = 1, width = 0.6, send = 0.2,
				spec = 0, wipe = 0, smear = 0, scram = 0, ice = 0, ring = 0, shift = 0, crush = 0, drop = 0, feed = 0;
				var x, y, z, sum, chx, chy, t, sp1, rm, sig, d, sel, cr, g, m;
				x = In.ar(a, 1) * Lag2.kr(wa, 0.15); y = In.ar(b, 1) * Lag2.kr(wb, 0.15); z = In.ar(c, 1) * Lag2.kr(wc, 0.15);
				// stations dissolve into each other bin by bin
				t = Impulse.kr(LFNoise0.kr(0.5).exprange(0.25, 5));
				chx = FFT(LocalBuf(1024), x + (z * 0.7), 0.5);
				chy = FFT(LocalBuf(1024), y + (z * 0.5), 0.5);
				chx = PV_RandWipe(chx, chy, Lag.kr(wipe, 0.3), t);
				chx = PV_BinScramble(chx, Lag.kr(scram, 0.2), 0.12, t);
				chx = PV_MagSmear(chx, (Lag.kr(smear, 0.3) * 9).round);
				chx = PV_MagFreeze(chx, LFNoise0.kr(1.3) < (ice * 2 - 1));
				sp1 = IFFT(chx) * 1.1;
				d = Lag.kr(spec, 0.3);
				m = Pan2.ar(x, width.neg * 0.8) + Pan2.ar(y, width * 0.8) + Pan2.ar(z, 0, 0.9);
				sig = (m * (1 - d)) + (sp1 * d * 0.9);
				// two of them multiply
				rm = LeakDC.ar(x * (y + (z * 0.6)) * 9).softclip;
				sig = sig + (rm * Lag.kr(ring, 0.2) * 0.8);
				sig = [FreqShift.ar(sig[0], Lag2.kr(shift, 0.6)), FreqShift.ar(sig[1], Lag2.kr(shift, 0.6))];
				// packets lost, resolution lost
				cr = Lag.kr(crush, 0.15);
				sig = (sig * (1 - cr)) + (Latch.ar(sig, Impulse.ar(cr.linexp(0, 1, 9000, 700) * LFNoise0.kr(6).exprange(0.6, 1.5))) * cr);
				g = Lag.kr(LFNoise0.kr([7, 8.3] * (1 + (drop * 2))) > (drop * 1.5 - 1), 0.004);
				sig = sig * g;
				// the delay of a planet
				sig = sig + (CombC.ar(LPF.ar(sig, 2400), 1.4, LFNoise2.kr([0.07, 0.09]).range(0.18, 1.2), 5, 0.55) * Lag.kr(feed, 0.3));
				sig = sig * Lag2.kr(duck, 0.35);
				Out.ar(im, [x, y]);
				Out.ar(out, sig);
				Out.ar(sp, sig * Lag.kr(send, 0.3));
			}),

			// ---- the radio path ---------------------------------------------
			SynthDef(\da_chan, {
				arg in = 0, out = 0, im = 0, sp = 0, amp = 0, off = 0, het = 0, sel = 0.3, flut = 0.2, dist = 0, pan = 0, send = 0.3, hue = 1800;
				var sig, a, o, w, d, fl, st, dd;
				a = Lag2.kr(amp, 0.09);
				o = Lag2.kr(off, 0.07);
				sig = In.ar(in, 1);
				sig = FreqShift.ar(sig, o);
				// selective fading: two paths of slightly different length
				d = LFNoise2.kr(Rand(0.06, 0.16)).range(0.0003, 0.0046);
				sig = sig + (DelayC.ar(sig, 0.01, d) * Lag.kr(sel, 0.4) * 0.9);
				fl = 1 - (LFNoise2.kr(Rand(4, 11)).range(0, 1) * Lag.kr(flut, 0.3));
				dd = Lag.kr(dist, 0.2);
				sig = (sig * (1 - (dd * 0.4))) + ((sig * (1 + (dd * 11))).clip2(0.5) * dd * 0.7);
				sig = LPF.ar(HPF.ar(sig, 90), Lag.kr(hue, 0.3).clip(400, 9000));
				// heterodyne: the carrier beating against the dial
				w = SinOsc.ar((o.abs + LFNoise2.kr(3, 4)).clip(0, 6000), 0, Lag.kr(het, 0.1) * (1 - (o.abs / 5200)).max(0));
				sig = (sig * a * fl) + (w * a.sqrt * fl * 0.085);
				Out.ar(im, sig);
				st = Pan2.ar(sig, Lag.kr(pan, 0.3));
				Out.ar(out, st);
				Out.ar(sp, st * Lag.kr(send, 0.3));
			}),

			// ---- the noise floor ---------------------------------------------
			SynthDef(\da_bed, {
				arg out = 0, sp = 0, amp = 0.1, color = 0.4, crackle = 0.2, tone = 0.1, motion = 0, grain = 0.3, where = 0.5;
				var a, n, air, res, ck, sw, sub, sig, c, mo, fl;
				a = Lag2.kr(amp, 0.25);
				c = Lag.kr(color, 0.6);
				mo = Lag3.kr(motion, 0.09);
				n = [PinkNoise.ar, PinkNoise.ar];
				air = LPF.ar(n, c.linexp(0, 1, 420, 6500)) * 1.4;
				// slow curtains: the floor is never flat
				res = BPF.ar(n, LFNoise2.kr([0.07, 0.09]).exprange(260, 2400), 0.22) * 3.4 * LFNoise2.kr([0.16, 0.13]).range(0.05, 1);
				// grain: the texture granulates into weak particles
				fl = LFNoise0.ar([1400, 1250] * (0.15 + Lag.kr(grain, 0.4))) * 0.3 * grain;
				fl = BPF.ar(fl, LFNoise2.kr(0.21).exprange(700, 3200), 0.5);
				ck = HPF.ar(Dust2.ar([9, 8] * Lag.kr(crackle, 0.4) * 5), 600) + Ringz.ar(Dust2.ar([1.1, 0.9] * crackle * 3), LFNoise0.kr(3).exprange(500, 3000), 0.012, 0.5);
				// the dial moving through the ether
				sw = BPF.ar(n, (Lag.kr(where, 0.04) * 13).frac.linexp(0, 1, 300, 3400), 0.11) * mo * 5;
				sw = sw + (SinOsc.ar(((Lag.kr(where, 0.06) * 41).frac - 0.5).abs * 4200 + 60) * mo.squared * 0.05);
				sub = SinOsc.ar([31.7, 31.9] * LFNoise2.kr(0.06).range(0.96, 1.05), 0, Lag.kr(tone, 1) * 0.24);
				sub = sub + (SinOsc.ar([47.3, 63.6], 0, LFNoise2.kr([0.1, 0.07]).max(0) * Lag.kr(tone, 1) * 0.1));
				sig = ((air + res + fl) * a * LFNoise2.kr(0.5).range(0.8, 1.06)) + (ck * a.sqrt * 0.34 * Lag.kr(crackle, 0.3)) + (sw * (0.04 + a)) + sub;
				Out.ar(out, sig);
				Out.ar(sp, ((res * 0.4) + (ck * 0.15)) * a);
			}),

			// ---- sustained interference ----------------------------------------
			SynthDef(\da_x_whistle, { arg out = 0, sp = 0, amp = 0, p = 0.5;
				var f = LFNoise2.kr([0.11, 0.07, 0.17]).exprange(380, 3900), sig;
				sig = SinOsc.ar(f + (LFNoise2.kr([3, 5, 7], 8)), 0, LFNoise2.kr([0.2, 0.26, 0.16]).range(0, 1).squared * [0.4, 0.3, 0.32]);
				sig = Splay.ar(sig, 0.7) * Lag2.kr(amp, 0.3);
				Out.ar(out, sig * 0.8); Out.ar(sp, sig * 0.5);
			}),
			SynthDef(\da_x_hum, { arg out = 0, sp = 0, amp = 0, p = 0.5;
				var f = 50 * LFNoise2.kr(0.2).range(0.99, 1.01), sig;
				sig = BPF.ar(LFPulse.ar(f * 2, 0, 0.09 + (p * 0.2)), f * LFNoise2.kr(0.12).exprange(4, 30), 0.4) * 1.5;
				sig = sig + SinOsc.ar(f * [1, 2, 3], 0, [0.35, 0.3, 0.16]).sum;
				sig = sig * LFNoise2.kr(1.1).range(0.6, 1) * Lag2.kr(amp, 0.4) * 0.42;
				Out.ar(out, sig ! 2);
			}),
			SynthDef(\da_x_pulse, { arg out = 0, sp = 0, amp = 0, p = 0.5;
				var r = p.linexp(0, 1, 1.4, 9) * LFNoise0.kr(0.13).range(0.5, 1.5).round(0.25), t, e, sig;
				t = Impulse.ar(r);
				e = Decay2.ar(t * (LFNoise0.ar(r) > -0.5), 0.002, 0.09);
				sig = BPF.ar(WhiteNoise.ar([1, 1]), LFNoise0.kr(r).exprange(320, 2800), 0.3) * e * 2.4;
				sig = sig + (SinOsc.ar(54 * (1 + e)) * e * 0.35);
				sig = sig * Lag2.kr(amp, 0.3);
				Out.ar(out, sig); Out.ar(sp, sig * 0.2);
			}),
			SynthDef(\da_x_digital, { arg out = 0, sp = 0, amp = 0, p = 0.5;
				var r = LFNoise0.kr(1.7).exprange(18, 240), b, sig, g;
				b = LFNoise0.ar(r * [1, 1.01]) ;
				sig = LFPulse.ar(420 + (b.round(0.25) * 900 * (0.4 + p)), 0, 0.5) - 0.5;
				sig = Latch.ar(sig, Impulse.ar(LFNoise0.kr(3).exprange(1300, 9000)));
				g = LFNoise0.kr(7 + (p * 12)) > 0.25;
				sig = LeakDC.ar(sig) * Lag.kr(g, 0.002) * Lag2.kr(amp, 0.2) * 0.3;
				Out.ar(out, sig);
			}),
			SynthDef(\da_x_metal, { arg out = 0, sp = 0, amp = 0, p = 0.5;
				var f = p.linexp(0, 1, 130, 620), exc, sig;
				exc = Dust2.ar([2.6, 2.1], 0.28) + (PinkNoise.ar([1, 1]) * LFNoise2.kr(0.4).max(0).squared * 0.05);
				sig = [1, 2.756, 4.09, 5.404, 8.93].collect({ arg r, i;
					Ringz.ar(exc, (f * r * (1 + LFNoise2.kr(0.1 + (i * 0.04), 0.018))).clip(30, 11000), 2.2 / (1 + (i * 0.6)), 0.18 / (1 + (i * 0.5)));
				}).sum;
				sig = (sig * SinOsc.ar(LFNoise2.kr(0.2).range(3, 60)).range(0.4, 1)).softclip * Lag2.kr(amp, 0.3) * 0.62;
				Out.ar(out, sig * 0.8); Out.ar(sp, sig * 0.7);
			}),
			SynthDef(\da_x_reson, { arg out = 0, sp = 0, amp = 0, p = 0.5;
				var n = PinkNoise.ar([1, 1]), f, sig;
				f = LFNoise2.kr([0.05, 0.07, 0.06, 0.09]).exprange(120, 2600);
				sig = f.collect({ arg x, i; Resonz.ar(n, x, 0.004 + (LFNoise2.kr(0.2).max(0) * 0.03)) * [13, 10, 8, 6][i] * LFNoise2.kr(0.13 + (i * 0.03)).range(0, 1) }).sum;
				sig = sig.softclip * Lag2.kr(amp, 0.4) * 1.1;
				Out.ar(out, sig * 0.8); Out.ar(sp, sig * 0.5);
			}),

			// ---- passing events --------------------------------------------------
			SynthDef(\da_burst, { arg out = 0, sp = 0, amp = 0.3, hz = 1200, dec = 0.5, pan = 0, q = 0.5;
				var e = EnvGen.ar(Env.perc(0.001, dec, 1, -4), doneAction: 2), sig;
				sig = BPF.ar(WhiteNoise.ar + Dust2.ar(1400), (hz * (0.5 + e)).clip(40, 12000), q.linexp(0, 1, 2, 0.12)) * (1.4 + (q * 1.5));
				sig = sig * e * (1 - (LFNoise0.ar(60).max(0) * 0.8));
				sig = Pan2.ar(sig * amp, pan);
				Out.ar(out, sig); Out.ar(sp, sig * 0.35);
			}),
			SynthDef(\da_sweep, { arg out = 0, sp = 0, amp = 0.1, from = 200, to = 3000, dur = 2, pan = 0, rough = 0;
				var e = EnvGen.ar(Env([0, 1, 0.8, 0], [dur * 0.12, dur * 0.6, dur * 0.28]), doneAction: 2), f, sig;
				f = XLine.ar(from.clip(20, 14000), to.clip(20, 14000), dur);
				sig = SinOsc.ar(f * (1 + (LFNoise0.ar(90) * rough * 0.08)), SinOsc.ar(f * 0.501) * rough * 3) * 0.6;
				sig = sig + (BPF.ar(WhiteNoise.ar, f, 0.06) * 1.4);
				sig = Pan2.ar(sig * e * amp, Line.kr(pan, pan.neg, dur));
				Out.ar(out, sig); Out.ar(sp, sig * 0.5);
			}),
			SynthDef(\da_packet, { arg out = 0, sp = 0, amp = 0.15, hz = 1100, dur = 0.5, pan = 0, baud = 120;
				var e = EnvGen.ar(Env([0, 1, 1, 0], [0.003, dur, 0.01]), doneAction: 2), sig, f;
				f = hz * (1 + (LFNoise0.ar(baud).round(0.334) * 0.34));
				sig = SinOsc.ar(f) + (SinOsc.ar(hz * 0.5, 0, 0.4) * LFPulse.ar(baud * 0.5));
				sig = Pan2.ar(sig * e * amp * 0.5, pan);
				Out.ar(out, sig); Out.ar(sp, sig * 0.2);
			}),
			// INTERFERENCE BLOOM: one whistle learns to become many things
			SynthDef(\da_bloom, { arg out = 0, sp = 0, amp = 0.3, hz = 420, dur = 18, pan = 0;
				var g, o, n = 6, parts, idx, sig, nz, e;
				e = EnvGen.kr(Env([0, 0.16, 1, 0.7, 0], [dur * 0.06, dur * 0.4, dur * 0.3, dur * 0.24], [2, 2, 0, -3]), doneAction: 2);
				g = EnvGen.kr(Env([0, 0.04, 1, 0.35], [dur * 0.12, dur * 0.4, dur * 0.48], [0, 2, -2]));
				o = LFNoise2.kr(0.4 ! n);
				parts = Array.fill(n, { arg i;
					var r = 1 + (g * ([0, 0.498, 1.02, 1.76, 2.53, 3.71][i] + (o[i] * 0.22)));
					var f = (hz * r).clip(25, 9000);
					var m = SinOsc.ar(f * LFNoise0.kr(0.4 + (i * 0.11)).exprange(0.25, 3.1).round(0.25), 0, g * (2.4 + (o[i] * 2)));
					SinOsc.ar(f, m) * (if (i == 0) { 1 } { g }) * (0.35 + (LFNoise2.kr(1.4 + (i * 0.3)).max(0) * 0.65));
				});
				nz = BPF.ar(PinkNoise.ar([1, 1]), (hz * LFNoise2.kr(0.5).exprange(1, 9)).clip(60, 8000), 0.2) * g * 2.2;
				sig = Splay.ar(parts, 0.9) * 0.55;
				sig = (sig + nz) * (1 - (g * 0.65 * LFPulse.kr(LFNoise0.kr(0.5).exprange(0.8, 17), 0, 0.45).lag(0.004)));
				sig = sig * e * amp * 2;
				Out.ar(out, sig); Out.ar(sp, sig * 0.5);
			}),

			// EMERGENCY TRANSMISSION
			SynthDef(\da_emerg, { arg out = 0, sp = 0, amp = 0.6, hz = 220, dur = 15;
				var t, rise, hit, main, fall, f, tones, seq, chant, gl, bits, sub, crash, sig, acc, choir;
				t = Line.kr(0, dur, dur, doneAction: 2);
				fall = EnvGen.kr(Env([1, 1, 0.2], [dur * 0.8, dur * 0.2], [0, 2]));
				main = EnvGen.kr(Env([0, 0, 1, 1, 0], [1.6, 0.02, dur * 0.64, dur * 0.36 - 1.7], [0, 0, 0, -2]));
				// the spectrum is drawn upward into one point
				rise = EnvGen.kr(Env([0.0001, 1, 0], [1.58, 0.03], 5));
				rise = (SinOsc.ar(XLine.kr(70, 2900, 1.6) * [1, 1.012]) * 0.35 + (BPF.ar(WhiteNoise.ar([1, 1]), XLine.kr(120, 5200, 1.6), 0.25) * 1.3)) * rise;
				hit = EnvGen.ar(Env([0, 0, 1, 0], [1.6, 0.004, 2.6], [0, 0, -4]));
				sub = (SinOsc.ar(hz * 0.25 * (1 + EnvGen.ar(Env([0, 0, 3, 0], [1.6, 0.001, 0.25], -4)))) * 2.4).tanh * hit;
				crash = BPF.ar(WhiteNoise.ar([1, 1]), 900, 1.4) * EnvGen.ar(Env([0, 0, 1, 0], [1.6, 0.002, 0.7], -5));
				// the call: three pitches outside any scale, circling faster
				acc = EnvGen.kr(Env([2.2, 2.2, 7.5], [1.6, dur * 0.7], 3));
				seq = Demand.kr(Impulse.kr(acc), 0, Dseq([1, 1.319, 1.1487, 1, 1.516, 1.319], inf));
				f = hz * 2 * Lag.kr(seq, 0.012) * fall;
				tones = SinOsc.ar(f * [1, 1.003], SinOsc.ar(f * 1.414) * 1.6) + (VarSaw.ar(f * [2.004, 1.996], 0, 0.3) * 0.35);
				tones = tones * LFPulse.kr(acc, 0, 0.7).lag(0.004) * 0.42;
				// something speaks through the carrier, too large for it
				gl = Pulse.ar(hz * 0.33 * fall * (1 + LFNoise2.kr(1.6, 0.05)), 0.2) + (PinkNoise.ar * 0.3);
				chant = BPF.ar(gl, Lag2.kr([TChoose.kr(Impulse.kr(1.7), [300, 450, 740, 590, 320]), TChoose.kr(Impulse.kr(1.7), [840, 1250, 1900, 2200, 900]), DC.kr(2500)], 0.09),
					[0.16, 0.1, 0.08], [1, 0.8, 0.5]).sum * 3.6;
				chant = chant * LFNoise2.kr(2.6).range(0.15, 1);
				choir = (SinOsc.ar(hz * [0.5, 0.749, 1, 1.189] * fall * (1 + LFNoise2.kr([0.7, 0.9, 0.6, 1.1], 0.01))) * 0.16).sum;
				bits = LFPulse.ar(hz * 4 * (1 + (LFNoise0.ar(90 ! 2).round(0.5) * 0.4)), 0, 0.5) - 0.5;
				bits = bits * Lag.kr(LFNoise0.kr([9, 11]) > 0.35, 0.002) * 0.2;
				sig = tones + (chant ! 2) + (choir ! 2) + bits;
				sig = (sig * 1.1 * main).softclip + rise + (sub ! 2) + (crash * 0.6);
				sig = sig * EnvGen.kr(Env([1, 1, 0], [dur - 0.6, 0.6])) * amp;
				Out.ar(out, sig); Out.ar(sp, sig * 0.4);
			}),

			// ---- frozen transmission ------------------------------------------------
			SynthDef(\da_freeze, { arg out = 0, sp = 0, buf = 0, pos = 0, amp = 0, density = 0.5;
				var a = Lag2.kr(amp, 0.35), t, d, p, sig;
				t = Impulse.kr(density.linexp(0, 1, 9, 26) ! 2, [0, 0.5]);
				d = 0.34;
				p = (pos - 0.08 - (LFNoise1.kr([0.11, 0.13]).range(0, 1).squared * 0.5) + LFNoise0.kr(20, 0.004)).wrap(0, 1);
				sig = GrainBuf.ar(1, t, d, buf, 1 + LFNoise2.kr([0.2, 0.23], 0.006), p, 4);
				sig = LeakDC.ar(sig) * a * 1.1;
				Out.ar(out, sig); Out.ar(sp, sig * 0.45);
			}),

			// ---- the receiver ----------------------------------------------------------
			SynthDef(\da_rx, {
				arg rx = 0, ix = 0, im = 0, sp = 0, out = 0, buf = 0, posb = 0,
				lo = 160, hi = 3600, rq = 0.9, imod = 0, over = 0, drive = 0.1, agc = 0.5, spk = 0.4,
				rec = 1, hush = 0, duck = 1, space = 0.35, size = 1, rt = 4, damp = 0.4, wob = 0.2, echo = 0.25, level = 1, shut = 1, storm = 0;
				var r, x, i, s, ring, third, sig, mono, env, gain, ph, fbk, ap, lines, times, gs, rv, dl, dry, h, ovl, snd, w;
				r = In.ar(rx, 2); x = In.ar(ix, 2); i = In.ar(im, 2); s = In.ar(sp, 2);
				h = Lag2.kr(1 - hush, 0.12);
				// INTERMODULATION: neighbours multiply inside an overloaded front end
				ring = i[0] * i[1];
				third = (i[0] + i[1]).cubed - i[0].cubed - i[1].cubed;
				sig = r + (LeakDC.ar((ring * 5) + (third * 4)).softclip * Lag.kr(imod, 0.2));
				sig = (sig * Lag.kr(duck, 0.25)) + x;
				ovl = Lag.kr(over, 0.2);
				sig = (sig * (1 - (ovl * 0.45))) + ((sig * (1 + (ovl * 8))).fold2(0.8) * ovl * 0.4);
				// passband
				sig = HPF.ar(sig, Lag.kr(lo, 0.15).clip(20, 2000));
				sig = RLPF.ar(sig, Lag.kr(hi, 0.15).clip(300, 16000), rq);
				// AGC breathing
				env = Amplitude.kr(Mix(sig) * 0.6, 0.012, 0.7);
				gain = (0.3 / (env + 0.07)).clip(0.45, 2.6);
				sig = sig * (1 + ((gain - 1) * Lag.kr(agc, 0.3)));
				// loudspeaker: a bump, a loss and a little effort
				sig = sig + (BPF.ar(sig, 1150, 0.8) * 0.5 * spk);
				w = Lag.kr(drive, 0.2);
				sig = (sig * (1 + (w * 4))).tanh * (1 / (1 + (w * 1.4)));
				sig = sig * h;
				// the tape never stops listening
				mono = Mix(sig) * 0.7;
				ph = Phasor.ar(0, Lag.kr(rec, 0.02), 0, BufFrames.ir(buf));
				BufWr.ar(mono * 1, buf, ph);
				Out.kr(posb, A2K.kr(ph) / BufFrames.ir(buf));
				// ionosphere
				snd = (s * h * Lag.kr(duck, 0.3)) + (sig * 0.12);
				snd = HPF.ar(snd, 110);
				fbk = LocalIn.ar(4);
				ap = AllpassC.ar(snd, 0.03, [0.0071, 0.0093], 0.1);
				ap = AllpassC.ar(ap, 0.06, [0.0227, 0.0313] + (LFNoise2.kr([0.3, 0.23]) * 0.0008), 0.22);
				dl = DelayC.ar(snd, 1.2, (Lag2.kr(echo, 1).clip(0.05, 1) * [0.83, 1.07] * (1 + (LFNoise2.kr([0.1, 0.13], 0.004 * wob)))), 0.4);
				ap = ap + dl;
				times = [0.0531, 0.0673, 0.0797, 0.0911] * Lag2.kr(size, 2).clip(0.4, 2);
				gs = times.collect({ arg t; 10 ** (-3 * t / Lag.kr(rt, 0.6).clip(0.2, 40)) });
				lines = [ap[0] + fbk[1] + fbk[2], ap[1] - fbk[0] - fbk[3], (ap[0] * 0.7) + fbk[0] - fbk[3], (ap[1] * 0.7) + fbk[1] - fbk[2]] * 0.7071;
				lines = DelayC.ar(lines, 0.22, (times * (1 + (LFNoise2.kr([0.12, 0.17, 0.21, 0.15], 0.004 * Lag.kr(wob, 0.5))))) - ControlDur.ir);
				lines = lines.collect({ arg l, k; LeakDC.ar(OnePole.ar(l, Lag.kr(damp, 0.5) * 0.8)) * gs[k] });
				LocalOut.ar(lines.clip2(4));
				rv = [lines[0] + (lines[2] * 0.7), lines[1] + (lines[3] * 0.7)] + (dl * 0.5);
				dry = sig;
				sig = dry + (rv * Lag.kr(space, 0.3));
				sig = LeakDC.ar(sig) * Lag.kr(level, 0.1) * Lag.kr(shut, 0.5);
				sig = Limiter.ar((sig * 0.9).tanh, 0.95, 0.008);
				sig = Select.ar(CheckBadValues.ar(sig, 0, 0) > 0, [sig, DC.ar([0, 0])]);
				Out.ar(out, sig);
			})
		];
	}

	*kinds { ^[\da_s_hiss, \da_s_chorus, \da_s_carrier, \da_s_key, \da_s_unk1, \da_s_unk2, \da_s_unk3, \da_s_voice, \da_s_choir,
		\da_s_mech1, \da_s_mech2, \da_s_mech3, \da_s_mech4, \da_s_mech5, \da_s_lost, \da_s_deep1, \da_s_deep2, \da_s_frag, \da_s_alien1, \da_s_alien2] }
	*ixs { ^[\da_x_whistle, \da_x_hum, \da_x_pulse, \da_x_digital, \da_x_metal, \da_x_reson] }

	alloc {
		var srv = context.server;

		Engine_DeadAir.defs.do({ arg d; d.add });
		words = Engine_DeadAir.lexicon.collect({ arg l; l.collect({ arg w; Engine_DeadAir.parseWord(w) }) });
		busSlot = Array.fill(numSlots, { Bus.audio(srv, 1) });
		busRx = Bus.audio(srv, 2);
		busIx = Bus.audio(srv, 2);
		busIm = Bus.audio(srv, 2);
		busSp = Bus.audio(srv, 2);
		busPos = Bus.control(srv, 1);
		ring = Buffer.alloc(srv, (srv.sampleRate * fragDur).asInteger, 1);
		frags = Array.fill(numFrags, { Buffer.alloc(srv, (srv.sampleRate * fragDur).asInteger, 1) });
		rings = Array.fill(numRings, { Buffer.alloc(srv, ringSize, 1) });
		busKiwi = Array.fill(numRings, { Bus.audio(srv, 1) });
		busStat = Array.fill(numRings, { Bus.control(srv, 2) });
		files = Array.fill(numSlots, nil);
		srv.sync;
		rings.do(_.zero);
		ring.zero;
		frags.do(_.zero);
		srv.sync;

		grpSrc = Group.new(context.xg, \addToTail);
		grpChan = Group.after(grpSrc);
		grpIx = Group.after(grpChan);
		grpFx = Group.after(grpIx);

		rx = Synth.new(\da_rx, [\rx, busRx, \ix, busIx, \im, busIm, \sp, busSp, \out, context.out_b, \buf, ring, \posb, busPos], grpFx);
		kiwi = Array.fill(numRings, { arg i; Synth.new(\da_ring, [\out, busKiwi[i], \buf, rings[i], \st, busStat[i]], grpSrc) });
		mixer = Synth.new(\da_mix, [\a, busKiwi[0], \b, busKiwi[1], \c, busKiwi[2], \out, busRx, \im, busIm, \sp, busSp], grpChan);
		bed = Synth.new(\da_bed, [\out, busIx, \sp, busSp, \amp, 0], grpIx);
		frz = Synth.newPaused(\da_freeze, [\out, busIx, \sp, busSp, \buf, ring], grpIx);
		srcs = Array.fill(numSlots, nil);
		chAmp = Array.fill(numSlots, 0);
		chRun = Array.fill(numSlots, false);
		chans = Array.fill(numSlots, { arg i;
			Synth.newPaused(\da_chan, [\in, busSlot[i], \out, busRx, \im, busIm.index + (i % 2), \sp, busSp], grpChan);
		});
		ixAmp = Array.fill(numIx, 0);
		ixRun = Array.fill(numIx, false);
		ix = Engine_DeadAir.ixs.collect({ arg n; Synth.newPaused(n, [\out, busIx, \sp, busSp], grpIx) });

		// put a source on a slot: slot, kind, hz, p1, p2, p3
		this.addCommand(\source, "iiffff", { arg msg;
			var i = msg[1].clip(0, numSlots - 1).asInteger, k = msg[2].asInteger;
			if (srcs[i].notNil) { srcs[i].set(\gate, 0); srcs[i] = nil };
			if (k >= 0) {
				srcs[i] = Synth.new(Engine_DeadAir.kinds[k], [\out, busSlot[i], \hz, msg[3], \p1, msg[4], \p2, msg[5], \p3, msg[6]], grpSrc);
			};
		});
		// put a remembered fragment on a slot: slot, frag, rate, grain, jump, decay
		this.addCommand(\frag, "iiffff", { arg msg;
			var i = msg[1].clip(0, numSlots - 1).asInteger, b = msg[2].clip(0, numFrags - 1).asInteger;
			if (srcs[i].notNil) { srcs[i].set(\gate, 0); srcs[i] = nil };
			srcs[i] = Synth.new(\da_s_frag, [\out, busSlot[i], \buf, frags[b], \rate, msg[3], \p1, msg[4], \p2, msg[5], \p3, msg[6]], grpSrc);
		});
		// slot, amp, offset hz, heterodyne, selective, flutter, distortion, pan, send, hue
		this.addCommand(\chan, "ifffffffff", { arg msg;
			var i = msg[1].clip(0, numSlots - 1).asInteger;
			chans[i].set(\amp, msg[2], \off, msg[3], \het, msg[4], \sel, msg[5], \flut, msg[6], \dist, msg[7], \pan, msg[8], \send, msg[9], \hue, msg[10]);
			chAmp[i] = msg[2];
			if (msg[2] > 0.0005) {
				if (chRun[i].not) { chRun[i] = true; chans[i].run(true) };
			} {
				if (chRun[i]) {
					SystemClock.sched(1.2, {
						if (chRun[i] and: { chAmp[i] <= 0.0005 }) { chRun[i] = false; chans[i].run(false) };
						nil
					});
				};
			};
		});
		// tell the bridge where the rings are
		this.addCommand(\link, "i", { arg msg;
			var n = NetAddr("127.0.0.1", msg[1].asInteger);
			numRings.do({ arg i; n.sendMsg("/ring", i, rings[i].bufnum, busStat[i].index, srv.addr.port) });
		});
		this.addCommand(\blend, "fff", { arg msg; mixer.set(\wa, msg[1], \wb, msg[2], \wc, msg[3]) });
		this.addCommand(\duck, "f", { arg msg; mixer.set(\duck, msg[1]) });
		this.addCommand(\mess, "ffffffffff", { arg msg;
			mixer.set(\spec, msg[1], \wipe, msg[2], \smear, msg[3], \scram, msg[4], \ice, msg[5], \ring, msg[6], \shift, msg[7], \crush, msg[8], \drop, msg[9], \feed, msg[10]);
		});
		this.addCommand(\place, "ff", { arg msg; mixer.set(\width, msg[1], \send, msg[2]) });
		// ring, stutter, reverse, seconds ago, wow
		this.addCommand(\head, "iffff", { arg msg; kiwi[msg[1].clip(0, numRings - 1).asInteger].set(\stut, msg[2], \rev, msg[3], \back, msg[4], \wow, msg[5]) });
		// an interception on a slot: slot, seconds into it, rate, unsteadiness, file
		this.addCommand(\scene, "ifffs", { arg msg;
			var i = msg[1].clip(0, numSlots - 1).asInteger, path = msg[5].asString;
			if (srcs[i].notNil) { srcs[i].set(\gate, 0); srcs[i] = nil };
			if (File.exists(path)) {
				Buffer.cueSoundFile(srv, path, (msg[2] * 12000).asInteger, 1, 32768, { arg b;
					var y = Synth.basicNew(\da_s_file, srv);
					srcs[i] = y;
					y.onFree({ b.close; b.free; if (srcs[i] === y) { srcs[i] = nil } });
					y.newMsg(grpSrc, [\out, busSlot[i], \buf, b, \rate, msg[3], \p3, msg[4]])
				});
			};
		});
		// telegraph key, exactly on time: slot, delay, value
		this.addCommand(\key, "iff", { arg msg;
			var i = msg[1].clip(0, numSlots - 1).asInteger, n = srcs[i];
			if (n.notNil) { srv.sendBundle(msg[2].max(0) + 0.02, [\n_set, n.nodeID, \key, msg[3]]) };
		});
		// speech: slot, delay, tongue, word, pitch, rate, breath, fall, tract, amp
		this.addCommand(\say, "ifiiffffff", { arg msg;
			var i = msg[1].clip(0, numSlots - 1).asInteger;
			var w = words[msg[3].clip(0, 2).asInteger][msg[4].clip(0, 9).asInteger];
			srv.makeBundle(msg[2].max(0) + 0.02, {
				Synth.new(\da_say, [\out, busSlot[i], \f0, msg[5], \rate, msg[6], \breath, msg[7], \fall, msg[8], \tract, msg[9], \amp, msg[10],
					\len, w.dur, \t, w.t, \f1, w.f1, \f2, w.f2, \f3, w.f3, \vo, w.vo, \no, w.no, \nf, w.nf], grpSrc);
			});
		});
		// interval signal: slot, delay, hz, amp, decay, kind
		this.addCommand(\chime, "ifffff", { arg msg;
			var i = msg[1].clip(0, numSlots - 1).asInteger;
			srv.makeBundle(msg[2].max(0) + 0.02, {
				Synth.new(\da_chime, [\out, busSlot[i], \hz, msg[3], \amp, msg[4], \dec, msg[5], \kind, msg[6]], grpSrc);
			});
		});

		this.addCommand(\bed, "fffff", { arg msg; bed.set(\amp, msg[1], \color, msg[2], \crackle, msg[3], \tone, msg[4], \grain, msg[5]) });
		this.addCommand(\motion, "ff", { arg msg; bed.set(\motion, msg[1], \where, msg[2]) });
		// sustained interference: which, level, character
		this.addCommand(\interf, "iff", { arg msg;
			var i = msg[1].clip(0, numIx - 1).asInteger;
			ix[i].set(\amp, msg[2], \p, msg[3]);
			ixAmp[i] = msg[2];
			if (msg[2] > 0.0005) {
				if (ixRun[i].not) { ixRun[i] = true; ix[i].run(true) };
			} {
				if (ixRun[i]) {
					SystemClock.sched(1.8, {
						if (ixRun[i] and: { ixAmp[i] <= 0.0005 }) { ixRun[i] = false; ix[i].run(false) };
						nil
					});
				};
			};
		});
		this.addCommand(\burst, "fffff", { arg msg; this.shot(\da_burst, [\amp, msg[1], \hz, msg[2], \dec, msg[3], \pan, msg[4], \q, msg[5]]) });
		this.addCommand(\sweep, "ffffff", { arg msg; this.shot(\da_sweep, [\amp, msg[1], \from, msg[2], \to, msg[3], \dur, msg[4], \pan, msg[5], \rough, msg[6]]) });
		this.addCommand(\packet, "fffff", { arg msg; this.shot(\da_packet, [\amp, msg[1], \hz, msg[2], \dur, msg[3], \pan, msg[4], \baud, msg[5]]) });
		this.addCommand(\bloom, "fff", { arg msg; this.shot(\da_bloom, [\amp, msg[1], \hz, msg[2], \dur, msg[3]]) });
		this.addCommand(\emergency, "fff", { arg msg; this.shot(\da_emerg, [\amp, msg[1], \hz, msg[2], \dur, msg[3]]) });

		this.addCommand(\band, "fff", { arg msg; rx.set(\lo, msg[1], \hi, msg[2], \rq, msg[3].clip(0.2, 1.4)) });
		this.addCommand(\front, "fffff", { arg msg; rx.set(\imod, msg[1], \over, msg[2], \drive, msg[3], \agc, msg[4], \spk, msg[5]) });
		this.addCommand(\space, "ffffff", { arg msg; rx.set(\space, msg[1], \size, msg[2], \rt, msg[3], \damp, msg[4], \wob, msg[5], \echo, msg[6]) });
		this.addCommand(\hush, "f", { arg msg; rx.set(\hush, msg[1].clip(0, 1)) });
		this.addCommand(\freeze, "f", { arg msg;
			if (msg[1] > 0.5) {
				busPos.get({ arg v;
					rx.set(\rec, 0, \duck, 0.12);
					frz.set(\pos, v, \amp, 1);
					frz.run(true);
				});
			} {
				rx.set(\rec, 1, \duck, 1);
				frz.set(\amp, 0);
				SystemClock.sched(1.8, { frz.run(false); nil });
			};
		});
		// keep the last seconds of reception in a fragment
		this.addCommand(\capture, "i", { arg msg;
			var b = frags[msg[1].clip(0, numFrags - 1).asInteger], n = ring.numFrames;
			busPos.get({ arg v;
				var p = (v * n).asInteger.clip(0, n - 1);
				ring.copyData(b, 0, p, n - p);
				if (p > 0) { ring.copyData(b, n - p, 0, p) };
			});
		});
		this.addCommand(\fragsave, "is", { arg msg; frags[msg[1].clip(0, numFrags - 1).asInteger].write(msg[2].asString, "wav", "int16") });
		this.addCommand(\fragload, "is", { arg msg;
			var p = msg[2].asString;
			if (File.exists(p)) { frags[msg[1].clip(0, numFrags - 1).asInteger].read(p) };
		});
		this.addCommand(\level, "f", { arg msg; rx.set(\level, msg[1]) });
		this.addCommand(\shut, "f", { arg msg; rx.set(\shut, msg[1]) });
	}

	shot { arg name, args;
		Synth.new(name, [\out, busIx, \sp, busSp] ++ args, grpIx);
	}

	free {
		grpSrc.free;
		grpChan.free;
		grpIx.free;
		grpFx.free;
		busSlot.do(_.free);
		busRx.free;
		busIx.free;
		busIm.free;
		busSp.free;
		busPos.free;
		ring.free;
		rings.do(_.free);
		busKiwi.do(_.free);
		busStat.do(_.free);
		frags.do(_.free);
	}
}
