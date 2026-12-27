"""The mown strip of the airfield as shader code: 1 on it, 0 outside, soft over 4 m. In metres in the frame of the runway, the same shape as
the ground decal of the airport. Used by the blades (build_field_grass.py) and the grass cards (build_level.py). %s = world position in cm."""
MOWN = """float2 rq = (%s) * 0.01 - float2(-650.0, -2700.0);
float rAlong = dot(rq, float2(0.8660, 0.5)), rAcross = dot(rq, float2(-0.5, 0.8660));
float mown = max((1.0 - smoothstep(52.0, 56.0, abs(rAcross))) * (1.0 - smoothstep(700.0, 706.0, abs(rAlong))),
                 (1.0 - smoothstep(164.0, 168.0, abs(rAlong + 352.5))) * (1.0 - smoothstep(66.0, 70.0, abs(rAcross + 100.0))));
"""
