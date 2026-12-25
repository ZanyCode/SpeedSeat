#include "FlightAudio.h"
#include "JetSound.h"
#include "ToySound.h"
#include "Async/Async.h"
#include "Async/MappedFileHandle.h"
#include "GenericPlatform/GenericPlatformFile.h"
#include "HAL/PlatformFileManager.h"

#include "Camera/PlayerCameraManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#include "HAL/FileManager.h"
#include "Misc/Paths.h"
#include "Sound/SoundAttenuation.h"

using namespace FlightAudio;

namespace FlightAudio
{
	float GTimeOfDayHours = 11.f;

	static FString AudioSettingsPath() { return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini")); }

	FVolumes& FVolumes::Get()
	{
		static FVolumes V;
		static bool bLoaded = false;
		if (!bLoaded)
		{
			bLoaded = true;
			V.Load();
		}
		return V;
	}

	void FVolumes::Load()
	{
		FConfigFile C;
		C.Read(AudioSettingsPath());
		auto G = [&](const TCHAR* K, float& Val)
		{
			FString S;
			if (C.GetString(TEXT("audio"), K, S)) Val = FMath::Clamp(FCString::Atof(*S), 0.f, 1.f);
		};
		G(TEXT("master"), Master);
		G(TEXT("engine"), Engine);
		G(TEXT("effects"), Effects);
		G(TEXT("ambience"), Ambience);
		G(TEXT("ui"), Ui);
	}

	void FVolumes::Save() const
	{
		FConfigFile C;
		C.Read(AudioSettingsPath());
		auto S = [&](const TCHAR* K, float Val) { C.SetString(TEXT("audio"), K, *FString::Printf(TEXT("%.2f"), Val)); };
		S(TEXT("master"), Master);
		S(TEXT("engine"), Engine);
		S(TEXT("effects"), Effects);
		S(TEXT("ambience"), Ambience);
		S(TEXT("ui"), Ui);
		C.Dirty = true;
		C.Write(AudioSettingsPath());
	}

	static void Norm(FBiquad& B, float B0, float B1, float B2, float A0, float A1, float A2)
	{
		B.B0 = B0 / A0; B.B1 = B1 / A0; B.B2 = B2 / A0; B.A1 = A1 / A0; B.A2 = A2 / A0;
	}

	void FBiquad::Lp(float F, float Q, float Sr)
	{
		F = FMath::Clamp(F, 10.f, Sr * 0.45f);
		const float W = 2.f * PI * F / Sr, Cs = FMath::Cos(W), Al = FMath::Sin(W) / (2.f * Q);
		Norm(*this, (1 - Cs) * 0.5f, 1 - Cs, (1 - Cs) * 0.5f, 1 + Al, -2 * Cs, 1 - Al);
	}
	void FBiquad::Hp(float F, float Q, float Sr)
	{
		F = FMath::Clamp(F, 10.f, Sr * 0.45f);
		const float W = 2.f * PI * F / Sr, Cs = FMath::Cos(W), Al = FMath::Sin(W) / (2.f * Q);
		Norm(*this, (1 + Cs) * 0.5f, -(1 + Cs), (1 + Cs) * 0.5f, 1 + Al, -2 * Cs, 1 - Al);
	}
	void FBiquad::Bp(float F, float Q, float Sr)
	{
		F = FMath::Clamp(F, 10.f, Sr * 0.45f);
		const float W = 2.f * PI * F / Sr, Cs = FMath::Cos(W), Al = FMath::Sin(W) / (2.f * Q);
		Norm(*this, Al, 0.f, -Al, 1 + Al, -2 * Cs, 1 - Al);
	}
	void FBiquad::Peak(float F, float Q, float Db, float Sr)
	{
		F = FMath::Clamp(F, 10.f, Sr * 0.45f);
		const float A = FMath::Pow(10.f, Db / 40.f);
		const float W = 2.f * PI * F / Sr, Cs = FMath::Cos(W), Al = FMath::Sin(W) / (2.f * Q);
		Norm(*this, 1 + Al * A, -2 * Cs, 1 - Al * A, 1 + Al / A, -2 * Cs, 1 - Al / A);
	}
	void FResonator::Set(float F, float Tau, float Sr)
	{
		const float Rr = FMath::Exp(-1.f / (Tau * Sr));
		const float W = 2.f * PI * F / Sr;
		C1 = 2.f * Rr * FMath::Cos(W);
		C2 = -Rr * Rr;
		G = FMath::Sin(W);
	}

	static float SoftClip(float X)
	{
		X = FMath::Clamp(X, -3.f, 3.f);
		return X * (27.f + X * X) / (27.f + 9.f * X * X);
	}
	static float Frac(float X) { return X - FMath::FloorToFloat(X); }
	/** Band-limited sawtooth step correction (polyBLEP): no aliasing tones above 20 kHz. */
	static float Blep(float T, float Dt)
	{
		if (T < Dt) { T /= Dt; return T + T - T * T - 1.f; }
		if (T > 1.f - Dt) { T = (T - 1.f) / Dt; return T * T + T + T + 1.f; }
		return 0.f;
	}
	static float Env(float T, float D, float A, float Rl) { return FMath::Clamp(FMath::Min(T / A, (D - T) / Rl), 0.f, 1.f); }
	static float MidiHz(int32 M) { return 440.f * FMath::Pow(2.f, (M - 69) / 12.f); }
}

// ======================================================================= recordings ===

namespace FlightAudio
{
	void FClip::Touch(int64 From, int64 Count) const
	{
		const int64 End = FMath::Min<int64>(From + Count, N);
		volatile int16 Sink = 0;
		// one read per 4 KB page
		if (S) for (int64 i = FMath::Max<int64>(From, 0); i < End; i += 2048) Sink = S[i];
		else for (int64 i = FMath::Max<int64>(From, 0); i < End; i += BlockStep * 3) Sink = Packed[i / BlockStep * BlockBytes];
		(void)Sink;
	}

	const int16* FClip::Block(int32 Index) const
	{
		static const int16 Steps[89] = { 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66,
			73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724,
			796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358,
			5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767 };
		static const int8 StepMove[8] = { -1, -1, -1, -1, 2, 4, 6, 8 };
		// Voices read forwards, so a block is decoded once per 43 ms and voice. Clips are never freed: a pointer is a safe key.
		struct FSlot { const FClip* Clip = nullptr; int32 Index = -1; uint32 Used = 0; int16 Pcm[BlockStep + 1]; };
		static constexpr int32 NumSlots = 64;
		thread_local TUniquePtr<FSlot[]> Cache;
		thread_local uint32 Clock = 0;
		thread_local int32 LastSlot = 0;
		if (!Cache) Cache = MakeUnique<FSlot[]>(NumSlots);
		if (Cache[LastSlot].Clip == this && Cache[LastSlot].Index == Index) return Cache[LastSlot].Pcm;
		++Clock;
		int32 Oldest = 0;
		for (int32 k = 0; k < NumSlots; ++k)
		{
			if (Cache[k].Clip == this && Cache[k].Index == Index)
			{
				Cache[k].Used = Clock;
				LastSlot = k;
				return Cache[k].Pcm;
			}
			if (Cache[k].Used < Cache[Oldest].Used) Oldest = k;
		}
		FSlot& Out = Cache[Oldest];
		Out.Clip = this;
		Out.Index = Index;
		Out.Used = Clock;
		LastSlot = Oldest;
		const uint8* D = Packed + int64(Index) * BlockBytes;
		int32 Value = int16(uint16(D[0]) | (uint16(D[1]) << 8));
		int32 Step = FMath::Min<int32>(D[2], 88);
		Out.Pcm[0] = int16(Value);
		for (int32 i = 0; i < BlockStep; ++i)
		{
			const int32 Code = (D[4 + i / 2] >> ((i & 1) * 4)) & 15;
			const int32 St = Steps[Step];
			const int32 Diff = (St >> 3) + ((Code & 4) ? St : 0) + ((Code & 2) ? St >> 1 : 0) + ((Code & 1) ? St >> 2 : 0);
			Value = FMath::Clamp((Code & 8) ? Value - Diff : Value + Diff, -32768, 32767);
			Step = FMath::Clamp(Step + StepMove[Code & 7], 0, 88);
			Out.Pcm[i + 1] = int16(Value);
		}
		return Out.Pcm;
	}

	void FClip::TouchAsync(int64 From, int64 Count) const
	{
		// clips are never freed, so the task may outlive the voice that asked for it
		Async(EAsyncExecution::ThreadPool, [this, From, Count]() { Touch(From, Count); });
	}

	FSampleBank& FSampleBank::Get()
	{
		static FSampleBank* Bank = new FSampleBank();   // never deleted: voices and tasks may still read at shutdown
		return *Bank;
	}

	TArray<const FClip*> FSampleBank::FindAll(const TCHAR* Prefix) const
	{
		TArray<FString> Names;
		for (const TPair<FName, FClip*>& P : Clips)
		{
			const FString Name = P.Key.ToString();
			// a set is <Prefix><number>: "waterfall_" must not pick up the old clip "waterfall_rapids"
			if (Name.StartsWith(Prefix) && Name.Mid(FCString::Strlen(Prefix)).IsNumeric() && P.Value->N > 48000 / 10) Names.Add(Name);
		}
		Names.Sort();
		TArray<const FClip*> Out;
		for (const FString& Name : Names) Out.Add(Clips.FindRef(FName(*Name)));
		return Out;
	}

