// Live round instruments drawn procedurally (no textures, no viewports).
// UV = 0..1 over the gauge quad, UV2.x = gauge id, COLOR.r = variant.
// Ids: 1 ASI, 2 attitude, 3 altimeter, 4 turn coordinator, 5 heading, 6 VSI, 7 tach,
//      8 fuel (small), 9 oil temp (small), 10 clock, 11 radio display (rectangular, aspect 4:1).
shader_type spatial;
render_mode cull_back, specular_schlick_ggx;

uniform float airspeed_kt = 0.0;
uniform float pitch_deg = 0.0;
uniform float roll_deg = 0.0;
uniform float altitude_ft = 0.0;
uniform float turn_rate = 0.0;     // deg/s, + right
uniform float slip = 0.0;          // ball deflection -1..1
uniform float heading_deg = 0.0;
uniform float vs_fpm = 0.0;
uniform float rpm = 0.0;
uniform float fuel = 0.8;          // 0..1
uniform float oil_temp = 0.55;     // 0..1
uniform float clock_s = 0.0;       // seconds since midnight

varying flat float gid;
varying flat float gvar;

const vec3 WHITE = vec3(0.92, 0.92, 0.9);
const vec3 FACE = vec3(0.02, 0.02, 0.022);

void vertex() {
	gid = UV2.x;
	gvar = COLOR.r;
}

float cov(float d) {
	float w = max(fwidth(d), 1e-4);
	return clamp(0.5 - d / w, 0.0, 1.0);
}

vec2 rot(vec2 p, float a) {
	float c = cos(a);
	float s = sin(a);
	return vec2(c * p.x - s * p.y, s * p.x + c * p.y);
}

float seg(vec2 p, vec2 a, vec2 b) {
	vec2 pa = p - a;
	vec2 ba = b - a;
	float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
	return length(pa - ba * h);
}

// Seven-segment glyph distance; q in cell units (x -0.5..0.5, y -1..1). Bits: a b c d e f g.
float glyph(vec2 q, int m) {
	float d = 1e3;
	if ((m & 1) != 0) { d = min(d, seg(q, vec2(-0.32, 0.9), vec2(0.32, 0.9))); }
	if ((m & 2) != 0) { d = min(d, seg(q, vec2(0.45, 0.78), vec2(0.45, 0.12))); }
	if ((m & 4) != 0) { d = min(d, seg(q, vec2(0.45, -0.12), vec2(0.45, -0.78))); }
	if ((m & 8) != 0) { d = min(d, seg(q, vec2(-0.32, -0.9), vec2(0.32, -0.9))); }
	if ((m & 16) != 0) { d = min(d, seg(q, vec2(-0.45, -0.12), vec2(-0.45, -0.78))); }
	if ((m & 32) != 0) { d = min(d, seg(q, vec2(-0.45, 0.78), vec2(-0.45, 0.12))); }
	if ((m & 64) != 0) { d = min(d, seg(q, vec2(-0.32, 0.0), vec2(0.32, 0.0))); }
	return d;
}

int digit_mask(int d) {
	if (d == 0) { return 63; }
	if (d == 1) { return 6; }
	if (d == 2) { return 91; }
	if (d == 3) { return 79; }
	if (d == 4) { return 102; }
	if (d == 5) { return 109; }
	if (d == 6) { return 125; }
	if (d == 7) { return 7; }
	if (d == 8) { return 127; }
	return 111;
}

// Distance to an n-digit number centred at c with glyph height h.
float number_d(vec2 p, vec2 c, float h, int value, int n) {
	float hh = h * 0.5;
	float adv = h * 0.66;
	float x0 = c.x - adv * float(n - 1) * 0.5;
	float d = 1e3;
	int v = value;
	for (int i = n - 1; i >= 0; i--) {
		vec2 q = (p - vec2(x0 + adv * float(i), c.y)) / hh;
		d = min(d, glyph(q, digit_mask(v % 10)) * hh);
		v /= 10;
	}
	return d - h * 0.075;
}

int ndigits(int v) {
	return v >= 100 ? 3 : (v >= 10 ? 2 : 1);
}

