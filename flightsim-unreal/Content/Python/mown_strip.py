"""The mown strip of the airfield as shader code: 1 on it, 0 outside, ragged, soft over 8 m. In metres in the frame of the runway, the same shape as
the ground decal of the airport. Used by the blades (build_field_grass.py) and the grass cards (build_level.py). %s = world position in cm."""
MOWN = """float2 rq = (%s) * 0.01 - float2(-650.0, -2700.0);
float rAlong = dot(rq, float2(0.8660, 0.5)), rAcross = dot(rq, float2(-0.5, 0.8660));
// ragged edge, the same wobble as the ground decal (MOWN in kit.py)
float edgeW = 4.5 * sin(rAlong * 0.043 + sign(rAcross) * 1.7) + 2.6 * sin(rAlong * 0.117 + sign(rAcross) * 0.6 + 1.3) + 1.4 * sin(rAlong * 0.31 + 2.1);
float edgeA = 3.5 * sin(rAlong * 0.071 + 0.4) + 2.0 * sin(rAcross * 0.13 + rAlong * 0.09 + 1.1);
float mown = max((1.0 - smoothstep(46.0 + edgeW, 54.0 + edgeW, abs(rAcross))) * (1.0 - smoothstep(700.0, 706.0, abs(rAlong))),
                 (1.0 - smoothstep(156.0 + edgeA, 164.0 + edgeA, abs(rAlong + 352.5))) * (1.0 - smoothstep(59.0 + edgeA, 67.0 + edgeA, abs(rAcross + 100.0))));
"""