	void FSampleBank::LoadAll()
	{
		if (bLoaded) return;
		bLoaded = true;
		const FString Dir = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), TEXT("audio"));
		TArray<FString> Files;
		IFileManager::Get().FindFiles(Files, *FPaths::Combine(Dir, TEXT("*.ssad")), true, false);
		TArray<FString> Wavs;
		IFileManager::Get().FindFiles(Wavs, *FPaths::Combine(Dir, TEXT("*.wav")), true, false);
		for (const FString& W : Wavs) if (!Files.Contains(FPaths::ChangeExtension(W, TEXT("ssad")))) Files.Add(W);
		int32 Mapped = 0;
		int64 InRam = 0;
		for (const FString& F : Files)
		{
			const FString Path = FPaths::Combine(Dir, F);
			FClip* Clip = new FClip();
			const uint8* Data = nullptr;
			int64 Size = 0;
			IMappedFileHandle* Handle = nullptr;
			IMappedFileRegion* Region = nullptr;
			FOpenMappedResult Res = FPlatformFileManager::Get().GetPlatformFile().OpenMappedEx(*Path);
			if (Res.HasValue())
			{
				Handle = Res.StealValue().Release();
				Region = Handle ? Handle->MapRegion(0, Handle->GetFileSize()) : nullptr;
				if (Region)
				{
					Data = Region->GetMappedPtr();
					Size = Region->GetMappedSize();
				}
			}
			if (!Data)
			{
				delete Region;
				delete Handle;
				Region = nullptr;
				Handle = nullptr;
				if (!FFileHelper::LoadFileToArray(Clip->Bytes, *Path))
				{
					delete Clip;
					continue;
				}
				Data = Clip->Bytes.GetData();
				Size = Clip->Bytes.Num();
			}
			if (F.EndsWith(TEXT(".ssad")))
			{
				// "SSAD", then uint32: version, samples, sample rate, samples per block, blocks
				uint32 H[6] = {};
				if (Size >= 24) FMemory::Memcpy(H, Data, 24);
				const bool bOk = H[0] == 0x44415353 && H[1] == 1 && H[2] <= uint32(MAX_int32) && H[4] == uint32(FClip::BlockStep + 1)
					&& int64(H[5]) * FClip::BlockStep + 1 >= int64(H[2]) && 24 + int64(H[5]) * FClip::BlockBytes <= Size;
				if (!bOk)
				{
					UE_LOG(LogTemp, Warning, TEXT("Sound recording skipped (damaged .ssad file): %s"), *F);
					delete Region;
					delete Handle;
					delete Clip;
					continue;
				}
				Clip->Packed = Data + 24;
				Clip->N = int32(H[2]);
				if (Region) ++Mapped;
				else InRam += Size;
				Clips.Add(FName(*FPaths::GetBaseFilename(F)), Clip);
				continue;
			}
			// minimal RIFF parser: find "fmt " and "data"; only PCM 16 bit mono is accepted
			int64 P = 12, DataOff = -1, DataLen = 0;
			uint16 Format = 0, Channels = 0, Bits = 0;
			auto U16 = [&](int64 O) { uint16 V; FMemory::Memcpy(&V, Data + O, 2); return V; };
			auto U32 = [&](int64 O) { uint32 V; FMemory::Memcpy(&V, Data + O, 4); return V; };
			while (Size >= 44 && P + 8 <= Size)
			{
				const uint32 Id = U32(P);
				const int64 Len = U32(P + 4);
				if (Id == 0x20746d66 /* "fmt " */ && P + 24 <= Size)
				{
					Format = U16(P + 8);
					Channels = U16(P + 10);
					Bits = U16(P + 22);
				}
				if (Id == 0x61746164 /* "data" */)
				{
					DataOff = P + 8;
					DataLen = FMath::Min(Len, Size - DataOff);
					break;
				}
				P += 8 + Len + (Len & 1);
			}
			if (DataOff < 0 || (Format != 1 && Format != 0xFFFE) || Channels != 1 || Bits != 16 || (DataOff & 1))
			{
				UE_LOG(LogTemp, Warning, TEXT("Sound recording skipped (not 16 bit mono PCM): %s"), *F);
				delete Region;
				delete Handle;
				delete Clip;
				continue;
			}
			Clip->S = reinterpret_cast<const int16*>(Data + DataOff);
			Clip->N = int32(FMath::Min<int64>(DataLen / 2, MAX_int32));
			if (Region) ++Mapped;
			else InRam += Size;
			Clips.Add(FName(*FPaths::GetBaseFilename(F)), Clip);   // handle and region stay open on purpose
		}
		UE_LOG(LogTemp, Display, TEXT("Sound recordings: %d (%d memory-mapped, %.0f MB in RAM)"), Clips.Num(), Mapped, InRam / 1048576.0);
	}

	void FGrainBed::Init(const TArray<const FClip*>& InClips, float InGain, float InRate, FRng& R, float Sr)
	{
		Slots.Reset();
		Bag.Reset();
		Gain = InGain;
		Rate = InRate;
		for (const FClip* Clip : InClips)
		{
			if (!Clip) continue;
			const int32 Num = FMath::Max(1, FMath::RoundToInt(Clip->N / (Sr * 90.f)));
			for (int32 k = 0; k < Num; ++k)
			{
				FSlot Sl;
				Sl.Clip = Clip;
				Sl.Start = int32(int64(Clip->N) * k / Num);
				Sl.Len = int32(int64(Clip->N) * (k + 1) / Num) - Sl.Start;
				Slots.Add(Sl);
			}
		}
		if (!IsSet()) return;
		A = Draw(R, Sr);
		// first section: start somewhere in its first half, so neighbouring emitters do not start alike
		PosA = Long() ? A.Start + R.F() * 0.5 * A.Len : double(A.Start);
		Left = PlayFrames(A, PosA, R, Sr);
		A.Clip->Touch(int64(PosA), int64(Sr * 3.f));
		A.Clip->TouchAsync(int64(PosA), int64(Left * Rate + Sr * 6.f));
	}

	FGrainBed::FSlot FGrainBed::Draw(FRng& R, float Sr)
	{
		if (!Long())
		{
			FSlot Sl = Slots[R.Int(0, Slots.Num() - 1)];
			Sl.Start += int32(R.F() * FMath::Max(Sl.Len - int32(Sr * 16.f), 1));
			return Sl;
		}
		if (Bag.Num() == 0)
		{
			for (int32 i = 0; i < Slots.Num(); ++i) Bag.Add(i);
			for (int32 i = Bag.Num() - 1; i > 0; --i) Bag.Swap(i, R.Int(0, i));
			// a new round must not start with the section that is still playing
			const FSlot& First = Slots[Bag.Last()];
			if (First.Clip == A.Clip && First.Start == A.Start) Bag.Swap(Bag.Num() - 1, 0);
		}
		return Slots[Bag.Pop()];
	}

	int32 FGrainBed::PlayFrames(const FSlot& Sl, double Pos, FRng& R, float Sr) const
	{
		// output frames until the crossfade starts; the crossfade still needs its length from this section
		const double FadeS = Long() ? 4.0 : 1.5;
		const double End = Long() ? double(Sl.Start) + Sl.Len : double(Sl.Clip->N) - 2.0;
		const double Room = FMath::Max((End - Pos) / Rate - FadeS * Sr, 0.0);
		return int32(Long() ? Room : FMath::Min(Room, double(R.Range(5.f, 14.f) * Sr)));
	}

	float FGrainBed::Next(FRng& R, float Sr)
	{
		if (!A.Clip) return 0.f;
		if (!bFading && !bNextReady && Left < int32(Sr * 10.f))
		{
			// choose the next section early and read it in the background
			B = Draw(R, Sr);
			PosB = B.Start;
			bNextReady = true;
			B.Clip->TouchAsync(B.Start, Long() ? int64(B.Len) : int64(Sr * 18.f));
		}
		if (Left <= 0 && !bFading)
		{
			bFading = true;
			Fade = 1.f;
		}
		float Y = A.Clip->At(PosA) * FMath::Sqrt(FMath::Clamp(Fade, 0.f, 1.f));
		if (bFading)
		{
			Y += B.Clip->At(PosB) * FMath::Sqrt(FMath::Clamp(1.f - Fade, 0.f, 1.f));
			PosB += Rate;
			Fade -= 1.f / ((Long() ? 4.f : 1.5f) * Sr);
		}
		PosA += Rate;
		--Left;
		if (bFading && Fade <= 0.f)
		{
			A = B;
			PosA = PosB;
			bFading = bNextReady = false;
			Fade = 1.f;
			Left = PlayFrames(A, PosA, R, Sr);
		}
		return Y * Gain;
	}

	void FBellStrikes::Toll(int32 Strikes, FRng& R)
	{
		if (Srcs.Num() == 0) return;
		for (const FClip* Clip : Srcs) Clip->TouchAsync(0, Clip->N);
		Left = Strikes;
		Wait = 0.5f;
		Gap = R.Range(2.5f, 3.f);   // a clock strikes evenly
	}

	float FBellStrikes::Next(FRng& R, float Dt)
	{
		if (Left > 0)
		{
			Wait -= Dt;
			if (Wait <= 0.f)
			{
				const FClip* Clip = Srcs[0];
				do { Clip = Srcs[R.Int(0, Srcs.Num() - 1)]; } while (Clip == Last && Srcs.Num() > 1);
				Last = Clip;
				// a free voice, otherwise the oldest one (it has almost faded out)
				FVoice* Best = &V[0];
				for (FVoice& Vc : V)
				{
					if (!Vc.Clip) { Best = &Vc; break; }
					if (Vc.Pos > Best->Pos) Best = &Vc;
				}
				*Best = { Clip, 0.0, R.Range(0.996f, 1.004f), Gain * R.Range(0.85f, 1.f) };
				--Left;
				Wait = Gap + R.Range(-0.04f, 0.04f);
			}
		}
		float Y = 0.f;
		for (FVoice& Vc : V)
		{
			if (!Vc.Clip) continue;
			Y += Vc.Clip->At(Vc.Pos) * Vc.G;
			Vc.Pos += Vc.Rate;
			if (int32(Vc.Pos) + 1 >= Vc.Clip->N) Vc.Clip = nullptr;
		}
		return Y;
	}

	float FOneShots::Next(FRng& R, float Dt)
	{
		if (Srcs.Num() == 0) return 0.f;
		if (!Cur)
		{
			Wait -= Dt;
			if (Wait > 0.f) return 0.f;
			if (GroupLeft <= 0) GroupLeft = R.Int(1, MaxGroup);
			do { Cur = Srcs[R.Int(0, Srcs.Num() - 1)]; } while (Cur == Last && Srcs.Num() > 1);
			Last = Cur;
			Pos = 0.0;
			Rate = R.Range(0.94f, 1.06f);
			G = Gain * R.Range(0.55f, 1.f);
		}
		if (int32(Pos) + 1 >= Cur->N)
		{
			Cur = nullptr;
			Wait = --GroupLeft > 0 ? R.Range(0.15f, 0.9f) : R.Range(MinWait, MaxWait);
			return 0.f;
		}
		const float Y = Cur->At(Pos) * G;
		Pos += Rate;
		return Y;
	}
}

// ======================================================================= aircraft ===

FAircraftSoundGen::FAircraftSoundGen(float InSampleRate) : Sr(InSampleRate), Dt(1.f / InSampleRate)
{
	Ex[0].Set(88.f, 0.030f, Sr);
	Ex[1].Set(176.f, 0.018f, Sr);
	Ex[2].Set(300.f, 0.010f, Sr);
	Ex[3].Set(640.f, 0.005f, Sr);
	Ex[4].Set(1500.f, 0.0025f, Sr);
	BodyLp.Lp(500.f, 0.7f, Sr);
	RaspHp.Hp(2500.f, 0.7f, Sr);
	SlapBp.Bp(1100.f, 0.8f, Sr);
	WindLo.Lp(180.f, 0.7f, Sr);
	BuffetLp.Lp(120.f, 0.7f, Sr);
	RattleBp.Bp(260.f, 1.2f, Sr);
	RollLp2.Lp(140.f, 0.7f, Sr);
	HornBp1.Bp(1650.f, 3.f, Sr);
	HornBp2.Bp(3300.f, 4.f, Sr);
	FlapLp.Lp(1800.f, 0.7f, Sr);
	ScreechBp.Bp(2200.f, 2.f, Sr);
	ClickHp.Hp(1800.f, 0.7f, Sr);
	CrashLp.Lp(900.f, 0.7f, Sr);
	CabinBoom.Peak(115.f, 1.2f, 4.5f, Sr);
	OutHp[0].Hp(28.f, 0.7f, Sr);
	OutHp[1].Hp(28.f, 0.7f, Sr);
}