// Radial tick marks at angles a0 + k*step (clockwise from 12 o'clock), k = 0..n.
float ticks_d(vec2 p, float a0, float stp, int n, float r0, float r1) {
	float ang = atan(p.x, p.y);
	float rel = mod(ang - a0, 2.0 * PI);
	float k = clamp(floor(rel / stp + 0.5), 0.0, float(n));
	float d = 1e3;
	for (int i = 0; i < 3; i++) {
		float kk = i == 0 ? k : (i == 1 ? 0.0 : float(n));
		float a = a0 + kk * stp;
		vec2 dir = vec2(sin(a), cos(a));
		d = min(d, seg(p, dir * r0, dir * r1));
	}
	return d;
}

// Annular arc between clockwise angles a0..a1 and radii r0..r1 (distance, < 0 inside).
float arc_d(vec2 p, float a0, float a1, float r0, float r1) {
	float r = length(p);
	float ang = atan(p.x, p.y);
	float span = a1 - a0;
	float rel = mod(ang - a0, 2.0 * PI);
	float ad = rel <= span ? -min(rel, span - rel) * r : min(rel - span, 2.0 * PI - rel) * r;
	float rd = max(r0 - r, r - r1);
	return max(ad, rd);
}

// Tapered needle pointing at clockwise angle a.
float needle_d(vec2 p, float a, float len, float w, float tail) {
	vec2 q = rot(p, a);
	float t = clamp(q.y / len, 0.0, 1.0);
	return seg(q, vec2(0.0, -tail), vec2(0.0, len)) - w * (1.0 - 0.65 * t);
}

vec2 polar(float a, float r) {
	return vec2(sin(a), cos(a)) * r;
}

vec3 asi(vec2 p) {
	vec3 col = FACE;
	col = mix(col, WHITE, cov(arc_d(p, radians(20.0 + (40.0 - 40.0) * 1.95) - radians(3.0), radians(20.0 + 45.0 * 1.95), 0.66, 0.72)));
	col = mix(col, vec3(0.1, 0.75, 0.2), cov(arc_d(p, radians(20.0 + 8.0 * 1.95), radians(20.0 + 89.0 * 1.95), 0.72, 0.80)));
	col = mix(col, vec3(0.95, 0.8, 0.1), cov(arc_d(p, radians(20.0 + 89.0 * 1.95), radians(20.0 + 123.0 * 1.95), 0.72, 0.80)));
	vec2 red = polar(radians(20.0 + 123.0 * 1.95), 1.0);
	col = mix(col, vec3(0.9, 0.1, 0.08), cov(seg(p, red * 0.68, red * 0.86) - 0.022));
	col = mix(col, WHITE, cov(ticks_d(p, radians(20.0), radians(19.5), 16, 0.80, 0.88) - 0.012));
	col = mix(col, WHITE, cov(ticks_d(p, radians(20.0), radians(39.0), 8, 0.74, 0.88) - 0.02));
	for (int i = 0; i < 7; i++) {
		int kt = 40 + 20 * i;
		vec2 c = polar(radians(20.0 + float(kt - 40) * 1.95), 0.53);
		col = mix(col, WHITE, cov(number_d(p, c, 0.15, kt, ndigits(kt))));
	}
	float kt = clamp(airspeed_kt, 0.0, 200.0);
	float a = radians(kt < 40.0 ? kt * 0.5 : 20.0 + (kt - 40.0) * 1.95);
	col = mix(col, WHITE, cov(needle_d(p, a, 0.84, 0.045, 0.15)));
	return col;
}

vec3 attitude(vec2 p) {
	float h = -clamp(pitch_deg, -40.0, 40.0) * 0.025;
	vec2 q = rot(p, -radians(roll_deg));
	vec3 sky = vec3(0.12, 0.42, 0.82);
	vec3 gnd = vec3(0.42, 0.26, 0.11);
	vec3 col = mix(gnd, sky, cov(h - q.y));
	col = mix(col, WHITE, cov(abs(q.y - h) - 0.014));
	for (int i = -4; i <= 4; i++) {
		if (i == 0) {
			continue;
		}
		float y = h + float(i) * 0.125;
		float len = (i % 2 == 0) ? 0.2 : 0.1;
		if (abs(q.y) < 0.62) {
			col = mix(col, WHITE, cov(seg(q, vec2(-len, y), vec2(len, y)) - 0.01));
		}
	}
	// Bank pointer on the ball.
	vec2 t = q - vec2(0.0, 0.74);
	float tri = max(abs(t.x) * 1.7 + t.y, -t.y - 0.08);
	col = mix(col, WHITE, cov(tri));
	// Fixed bank scale.
	float bank_ang[9] = float[](-60.0, -30.0, -20.0, -10.0, 0.0, 10.0, 20.0, 30.0, 60.0);
	for (int i = 0; i < 9; i++) {
		vec2 d = polar(radians(bank_ang[i]), 1.0);
		float r1 = (abs(bank_ang[i]) == 30.0 || abs(bank_ang[i]) == 60.0) ? 0.96 : 0.9;
		col = mix(col, WHITE, cov(seg(p, d * 0.82, d * r1) - 0.016));
	}
	// Miniature airplane.
	vec3 orange = vec3(1.0, 0.55, 0.08);
	float ap = min(seg(p, vec2(-0.5, -0.02), vec2(-0.16, -0.02)), seg(p, vec2(0.16, -0.02), vec2(0.5, -0.02)));
	ap = min(ap, min(seg(p, vec2(-0.16, -0.02), vec2(0.0, -0.12)), seg(p, vec2(0.16, -0.02), vec2(0.0, -0.12))));
	col = mix(col, orange, cov(ap - 0.025));
	col = mix(col, orange, cov(length(p - vec2(0.0, -0.02)) - 0.035));
	return col;
}

