def sub(f, pairs):
    s = open(f, encoding='utf8').read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, a)
        s = s.replace(a, b)
    open(f, 'w', encoding='utf8', newline='\n').write(s)
sub('FootRules.h', [
 ('return Wave == 1 ? 6 : Wave == 2 ? 9 : 12; }', 'return Wave == 1 ? 8 : Wave == 2 ? 12 : 16; }'),
 ('BetweenBalls = 0.32f;', 'BetweenBalls = 0.32f, RunningEvery = 2.2f;      // from the second wave on they also shoot while they run'),
])
sub('FootRules.cpp', [
 ('Rng.FRandRange(0.25f, 0.9f) : 0.3f;', 'Rng.FRandRange(0.5f, 1.5f) : 0.3f;'),
 ('		Turn(YawOf(E.Vel), 540.f);\n', '''		Turn(YawOf(E.Vel), 540.f);
		if (Wave >= 2 && E.Kind != EFootKind::Heavy && Phase == EFootPhase::Fight && Far < 4000.0 && (M.NextBall -= Dt) <= 0.f)
		{
			M.NextBall = RunningEvery * Rng.FRandRange(0.7f, 1.3f);
			if (Aiming() < MostAim && World.IsFree(E.Muzzle, Now.Eye)) ShootBack(I);
		}
'''),
])