void FAircraftSoundGen::UpdateBlock(float BlockDt)
{
	auto K = [&](float Tau) { return 1.f - FMath::Exp(-BlockDt / Tau); };
	const float RpmT = P.bCrashed ? 0.f : P.Rpm;
	RpmS += (RpmT - RpmS) * K(P.bCrashed ? 0.9f : 0.12f);
	LoadS += (P.Load - LoadS) * K(0.12f);
	IasS += (P.IasMs - IasS) * K(0.2f);
	DopS += (FMath::Clamp(P.Doppler, 0.6f, 1.6f) - DopS) * K(0.05f);
	DistS += (FMath::Max(P.DistanceM, 1.f) - DistS) * K(0.05f);
	PanS += (FMath::Clamp(P.Pan, -1.f, 1.f) - PanS) * K(0.05f);
	AspS += (FMath::Clamp(P.AspectCos, -1.f, 1.f) - AspS) * K(0.08f);
	FadeS += (P.Fade - FadeS) * K(0.08f);
	CockpitS += ((P.bCockpit ? 1.f : 0.f) - CockpitS) * K(0.03f);
	const float HornT = P.bOnGround ? 0.f : FMath::SmoothStep(0.15f, 0.6f, P.StallWarning);
	HornS += (HornT - HornS) * K(HornT > HornS ? 0.12f : 0.08f);
	const float BufT = P.bOnGround ? 0.f : FMath::Clamp(FMath::SmoothStep(0.65f, 1.f, P.StallWarning) * 0.7f + (P.bStalled ? 0.6f : 0.f), 0.f, 1.f);
	BuffetS += (BufT - BuffetS) * K(0.15f);
	const float RollT = (P.bOnGround && !P.bWater && !P.bCrashed) ? FMath::Clamp(P.GroundSpeedMs / 30.f, 0.f, 1.2f) : 0.f;
	RollS += (RollT - RollS) * K(0.05f);
	FlapS += ((FMath::Abs(P.FlapRate) > 0.005f ? 1.f : 0.f) - FlapS) * K(0.04f);
	BrakeS += (((P.bOnGround && P.GroundSpeedMs > 2.f) ? P.Brake : 0.f) - BrakeS) * K(0.08f);

	const float WantCabin = FMath::Lerp(16000.f, 6500.f, CockpitS);   // audio critic R2: 3.4 kHz sounded like a telephone
	if (FMath::Abs(WantCabin - CabinFc) > 50.f) { CabinFc = WantCabin; CabinLp.Lp(CabinFc, 0.6f, Sr); }
	// duller behind the aircraft, where the fuselage and the tail cover the propeller
	const float AirExt = FMath::Clamp((18000.f * FMath::Exp(-DistS / 450.f) + 900.f) * (1.f + 0.6f * FMath::Min(AspS, 0.f)), 900.f, 18000.f);
	const float WantAir = FMath::Lerp(AirExt, 18000.f, CockpitS);
	if (FMath::Abs(WantAir - AirFc) > 80.f) { AirFc = WantAir; AirLp[0].Lp(AirFc, 0.6f, Sr); AirLp[1].Lp(AirFc, 0.6f, Sr); }
	WindHi.Bp(450.f + 14.f * IasS, 0.6f, Sr);
	WindHi2.Bp(1800.f + 25.f * IasS, 1.2f, Sr);
	RollLp.Lp(60.f + P.GroundSpeedMs * 6.f, 0.7f, Sr);

	if (LastTouchdown < 0) LastTouchdown = P.TouchdownCount;
	if (P.TouchdownCount != LastTouchdown)
	{
		LastTouchdown = P.TouchdownCount;
		const float S = FMath::Max(P.TouchdownSink, 0.f);
		TdThump = FMath::Clamp(0.25f + S * 0.35f, 0.f, 1.2f);
		TdPh = 0.f;
		if (P.bRunway && P.GroundSpeedMs > 12.f)
		{
			ScreechT = 0.f;
			ScreechDur = FMath::Clamp(0.1f + P.GroundSpeedMs / 150.f + S * 0.12f, 0.1f, 0.6f);
			ScreechAmp = FMath::Clamp(0.25f + S * 0.3f, 0.f, 0.9f);
		}
		if (S > 2.3f) { ClonkT = 0.f; ClonkAmp = FMath::Clamp((S - 2.f) * 0.4f, 0.f, 1.f); }
	}
	if (LastClick < 0) LastClick = P.ClickCount;
	if (P.ClickCount != LastClick) { LastClick = P.ClickCount; ClickEnv = 1.f; }
	if (P.bCrashed && !bLastCrashed) { CrashT = 0.f; CrashAmp = 1.f; }
	if (LastImpact < 0) LastImpact = P.ImpactCount;
	if (P.ImpactCount != LastImpact)
	{
		LastImpact = P.ImpactCount;
		CrashT = 0.f;
		CrashAmp = FMath::Clamp(P.ImpactSpeed / 12.f, 0.15f, 1.f);
	}
	bLastCrashed = P.bCrashed;
	const bool bFlapMoving = FMath::Abs(P.FlapRate) > 0.005f;
	if (PrevFlapMoving > 0.5f && !bFlapMoving) FlapStopEnv = 1.f;
	PrevFlapMoving = bFlapMoving ? 1.f : 0.f;
}

void FAircraftSoundGen::Render(float* Out, int32 Frames)
{
	auto On = [&](uint32 Bit) { return (SoloMask & Bit) ? 1.f : 0.f; };
	for (int32 Base = 0; Base < Frames; Base += 32)
	{
		const int32 N = FMath::Min(32, Frames - Base);
		UpdateBlock(N * Dt);
		const float RpmN = RpmS / 2700.f;
		const float Running = FMath::SmoothStep(150.f, 450.f, RpmS);
		const float Idle = FMath::Clamp((1300.f - RpmS) / 600.f, 0.f, 1.f);
		const float FireHz = RpmS / 30.f * DopS;
		const float BladeHz = RpmS / 30.f * DopS;
		const float Ext = 1.f - CockpitS;
		const float EngG = 0.055f * (0.35f + 0.65f * LoadS) * (0.55f + 0.45f * RpmN) * P.VolEngine * Running * On(1);
		const float PropTone = 0.10f * FMath::Pow(RpmN, 2.2f) * (1.f + Ext * 0.6f) * P.VolEngine * Running * On(2);
		const float PropSlap = 0.06f * FMath::Pow(RpmN, 3.5f) * (1.f + Ext * 1.5f) * P.VolEngine * Running * On(2);
		const float WindL = FMath::Clamp(FMath::Square(IasS / 55.f), 0.f, 1.8f) + FMath::Abs(P.BetaDeg) / 15.f * 0.6f + FMath::Max(P.AlphaDeg - 10.f, 0.f) / 8.f * 0.3f;
		const float WindG = WindL * (0.30f * CockpitS + 0.15f * Ext) * P.VolEffects * On(4);
		// outside: a propeller is loudest in its own plane and quiet along its axis, the exhaust is louder from behind
		const float PropDir = FMath::Lerp(0.40f + 0.75f * (1.f - AspS * AspS), 1.f, CockpitS);
		const float EngDir = FMath::Lerp(1.f - 0.30f * AspS, 1.f, CockpitS);
		const float DistG = FMath::Lerp(FMath::Clamp(14.f / DistS, 0.f, 1.3f), 1.f, CockpitS);
		const float PanA = (PanS * Ext + 1.f) * PI * 0.25f;
		const float GL = FMath::Cos(PanA) * 1.4142f, GR = FMath::Sin(PanA) * 1.4142f;
		const float Fx = P.VolEffects;

		for (int32 i = 0; i < N; ++i)
		{
			// ---- engine: one exhaust pulse per firing (4 cyl, 4 stroke: 2 per revolution) ----
			if (RpmS > 120.f)
			{
				FirePhase += FireHz * Dt * (1.f + FireJit);
				if (FirePhase >= 1.f)
				{
					FirePhase -= 1.f;
					Cyl = (Cyl + 1) & 3;
					const float A = CylGain[Cyl] * (1.f + R.S11() * (0.05f + 0.25f * Idle));
					Exc += A;
					NoiseBurst = A;
					FireJit = R.S11() * (0.01f + 0.06f * Idle);
				}
			}
			const float X = Exc;
			Exc *= 0.6f;
			const float Nb = NoiseBurst * R.S11();
			NoiseBurst *= 0.9931f;
			const float E = X + Nb * (0.15f + 0.5f * LoadS) * 0.3f;
			float Eng = Ex[0].P(E) * (0.35f + 0.65f * RpmN) + Ex[1].P(E) * 0.7f + Ex[2].P(E) * 0.5f + Ex[3].P(E) * (0.15f + 0.45f * LoadS) + Ex[4].P(E) * (0.05f + 0.35f * LoadS);
			Eng += BodyLp.P(E) * 0.6f + RaspHp.P(Nb) * (0.05f + 0.25f * LoadS) * (0.4f + Ext);
			Eng *= EngG * EngDir;

			// ---- propeller: blade pass harmonics + blade slap ----
			BladePhase += BladeHz * Dt;
			if (BladePhase >= 1.f) BladePhase -= 1.f;
			const float W = 2.f * PI * BladePhase;
			const float Tone = FMath::Sin(W) + 0.55f * FMath::Sin(2 * W) + 0.35f * FMath::Sin(3 * W) + 0.22f * FMath::Sin(4 * W) + 0.12f * FMath::Sin(5 * W) + 0.08f * FMath::Sin(6 * W);
			float C = 0.5f + 0.5f * FMath::Cos(W);
			C *= C; C *= C; C *= C;
			const float Slap = SlapBp.P(R.S11() * C * 3.f);
			const float Prop = (Tone * PropTone + Slap * PropSlap) * PropDir;

			// ---- ground: rolling rumble, grass bumps, touchdown ----
			float Ground = RollLp2.P(RollLp.P(R.S11())) * RollS * (P.bRunway ? 0.9f : 1.6f) * 2.5f;
			if (!P.bRunway && P.bOnGround && R.F() < RollS * 6.f * Dt) { ThumpEnv = 0.4f + 0.6f * R.F(); ThumpF = R.Range(35.f, 70.f); ThumpPh = 0.f; }
			ThumpPh += ThumpF * Dt;
			Ground += FMath::Sin(2.f * PI * ThumpPh) * ThumpEnv * 0.5f;
			ThumpEnv *= 0.99917f;
			Ground += R.S11() * BrakeS * 0.015f;
			if (TdThump > 0.001f) { TdPh += 55.f * Dt; Ground += FMath::Sin(2.f * PI * TdPh) * TdThump; TdThump *= 0.99958f; }
			if (ScreechT < ScreechDur)
			{
				const float U = ScreechT / ScreechDur;
				const float En = FMath::Min(1.f, ScreechT / 0.01f) * (1.f - U) * (1.f - U);
				ScreechPh += (1100.f - 350.f * U) * Dt;
				Ground += (ScreechBp.P(R.S11()) * 1.5f + FMath::Sin(2.f * PI * ScreechPh) * 0.35f) * En * ScreechAmp;
				ScreechT += Dt;
			}
			if (ClonkT < 0.6f)
			{
				const float En = FMath::Exp(-ClonkT / 0.12f);
				Ground += (FMath::Sin(2.f * PI * 220.f * ClonkT) * 0.6f + FMath::Sin(2.f * PI * 563.f * ClonkT) * 0.4f + FMath::Sin(2.f * PI * 1130.f * ClonkT) * 0.25f) * En * ClonkAmp;
				ClonkT += Dt;
			}
			Ground *= 0.4f * Fx * On(16);

			// ---- airframe sound to the listener (cabin filter in the cockpit, distance outside) ----
			float Air = (Eng + Prop + Ground) * DistG;
			Air = CabinLp.P(Air);
			Air = FMath::Lerp(Air, CabinBoom.P(Air), CockpitS);

			// ---- wind ----
			const float Pk = Pink.P(R.S11());
			float Wind = WindLo.P(Pk) * 1.6f + WindHi.P(Pk) * 0.9f + WindHi2.P(Pink2.P(R.S11())) * 0.35f * FMath::Clamp(IasS / 50.f, 0.f, 1.5f);
			Wind *= WindG * FMath::Lerp(DistG, 1.f, CockpitS);

			// ---- stall: buffet + horn (cockpit, left) ----
			// Buffet: separated airflow hits the tail 8-14 times a second, irregularly. Every hit is a 45-85 Hz thump with
			// a little panel rattle (the old noise below 22 Hz could not be heard).
			BufWait -= Dt;
			if (BufWait <= 0.f)
			{
				BufWait = R.Range(0.07f, 0.125f);
				BufEnv = R.Range(0.45f, 1.f);
				BufF = R.Range(45.f, 85.f);
			}
			BufPh = Frac(BufPh + BufF * Dt);
			BufEnv *= 1.f - Dt / 0.06f;
			const float Buf = (FMath::Sin(2.f * PI * BufPh) * 0.75f + BuffetLp.P(R.S11()) * 2.f + RattleBp.P(R.S11()) * 0.5f) * BufEnv * BuffetS * 0.8f * Fx * On(8);
			// Horn: the reed wanders by up to +-2.5 % (new target every 0.15-0.5 s), flutters at 6.3 Hz and rises with the airspeed.
			HornWait -= Dt;
			if (HornWait <= 0.f) { HornWait = R.Range(0.15f, 0.5f); HornTo = R.Range(-0.025f, 0.025f); }
			HornJit += (HornTo - HornJit) * Dt / 0.07f;
			HornLfo = Frac(HornLfo + 6.3f * Dt);
			const float HornFl = FMath::Sin(2.f * PI * HornLfo);
			const float HornF = 1650.f * (1.f + HornJit + 0.008f * HornFl + 0.003f * FMath::Clamp(IasS - 28.f, -10.f, 10.f));
			HornPh = Frac(HornPh + HornF * Dt);
			const float Saw = 2.f * HornPh - 1.f - Blep(HornPh, HornF * Dt);
			const float Horn = (HornBp1.P(Saw) + HornBp2.P(Saw) * 0.5f + Saw * 0.08f) * HornS * (0.22f + 0.025f * HornFl) * Fx * On(8) * FMath::Lerp(DistG * 0.3f, 1.f, CockpitS);

			// ---- flap motor, end stop, switch clicks ----
			FlapPh += 360.f * Dt;
			const float FSaw = (2.f * Frac(FlapPh) - 1.f) + 0.5f * (2.f * Frac(2.f * FlapPh) - 1.f);
			float Flap = FlapLp.P(FSaw) * FlapS * 0.05f;
			Flap += ClickHp.P(R.S11() * (FlapStopEnv * 0.5f + ClickEnv * 0.35f));
			FlapStopEnv *= 0.9958f;
			ClickEnv *= 0.9958f;
			Flap *= Fx * On(32) * (0.2f + 0.8f * CockpitS);

			// ---- crash ----
			float Crash = 0.f;
			if (CrashT < 3.f)
			{
				Crash = CrashLp.P(R.S11()) * FMath::Exp(-CrashT / 0.5f) * 3.f
					+ (FMath::Sin(2.f * PI * 310.f * CrashT) * 0.3f + FMath::Sin(2.f * PI * 787.f * CrashT) * 0.25f + FMath::Sin(2.f * PI * 1453.f * CrashT) * 0.15f) * FMath::Exp(-CrashT / 0.9f) * 0.8f;
				CrashT += Dt;
				Crash *= CrashAmp * Fx * 0.5f * On(64) * FMath::Lerp(DistG, 1.f, CockpitS);
			}

			const float Mono = Air + Wind + Buf + Crash;
			float L = AirLp[0].P(Mono * GL) + Horn * (1.f + 0.25f * CockpitS) + Flap;
			float Rt = AirLp[1].P(Mono * GR) + Horn * (1.f - 0.25f * CockpitS) + Flap;
			const float G = P.VolMaster * FadeS * FMath::Lerp(1.f, 0.60f, CockpitS);   // cockpit about 4.4 dB quieter
			L = OutHp[0].P(L); Rt = OutHp[1].P(Rt);   // no infrasound
			Out[(Base + i) * 2] = SoftClip(L * G);
			Out[(Base + i) * 2 + 1] = SoftClip(Rt * G);
		}
	}
}