vec3 altimeter(vec2 p) {
	vec3 col = FACE;
	col = mix(col, WHITE, cov(ticks_d(p, 0.0, radians(7.2), 49, 0.83, 0.9) - 0.01));
	col = mix(col, WHITE, cov(ticks_d(p, 0.0, radians(36.0), 9, 0.74, 0.9) - 0.022));
	float ang = atan(p.x, p.y);
	float k = mod(floor(mod(ang, 2.0 * PI) / radians(36.0) + 0.5), 10.0);
	col = mix(col, WHITE, cov(number_d(p, polar(k * radians(36.0), 0.58), 0.19, int(k), 1)));
	// Kollsman window.
	vec2 kw = p - vec2(0.52, -0.02);
	float box = max(abs(kw.x) - 0.17, abs(kw.y) - 0.07);
	col = mix(col, vec3(0.75), cov(box));
	col = mix(col, vec3(0.05), cov(number_d(p, vec2(0.52, -0.02), 0.075, 2992, 4)));
	float alt = altitude_ft;
	col = mix(col, WHITE, cov(needle_d(p, alt / 10000.0 * 2.0 * PI, 0.5, 0.07, 0.08)));
	col = mix(col, WHITE, cov(needle_d(p, alt / 1000.0 * 2.0 * PI, 0.84, 0.035, 0.15)));
	return col;
}

vec3 turn_coord(vec2 p) {
	vec3 col = FACE;
	float marks[4] = float[](90.0, 106.0, -90.0, -106.0);
	for (int i = 0; i < 4; i++) {
		vec2 d = polar(radians(marks[i]), 1.0);
		col = mix(col, WHITE, cov(seg(p, d * 0.70, d * 0.86) - 0.02));
	}
	// Inclinometer.
	vec2 tb = p - vec2(0.0, -0.46);
	float tube = length(max(abs(tb) - vec2(0.33, 0.0), 0.0)) - 0.075;
	col = mix(col, vec3(0.82, 0.8, 0.72), cov(tube));
	col = mix(col, FACE, cov(min(abs(tb.x - 0.09), abs(tb.x + 0.09)) - 0.008) * cov(tube));
	col = mix(col, vec3(0.02), cov(length(tb - vec2(clamp(slip, -1.0, 1.0) * 0.3, 0.0)) - 0.062));
	// Airplane symbol banks with the turn rate (standard rate = 15 deg on the dial).
	float bank = clamp(turn_rate / 3.0 * 16.0, -35.0, 35.0);
	vec2 q = rot(p, radians(bank));
	float ap = seg(q, vec2(-0.62, 0.0), vec2(0.62, 0.0)) - 0.035;
	ap = min(ap, length(q) - 0.1);
	ap = min(ap, seg(q, vec2(0.0, 0.0), vec2(0.0, 0.2)) - 0.025);
	col = mix(col, WHITE, cov(ap));
	return col;
}

