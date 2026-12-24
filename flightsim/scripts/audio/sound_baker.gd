class_name SoundBaker
extends RefCounted
## Synthesises the Soundscape's sounds into AudioStreamWAVs (16-bit mono). Loops are made
## seamless either by whole numbers of periods or by cross-fading the tail into the head.
## Runs once on a worker thread at startup (about 1 s of CPU in total, see Soundscape).

const RATE := 22050
const RATE_LO := 11025

var rng := RandomNumberGenerator.new()


func _init(seed_value := 4242) -> void:
	rng.seed = seed_value


# --------------------------------------------------------------- cockpit ---

## Airflow rush: band-limited noise with slow gusts (pitch / volume steered at runtime).
func wind() -> AudioStreamWAV:
	var n := int(2.5 * RATE)
	var fade := int(0.3 * RATE)
	var buf := PackedFloat32Array()
	buf.resize(n + fade)
	var lp1 := 0.0
	var lp2 := 0.0
	var lo := 0.0
	for i in n + fade:
		var t := float(i) / RATE
		var w := rng.randf() * 2.0 - 1.0
		lp1 += (w - lp1) * 0.28
		lp2 += (lp1 - lp2) * 0.28
		lo += (lp2 - lo) * 0.012
		var gust := 0.8 + 0.12 * sin(TAU * 0.7 * t) + 0.08 * sin(TAU * 1.9 * t + 1.0)
		buf[i] = ((lp2 - lo) * 1.0 + lo * 1.6) * gust
	return _wav(_loopify(buf, fade), RATE, true)


## Buffet: low rumble shaken by irregular bumps (~10 per second).
func buffet() -> AudioStreamWAV:
	var n := int(2.0 * RATE_LO)
	var fade := int(0.25 * RATE_LO)
	var buf := PackedFloat32Array()
	buf.resize(n + fade)
	var brown := 0.0
	var env := 0.0
	var amp := 0.0
	var decay := exp(-1.0 / (0.035 * RATE_LO))
	for i in n + fade:
		var w := rng.randf() * 2.0 - 1.0
		brown += (w - brown) * 0.035
		if rng.randf() < 11.0 / RATE_LO:
			amp = rng.randf_range(0.5, 1.0)
			env = 1.0
		env *= decay
		buf[i] = brown * (0.35 + 1.4 * env * amp)
	return _wav(_loopify(buf, fade), RATE_LO, true)