// ======================================================================= ambience ===

FAmbientSoundGen::FAmbientSoundGen(EAmbientKind InKind, uint32 Seed, int32 InRole, float InSampleRate)
	: Kind(InKind), Role(InRole), Sr(InSampleRate), Dt(1.f / InSampleRate), R(Seed * 2654435761u + 17u)
{
	switch (Kind)
	{
	case EAmbientKind::SurfReef: BedLp.Lp(350.f, 0.7f, Sr); WaveBp.Bp(800.f, 0.45f, Sr); NumVoices = 0; break;
	case EAmbientKind::SurfCliff: BedLp.Lp(420.f, 0.7f, Sr); WaveBp.Bp(650.f, 0.45f, Sr); NumVoices = 0; break;
	case EAmbientKind::SurfBeach: BedLp.Lp(600.f, 0.7f, Sr); WaveBp.Bp(1300.f, 0.5f, Sr); NumVoices = 0; break;
	case EAmbientKind::Gulls: BedLp.Lp(600.f, 0.7f, Sr); WaveBp.Bp(1300.f, 0.5f, Sr); NumVoices = 2; break;
	case EAmbientKind::SurfLagoon: BedLp.Lp(500.f, 0.7f, Sr); NumVoices = 0; break;
	case EAmbientKind::Jungle: BedHp.Hp(1500.f, 0.7f, Sr); NumVoices = 3; break;
	case EAmbientKind::DryForest: BedHp.Hp(1500.f, 0.7f, Sr); NumVoices = 2; break;
	case EAmbientKind::Palms: BedHp.Hp(900.f, 0.7f, Sr); NumVoices = 1; break;
	case EAmbientKind::Village: BedLp.Lp(400.f, 0.7f, Sr); NumVoices = 2; break;
	case EAmbientKind::Waterfall: BedLp.Lp(300.f, 0.7f, Sr); BedBp.Bp(1500.f, 0.5f, Sr); BedHp.Hp(5000.f, 0.7f, Sr); NumVoices = 0; break;
	}
	WaveHp.Hp(2500.f, 0.7f, Sr);
	FizzHp.Hp(4000.f, 0.7f, Sr);
	SetupRecordings();
	WaveTimer = R.Range(0.5f, 6.f);
	for (int32 i = 0; i < 4; ++i) { V[i].Wait = R.Range(0.3f, 5.f); IndPitch[i] = R.Range(0.9f, 1.1f); }
}

void FAmbientSoundGen::SetupRecordings()
{
	using namespace FlightAudio;
	const FSampleBank& Bank = FSampleBank::Get();
	// Clip set <Prefix><number>. A missing set is an error in the log. Surf,
	// waterfall and leaves then stay synthetic, animals stay silent (synthetic insects sounded like one steady tone).
	auto Bed = [&](FGrainBed& G, const TCHAR* Prefix, float Gain, int32 Part = -1)
	{
		TArray<const FClip*> Set = Bank.FindAll(Prefix);
		if (Set.Num() == 0) UE_LOG(LogTemp, Error, TEXT("Sound recordings missing: %s*"), Prefix);
		if (Part >= 0 && Set.Num() >= 4)
		{
			TArray<const FClip*> Half;
			for (int32 k = 0; k < Set.Num(); ++k) if (k % 2 == Part) Half.Add(Set[k]);
			Set = MoveTemp(Half);
		}
		G.Init(Set, Gain, 1.f, R, Sr);
	};
	auto Start = [&](FOneShots& O, float Gain, float W0, float W1)
	{
		for (const FClip* Clip : O.Srcs) Clip->TouchAsync(0, Clip->N);
		O.Gain = Gain;
		O.MinWait = W0;
		O.MaxWait = W1;
		O.Wait = R.Range(W0 * 0.3f, W1);
	};
	auto Shots = [&](FOneShots& O, std::initializer_list<const TCHAR*> Names, float Gain, float W0, float W1)
	{
		for (const TCHAR* Name : Names)
		{
			if (const FClip* Clip = Bank.Find(Name)) O.Srcs.Add(Clip);
		}
		Start(O, Gain, W0, W1);
	};
	switch (Kind)
	{
	case EAmbientKind::SurfBeach:
		Bed(RecDay, TEXT("surf_beach_"), 1.0f);
		bRecBeds = RecDay.IsSet();
		break;
	case EAmbientKind::SurfReef:
		Bed(RecDay, TEXT("surf_reef_"), 1.0f);
		bRecBeds = RecDay.IsSet();
		break;
	case EAmbientKind::SurfCliff:
		Bed(RecDay, TEXT("surf_cliff_"), 1.1f);
		bRecBeds = RecDay.IsSet();
		break;
	case EAmbientKind::Waterfall:
		Bed(RecDay, TEXT("waterfall_"), 1.2f);
		bRecBeds = RecDay.IsSet();
		break;
	case EAmbientKind::SurfLagoon:
		Bed(RecDay, TEXT("surf_lagoon_"), 0.45f);   // distant surf heard through the forest
		bRecBeds = RecDay.IsSet();
		break;
	case EAmbientKind::Gulls:
		Bed(RecDay, TEXT("surf_beach_"), 0.35f);
		RecCalls.Srcs = Bank.FindAll(TEXT("gull_call_"));
		RecCalls.MaxGroup = 6;                       // at most about 10 s per group
		Start(RecCalls, 0.9f, 6.f, 30.f);
		bRecBeds = RecCalls.Srcs.Num() > 0;
		break;
	case EAmbientKind::Jungle:
	case EAmbientKind::DryForest:
	case EAmbientKind::Palms:
	{
		const float G = Kind == EAmbientKind::Jungle ? 1.f : 0.55f;
		const int32 Part = Kind == EAmbientKind::Jungle ? -1 : Kind == EAmbientKind::DryForest ? 0 : 1;   // half of the clips each
		Bed(RecDay, TEXT("jungle_day_"), G, Part);
		Bed(RecNight, TEXT("jungle_night_"), G * 0.8f, Part);
		bRecBeds = RecDay.IsSet() && RecNight.IsSet();
		break;
	}
	case EAmbientKind::Village:
		Shots(RecMorning, { TEXT("rooster_1"), TEXT("rooster_2") }, 0.8f, 15.f, 70.f);
		Bed(RecDay, TEXT("village_day_"), 0.8f);
		Bed(RecDay2, TEXT("village_dawn_"), 0.6f);   // pulsing dawn insect in it: only played around sunrise
		Bed(RecNight, TEXT("village_night_"), 0.7f);
		if (RecNight.IsSet()) Bed(RecNight2, TEXT("jungle_night_"), 0.25f);   // only one night recording: quiet jungle below
		bRecVillage = bRecBeds = RecDay.IsSet() && RecNight.IsSet();
		RecDogs.Srcs = Bank.FindAll(TEXT("dog_"));
		Start(RecDogs, 0.7f, 20.f, 90.f);
		if (Role == 3)   // one church
		{
			RecBell.Srcs = Bank.FindAll(TEXT("church_strike_"));
			if (RecBell.Srcs.Num() == 0) UE_LOG(LogTemp, Error, TEXT("Sound recordings missing: church_strike_*"));
		}
		break;
	default: break;
	}
}