vec3 heading_ind(vec2 p) {
	vec3 col = FACE;
	vec2 cp = rot(p, -radians(heading_deg));
	col = mix(col, WHITE, cov(ticks_d(cp, 0.0, radians(5.0), 71, 0.81, 0.88) - 0.009));
	col = mix(col, WHITE, cov(ticks_d(cp, 0.0, radians(10.0), 35, 0.75, 0.88) - 0.014));
	float cang = atan(cp.x, cp.y);
	int k = int(mod(floor(mod(cang, 2.0 * PI) / radians(30.0) + 0.5), 12.0));
	vec2 lp = rot(cp, float(k) * radians(30.0));
	vec2 c = vec2(0.0, 0.57);
	float d;
	if (k % 3 == 0) {
		int m = k == 0 ? 55 : (k == 3 ? 121 : (k == 6 ? 109 : 62));
		d = glyph((lp - c) / 0.11, m) * 0.11 - 0.017;
	} else {
		int v = k * 3;
		d = number_d(lp, c, 0.17, v, ndigits(v));
	}
	col = mix(col, k == 0 ? vec3(1.0, 0.35, 0.2) : WHITE, cov(d));
	// Fixed lubber line, 45-degree marks and airplane.
	vec3 orange = vec3(1.0, 0.55, 0.08);
	col = mix(col, orange, cov(seg(p, vec2(0.0, 0.72), vec2(0.0, 0.95)) - 0.02));
	for (int i = 1; i < 8; i++) {
		vec2 d2 = polar(radians(45.0 * float(i)), 1.0);
		col = mix(col, WHITE, cov(seg(p, d2 * 0.9, d2 * 0.97) - 0.015));
	}
	float ap = seg(p, vec2(0.0, -0.3), vec2(0.0, 0.28)) - 0.025;
	ap = min(ap, seg(p, vec2(-0.26, 0.05), vec2(0.26, 0.05)) - 0.025);
	ap = min(ap, seg(p, vec2(-0.11, -0.26), vec2(0.11, -0.26)) - 0.02);
	col = mix(col, orange, cov(ap));
	return col;
}

vec3 vsi(vec2 p) {
	vec3 col = FACE;
	float a0 = radians(-260.0);
	col = mix(col, WHITE, cov(ticks_d(p, a0, radians(8.5), 40, 0.82, 0.89) - 0.01));
	col = mix(col, WHITE, cov(ticks_d(p, a0, radians(42.5), 8, 0.74, 0.89) - 0.022));
	col = mix(col, WHITE, cov(number_d(p, polar(radians(-90.0), 0.58), 0.17, 0, 1)));
	for (int i = 1; i <= 3; i++) {
		int v = i * 5;
		col = mix(col, WHITE, cov(number_d(p, polar(radians(-90.0 + 42.5 * float(i)), 0.56), 0.15, v, ndigits(v))));
		col = mix(col, WHITE, cov(number_d(p, polar(radians(-90.0 - 42.5 * float(i)), 0.56), 0.15, v, ndigits(v))));
	}
	float a = radians(-90.0 + clamp(vs_fpm, -2000.0, 2000.0) / 2000.0 * 170.0);
	col = mix(col, WHITE, cov(needle_d(p, a, 0.84, 0.045, 0.15)));
	return col;
}

vec3 tach(vec2 p) {
	vec3 col = FACE;
	float a0 = radians(-135.0);
	float per = radians(270.0) / 3500.0;
	col = mix(col, vec3(0.1, 0.75, 0.2), cov(arc_d(p, a0 + 2100.0 * per, a0 + 2700.0 * per, 0.74, 0.84)));
	vec2 red = polar(a0 + 2700.0 * per, 1.0);
	col = mix(col, vec3(0.9, 0.1, 0.08), cov(seg(p, red * 0.7, red * 0.9) - 0.025));
	col = mix(col, WHITE, cov(ticks_d(p, a0, 100.0 * per, 35, 0.84, 0.9) - 0.01));
	col = mix(col, WHITE, cov(ticks_d(p, a0, 500.0 * per, 7, 0.76, 0.9) - 0.022));
	for (int i = 0; i <= 7; i++) {
		int v = i * 5;
		col = mix(col, WHITE, cov(number_d(p, polar(a0 + float(i) * 500.0 * per, 0.56), 0.16, v, ndigits(v))));
	}
	float a = a0 + clamp(rpm, 0.0, 3500.0) * per;
	col = mix(col, WHITE, cov(needle_d(p, a, 0.84, 0.05, 0.15)));
	return col;
}

