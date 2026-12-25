// Offline renders of the synthesised sound (Saved/AudioRender/*.wav) for listening and for
// Saved/Kritik/audio/audio_check.py. Run: Automation RunTests SpeedSeat.Audio
#include "FlightAudio.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
	constexpr float Sr = 48000.f;

	void WriteWav(const FString& Name, const TArray<float>& Interleaved, int32 Channels)
	{
		TArray<uint8> B;
		const int32 N = Interleaved.Num();
		auto U32 = [&](uint32 V) { B.Append(reinterpret_cast<uint8*>(&V), 4); };
		auto U16 = [&](uint16 V) { B.Append(reinterpret_cast<uint8*>(&V), 2); };
		B.Append(reinterpret_cast<const uint8*>("RIFF"), 4); U32(36 + N * 2);
		B.Append(reinterpret_cast<const uint8*>("WAVEfmt "), 8); U32(16); U16(1); U16(uint16(Channels)); U32(uint32(Sr)); U32(uint32(Sr) * Channels * 2); U16(uint16(Channels * 2)); U16(16);
		B.Append(reinterpret_cast<const uint8*>("data"), 4); U32(N * 2);
		for (float X : Interleaved) U16(uint16(int16(FMath::Clamp(X, -1.f, 1.f) * 32767.f)));
		const FString Dir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("AudioRender"));
		FFileHelper::SaveArrayToFile(B, *FPaths::Combine(Dir, Name + TEXT(".wav")));
	}

	void Stats(const TCHAR* Name, const TArray<float>& X)
	{
		double S = 0; float Pk = 0;
		for (float V : X) { S += V * V; Pk = FMath::Max(Pk, FMath::Abs(V)); }
		const double Rms = FMath::Sqrt(S / FMath::Max(1, X.Num()));
		UE_LOG(LogTemp, Display, TEXT("AUDIO %-28s rms %.4f (%.1f dBFS) peak %.3f"), Name, Rms, 20.0 * FMath::LogX(10.0, FMath::Max(Rms, 1e-9)), Pk);
	}

	/** Renders Seconds of the aircraft sound, calling Script(t, Params) every 10 ms. */
	template <typename F>
	TArray<float> RenderAircraft(float Seconds, uint32 Solo, F Script)
	{
		FAircraftSoundGen G(Sr);
		G.SoloMask = Solo;
		TArray<float> Out;
		const int32 Block = 480;
		const int32 Blocks = int32(Seconds * Sr / Block);
		Out.SetNumZeroed(Blocks * Block * 2);
		for (int32 b = 0; b < Blocks; ++b)
		{
			Script(b * Block / Sr, G.P);
			G.Render(Out.GetData() + b * Block * 2, Block);
		}
		return Out;
	}

	FAircraftSoundParams Cruise()
	{
		FAircraftSoundParams P;
		P.Rpm = 2400.f; P.Load = 0.75f; P.IasMs = 55.f; P.bOnGround = false; P.bCockpit = true;
		return P;
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioBedsTest, "SpeedSeat.Audio.Beds", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FAudioBedsTest::RunTest(const FString&)
{
	// Beds made of generated clips (constant level) at a low sample rate. Clips are never freed in the game, because
	// background reads may still use them; the same here.
	using namespace FlightAudio;
	const float TestRate = 1000.f;
	auto MakeClip = [&](float Seconds)
	{
		FClip* Clip = new FClip();
		Clip->N = int32(Seconds * TestRate);
		Clip->Bytes.SetNumUninitialized(int64(Clip->N) * 2);
		int16* Data = reinterpret_cast<int16*>(Clip->Bytes.GetData());
		for (int32 i = 0; i < Clip->N; ++i) Data[i] = 8192;   // 0.25
		Clip->S = Data;
		return Clip;
	};
	for (uint32 Seed = 1; Seed <= 5; ++Seed)
	{
		FRng R(Seed * 7919u);
		FGrainBed Bed;
		Bed.Init({ MakeClip(180.f), MakeClip(270.f), MakeClip(100.f) }, 1.f, 1.f, R, TestRate);
		const int32 NumSlots = Bed.Slots.Num();
		TestEqual(TEXT("sections of 180 + 270 + 100 s"), NumSlots, 6);
		TArray<TPair<const FClip*, int32>> Played;
		Played.Add({ Bed.A.Clip, Bed.A.Start });
		float Lowest = 1e9f, Highest = 0.f;
		for (int32 i = 0; i < int32(TestRate * 3600.f) && Played.Num() < NumSlots * 4; ++i)
		{
			const float Y = Bed.Next(R, TestRate);
			Lowest = FMath::Min(Lowest, Y);
			Highest = FMath::Max(Highest, Y);
			const TPair<const FClip*, int32> Now(Bed.A.Clip, Bed.A.Start);
			if (Now != Played.Last()) Played.Add(Now);
		}
		TestEqual(TEXT("four full rounds were played"), Played.Num(), NumSlots * 4);
		for (int32 Round = 0; Round + NumSlots <= Played.Num(); Round += NumSlots)
		{
			TSet<TPair<const FClip*, int32>> Unique;
			for (int32 k = 0; k < NumSlots; ++k) Unique.Add(Played[Round + k]);
			TestEqual(TEXT("every section once per round"), Unique.Num(), NumSlots);
		}
		TestTrue(TEXT("no gap in the sound"), Lowest > 0.24f);
		TestTrue(TEXT("crossfades are not louder than an equal-power sum"), Highest < 0.25f * 1.4143f + 0.001f);
	}
	// little material: short random pieces, also without gaps
	FRng R(5u);
	FGrainBed Short;
	Short.Init({ MakeClip(30.f) }, 1.f, 0.85f, R, TestRate);
	float Lowest = 1e9f;
	for (int32 i = 0; i < int32(TestRate * 600.f); ++i) Lowest = FMath::Min(Lowest, Short.Next(R, TestRate));
	TestTrue(TEXT("short clip plays without gaps"), Lowest > 0.24f);
	FGrainBed Empty;
	Empty.Init({}, 1.f, 1.f, R, TestRate);
	TestEqual(TEXT("no clip is silent"), Empty.Next(R, TestRate), 0.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioClipsTest, "SpeedSeat.Audio.Clips", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FAudioClipsTest::RunTest(const FString&)
{
	FlightAudio::FSampleBank& Bank = FlightAudio::FSampleBank::Get();
	Bank.LoadAll();
	// every clip of the list must load
	TArray<FString> Lines;
	const FString List = FPaths::Combine(FPaths::ProjectDir(), TEXT("Tools"), TEXT("audio_sources.tsv"));
	if (!TestTrue(TEXT("audio_sources.tsv can be read"), FFileHelper::LoadFileToStringArray(Lines, *List))) return false;
	int32 Checked = 0;
	bool bHeader = true;
	for (const FString& Line : Lines)
	{
		if (Line.IsEmpty() || Line.StartsWith(TEXT("#"))) continue;
		if (bHeader) { bHeader = false; continue; }
		FString Clip, Rest;
		if (!Line.Split(TEXT("\t"), &Clip, &Rest)) continue;
		const FlightAudio::FClip* Found = Bank.Find(*Clip);
		TestTrue(FString::Printf(TEXT("clip %s is loaded"), *Clip), Found && Found->N > 4800);
		++Checked;
	}
	TestTrue(TEXT("the list has at least 40 clips"), Checked >= 40);
	for (const TCHAR* Name : { TEXT("rooster_1"), TEXT("rooster_2") })
	{
		TestTrue(FString::Printf(TEXT("clip %s is loaded"), Name), Bank.Find(Name) != nullptr);
	}
	// and every set the game plays must have clips
	for (const TCHAR* Prefix : { TEXT("surf_beach_"), TEXT("surf_reef_"), TEXT("surf_cliff_"), TEXT("surf_lagoon_"), TEXT("waterfall_"), TEXT("jungle_day_"),
		TEXT("jungle_night_"), TEXT("village_day_"), TEXT("village_dawn_"), TEXT("village_night_"), TEXT("gull_call_"), TEXT("dog_"), TEXT("church_strike_") })
	{
		TestTrue(FString::Printf(TEXT("set %s* has clips"), Prefix), Bank.FindAll(Prefix).Num() > 0);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioCompressedTest, "SpeedSeat.Audio.Compressed", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FAudioCompressedTest::RunTest(const FString&)
{
	// two blocks by hand: 100, then codes 0 (small steps up) / 8 (small steps down); neighbouring blocks share an edge sample
	using namespace FlightAudio;
	FClip* Clip = new FClip();
	Clip->Bytes.SetNumZeroed(FClip::BlockBytes * 2);
	uint8* D = Clip->Bytes.GetData();
	D[0] = 100;                                                        // first sample 100, step index 0
	D[4] = 0x47;                                                       // codes 7 and 4
	FMemory::Memset(D + FClip::BlockBytes + 4, 0x88, FClip::BlockStep / 2);
	D[FClip::BlockBytes] = 0x18; D[FClip::BlockBytes + 1] = 0xFC;      // -1000
	Clip->Packed = D;
	Clip->N = FClip::BlockStep * 2 + 1;
	auto Is = [&](double Pos, float Want) { return FMath::Abs(Clip->At(Pos) * 32768.f - Want) < 0.01f; };
	TestTrue(TEXT("first sample"), Is(0.0, 100.f));
	TestTrue(TEXT("code 7 at step 7: +11"), Is(1.0, 111.f));
	TestTrue(TEXT("code 4 at step 16: +18"), Is(2.0, 129.f));
	TestTrue(TEXT("halfway between two samples"), Is(0.5, 105.5f));
	TestTrue(TEXT("second block starts with its own sample"), Is(double(FClip::BlockStep), -1000.f));
	TestTrue(TEXT("outside is silent"), Clip->At(-1.0) == 0.f && Clip->At(double(Clip->N)) == 0.f);

	// real recordings against their source, where Tools/out/audio exists (only on a computer that generated them)
	FSampleBank& Bank = FSampleBank::Get();
	Bank.LoadAll();
	int32 Compared = 0;
	for (const TPair<FName, FClip*>& P : Bank.Clips)
	{
		TArray64<uint8> W;
		const FString Path = FPaths::Combine(FPaths::ProjectDir(), TEXT("Tools"), TEXT("out"), TEXT("audio"), P.Key.ToString() + TEXT(".wav"));
		if (!P.Value->Packed || Compared >= 12 || !FPaths::FileExists(Path) || !FFileHelper::LoadFileToArray(W, *Path)) continue;
		const int64 Off = W.Num() - int64(P.Value->N) * 2;             // ffmpeg writes the samples last
		if (!TestTrue(FString::Printf(TEXT("%s has the length of its source"), *P.Key.ToString()), Off >= 44 && Off < 400)) continue;
		const int16* Src = reinterpret_cast<const int16*>(W.GetData() + Off);
		double Sig = 0.0, Err = 0.0;
		for (int32 i = 0; i + 1 < P.Value->N; i += 7)
		{
			Sig += double(Src[i]) * Src[i];
			Err += FMath::Square(double(P.Value->At(i)) * 32768.0 - Src[i]);
		}
		const double Snr = 10.0 * FMath::LogX(10.0, Sig / FMath::Max(Err, 1e-9));
		AddInfo(FString::Printf(TEXT("%s: signal to noise %.1f dB"), *P.Key.ToString(), Snr));
		TestTrue(FString::Printf(TEXT("%s sounds like its source"), *P.Key.ToString()), Snr > 12.0);
		++Compared;
	}
	AddInfo(FString::Printf(TEXT("%d recordings compared"), Compared));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioRenderTest, "SpeedSeat.Audio.Render", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FAudioRenderTest::RunTest(const FString&)
{
	FlightAudio::FSampleBank::Get().LoadAll();
	// layer levels in cruise (cockpit)
	static const TCHAR* LayerNames[] = { TEXT("layer_engine"), TEXT("layer_prop"), TEXT("layer_wind") };
	for (int32 i = 0; i < 3; ++i)
	{
		Stats(LayerNames[i], RenderAircraft(4.f, 1u << i, [](float, FAircraftSoundParams& P) { P = Cruise(); }));
	}
	TArray<float> A = RenderAircraft(4.f, ~0u, [](float, FAircraftSoundParams& P) { P = Cruise(); });
	Stats(TEXT("cruise_cockpit_all"), A);
	WriteWav(TEXT("cruise_cockpit"), A, 2);

	// 1: idle, run-up, take-off roll, lift-off
	A = RenderAircraft(40.f, ~0u, [](float T, FAircraftSoundParams& P)
	{
		P = FAircraftSoundParams();
		P.bCockpit = true;
		const float Thr = FMath::Clamp((T - 6.f) / 8.f, 0.f, 1.f);
		P.Load = Thr;
		P.Rpm = 700.f + Thr * 1650.f + FMath::Clamp(T - 14.f, 0.f, 20.f) * 15.f;
		const float Roll = FMath::Clamp(T - 12.f, 0.f, 30.f);
		P.GroundSpeedMs = FMath::Min(Roll * 2.2f, 40.f);
		P.IasMs = P.GroundSpeedMs;
		P.bOnGround = P.GroundSpeedMs < 29.f;
		P.bRunway = true;
	});
	Stats(TEXT("01_start_cockpit"), A);
	WriteWav(TEXT("01_start_cockpit"), A, 2);

	// 2: cruise, throttle back, windmilling descent
	A = RenderAircraft(30.f, ~0u, [](float T, FAircraftSoundParams& P)
	{
		P = Cruise();
		if (T > 12.f) { P.Load = 0.05f; P.Rpm = 1500.f; P.IasMs = 60.f + (T - 12.f) * 0.5f; }
	});
	Stats(TEXT("02_reise_sinkflug"), A);
	WriteWav(TEXT("02_reise_sinkflug"), A, 2);

	// 3: slow flight to the stall
	auto StallScript = [](float T, FAircraftSoundParams& P)
	{
		P = Cruise();
		P.Load = 0.15f; P.Rpm = 1600.f;
		P.IasMs = FMath::Max(55.f - T * 2.f, 23.f);
		P.AlphaDeg = FMath::Clamp(4.f + T, 0.f, 20.f);
		P.StallWarning = FMath::Clamp((T - 8.f) / 8.f, 0.f, 1.f);
		P.bStalled = T > 17.f && T < 20.f;
		if (T > 20.f) { P.IasMs = 30.f + (T - 20.f) * 5.f; P.StallWarning = 0.2f; P.AlphaDeg = 5.f; }
	};
	A = RenderAircraft(25.f, ~0u, StallScript);
	Stats(TEXT("03_stall"), A);
	WriteWav(TEXT("03_stall"), A, 2);
	A = RenderAircraft(25.f, 8u, StallScript);   // horn and buffet alone (bStalled from 17 s to 20 s)
	Stats(TEXT("03_stall_solo"), A);
	WriteWav(TEXT("03_stall_solo"), A, 2);

	// 4: flaps out, touchdown, roll-out (runway), second touchdown on grass
	A = RenderAircraft(30.f, ~0u, [](float T, FAircraftSoundParams& P)
	{
		P = Cruise();
		P.Load = 0.2f; P.Rpm = 1400.f; P.IasMs = 33.f;
		P.FlapRate = (T > 1.f && T < 4.f) ? 0.2f : 0.f;
		P.ClickCount = T > 1.f ? 1 : 0;
		if (T > 8.f)
		{
			P.bOnGround = true; P.bRunway = true; P.TouchdownCount = 1; P.TouchdownSink = 1.2f;
			P.Rpm = 800.f; P.Load = 0.f;
			P.GroundSpeedMs = FMath::Max(30.f - (T - 8.f) * 2.f, 0.f); P.IasMs = P.GroundSpeedMs; P.Brake = T > 12.f ? 0.6f : 0.f;
		}
		if (T > 22.f) { P.bRunway = false; P.TouchdownCount = 2; P.TouchdownSink = 2.8f; P.GroundSpeedMs = 15.f - (T - 22.f); P.IasMs = P.GroundSpeedMs; }
	});
	Stats(TEXT("04_landung"), A);
	WriteWav(TEXT("04_landung"), A, 2);

	// 5: exterior fly-by at 50 m/s, 30 m from the camera
	A = RenderAircraft(16.f, ~0u, [](float T, FAircraftSoundParams& P)
	{
		P = Cruise();
		P.bCockpit = false;
		const float X = (T - 8.f) * 50.f;
		P.DistanceM = FMath::Sqrt(X * X + 30.f * 30.f);
		const float Vr = 50.f * X / P.DistanceM;
		P.Doppler = 343.f / (343.f + Vr);
		P.Pan = FMath::Clamp(X / 60.f, -1.f, 1.f);
		P.AspectCos = -X / P.DistanceM;   // flies along +X, the camera stands at X = 0
	});
	Stats(TEXT("05_vorbeiflug_aussen"), A);
	WriteWav(TEXT("05_vorbeiflug_aussen"), A, 2);

	// 6: the same distance from five directions (30 m, no Doppler): directivity
	static const TCHAR* DirNames[] = { TEXT("06_richtung_0_vorn"), TEXT("06_richtung_45"), TEXT("06_richtung_90_seite"), TEXT("06_richtung_135"), TEXT("06_richtung_180_hinten") };
	float SideRms = 0.f, FrontRms = 0.f;
	for (int32 k = 0; k < 5; ++k)
	{
		const float Aspect = FMath::Cos(FMath::DegreesToRadians(45.f * k));
		A = RenderAircraft(5.f, ~0u, [Aspect](float, FAircraftSoundParams& P)
		{
			P = Cruise();
			P.bCockpit = false;
			P.DistanceM = 30.f;
			P.AspectCos = Aspect;
		});
		Stats(DirNames[k], A);
		WriteWav(DirNames[k], A, 2);
		double Sum = 0.0;
		const int32 From = A.Num() / 2;   // the first seconds settle
		for (int32 i = From; i < A.Num(); ++i) Sum += double(A[i]) * A[i];
		const float Rms = float(FMath::Sqrt(Sum / (A.Num() - From)));
		if (k == 0) FrontRms = Rms;
		if (k == 2) SideRms = Rms;
	}
	TestTrue(TEXT("outside, the aircraft is louder from the side than from the front"), SideRms > FrontRms * 1.2f);

	// 7: a damaged engine (cylinders drop out, knocking) and a dead one turned by the wind
	auto EngineRms = [&](const TCHAR* Name, float Rpm, float Damage, bool bDead)
	{
		TArray<float> X = RenderAircraft(6.f, 1u, [=](float, FAircraftSoundParams& P) { P = Cruise(); P.Rpm = Rpm; P.EngineDamage = Damage; P.bEngineDead = bDead; });
		Stats(Name, X);
		WriteWav(Name, X, 2);
		double Sum = 0.0;
		for (int32 i = X.Num() / 2; i < X.Num(); ++i) Sum += double(X[i]) * X[i];
		return float(FMath::Sqrt(Sum / (X.Num() / 2)));
	};
	const float Hurt = EngineRms(TEXT("07_motor_beschaedigt"), 1900.f, 0.5f, false), Dead = EngineRms(TEXT("07_motor_tot"), 500.f, 1.f, true);
	TestTrue(TEXT("a damaged engine is heard"), Hurt > 0.02f);
	TestTrue(TEXT("a dead engine only breathes and knocks"), Dead < Hurt * 0.5f);

	// ambience, one emitter each
	struct FAmb { EAmbientKind K; const TCHAR* Name; float Sec; float Hour; int32 Role; };
	const FAmb AmbOld[] = {
		
		
		
		{ EAmbientKind::DryForest, TEXT("amb_trockenwald"), 90.f, 14.f, 0 },
		{ EAmbientKind::Palms, TEXT("amb_palmen"), 60.f, 11.f, 0 },
		{ EAmbientKind::SurfReef, TEXT("amb_riff"), 90.f, 11.f, 0 },
		{ EAmbientKind::SurfBeach, TEXT("amb_strand"), 90.f, 11.f, 0 },
		{ EAmbientKind::SurfCliff, TEXT("amb_steilkueste"), 60.f, 11.f, 0 },
		{ EAmbientKind::SurfLagoon, TEXT("amb_lagune"), 45.f, 11.f, 0 },
		{ EAmbientKind::Waterfall, TEXT("amb_wasserfall"), 45.f, 11.f, 0 },
		{ EAmbientKind::Gulls, TEXT("amb_moewen"), 90.f, 11.f, 0 },
		{ EAmbientKind::Village, TEXT("amb_dorf_bar"), 150.f, 12.f, 0 },
		{ EAmbientKind::Village, TEXT("amb_dorf_tiere"), 90.f, 7.f, 1 },
		{ EAmbientKind::Village, TEXT("amb_dorf_arbeit"), 90.f, 10.f, 2 },
		{ EAmbientKind::Village, TEXT("amb_dorf_kirche"), 60.f, 11.99f, 3 },
	};
	// the audio critic's list: all kinds, 180 s day and night, jungle at dusk
	TArray<FAmb> Amb;
	static const TCHAR* KindNames[] = { TEXT("SurfReef"), TEXT("SurfBeach"), TEXT("SurfCliff"), TEXT("SurfLagoon"), TEXT("Jungle"), TEXT("DryForest"), TEXT("Palms"), TEXT("Village"), TEXT("Waterfall"), TEXT("Gulls") };
	static TArray<FString> NameStore;
	NameStore.Reset();
	for (int32 k = 0; k < 10; ++k)
	{
		NameStore.Add(FString::Printf(TEXT("amb_%s_tag"), KindNames[k]));
		NameStore.Add(FString::Printf(TEXT("amb_%s_nacht"), KindNames[k]));
	}
	NameStore.Add(TEXT("amb_Jungle_daemmerung"));
	for (int32 k = 0; k < 10; ++k)
	{
		Amb.Add({ EAmbientKind(k), *NameStore[k * 2], 180.f, 11.f, 0 });
		Amb.Add({ EAmbientKind(k), *NameStore[k * 2 + 1], 180.f, 23.f, 0 });
	}
	Amb.Add({ EAmbientKind::Jungle, *NameStore[20], 180.f, 18.5f, 0 });
	for (const FAmb& D : AmbOld) Amb.Add(D);
	for (const FAmb& D : Amb)
	{
		FAmbientSoundGen G(D.K, FCrc::StrCrc32(D.Name), D.Role, Sr);   // own seed per file
		TArray<float> M;
		M.SetNumZeroed(int32(D.Sec * Sr));
		const int32 Block = 480;
		for (int32 b = 0; b + Block <= M.Num(); b += Block)
		{
			G.Hour = D.Hour + b / Sr / 3600.f;
			G.Render(M.GetData() + b, Block);
		}
		Stats(D.Name, M);
		WriteWav(D.Name, M, 1);
	}
	return true;
}

#endif