void FAmbientSoundGen::StartCall(FVoice& Vc, int32 Slot)
{
	struct FW { ECall C; float W; };
	FW Opt[8];
	int32 No = 0;
	auto Add = [&](ECall C, float W)
	{
		if ((C == Voices && bRecVillage) || C == Bark || C == Rooster) return;   // recorded instead (animals: never synthetic)
		if (No < 8) Opt[No++] = { C, W };
	};
	const bool bNight = IsNight(), bDusk = IsDusk();
	switch (Kind)
	{
	case EAmbientKind::Jungle:
		if (bNight) { Add(Coqui, 3); Add(Cricket, 3); }
		else if (bDusk) { Add(Cicada, 2); Add(Whistle, 1); Add(Squawk, 1); Add(Coqui, 1); }
		else { Add(Whistle, 3); Add(Trill, 2); Add(Squawk, 2); Add(Coo, 1); Add(Chips, 2); Add(Kiskadee, 2); Add(Buzz, 1); }
		break;
	case EAmbientKind::DryForest:
		if (bNight) { Add(Cricket, 3); Add(Coqui, 1); }
		else { Add(Coo, 3); Add(Kiskadee, 2); Add(Chips, 2); Add(Trill, 1); if (Hour > 10.f && Hour < 18.f) Add(Cicada, 2); }
		break;
	case EAmbientKind::Palms:
		if (bNight) Add(Cricket, 1); else { Add(Coo, 2); Add(Chips, 1); Add(Kiskadee, 1); }
		break;
	case EAmbientKind::Gulls:
		if (!bNight) { Add(Gull, 3); Add(Kek, 1); }
		break;
	case EAmbientKind::Village:
		if (Slot == 0)
		{
			if (Role == 0) { if (Hour > 17.f && Hour < 23.5f) Add(SteelPan, 1); else Add(Voices, 1); }   // bar music in the evening
			else if (Role == 1) Add(Bark, 1);
			else if (Role == 2) { if (Hour > 7.f && Hour < 18.f) Add(Hammer, 1); else Add(Bark, 1); }
			else Add(Voices, 1);
		}
		else
		{
			if (Role == 1) { if (Hour > 5.f && Hour < 9.f) Add(Rooster, 1); Add(Cluck, 2); }
			else if (Role == 3 && bNight) Add(Bark, 1);
			else Add(Voices, 1);
		}
		break;
	default: break;
	}
	if (No == 0) { Vc.Type = None; Vc.Wait = R.Range(5.f, 15.f); return; }
	float Sum = 0.f;
	for (int32 i = 0; i < No; ++i) Sum += Opt[i].W;
	float Pick = R.F() * Sum;
	ECall C = Opt[No - 1].C;
	for (int32 i = 0; i < No; ++i) { if (Pick < Opt[i].W) { C = Opt[i].C; break; } Pick -= Opt[i].W; }

	Vc = FVoice();
	Vc.Type = C;
	Vc.Notes = 1;
	Vc.Gap = 0.f;
	switch (C)
	{
	case Whistle:
		Vc.Notes = R.Int(1, 4); Vc.NoteDur = R.Range(0.18f, 0.45f); Vc.Gap = R.Range(0.06f, 0.15f);
		Vc.F0 = R.Range(1800.f, 3400.f); Vc.F1 = Vc.F0 * R.Range(0.7f, 1.3f); Vc.F2 = R.Range(0.85f, 1.05f);
		Vc.Amp = R.Range(0.12f, 0.25f); Vc.Wait = R.Range(1.5f, 9.f); break;
	case Trill:
		Vc.NoteDur = R.Range(0.6f, 1.6f); Vc.F0 = R.Range(3000.f, 5200.f); Vc.Rate = R.Range(16.f, 30.f);
		Vc.Amp = R.Range(0.08f, 0.16f); Vc.Wait = R.Range(3.f, 12.f); break;
	case Squawk:
		Vc.Notes = R.Int(1, 3); Vc.NoteDur = R.Range(0.15f, 0.35f); Vc.Gap = R.Range(0.1f, 0.3f); Vc.F0 = R.Range(480.f, 760.f);
		Vc.Fa.Bp(R.Range(1500.f, 2200.f), 2.f, Sr); Vc.Fb.Bp(R.Range(2900.f, 3800.f), 2.5f, Sr);
		Vc.Amp = R.Range(0.18f, 0.32f); Vc.Wait = R.Range(4.f, 18.f); break;
	case Coo:
		Vc.Notes = R.Int(3, 5); Vc.NoteDur = R.Range(0.25f, 0.4f); Vc.Gap = R.Range(0.12f, 0.25f); Vc.F0 = R.Range(380.f, 560.f);
		Vc.Amp = R.Range(0.12f, 0.2f); Vc.Wait = R.Range(4.f, 15.f); break;
	case Chips:
		Vc.Notes = R.Int(4, 12); Vc.NoteDur = R.Range(0.02f, 0.035f); Vc.Gap = R.Range(0.05f, 0.12f); Vc.F0 = R.Range(4200.f, 7000.f);
		Vc.Amp = R.Range(0.06f, 0.12f); Vc.Wait = R.Range(1.f, 7.f); break;
	case Kiskadee:
		Vc.NoteDur = 0.64f; Vc.F0 = R.Range(2300.f, 2900.f); Vc.Amp = R.Range(0.12f, 0.2f); Vc.Wait = R.Range(4.f, 16.f); break;
	case Buzz:
		Vc.NoteDur = R.Range(0.8f, 1.5f); Vc.F0 = R.Range(6000.f, 7500.f); Vc.Rate = R.Range(60.f, 90.f);
		Vc.Amp = R.Range(0.03f, 0.06f); Vc.Wait = R.Range(3.f, 12.f); break;
	case Coqui:
		Vc.NoteDur = 0.27f; Vc.F0 = R.Range(1050.f, 1250.f); Vc.F1 = R.Range(1800.f, 2150.f);
		Vc.Amp = R.Range(0.06f, 0.16f); Vc.Wait = R.Range(0.8f, 4.f); break;
	case Cricket:
		Vc.Notes = R.Int(6, 40); Vc.Rate = R.Range(0.35f, 0.7f); Vc.NoteDur = Vc.Notes * Vc.Rate; Vc.F0 = R.Range(4200.f, 5200.f);
		Vc.Amp = R.Range(0.03f, 0.07f); Vc.Wait = R.Range(3.f, 20.f); break;
	case Cicada:
		Vc.NoteDur = R.Range(4.f, 12.f); Vc.F0 = R.Range(5200.f, 6800.f); Vc.Rate = R.Range(140.f, 220.f);
		Vc.Fa.Bp(Vc.F0, 4.f, Sr); Vc.Amp = R.Range(0.05f, 0.1f); Vc.Wait = R.Range(8.f, 40.f); break;
	case Bark:
		Vc.Notes = R.Int(1, 5); Vc.NoteDur = R.Range(0.12f, 0.2f); Vc.Gap = R.Range(0.2f, 0.4f); Vc.F0 = R.Range(330.f, 520.f);
		Vc.Fa.Bp(R.Range(700.f, 900.f), 1.5f, Sr); Vc.Fb.Bp(R.Range(1500.f, 1900.f), 2.f, Sr);
		Vc.Amp = R.Range(0.2f, 0.35f); Vc.Wait = R.Range(6.f, 40.f); break;
	case Rooster:
		Vc.NoteDur = R.Range(1.5f, 1.9f); Vc.F0 = R.Range(0.9f, 1.1f);
		Vc.Fa.Bp(1100.f, 1.2f, Sr); Vc.Fb.Bp(2500.f, 2.f, Sr); Vc.Amp = R.Range(0.2f, 0.3f); Vc.Wait = R.Range(20.f, 90.f); break;
	case Cluck:
		Vc.Notes = R.Int(2, 6); Vc.NoteDur = 0.06f; Vc.Gap = R.Range(0.15f, 0.3f); Vc.F0 = R.Range(330.f, 420.f);
		Vc.Fa.Bp(900.f, 2.f, Sr); Vc.Amp = R.Range(0.1f, 0.18f); Vc.Wait = R.Range(3.f, 15.f); break;
	case Hammer:
		Vc.Notes = R.Int(2, 8); Vc.NoteDur = 0.12f; Vc.Gap = R.Range(0.35f, 0.6f); Vc.F0 = R.Range(850.f, 1100.f);
		Vc.Amp = R.Range(0.15f, 0.25f); Vc.Wait = R.Range(4.f, 25.f); break;
	case Voices:
		Vc.NoteDur = R.Range(1.2f, 4.f); Vc.F0 = R.Range(110.f, 230.f); Vc.F2 = R.Range(0.12f, 0.25f); Vc.Ph2 = R.Range(0.f, 6.f);
		Vc.Amp = R.Range(0.06f, 0.12f); Vc.Wait = (bNight ? R.Range(5.f, 30.f) : R.Range(0.3f, 3.f)); break;
	case SteelPan:
	{
		Vc.NoteDur = R.Range(30.f, 80.f); Vc.Tempo = R.Range(100.f, 125.f); Vc.Amp = R.Range(0.12f, 0.18f); Vc.Wait = R.Range(15.f, 60.f);
		static const int32 Scale[9] = { 60, 62, 64, 67, 69, 72, 74, 76, 79 };
		for (int32 k = 0; k < 16; ++k) Vc.Motif[k] = (R.F() < 0.4f) ? -1 : Scale[R.Int(0, 8)];
		Vc.LastSeg = R.Int(-5, 4);   // key of this song (semitones)
		break;
	}
	case Bell:
	{
		const int32 H = FMath::FloorToInt(Hour) % 12;
		Vc.Notes = H == 0 ? 12 : H; Vc.NoteDur = Vc.Notes * 2.3f + 5.f; Vc.F0 = 392.f; Vc.Amp = 0.18f; Vc.Wait = R.Range(1.f, 5.f);
		break;
	}
	case Gull:
		Vc.Notes = R.Int(1, 6); Vc.NoteDur = R.Range(0.25f, 0.4f); Vc.Gap = R.Range(0.08f, 0.15f); Vc.F0 = R.Range(1000.f, 1300.f);
		Vc.Fa.Bp(R.Range(1800.f, 2200.f), 1.5f, Sr); Vc.Fb.Bp(R.Range(3100.f, 3700.f), 2.f, Sr);
		Vc.Amp = R.Range(0.15f, 0.28f); Vc.Wait = R.Range(2.f, 14.f); break;
	case Kek:
		Vc.Notes = R.Int(3, 8); Vc.NoteDur = 0.07f; Vc.Gap = 0.1f; Vc.F0 = R.Range(1200.f, 1450.f);
		Vc.Fa.Bp(2000.f, 1.5f, Sr); Vc.Fb.Bp(3400.f, 2.f, Sr); Vc.Amp = R.Range(0.12f, 0.2f); Vc.Wait = R.Range(2.f, 10.f); break;
	default: break;
	}
	// individual pitch of this slot and +-5 % per call, +-20 % duration
	if (C != SteelPan && C != Bell && C != Voices)
	{
		const float Pm = IndPitch[Slot] * R.Range(0.95f, 1.05f);
		Vc.F0 *= Pm; Vc.F1 *= Pm;
		Vc.NoteDur *= R.Range(0.85f, 1.15f);
	}
	Vc.Dur = (C == Trill || C == Buzz || C == Cicada || C == Voices || C == SteelPan || C == Rooster || C == Kiskadee || C == Coqui || C == Bell || C == Cricket)
		? Vc.NoteDur : Vc.Notes * (Vc.NoteDur + Vc.Gap);
	Vc.T = 0.f;
}