vec3 small_gauge(vec2 p, float v, bool green) {
	vec3 col = FACE;
	float a0 = radians(-60.0);
	float a1 = radians(60.0);
	if (green) {
		col = mix(col, vec3(0.1, 0.75, 0.2), cov(arc_d(p, mix(a0, a1, 0.3), mix(a0, a1, 0.8), 0.66, 0.8)));
	} else {
		col = mix(col, vec3(0.9, 0.1, 0.08), cov(arc_d(p, a0, mix(a0, a1, 0.08), 0.66, 0.8)));
	}
	col = mix(col, WHITE, cov(ticks_d(p, a0, (a1 - a0) / 4.0, 4, 0.66, 0.86) - 0.03));
	vec2 piv = vec2(0.0, -0.35);
	col = mix(col, WHITE, cov(needle_d(p - piv, mix(a0, a1, clamp(v, 0.0, 1.0)), 1.05, 0.06, 0.0)));
	col = mix(col, vec3(0.2), cov(length(p - piv) - 0.1));
	return col;
}

vec3 clock_face(vec2 p) {
	vec3 col = FACE;
	col = mix(col, WHITE, cov(ticks_d(p, 0.0, radians(6.0), 59, 0.84, 0.9) - 0.01));
	col = mix(col, WHITE, cov(ticks_d(p, 0.0, radians(30.0), 11, 0.72, 0.9) - 0.03));
	float s = mod(clock_s, 43200.0);
	col = mix(col, WHITE, cov(needle_d(p, s / 43200.0 * 2.0 * PI, 0.5, 0.06, 0.05)));
	col = mix(col, WHITE, cov(needle_d(p, mod(s, 3600.0) / 3600.0 * 2.0 * PI, 0.8, 0.04, 0.05)));
	col = mix(col, vec3(0.9, 0.15, 0.1), cov(needle_d(p, mod(s, 60.0) / 60.0 * 2.0 * PI, 0.85, 0.015, 0.2)));
	return col;
}

vec3 radio(vec2 uv, int variant) {
	vec2 p = vec2((uv.x - 0.5) * 4.0, 0.5 - uv.y);
	vec3 col = vec3(0.02, 0.05, 0.03);
	vec3 lcd = vec3(0.35, 1.0, 0.45);
	int a = 12280;
	int b = 11830;
	if (variant == 1) {
		a = 11810;
		b = 11370;
	} else if (variant == 2) {
		a = 11150;
		b = 10970;
	} else if (variant == 3) {
		a = 1200;
		b = 0;
	}
	float d = 1e3;
	if (variant == 3) {
		d = number_d(p, vec2(-0.2, 0.0), 0.55, a, 4);
	} else {
		d = min(number_d(p, vec2(-0.95, 0.0), 0.5, a, 5), number_d(p, vec2(0.95, 0.0), 0.5, b, 5));
		d = min(d, length(p - vec2(-0.95 + 0.33 * 0.5 * 1.0, -0.25)) - 0.035);
		d = min(d, length(p - vec2(0.95 + 0.33 * 0.5 * 1.0, -0.25)) - 0.035);
	}
	col = mix(col, lcd, cov(d));
	return col;
}

void fragment() {
	int id = int(gid + 0.5);
	vec3 col;
	float glow = 0.0;
	if (id == 11) {
		col = radio(UV, int(gvar * 4.0 + 0.5));
		glow = 1.0;
	} else {
		vec2 p = vec2(UV.x * 2.0 - 1.0, 1.0 - UV.y * 2.0);
		float r = length(p);
		if (r > 1.0) {
			discard;
		}
		vec2 g = p / 0.9;   // dial coordinates inside the bezel
		if (id == 1) {
			col = asi(g);
		} else if (id == 2) {
			col = attitude(g);
		} else if (id == 3) {
			col = altimeter(g);
		} else if (id == 4) {
			col = turn_coord(g);
		} else if (id == 5) {
			col = heading_ind(g);
		} else if (id == 6) {
			col = vsi(g);
		} else if (id == 7) {
			col = tach(g);
		} else if (id == 8) {
			col = small_gauge(g, fuel, false);
		} else if (id == 9) {
			col = small_gauge(g, oil_temp, true);
		} else {
			col = clock_face(g);
		}
		col = mix(col, FACE, cov(length(g - vec2(0.0)) - 0.06) * (id == 2 ? 0.0 : 1.0));
		float inside = cov(r - 0.9);
		glow = inside * 0.55;
		col = mix(vec3(0.07, 0.07, 0.075) + 0.06 * smoothstep(0.93, 1.0, r) * max(p.y, 0.0), col, inside);
	}
	ALBEDO = col;
	EMISSION = col * glow;
	ROUGHNESS = 0.25;
	SPECULAR = 0.35;
}