## C172 stall horn: a pneumatic reed, a buzzy square-ish tone around 1.6 kHz with flutter.
## 0.5 s holds whole periods of the tone (800) and the flutter (12), so it loops cleanly.
func horn() -> AudioStreamWAV:
	var n := int(0.5 * RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var f := 1600.0
	for i in n:
		var t := float(i) / RATE
		var ph := TAU * f * t
		var v := sin(ph) + sin(3.0 * ph) / 3.0 + sin(5.0 * ph) / 6.0 + 0.25 * sin(2.0 * ph + 0.6)
		var flutter := 1.0 + 0.18 * sin(TAU * 24.0 * t) + 0.06 * sin(TAU * 48.0 * t + 1.0)
		buf[i] = v * flutter + (rng.randf() - 0.5) * 0.08
	return _wav(buf, RATE, true)


## Tyre chirp: two short squeals (both mains) with a burst of scrub noise.
func chirp() -> AudioStreamWAV:
	var n := int(0.4 * RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	for k in 2:
		var start := int((0.0 if k == 0 else 0.055) * RATE)
		var f0 := 1150.0 if k == 0 else 980.0
		var ph := 0.0
		var lp := 0.0
		for i in range(start, n):
			var t := float(i - start) / RATE
			var env := minf(t / 0.004, 1.0) * exp(-t / (0.07 if k == 0 else 0.05))
			if t > 0.02 and env < 0.001:
				break
			ph += TAU * (f0 * (1.0 - 0.35 * minf(t / 0.12, 1.0))) / RATE
			var w := rng.randf() * 2.0 - 1.0
			lp += (w - lp) * 0.5
			buf[i] += env * (sin(ph) * 0.8 + sin(2.0 * ph) * 0.25 + lp * 0.45) * (1.0 if k == 0 else 0.7)
	return _wav(buf, RATE, false)


## Soft touchdown on grass / sand: a low thump and a little scrub.
func thud() -> AudioStreamWAV:
	var n := int(0.35 * RATE_LO)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var ph := 0.0
	var lp := 0.0
	for i in n:
		var t := float(i) / RATE_LO
		var env := minf(t / 0.006, 1.0) * exp(-t / 0.09)
		ph += TAU * (75.0 - 30.0 * minf(t / 0.2, 1.0)) / RATE_LO
		var w := rng.randf() * 2.0 - 1.0
		lp += (w - lp) * 0.12
		buf[i] = env * (sin(ph) + lp * 0.8)
	return _wav(buf, RATE_LO, false)


## Rolling rumble: smooth tyre roar on asphalt, bumpy thumps and rustle on grass.
func roll(grass: bool) -> AudioStreamWAV:
	var n := int(2.0 * RATE_LO)
	var fade := int(0.25 * RATE_LO)
	var buf := PackedFloat32Array()
	buf.resize(n + fade)
	var lp := 0.0
	var lp2 := 0.0
	var env := 0.0
	var bump_f := 60.0
	var ph := 0.0
	var decay := exp(-1.0 / (0.05 * RATE_LO))
	for i in n + fade:
		var t := float(i) / RATE_LO
		var w := rng.randf() * 2.0 - 1.0
		lp += (w - lp) * (0.14 if grass else 0.07)
		lp2 += (lp - lp2) * 0.3
		var v := lp2 * (1.0 + 0.15 * sin(TAU * 7.0 * t))
		if grass:
			if rng.randf() < 13.0 / RATE_LO:
				env = rng.randf_range(0.4, 1.0)
				bump_f = rng.randf_range(45.0, 90.0)
			env *= decay
			ph += TAU * bump_f / RATE_LO
			v = v * 0.8 + env * sin(ph) * 0.9 + (w - lp) * 0.05
		buf[i] = v
	return _wav(_loopify(buf, fade), RATE_LO, true)


## Flap motor: electric whine (440 Hz and harmonics) with gear hum; 0.5 s holds whole periods.
func flap_motor() -> AudioStreamWAV:
	var n := int(0.5 * RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	for i in n:
		var t := float(i) / RATE
		var ph := TAU * 440.0 * t
		var v := sin(ph) * 0.6 + sin(2.0 * ph) * 0.3 + sin(3.0 * ph + 0.5) * 0.15 + sin(TAU * 1320.0 * t) * 0.12
		v *= 1.0 + 0.2 * sin(TAU * 100.0 * t)
		buf[i] = v + (rng.randf() - 0.5) * 0.06
	return _wav(buf, RATE, true)


# -------------------------------------------------------------- ambience ---

## Surf: a constant wash plus breaking waves every 2-3 s with hissing backwash.
func surf() -> AudioStreamWAV:
	var n := int(8.0 * RATE_LO)
	var fade := int(1.0 * RATE_LO)
	var buf := PackedFloat32Array()
	buf.resize(n + fade)
	var brown := 0.0
	var lpa := 0.0
	var lpb := 0.0
	var crashes := [0.4, 3.0, 5.5, 8.3]
	for i in n + fade:
		var t := float(i) / RATE_LO
		var w := rng.randf() * 2.0 - 1.0
		brown += (w - brown) * 0.03
		lpa += (w - lpa) * 0.45
		lpb += (w - lpb) * 0.06
		var hiss := lpa - lpb
		var env := 0.0
		for c: float in crashes:
			var dtc := t - c
			if dtc > -0.35 and dtc < 3.5:
				env += smoothstep(-0.35, 0.0, dtc) * exp(-maxf(dtc, 0.0) / 1.1)
		buf[i] = brown * (0.9 + 0.8 * env) + hiss * (0.12 + 0.55 * env)
	return _wav(_loopify(buf, fade), RATE_LO, true)


## Jungle birds: sparse, varied calls over a soft rustle. 20 s long with long random gaps,
## so the loop does not stand out (a 6 s loop with dense whistles was heard as a constant
## repetitive chirping).
func birds() -> AudioStreamWAV:
	var n := int(20.0 * RATE)
	var fade := int(0.8 * RATE)
	var buf := PackedFloat32Array()
	buf.resize(n + fade)
	var lp := 0.0
	for i in n + fade:
		var w := rng.randf() * 2.0 - 1.0
		lp += (w - lp) * 0.08
		buf[i] = lp * 0.05
	var t := 0.4
	while t < 19.0:
		var kind := rng.randi() % 5
		var start := int(t * RATE)
		match kind:
			0:      # whistle: a single soft rising or falling sweep
				var dur := rng.randf_range(0.18, 0.4)
				var f0 := rng.randf_range(1600.0, 2600.0)
				_tone(buf, start, dur, f0, f0 * rng.randf_range(0.75, 1.3), rng.randf_range(0.2, 0.4), 0.0, 0.0)
			1:      # short trill, quieter
				_tone(buf, start, rng.randf_range(0.3, 0.55), rng.randf_range(2200.0, 3000.0), 0.0, 0.18, 22.0, 0.0)
			2, 3:   # two-note call (dove like, low and mellow)
				var f := rng.randf_range(600.0, 950.0)
				_tone(buf, start, 0.25, f, f * 0.98, 0.45, 0.0, 0.0)
				_tone(buf, start + int(0.32 * RATE), 0.32, f * 0.8, f * 0.78, 0.4, 0.0, 0.0)
			_:      # distant parrot squawk
				_tone(buf, start, rng.randf_range(0.15, 0.3), rng.randf_range(900.0, 1300.0), 0.0, 0.25, 0.0, 0.6)
		t += rng.randf_range(1.1, 3.2)
	return _wav(_loopify(buf, fade), RATE, true)


## Insects: a cicada chorus made of band-passed noise (a hiss that swells and fades, no pure
## tone: the former 4.4 kHz sine was heard as a constant whistle) and a few soft, irregular
## cricket chirps.
func insects() -> AudioStreamWAV:
	var n := int(12.0 * RATE)
	var fade := int(0.8 * RATE)
	var buf := PackedFloat32Array()
	buf.resize(n + fade)
	# State-variable band-pass around 5 kHz, low Q: noisy, not tonal.
	var fc := 2.0 * sin(PI * 5000.0 / RATE)
	var q := 1.0 / 1.6
	var low := 0.0
	var band := 0.0
	for i in n + fade:
		var t := float(i) / RATE
		var w := rng.randf() * 2.0 - 1.0
		var high := w - low - q * band
		band += fc * high
		low += fc * band
		var am := 0.65 + 0.35 * sin(TAU * 88.0 * t)
		var swell := 0.5 + 0.3 * sin(TAU * t / 12.0 - 1.2) + 0.2 * sin(TAU * t * 0.23 + 0.5)
		buf[i] = band * am * swell * 0.5
	for k in 2:
		var f := 3300.0 if k == 0 else 3900.0
		var t := 0.3 + k * 1.7
		while t < 12.5:
			for p in 2:
				_tone(buf, int((t + p * 0.05) * RATE), 0.02, f, f, 0.08, 0.0, 0.0)
			t += rng.randf_range(0.9, 2.6)
	return _wav(_loopify(buf, fade), RATE, true)


## Beach bar / village: crowd babble with laughter and a steel-pan calypso loop.
## 4 s = two bars at 120 bpm; the music loops by construction, the crowd is cross-faded.
func party() -> AudioStreamWAV:
	var n := int(4.0 * RATE)
	var fade := int(0.5 * RATE)
	# Crowd: a few voices (noise through a formant resonator, syllable-gated) + murmur.
	var crowd := PackedFloat32Array()
	crowd.resize(n + fade)
	var murmur := 0.0
	for i in n + fade:
		var w := rng.randf() * 2.0 - 1.0
		murmur += (w - murmur) * 0.05
		crowd[i] = murmur * 0.5
	for v in 4:
		var fc := rng.randf_range(420.0, 950.0)
		var r := 0.985
		var c1 := 2.0 * r * cos(TAU * fc / RATE)
		var c2 := -r * r
		var y1 := 0.0
		var y2 := 0.0
		var syl := rng.randf_range(3.5, 5.5)
		var ph := rng.randf() * TAU
		var talk := 1.0
		var gate := 1.0
		for i in n + fade:
			if i % 2205 == 0:
				gate = 1.0 if rng.randf() < 0.7 else 0.0
			talk += (gate - talk) * 0.002   # pauses between phrases, without clicks
			var x := (rng.randf() * 2.0 - 1.0) * 0.08
			var y := c1 * y1 + c2 * y2 + x
			y2 = y1
			y1 = y
			ph += TAU * syl / RATE
			var s := sin(ph)
			crowd[i] += y * s * s * talk * 0.35
	# A laugh or two: quick "ha-ha-ha" bursts.
	for k in 2:
		var at := int(rng.randf_range(0.3, 3.2) * RATE)
		for h in 4:
			_tone(crowd, at + int(h * 0.13 * RATE), 0.09, rng.randf_range(260.0, 340.0), 0.0, 0.25, 0.0, 0.5)
	var buf := _loopify(crowd, fade)
	# Music: steel pan on eighth notes over a I-IV-V-I progression, bass on 1 and 3.
	var roots := [261.63, 349.23, 392.0, 261.63]   # C F G C (half a bar each)
	var pattern := [0, 2, 1, 2, 0, 2, 1, 4]        # chord tone index per eighth
	var steps := [1.0, 1.25, 1.5, 2.0, 2.5]         # root, third, fifth, octave, 10th
	for e in 16:
		var root: float = roots[e / 4]
		var idx: int = pattern[e % 8]
		var f: float = root * float(steps[idx])
		if e % 3 == 2:
			f = root * float(steps[(idx + 1) % 5])   # a little melodic movement
		_pan(buf, int(e * 0.25 * RATE), f, 0.42)
		if e % 4 == 0:
			_bass(buf, int(e * 0.25 * RATE), root * 0.25, 0.45)
		if e % 2 == 1:
			_pan(buf, int(e * 0.25 * RATE), root * 1.5, 0.18)   # off-beat chord stab
	return _wav(buf, RATE, true)


## Seagulls: "kyow" cries in runs of two to four, from two birds.
func gulls() -> AudioStreamWAV:
	var n := int(6.0 * RATE)
	var fade := int(0.5 * RATE)
	var buf := PackedFloat32Array()
	buf.resize(n + fade)
	for g in 2:
		var base := 1500.0 if g == 0 else 1250.0
		var t := 0.2 + g * 1.7
		while t < 6.2:
			var reps := 2 + rng.randi() % 3
			for r in reps:
				var st := int((t + r * 0.36) * RATE)
				var dur := rng.randf_range(0.24, 0.32)
				var m := int(dur * RATE)
				var ph := 0.0
				for i in m:
					var j := st + i
					if j >= buf.size():
						break
					var u := float(i) / m
					var f := base * (1.0 + 0.25 * sin(PI * minf(u * 1.6, 1.0)) - 0.3 * u) * (1.0 + 0.01 * sin(TAU * 30.0 * u * dur))
					ph += TAU * f / RATE
					var env := sin(PI * u) * (0.6 + 0.4 * (1.0 - u))
					var v := sin(ph) * 0.6 + sin(2.0 * ph) * 0.45 + sin(3.0 * ph) * 0.3 + sin(4.0 * ph) * 0.15
					buf[j] += v * env * (0.5 if g == 0 else 0.38)
			t += reps * 0.36 + rng.randf_range(1.0, 2.6)
	return _wav(_loopify(buf, fade), RATE, true)


## Waterfall roar: deep brown rumble, a broad mid-band rush and a fine spray hiss.
func falls() -> AudioStreamWAV:
	var n := int(3.0 * RATE_LO)
	var fade := int(0.4 * RATE_LO)
	var buf := PackedFloat32Array()
	buf.resize(n + fade)
	var brown := 0.0
	var mid := 0.0
	var lo := 0.0
	for i in n + fade:
		var t := float(i) / RATE_LO
		var w := rng.randf() * 2.0 - 1.0
		brown += (w - brown) * 0.025
		mid += (w - mid) * 0.22
		lo += (mid - lo) * 0.05
		buf[i] = brown * 1.6 + (mid - lo) * 0.7 + w * 0.05 * (0.9 + 0.1 * sin(TAU * 0.9 * t))
	return _wav(_loopify(buf, fade), RATE_LO, true)


# --------------------------------------------------------------- helpers ---

## Adds a tone from f0 to f1 (f1 = 0: constant) with a sine envelope; `trill` Hz amplitude
## modulation and `harsh` 0..1 extra odd harmonics.
func _tone(buf: PackedFloat32Array, start: int, dur: float, f0: float, f1: float, amp: float, trill_depth: float, trill_hz: float, harsh := 0.0) -> void:
	var m := int(dur * RATE)
	var ph := 0.0
	var fe := f1 if f1 > 0.0 else f0
	for i in m:
		var j := start + i
		if j < 0 or j >= buf.size():
			continue
		var u := float(i) / m
		ph += TAU * lerpf(f0, fe, u) / RATE
		var env := sin(PI * u)
		var v := sin(ph)
		if harsh > 0.0:
			v += harsh * (sin(3.0 * ph) * 0.6 + sin(5.0 * ph) * 0.35 + sin(2.0 * ph) * 0.4)
		if trill_hz > 0.0:
			v *= 1.0 - trill_depth + trill_depth * (0.5 + 0.5 * sin(TAU * trill_hz * u * dur))
		buf[j] += v * env * amp


## Steel-pan note: harmonic partials with a bright, fast-decaying attack.
func _pan(buf: PackedFloat32Array, start: int, f: float, amp: float) -> void:
	var m := int(0.6 * RATE)
	var n := buf.size()
	for i in m:
		var t := float(i) / RATE
		var env := minf(t / 0.003, 1.0) * exp(-t / 0.22)
		var ph := TAU * f * t
		var v := sin(ph) + 0.5 * sin(2.0 * ph) * exp(-t / 0.08) + 0.3 * sin(3.0 * ph + 0.3) * exp(-t / 0.05)
		buf[(start + i) % n] += v * env * amp


func _bass(buf: PackedFloat32Array, start: int, f: float, amp: float) -> void:
	var m := int(0.45 * RATE)
	var n := buf.size()
	for i in m:
		var t := float(i) / RATE
		var env := minf(t / 0.01, 1.0) * exp(-t / 0.25)
		buf[(start + i) % n] += sin(TAU * f * t) * env * amp


## Seamless loop: the last `fade` samples are cross-faded into the first ones.
static func _loopify(buf: PackedFloat32Array, fade: int) -> PackedFloat32Array:
	var n := buf.size() - fade
	var out := buf.slice(0, n)
	for i in fade:
		var w := float(i) / fade
		out[i] = buf[i] * w + buf[n + i] * (1.0 - w)
	return out


## Normalised (peak 0.9) 16-bit mono AudioStreamWAV.
static func _wav(buf: PackedFloat32Array, rate: int, loop: bool) -> AudioStreamWAV:
	var peak := 1.0e-6
	for v in buf:
		peak = maxf(peak, absf(v))
	var k := 0.9 / peak * 32767.0
	var data := PackedByteArray()
	data.resize(buf.size() * 2)
	for i in buf.size():
		data.encode_s16(i * 2, int(buf[i] * k))
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = rate
	w.stereo = false
	w.data = data
	if loop:
		w.loop_mode = AudioStreamWAV.LOOP_FORWARD
		w.loop_begin = 0
		w.loop_end = buf.size()
	return w