float FAmbientSoundGen::RenderCall(FVoice& Vc)
{
	const float T = Vc.T;
	Vc.T += Dt;
	if (T >= Vc.Dur) { Vc.Type = None; return 0.f; }
	const float NoteLen = Vc.NoteDur + Vc.Gap;
	const int32 K = (NoteLen > 0.f) ? FMath::FloorToInt(T / NoteLen) : 0;
	const float Tn = T - K * NoteLen;
	const bool bIn = K < Vc.Notes && Tn < Vc.NoteDur;
	auto Osc = [&](float F)
	{
		Vc.Lp += (R.S11() - Vc.Lp) * 0.004f;
		Vc.Ph = Frac(Vc.Ph + F * (1.f + 0.012f * Vc.Lp) * Dt);
		Vc.Ph2 = Frac(Vc.Ph2 + F * 2.003f * Dt);
		const float X = 2.f * PI * Vc.Ph;
		return 0.82f * FMath::Sin(X) + 0.14f * FMath::Sin(2.f * PI * Vc.Ph2) + 0.06f * FMath::Sin(3.f * X + 1.3f) + 0.04f * R.S11();
	};
	auto SawO = [&](float F) { Vc.Ph = Frac(Vc.Ph + F * Dt); return 2.f * Vc.Ph - 1.f - Blep(Vc.Ph, F * Dt); };
	float S = 0.f;
	switch (Vc.Type)
	{
	case Whistle:
		if (bIn)
		{
			const float F = FMath::Lerp(Vc.F0, Vc.F1, Tn / Vc.NoteDur) * FMath::Pow(Vc.F2, float(K));
			const float O = Osc(F);
			S = (O + 0.15f * FMath::Sin(4.f * PI * Vc.Ph)) * Env(Tn, Vc.NoteDur, 0.015f, 0.05f);
		}
		break;
	case Trill:
	{
		const float F = Vc.F0 * (1.f - 0.15f * T / Vc.Dur);
		const float Am = FMath::Square(FMath::Max(0.f, FMath::Sin(2.f * PI * Vc.Rate * T)));
		S = Osc(F) * Am * Env(T, Vc.Dur, 0.05f, 0.15f);
		break;
	}
	case Squawk:
		if (bIn)
		{
			Vc.Lp += (R.S11() - Vc.Lp) * 0.01f;
			const float F = Vc.F0 * (1.f + 0.1f * FMath::Sin(2.f * PI * 35.f * T) + 0.06f * Vc.Lp);
			const float Src = SawO(F) + 0.35f * R.S11();
			S = (Vc.Fa.P(Src) * 1.2f + Vc.Fb.P(Src) * 0.8f) * Env(Tn, Vc.NoteDur, 0.01f, 0.04f) * 1.6f;
		}
		break;
	case Coo:
		if (bIn)
		{
			const float O = Osc(Vc.F0 * (1.f - 0.08f * Tn / Vc.NoteDur));
			S = (O + 0.1f * FMath::Sin(4.f * PI * Vc.Ph)) * Env(Tn, Vc.NoteDur, 0.05f, 0.1f);
		}
		break;
	case Chips:
		if (bIn) S = Osc(Vc.F0 * (1.f - 0.2f * Tn / Vc.NoteDur)) * Env(Tn, Vc.NoteDur, 0.004f, 0.01f);
		break;
	case Kiskadee:
	{
		static const float Off[3] = { 0.f, 0.18f, 0.34f }, Len[3] = { 0.11f, 0.09f, 0.30f };
		for (int32 j = 0; j < 3; ++j)
		{
			const float Tj = T - Off[j];
			if (Tj >= 0.f && Tj < Len[j])
			{
				const float F = j == 0 ? Vc.F0 : j == 1 ? Vc.F0 * 0.82f : Vc.F0 * FMath::Lerp(1.1f, 0.82f, Tj / Len[j]);
				const float O = Osc(F);
				S = (O + 0.3f * FMath::Sin(4.f * PI * Vc.Ph)) * Env(Tj, Len[j], 0.01f, 0.03f);
			}
		}
		break;
	}
	case Buzz:
	{
		const float M = FMath::Sin(2.f * PI * Vc.Rate * T);
		S = Osc(Vc.F0 + 400.f * M) * (0.5f + 0.5f * M) * Env(T, Vc.Dur, 0.05f, 0.1f);
		break;
	}
	case Coqui:
		if (T < 0.09f) S = Osc(Vc.F0) * Env(T, 0.09f, 0.01f, 0.03f);
		else if (T >= 0.13f) { const float Tq = T - 0.13f; S = Osc(Vc.F1 * (1.f + 0.08f * Tq / 0.14f)) * Env(Tq, 0.14f, 0.01f, 0.04f); }
		break;
	case Cricket:
	{
		Vc.F0 *= 1.f + R.S11() * 1e-5f;
		const int32 Kc = FMath::FloorToInt(T / Vc.Rate);
		const float Tc = T - Kc * Vc.Rate;
		const int32 J = FMath::FloorToInt(Tc / 0.04f);
		const float Tp = Tc - J * 0.04f;
		const float O = Osc(Vc.F0);
		if (J < 4 && Tp < 0.018f) S = O * FMath::Sin(PI * Tp / 0.018f);
		break;
	}
	case Cicada:
	{
		const float Am = FMath::Pow(FMath::Max(0.f, FMath::Sin(2.f * PI * Vc.Rate * (1.f + 0.05f * T / Vc.Dur) * T)), 3.f);
		S = Vc.Fa.P(R.S11()) * 3.f * Am * Env(T, Vc.Dur, 1.5f, 2.f) * (0.75f + 0.25f * FMath::Sin(2.f * PI * 4.3f * T));
		break;
	}
	case Bark:
		if (bIn)
		{
			const float Src = SawO(Vc.F0 * (1.f - 0.3f * Tn / Vc.NoteDur)) + 0.6f * R.S11();
			S = (Vc.Fa.P(Src) + Vc.Fb.P(Src) * 0.6f) * Env(Tn, Vc.NoteDur, 0.008f, 0.07f) * 1.8f;
		}
		else { Vc.Fa.P(0.f); Vc.Fb.P(0.f); }
		break;
	case Rooster:
	{
		float F;
		if (T < 0.14f) F = 520.f; else if (T < 0.32f) F = 720.f; else if (T < 0.55f) F = 640.f;
		else F = FMath::Lerp(840.f, 560.f, (T - 0.55f) / (Vc.Dur - 0.55f)) * (1.f + 0.03f * FMath::Sin(2.f * PI * 6.f * T));
		F *= Vc.F0;
		const float Dip = (FMath::Abs(T - 0.14f) < 0.02f || FMath::Abs(T - 0.32f) < 0.02f || FMath::Abs(T - 0.55f) < 0.02f) ? 0.15f : 1.f;
		const float Src = SawO(F) + 0.2f * R.S11();
		S = (Vc.Fa.P(Src) + Vc.Fb.P(Src) * 0.7f) * Dip * Env(T, Vc.Dur, 0.02f, 0.2f) * 1.6f;
		break;
	}
	case Cluck:
		if (bIn)
		{
			const float Src = SawO(Vc.F0 * (1.f - 0.2f * Tn / Vc.NoteDur)) * 0.5f + 0.6f * R.S11();
			S = Vc.Fa.P(Src) * Env(Tn, Vc.NoteDur, 0.005f, 0.03f) * 1.8f;
		}
		else Vc.Fa.P(0.f);
		break;
	case Hammer:
		if (bIn)
		{
			const float E = FMath::Exp(-Tn / 0.025f);
			S = (FMath::Sin(2.f * PI * Vc.F0 * Tn) + 0.6f * FMath::Sin(2.f * PI * Vc.F0 * 2.42f * Tn) + 0.3f * FMath::Sin(2.f * PI * Vc.F0 * 3.9f * Tn)) * E
				+ R.S11() * FMath::Exp(-Tn / 0.003f) * 0.8f;
		}
		break;
	case Voices:
	{
		static const float Vow[6][2] = { { 730.f, 1090.f }, { 270.f, 2290.f }, { 530.f, 1840.f }, { 570.f, 840.f }, { 300.f, 870.f }, { 660.f, 1720.f } };
		const int32 Seg = FMath::FloorToInt(T / Vc.F2);
		if (Seg != Vc.LastSeg)
		{
			Vc.LastSeg = Seg;
			const int32 Vi = R.Int(0, 5);
			Vc.Fa.Bp(Vow[Vi][0], 5.f, Sr);
			Vc.Fb.Bp(Vow[Vi][1], 7.f, Sr);
		}
		const float Ts = T - Seg * Vc.F2;
		const float F = Vc.F0 * (1.f + 0.15f * FMath::Sin(2.f * PI * 0.7f * T + Vc.Ph2)) * (1.f - 0.1f * T / Vc.Dur);
		const float G = SawO(F);
		const float Am = FMath::Pow(FMath::Max(0.f, FMath::Sin(PI * Ts / Vc.F2)), 0.6f);
		S = (Vc.Fa.P(G) + Vc.Fb.P(G) * 0.5f) * Am * Env(T, Vc.Dur, 0.05f, 0.2f) * 2.5f;
		break;
	}
	case SteelPan:
	{
		const float Eighth = 30.f / Vc.Tempo;
		const int32 Step = FMath::FloorToInt(T / Eighth);
		if (Step != Vc.Step && T < Vc.Dur - 2.5f)
		{
			Vc.Step = Step;
			const int32 Idx = Step % 16;
			if (Idx == 0 && Step > 0)
			{
				static const int32 Scale[9] = { 60, 62, 64, 67, 69, 72, 74, 76, 79 };
				for (int32 m = 0; m < 5; ++m) Vc.Motif[R.Int(0, 15)] = (R.F() < 0.4f) ? -1 : Scale[R.Int(0, 8)];
			}
			auto Trig = [&](float F, float A)
			{
				FVoice::FNote& Nt = Vc.NoteV[Vc.NextNote];
				Nt = FVoice::FNote();
				Nt.F = F; Nt.T = 0.f; Nt.A = A;
				Vc.NextNote = (Vc.NextNote + 1) % 6;
			};
			// the melody follows the chords (I IV V I, one bar each) so no pitch stays for long
			static const int32 Roots[4] = { 0, 5, 7, 0 };
			const int32 Bar = (Step / 8) % 4;
			if (Vc.Motif[Idx] >= 0) Trig(MidiHz(Vc.Motif[Idx] + Roots[Bar] + Vc.LastSeg), 0.22f + 0.1f * R.F());
			if (Step % 4 == 0) Trig(MidiHz(36 + Roots[Bar] + Vc.LastSeg), 0.5f);
		}
		for (FVoice::FNote& Nt : Vc.NoteV)
		{
			if (Nt.T > 2.5f) continue;
			const float t = Nt.T;
			if (Nt.F >= 150.f)
			{
				S += Nt.A * FMath::Min(1.f, t / 0.003f) * (FMath::Sin(2.f * PI * Nt.F * t) * FMath::Exp(-t / 0.6f) + 0.5f * FMath::Sin(4.f * PI * Nt.F * t) * FMath::Exp(-t / 0.45f)
					+ 0.25f * FMath::Sin(6.f * PI * Nt.F * t) * FMath::Exp(-t / 0.25f) + 0.12f * FMath::Sin(8.f * PI * Nt.F * t) * FMath::Exp(-t / 0.15f));
			}
			else
			{
				S += Nt.A * FMath::Min(1.f, t / 0.01f) * (FMath::Sin(2.f * PI * Nt.F * t) + 0.3f * FMath::Sin(4.f * PI * Nt.F * t)) * FMath::Exp(-t / 0.5f);
			}
			Nt.T += Dt;
		}
		break;
	}
	case Bell:
	{
		static const float Ratio[8] = { 0.5f, 1.f, 1.2f, 1.5f, 2.f, 2.5f, 3.f, 4.2f };
		static const float Dec[8] = { 4.f, 3.f, 2.5f, 2.f, 1.6f, 1.2f, 1.f, 0.6f };
		static const float Amp[8] = { 0.5f, 1.f, 0.6f, 0.4f, 0.5f, 0.25f, 0.2f, 0.1f };
		for (int32 k = 0; k < Vc.Notes; ++k)
		{
			const float Tk = T - k * 2.3f;
			if (Tk < 0.f || Tk > 6.f) continue;
			for (int32 p = 0; p < 8; ++p) S += Amp[p] * FMath::Sin(2.f * PI * Vc.F0 * Ratio[p] * Tk) * FMath::Exp(-Tk / Dec[p]) * FMath::Min(1.f, Tk / 0.002f);
		}
		S *= 0.3f;
		break;
	}
	case Gull:
	case Kek:
		if (bIn)
		{
			const float U = Tn / Vc.NoteDur;
			float F = Vc.F0;
			if (Vc.Type == Gull) F = U < 0.25f ? FMath::Lerp(Vc.F0, Vc.F0 * 1.4f, U / 0.25f) : FMath::Lerp(Vc.F0 * 1.4f, Vc.F0 * 0.75f, (U - 0.25f) / 0.75f);
			Vc.Lp += (R.S11() - Vc.Lp) * 0.02f;
			const float Src = SawO(F * (1.f + 0.03f * Vc.Lp)) + 0.25f * R.S11();
			S = (Vc.Fa.P(Src) + Vc.Fb.P(Src) * 0.6f) * Env(Tn, Vc.NoteDur, 0.01f, 0.05f) * 1.8f;
		}
		else { Vc.Fa.P(0.f); Vc.Fb.P(0.f); }
		break;
	default: break;
	}
	return S * Vc.Amp;
}

float FAmbientSoundGen::Bed()
{
	const float W = R.S11();
	const float Pk = Pink.P(W);
	Brown = (Brown + 0.02f * W) / 1.02f;
	const float Br = Brown * 3.5f;
	SwellTimer -= Dt;
	// the roar of breaking water is made of many irregular washes, not a steady hiss
	const bool bRough = Kind == EAmbientKind::SurfReef || Kind == EAmbientKind::SurfCliff;
	if (SwellTimer <= 0.f) { SwellTimer = bRough ? R.Range(0.4f, 2.2f) : R.Range(2.f, 6.f); SwellTarget = bRough ? R.Range(0.1f, 1.f) : R.Range(0.3f, 1.f); }
	Swell += (SwellTarget - Swell) * Dt / (bRough ? 0.5f : 2.5f);
	if (R.F() < Dt / 3.f) GustTarget = R.Range(0.1f, 1.f);
	Gust += (GustTarget - Gust) * Dt / 1.2f;

	float S = 0.f;
	const bool bReef = Kind == EAmbientKind::SurfReef, bCliff = Kind == EAmbientKind::SurfCliff;
	const bool bBeach = Kind == EAmbientKind::SurfBeach || Kind == EAmbientKind::Gulls;
	if (bReef || bCliff || bBeach)
	{
		const float Gm = Kind == EAmbientKind::Gulls ? 0.35f : 1.f;
		S += BedLp.P(Br) * Swell * (bReef ? 0.5f : bCliff ? 0.32f : 0.22f) * Gm;
		WaveTimer -= Dt;
		if (WaveTimer <= 0.f && WaveT > WaveDur)
		{
			WaveT = 0.f;
			WaveRise = R.Range(0.6f, 1.4f) * (bCliff ? 0.5f : 1.f);
			WaveDur = WaveRise + R.Range(2.5f, 5.5f);
			if (SetLeft <= 0) { SetLeft = R.Int(3, 7) + R.Int(2, 4); SetGain = 1.f; }
			--SetLeft;
			SetGain = SetLeft > 2 ? R.Range(0.8f, 1.1f) : R.Range(0.3f, 0.55f);   // a set of big waves, then calmer
			WaveAmp = R.Range(0.6f, 1.f) * SetGain;
			BoomF = R.Range(35.f, 60.f);
			BoomPh = 0.f;
			WaveTimer = R.Range(6.f, 14.f);
		}
		if (WaveT < WaveDur)
		{
			const float After = WaveT - WaveRise;
			const float E = After < 0.f ? FMath::Square(WaveT / WaveRise) : FMath::Exp(-After / (bBeach ? 0.9f : bCliff ? 0.55f : 1.4f));
			float Wv = WaveBp.P(Pk) * E * WaveAmp * 1.6f;
			if (bBeach && After > 0.f) Wv += WaveHp.P(W) * FMath::Exp(-After / 2.f) * 0.25f * WaveAmp;
			if ((bReef || bCliff) && After > -0.05f)
			{
				BoomPh += BoomF * Dt;
				Wv += FMath::Sin(2.f * PI * BoomPh) * FMath::Exp(-FMath::Max(After, 0.f) / 0.25f) * 0.8f * WaveAmp * (bCliff ? 1.3f : 1.f);
			}
			const float Imp = (R.F() < E * (bCliff ? 0.05f : 0.02f)) ? R.S11() * 2.f : 0.f;
			Wv += FizzHp.P(Imp) * 0.5f;
			S += Wv * Gm;
			WaveT += Dt;
		}
		else
		{
			WaveBp.P(Pk);
		}
	}
	else if (Kind == EAmbientKind::SurfLagoon)
	{
		S += BedLp.P(Pk) * 0.06f * Swell;
		LapWait -= Dt;
		if (LapWait <= 0.f && LapT > LapDur)
		{
			LapT = 0.f; LapDur = R.Range(0.06f, 0.25f); LapAmp = R.Range(0.2f, 1.f); LapWait = R.Range(0.15f, 1.2f);
			LapBp.Bp(R.Range(500.f, 1600.f), 1.2f, Sr);
		}
		if (LapT < LapDur) { S += LapBp.P(W) * FMath::Sin(PI * LapT / LapDur) * LapAmp * 0.6f; LapT += Dt; }
	}
	else if (Kind == EAmbientKind::Jungle || Kind == EAmbientKind::DryForest || Kind == EAmbientKind::Palms)
	{
		S += BedHp.P(Pk) * Gust * (Kind == EAmbientKind::Palms ? 0.14f : 0.06f);
	}
	else if (Kind == EAmbientKind::Waterfall)
	{
		S += (BedLp.P(Br) * 0.9f + BedBp.P(Pk) * 0.5f + BedHp.P(W) * 0.12f) * (0.8f + 0.2f * Swell);
	}
	else if (Kind == EAmbientKind::Village)
	{
		S += BedLp.P(Pk) * 0.02f;
	}
	return S;
}

void FAmbientSoundGen::Render(float* OutMono, int32 Frames)
{
	if (Kind == EAmbientKind::Village && Role == 3)
	{
		const int32 H = FMath::FloorToInt(Hour);
		if (LastBellHour < 0) LastBellHour = H;
		else if (H != LastBellHour)
		{
			LastBellHour = H;
			if (H >= 7 && H <= 21)
			{
				if (RecBell.Srcs.Num() > 0) RecBell.Toll(H % 12 == 0 ? 12 : H % 12, R);
				else bBellPending = true;
			}
		}
	}
	NightMix += ((IsNight() ? 1.f : 0.f) - NightMix) * FMath::Min(1.f, Frames * Dt / 20.f);
	const bool bDawn = RecDay2.IsSet() && Hour > 5.f && Hour < 7.f;
	DawnMix += ((bDawn ? 1.f : 0.f) - DawnMix) * FMath::Min(1.f, Frames * Dt / 20.f);
	const bool bNoSynthAnimals = (Kind == EAmbientKind::Jungle || Kind == EAmbientKind::DryForest || Kind == EAmbientKind::Palms || Kind == EAmbientKind::Gulls);
	for (int32 i = 0; i < Frames; ++i)
	{
		float S = 0.f;
		if (bRecBeds)
		{
			const bool bSurf = Kind == EAmbientKind::SurfBeach || Kind == EAmbientKind::SurfReef || Kind == EAmbientKind::SurfCliff || Kind == EAmbientKind::SurfLagoon || Kind == EAmbientKind::Waterfall;
			if (bSurf || Kind == EAmbientKind::Gulls) S += RecDay.Next(R, Sr) + RecDay2.Next(R, Sr);
			else S += (RecDay.Next(R, Sr) * (1.f - DawnMix) + RecDay2.Next(R, Sr) * DawnMix) * (1.f - NightMix) + (RecNight.Next(R, Sr) + RecNight2.Next(R, Sr)) * NightMix;
			if (RecCalls.Cur || !IsNight()) S += RecCalls.Next(R, Dt);   // gulls: no new calls at night
			if (!bSurf && Kind != EAmbientKind::Gulls) S += Bed() * 0.5f;   // leaf rustle stays synthetic
		}
		else
		{
			S = Bed();
		}
		if (Kind == EAmbientKind::Village)
		{
			if (Hour > 5.f && Hour < 9.f) S += RecMorning.Next(R, Dt);
			S += RecDogs.Next(R, Dt);
			S += RecBell.Next(R, Dt);
		}
		for (int32 v = 0; v < (bNoSynthAnimals ? 0 : NumVoices); ++v)
		{
			FVoice& Vc = V[v];
			if (Vc.Type == None)
			{
				if (bBellPending && v == 1)
				{
					bBellPending = false;
					Vc = FVoice();
					Vc.Type = Bell;
					const int32 H = FMath::FloorToInt(Hour) % 12;
					Vc.Notes = H == 0 ? 12 : H; Vc.NoteDur = Vc.Notes * 2.3f + 5.f; Vc.Dur = Vc.NoteDur; Vc.F0 = 392.f; Vc.Amp = 0.25f; Vc.Wait = 2.f;
					continue;
				}
				Vc.Wait -= Dt;
				if (Vc.Wait <= 0.f) StartCall(Vc, v);
				continue;
			}
			const float Post = Vc.Wait;
			S += RenderCall(Vc);
			if (Vc.Type == None) Vc.Wait = Post;
		}
		OutMono[i] = SoftClip(S);
	}
}

// ======================================================================= components ===

void UAmbientSynth::Setup(EAmbientKind InKind, uint32 Seed, int32 Role)
{
	Kind = InKind;
	SeedV = Seed;
	RoleV = Role;
}

bool UAmbientSynth::Init(int32& SampleRate)
{
	NumChannels = 1;
	Gen = MakeUnique<FAmbientSoundGen>(Kind, SeedV, RoleV, float(SampleRate));
	return true;
}

int32 UAmbientSynth::OnGenerateAudio(float* OutAudio, int32 NumSamples)
{
	if (!Gen) { FMemory::Memzero(OutAudio, NumSamples * sizeof(float)); return NumSamples; }
	Gen->Hour = HourAtomic.load();
	Gen->Render(OutAudio, NumSamples);
	return NumSamples;
}

UAircraftSynth::UAircraftSynth(const FObjectInitializer& Init) : Super(Init)
{
	bIsUISound = true;          // keeps rendering while the game is paused; the generator fades itself out
	bAllowSpatialization = false;
}

void UAircraftSynth::SetParams(const FAircraftSoundParams& In, const FJetSoundParams* Jet, bool bToy)
{
	FScopeLock L(&Lock);
	Pending = In;
	bPendingToy = bToy;
	bPendingJet = Jet != nullptr;
	if (Jet) PendingJet = MakeShared<FJetSoundParams>(*Jet);
}

bool UAircraftSynth::Init(int32& SampleRate)
{
	NumChannels = 2;
	Gen = MakeUnique<FAircraftSoundGen>(float(SampleRate));
	JetGen = MakeShared<FJetSoundGen>(float(SampleRate));
	ToyGen = MakeShared<FToySoundGen>(float(SampleRate));
	return true;
}

int32 UAircraftSynth::OnGenerateAudio(float* OutAudio, int32 NumSamples)
{
	if (!Gen || !JetGen || !ToyGen) { FMemory::Memzero(OutAudio, NumSamples * sizeof(float)); return NumSamples; }
	bool bJet = false, bToy = false;
	{
		FScopeLock L(&Lock);
		Gen->P = JetGen->P = ToyGen->P = Pending;
		bToy = bPendingToy;
		if (PendingJet) JetGen->J = *PendingJet;
		bJet = bPendingJet;
	}
	if (bToy) { ToyGen->Render(OutAudio, NumSamples / 2); return NumSamples; }   // changed in the menu, where it is silent
	const float Want = bJet ? 1.f : 0.f;
	if (JetMix == Want)
	{
		// normally only one of the two is computed
		if (bJet) JetGen->Render(OutAudio, NumSamples / 2);
		else Gen->Render(OutAudio, NumSamples / 2);
		return NumSamples;
	}
	MixBuffer.SetNumUninitialized(NumSamples);
	Gen->Render(OutAudio, NumSamples / 2);
	JetGen->Render(MixBuffer.GetData(), NumSamples / 2);
	const float Step = (bJet ? 1.f : -1.f) / 12000.f;      // a quarter of a second
	for (int32 i = 0; i + 1 < NumSamples; i += 2)
	{
		JetMix = FMath::Clamp(JetMix + Step, 0.f, 1.f);
		OutAudio[i] += (MixBuffer[i] - OutAudio[i]) * JetMix;
		OutAudio[i + 1] += (MixBuffer[i + 1] - OutAudio[i + 1]) * JetMix;
	}
	return NumSamples;
}

// ======================================================================= soundscape ===

namespace
{
	struct FPoolDef { EAmbientKind Kind; const TCHAR* Name; int32 Voices; float Inner, Falloff, Gain; };
	const FPoolDef GPoolDefs[] = {
		{ EAmbientKind::SurfReef, TEXT("surf_reef"), 3, 150.f, 2500.f, 1.0f },
		{ EAmbientKind::SurfBeach, TEXT("surf_beach"), 3, 60.f, 900.f, 0.9f },
		{ EAmbientKind::SurfCliff, TEXT("surf_cliff"), 2, 120.f, 1800.f, 1.0f },
		{ EAmbientKind::SurfLagoon, TEXT("surf_lagoon"), 2, 30.f, 300.f, 0.8f },
		{ EAmbientKind::Jungle, TEXT("jungle"), 4, 80.f, 500.f, 0.9f },
		{ EAmbientKind::DryForest, TEXT("dryforest"), 2, 80.f, 450.f, 0.8f },
		{ EAmbientKind::Palms, TEXT("palms"), 2, 40.f, 250.f, 0.8f },
		{ EAmbientKind::Village, TEXT("village"), 4, 60.f, 600.f, 0.9f },
		{ EAmbientKind::Waterfall, TEXT("waterfall"), 1, 120.f, 1400.f, 1.0f },
		{ EAmbientKind::Gulls, TEXT("gulls"), 2, 60.f, 600.f, 0.9f },
	};
}

AFlightSoundscape::AFlightSoundscape()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bTickEvenWhenPaused = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AFlightSoundscape::LoadPoints()
{
	TArray<FString> Lines;
	FFileHelper::LoadFileToStringArray(Lines, *FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), TEXT("sound_points.csv")));
	for (const FString& L : Lines)
	{
		TArray<FString> C;
		L.ParseIntoArray(C, TEXT(","));
		if (C.Num() < 4 || C[0] == TEXT("kind")) continue;
		for (FPool& P : Pools)
		{
			for (const FPoolDef& D : GPoolDefs)
			{
				if (D.Kind == P.Kind && C[0] == D.Name)
				{
					P.Points.Add(FVector(FCString::Atof(*C[1]) * 100.f, FCString::Atof(*C[2]) * 100.f, FCString::Atof(*C[3]) * 100.f + 150.f));
				}
			}
		}
	}
}

void AFlightSoundscape::BeginPlay()
{
	Super::BeginPlay();
	for (const FPoolDef& D : GPoolDefs)
	{
		FPool& P = Pools.AddDefaulted_GetRef();
		P.Kind = D.Kind;
		P.Inner = D.Inner;
		P.Falloff = D.Falloff;
		P.Gain = D.Gain;
	}
	LoadPoints();
	FlightAudio::FSampleBank::Get().LoadAll();
	uint32 Seed = 11;
	for (FPool& P : Pools)
	{
		const FPoolDef* D = nullptr;
		for (const FPoolDef& X : GPoolDefs) if (X.Kind == P.Kind) D = &X;
		const int32 N = FMath::Min(D->Voices, P.Points.Num());
		for (int32 k = 0; k < N; ++k)
		{
			UAmbientSynth* S = NewObject<UAmbientSynth>(this);
			S->Setup(P.Kind, Seed++, k % 4);
			S->bAllowSpatialization = true;
			S->bOverrideAttenuation = true;
			FSoundAttenuationSettings& A = S->AttenuationOverrides;
			A.bAttenuate = true;
			A.bSpatialize = true;
			A.AttenuationShape = EAttenuationShape::Sphere;
			A.AttenuationShapeExtents = FVector(P.Inner * 100.f, 0.f, 0.f);
			A.FalloffDistance = P.Falloff * 100.f;
			A.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
			A.dBAttenuationAtMax = -50.f;
			A.bAttenuateWithLPF = true;
			A.LPFRadiusMin = P.Inner * 100.f;
			A.LPFRadiusMax = P.Falloff * 100.f;
			A.LPFFrequencyAtMin = 20000.f;
			A.LPFFrequencyAtMax = 2500.f;
			S->SetupAttachment(RootComponent);
			S->RegisterComponent();
			S->SetVolumeMultiplier(0.f);
			S->Start();
			P.VoiceIdx.Add(Voices.Add(S));
			P.Assigned.Add(-1);
			VoiceFade.Add(0.f);
		}
	}
	UE_LOG(LogTemp, Display, TEXT("Soundscape: %d ambient voices"), Voices.Num());
}

void AFlightSoundscape::Reassign(const FVector& Listener)
{
	for (FPool& P : Pools)
	{
		const int32 N = P.VoiceIdx.Num();
		if (N == 0) continue;
		TArray<int32> Order;
		Order.Reserve(P.Points.Num());
		for (int32 i = 0; i < P.Points.Num(); ++i) Order.Add(i);
		Order.Sort([&](int32 A, int32 B) { return FVector::DistSquared(P.Points[A], Listener) < FVector::DistSquared(P.Points[B], Listener); });
		Order.SetNum(FMath::Min(N, Order.Num()));
		TArray<int32> Free;
		for (int32 v = 0; v < N; ++v)
		{
			if (!Order.Contains(P.Assigned[v])) Free.Add(v);
		}
		for (int32 Pt : Order)
		{
			if (P.Assigned.Contains(Pt) || Free.Num() == 0) continue;
			const int32 v = Free.Pop();
			P.Assigned[v] = Pt;
			UAmbientSynth* S = Voices[P.VoiceIdx[v]];
			S->SetWorldLocation(P.Points[Pt]);
			VoiceFade[P.VoiceIdx[v]] = 0.f;
		}
	}
}

void AFlightSoundscape::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	FVector Listener = FVector::ZeroVector;
	if (APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0)) Listener = Cam->GetCameraLocation();
	ReassignTimer -= DeltaSeconds;
	if (ReassignTimer <= 0.f)
	{
		ReassignTimer = 0.5f;
		Reassign(Listener);
	}
	const FVolumes& Vol = FVolumes::Get();
	for (const FPool& P : Pools)
	{
		for (int32 v = 0; v < P.VoiceIdx.Num(); ++v)
		{
			const int32 I = P.VoiceIdx[v];
			const float Target = (P.Assigned[v] >= 0 && !bPaused) ? P.Gain * Vol.Ambience * Vol.Master * (1.f - 0.8f * Masking) : 0.f;
			VoiceFade[I] += (Target - VoiceFade[I]) * FMath::Min(1.f, DeltaSeconds * 2.f);
			Voices[I]->SetVolumeMultiplier(FMath::Max(VoiceFade[I], 0.0001f));
			Voices[I]->SetHour(GTimeOfDayHours);
		}
	}
}
