#include "FortSound.h"
#include "FlightAudio.h"
#include "FortState.h"
#include "FortEffects.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/Engine.h"
#include "Engine/Level.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"

using namespace FlightAudio;

namespace
{
	enum EBus { Ambience, Effects, Ui };      // which slider of the player
	struct FKind { const TCHAR* Name; float Gain, Inner, Reach; EBus Bus = Ambience; float Wait = 1e9f; };      // level at Inner metres, silent at Reach metres; Wait = longest delay of the sound on its way, s (a game: the bang belongs to its picture)
	const FKind Shots[] = { { TEXT("horn"), 1.0f, 12.f, 1500.f }, { TEXT("whistle"), 0.55f, 8.f, 600.f }, { TEXT("cheer"), 0.8f, 10.f, 600.f }, { TEXT("barrier"), 0.4f, 5.f, 120.f },
		{ TEXT("march"), 0.55f, 8.f, 260.f }, { TEXT("kick"), 0.6f, 6.f, 250.f }, { TEXT("clank"), 0.5f, 6.f, 300.f }, { TEXT("mumble"), 0.5f, 3.f, 60.f },
		{ TEXT("launch"), 1.0f, 110.f, 6000.f, Effects, 0.7f }, { TEXT("bang"), 1.0f, 90.f, 2600.f, Effects, 0.9f }, { TEXT("boom"), 1.0f, 260.f, 9000.f, Effects, 1.4f }, { TEXT("splash"), 0.9f, 60.f, 2200.f, Effects, 0.9f },
		{ TEXT("pop"), 0.9f, 110.f, 4500.f, Effects, 0.9f }, { TEXT("flares"), 0.8f, 30.f, 900.f, Effects, 0.f }, { TEXT("missile"), 0.9f, 30.f, 900.f, Effects, 0.f }, { TEXT("hit"), 1.0f, 30.f, 600.f, Effects, 0.f },
		{ TEXT("seen"), 0.8f, 10.f, 100.f, Ui, 0.f }, { TEXT("aimed"), 0.8f, 10.f, 100.f, Ui, 0.f }, { TEXT("incoming"), 0.8f, 10.f, 100.f, Ui, 0.f } };
	const FKind Loops[] = { { TEXT("generator"), 0.55f, 5.f, 420.f }, { TEXT("workshop"), 0.9f, 8.f, 380.f }, { TEXT("harbour"), 0.8f, 18.f, 260.f }, { TEXT("radio"), 0.34f, 3.f, 110.f },
		{ TEXT("pen"), 0.75f, 30.f, 160.f }, { TEXT("bunker"), 0.42f, 14.f, 60.f }, { TEXT("lorry"), 0.75f, 6.f, 700.f }, { TEXT("car"), 0.5f, 5.f, 420.f }, { TEXT("boat"), 0.75f, 8.f, 900.f },
		{ TEXT("weld"), 0.8f, 4.f, 160.f }, { TEXT("fire"), 0.6f, 2.5f, 60.f }, { TEXT("siren"), 0.75f, 150.f, 6500.f, Effects }, { TEXT("rocket"), 1.0f, 28.f, 1800.f, Effects }, { TEXT("cannon"), 0.8f, 20.f, 2500.f, Effects } };
	static_assert(UE_ARRAY_COUNT(Shots) == int32(EFortSfx::Num) && UE_ARRAY_COUNT(Loops) == int32(EFortLoop::Num));
	// the fight on foot: what belongs to a hit is louder than the shot, a miss is quieter than both
	const FKind Foot[] = {
		{ TEXT("foot_tick"), 1.0f, 10.f, 100.f, Effects, 0.f }, { TEXT("foot_ding"), 0.8f, 10.f, 100.f, Effects, 0.f }, { TEXT("foot_thump"), 1.0f, 10.f, 100.f, Effects, 0.f }, { TEXT("foot_chord"), 0.8f, 10.f, 100.f, Effects, 0.f },
		{ TEXT("foot_grunt"), 0.8f, 9.f, 140.f, Effects, 0.02f }, { TEXT("foot_tumble"), 0.8f, 9.f, 120.f, Effects, 0.02f }, { TEXT("foot_stars"), 0.5f, 7.f, 60.f, Effects, 0.02f }, { TEXT("foot_clank"), 0.7f, 6.f, 90.f, Effects, 0.02f },
		{ TEXT("foot_rifle"), 0.55f, 10.f, 100.f, Effects, 0.f }, { TEXT("foot_blunder"), 0.9f, 10.f, 100.f, Effects, 0.f }, { TEXT("foot_enemy"), 0.7f, 12.f, 400.f, Effects, 0.15f }, { TEXT("foot_coco"), 1.0f, 18.f, 700.f, Effects, 0.1f },
		{ TEXT("foot_bounce"), 0.6f, 6.f, 80.f, Effects, 0.02f }, { TEXT("foot_throw"), 0.6f, 10.f, 100.f, Effects, 0.f }, { TEXT("foot_reload"), 0.6f, 10.f, 100.f, Effects, 0.f }, { TEXT("foot_load"), 0.6f, 10.f, 100.f, Effects, 0.f },
		{ TEXT("foot_dry"), 0.6f, 10.f, 100.f, Effects, 0.f }, { TEXT("foot_switch"), 0.5f, 10.f, 100.f, Effects, 0.f }, { TEXT("foot_sand"), 0.4f, 7.f, 120.f, Effects, 0.05f }, { TEXT("foot_grass"), 0.4f, 7.f, 120.f, Effects, 0.05f },
		{ TEXT("foot_stone"), 0.4f, 7.f, 120.f, Effects, 0.05f }, { TEXT("foot_wood"), 0.45f, 7.f, 120.f, Effects, 0.05f }, { TEXT("foot_metal"), 0.4f, 7.f, 140.f, Effects, 0.05f }, { TEXT("foot_water"), 0.4f, 7.f, 120.f, Effects, 0.05f },
		{ TEXT("foot_hurt"), 0.9f, 10.f, 100.f, Effects, 0.f }, { TEXT("foot_whiz"), 0.6f, 4.f, 40.f, Effects, 0.f }, { TEXT("foot_down"), 0.8f, 10.f, 100.f, Effects, 0.f }, { TEXT("foot_shout"), 0.8f, 12.f, 220.f, Effects, 0.1f } };
	constexpr int32 MaxVoices = 20;
	constexpr float Ceiling = 0.80f;

	enum class ERoom : uint8 { Outside, Bunker, Pen, Hall };
	struct FEcho { float T60, Wet, Bright; };
	FEcho EchoOf(ERoom R) { return R == ERoom::Bunker ? FEcho{ 1.5f, 0.34f, 2600.f } : R == ERoom::Pen ? FEcho{ 3.6f, 0.55f, 2000.f } : R == ERoom::Hall ? FEcho{ 1.6f, 0.26f, 3000.f } : FEcho{ 0.3f, 0.f, 3000.f }; }
	struct FRoom { FTransform T; FVector Half; ERoom Kind; };

	/** What the game thread wants to hear, for the audio thread. */
	struct FVoiceIn { int32 Id = 0; const FClip* Clip = nullptr; bool bLoop = false; float Rate = 1.f, L = 0.f, R = 0.f, Cut = 18000.f, Delay = 0.f; };

	struct FVoiceOut
	{
		FVoiceIn In;
		double Pos = 0.0;
		float L = 0.f, R = 0.f, Rate = 1.f, Cut = 18000.f, Wait = 0.f;
		bool bNew = true, bDone = false, bWanted = true;
		FBiquad Lp;
	};

	/** Echo of a room: four feedback lines that pass everything on to each other. */
	struct FFortEcho
	{
		TArray<float> Line[4], Diff[2];
		int32 At[4] = {}, Da[2] = {};
		float Low[4] = {}, Fb[4] = {}, Wet = 0.f, Damp = 0.3f;
		void Init(float Sr)
		{
			const float Ms[4] = { 31.7f, 41.3f, 53.9f, 67.1f }, D[2] = { 7.3f, 11.9f };
			for (int32 I = 0; I < 4; ++I) { Line[I].Init(0.f, int32(Ms[I] * 0.001f * Sr)); At[I] = 0; }
			for (int32 I = 0; I < 2; ++I) { Diff[I].Init(0.f, int32(D[I] * 0.001f * Sr)); Da[I] = 0; }
		}
		void Set(const FEcho& E, float Sr)
		{
			for (int32 I = 0; I < 4; ++I) Fb[I] = FMath::Pow(10.f, -3.f * Line[I].Num() / Sr / E.T60);
			Damp = 1.f - FMath::Exp(-2.f * PI * E.Bright / Sr);
		}
		void Next(float X, float& L, float& R)
		{
			for (int32 I = 0; I < 2; ++I)
			{
				float& M = Diff[I][Da[I]];
				const float Y = M - 0.6f * X;
				M = X + 0.6f * Y;
				X = Y;
				if (++Da[I] >= Diff[I].Num()) Da[I] = 0;
			}
			float V[4];
			for (int32 I = 0; I < 4; ++I) { Low[I] += (Line[I][At[I]] - Low[I]) * Damp; V[I] = Low[I] * Fb[I]; }
			const float S = (V[0] + V[1] + V[2] + V[3]) * 0.5f;
			for (int32 I = 0; I < 4; ++I)
			{
				Line[I][At[I]] = X * 0.5f + V[I] - S;
				if (++At[I] >= Line[I].Num()) At[I] = 0;
			}
			L += (V[0] + V[2]) * Wet;
			R += (V[1] + V[3]) * Wet;
		}
	};
}

/** Everything that sounds, without anything of the engine's objects, so that the test can render it as well. */
struct FFortMix
{
	// --- game thread
	struct FSource
	{
		int32 Id = 0;
		const FClip* Clip = nullptr;
		FKind Kind{};
		bool bLoop = false;
		FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector;
		float Gain = 1.f, Pitch = 1.f, Delay = 0.f, Left = 1e9f;
		bool bHead = false;                       // in the player's ears, no place
		double Seen = -1.0;                       // engines: last call; < 0 = stays
		uint32 Key = 0;
		TWeakObjectPtr<const AActor> Owner;
		int32 Room = -2;                          // -2 = not looked up yet, -1 = outside
	};
	TArray<FSource> Sources;
	TArray<FRoom> Rooms;
	int32 LastId = 0;
	double Now = 0.0;
	FVector Ear = FVector::ZeroVector, EarVel = FVector::ZeroVector;
	bool bEar = false;
	float Bus[3] = { 1.f, 1.f, 1.f };
	FRng Rnd{ 9127 };
	TMap<FString, int32> LastTake;

	// --- both
	FCriticalSection Lock;
	TArray<FVoiceIn> Wanted;
	float Volume = 1.f;
	ERoom EarRoom = ERoom::Outside;
	std::atomic<bool> bSilent{ true };

	// --- audio thread
	TArray<TUniquePtr<FVoiceOut>> Voices;
	TArray<FVoiceIn> Now_;
	FFortEcho Echo;
	ERoom HeardRoom = ERoom::Outside;
	float Sr = 48000.f, VolS = 0.f, Squeeze = 1.f;
	float LastPeak = 0.f;

	static const FClip* Pick(const TCHAR* Name, FRng& R, TMap<FString, int32>& Last)
	{
		const TArray<const FClip*> C = FSampleBank::Get().FindAll(*FString::Printf(TEXT("fort_%s_"), Name));
		if (!C.Num()) return nullptr;
		int32 I = R.Int(0, C.Num() - 1);
		int32& L = Last.FindOrAdd(Name, -1);
		if (I == L) I = (I + 1) % C.Num();
		L = I;
		return C[I];
	}

	int32 RoomAt(const FVector& P) const
	{
		for (int32 I = 0; I < Rooms.Num(); ++I)
		{
			const FVector Q = Rooms[I].T.InverseTransformPositionNoScale(P);
			if (FMath::Abs(Q.X) < Rooms[I].Half.X && FMath::Abs(Q.Y) < Rooms[I].Half.Y && FMath::Abs(Q.Z) < Rooms[I].Half.Z) return I;
		}
		return -1;
	}

	FSource* AddSource(const FKind& K, bool bLoop, const FVector& Where, float Gain, float Pitch)
	{
		const FClip* C = Pick(K.Name, Rnd, LastTake);
		if (!C) return nullptr;
		FSource& S = Sources.AddDefaulted_GetRef();
		S.Id = ++LastId;
		S.Clip = C;
		S.Kind = K;
		S.bLoop = bLoop;
		S.Pos = Where;
		S.Gain = Gain;
		S.Pitch = Pitch;
		if (!bLoop) S.Left = C->N / 48000.f / FMath::Max(Pitch * 0.9f, 0.1f) + 0.2f;
		return &S;
	}

	void Update(float Dt, const FVector& Eye, const FVector& Right, float Vol)
	{
		Now += Dt;
		if (bEar && Dt > 1e-4f)
		{
			const FVector V = (Eye - Ear) / Dt;
			if (V.SizeSquared() < FMath::Square(90000.0)) EarVel = FMath::VInterpTo(EarVel, V, Dt, 8.f);      // a jump of the camera is no speed
		}
		Ear = Eye;
		bEar = true;
		const int32 In = RoomAt(Eye);
		TArray<FVoiceIn> Out;
		for (int32 I = Sources.Num() - 1; I >= 0; --I)
		{
			FSource& S = Sources[I];
			if (S.Seen >= 0.0 && Now - S.Seen > 0.5) { Sources.RemoveAt(I); continue; }
			if (const AActor* A = S.Owner.Get()) S.Pos = A->GetActorLocation();
			if (S.bHead) { S.Pos = Eye; S.Vel = EarVel; }
			const float D = float(FVector::Dist(S.Pos, Eye)) * 0.01f;
			if (!S.bLoop)
			{
				if (S.Left > 1e8f) continue;
				S.Left -= Dt;
				if (S.Left < -S.Delay) { Sources.RemoveAt(I); continue; }
			}
			if (D > S.Kind.Reach) continue;
			if (S.Room == -2 || S.Seen >= 0.0) S.Room = RoomAt(S.Pos);
			const FVector Dir = (S.Pos - Eye).GetSafeNormal();
			const float Edge = 1.f - FMath::SmoothStep(0.55f, 1.f, D / S.Kind.Reach);
			float G = S.Kind.Gain * S.Gain * S.Kind.Inner / FMath::Max(D, S.Kind.Inner) * Edge;
			if (S.Kind.Name == Loops[int32(EFortLoop::Weld)].Name && S.Owner.IsValid()) G *= UFortEffects::WeldLevel;      // only while somebody welds
			if (S.Kind.Name == Loops[int32(EFortLoop::Fire)].Name && S.Owner.IsValid()) G *= UFortEffects::FireLevel;
			float Cut = 700.f + 17000.f * FMath::Exp(-FMath::Max(D - S.Kind.Inner, 0.f) / 260.f);
			G *= Bus[S.Kind.Bus];
			if (S.Kind.Inner > 100.f) Cut = FMath::Max(Cut, 700.f + 5000.f * FMath::Exp(-D / 2500.f));      // what is loud enough for kilometres keeps some of its edge
			if (S.bHead) Cut = 18000.f;
			else if (S.Room != In) { G *= 0.30f; Cut = FMath::Min(Cut, 900.f); }      // a wall of rock or concrete between
			const float Away = FMath::Clamp(float(FVector::DotProduct(S.Vel - EarVel, Dir)) * 0.01f, -170.f, 170.f);
			FVoiceIn V;
			V.Id = S.Id;
			V.Clip = S.Clip;
			V.bLoop = S.bLoop;
			V.Rate = FMath::Clamp(S.Pitch * 343.f / (343.f + Away), 0.3f, 3.f);
			const float Side = float(FVector::DotProduct(Dir, Right)) * FMath::Clamp(D / S.Kind.Inner, 0.f, 1.f) * 0.8f;
			const float A = (Side + 1.f) * PI * 0.25f;
			V.L = G * FMath::Cos(A) * 1.4142f;
			V.R = G * FMath::Sin(A) * 1.4142f;
			V.Cut = Cut;
			V.Delay = S.Delay;
			if (G > 0.0008f) Out.Add(V);
		}
		if (Out.Num() > MaxVoices)
		{
			Out.Sort([](const FVoiceIn& A, const FVoiceIn& B) { return A.L + A.R > B.L + B.R; });
			Out.SetNum(MaxVoices);
		}
		FScopeLock L(&Lock);
		Wanted = MoveTemp(Out);
		Volume = Vol;
		EarRoom = In >= 0 ? Rooms[In].Kind : ERoom::Outside;
		bSilent = Wanted.Num() == 0;
	}

	void Start(float InSr) { Sr = InSr; Echo.Init(Sr); Echo.Set(EchoOf(ERoom::Outside), Sr); }

	void Render(float* Out, int32 Frames)
	{
		FMemory::Memzero(Out, Frames * 2 * sizeof(float));
		float Vol;
		ERoom Room;
		{
			FScopeLock L(&Lock);
			Now_ = Wanted;
			Vol = Volume;
			Room = EarRoom;
		}
		for (TUniquePtr<FVoiceOut>& V : Voices) V->bWanted = false;
		for (const FVoiceIn& I : Now_)
		{
			TUniquePtr<FVoiceOut>* Have = Voices.FindByPredicate([&](const TUniquePtr<FVoiceOut>& V) { return V->In.Id == I.Id; });
			if (!Have)
			{
				Have = &Voices.Add_GetRef(MakeUnique<FVoiceOut>());
				(*Have)->Wait = I.Delay;
				(*Have)->Rate = I.Rate;
				(*Have)->Cut = I.Cut;
				if (I.bLoop) (*Have)->Pos = double((uint32(I.Id) * 2654435761u) >> 8) / 16777216.0 * (I.Clip->N - 2);      // two lorries never run in step
				else { (*Have)->L = I.L; (*Have)->R = I.R; }
			}
			(*Have)->In = I;
			(*Have)->bWanted = true;
		}
		if (Room != HeardRoom) { HeardRoom = Room; if (Room != ERoom::Outside) Echo.Set(EchoOf(Room), Sr); }
		const float WetTo = EchoOf(Room).Wet, Smooth = 1.f - FMath::Exp(-64.f / Sr / 0.04f);
		if (!Voices.Num() && Echo.Wet < 1e-4f && WetTo == 0.f) { VolS = Vol; return; }

		for (int32 K = Voices.Num() - 1; K >= 0; --K)
		{
			FVoiceOut& V = *Voices[K];
			const FClip& C = *V.In.Clip;
			const float ToL = V.bWanted ? V.In.L : 0.f, ToR = V.bWanted ? V.In.R : 0.f;
			for (int32 Base = 0; Base < Frames && !V.bDone; Base += 64)
			{
				const int32 N = FMath::Min(64, Frames - Base);
				if (V.Wait > 0.f) { V.Wait -= N / Sr; continue; }
				const float L0 = V.L, R0 = V.R;
				V.L += (ToL - V.L) * Smooth;
				V.R += (ToR - V.R) * Smooth;
				V.Rate += (V.In.Rate - V.Rate) * Smooth;
				V.Cut += (V.In.Cut - V.Cut) * Smooth;
				V.Lp.Lp(FMath::Clamp(V.Cut, 200.f, Sr * 0.45f), 0.6f, Sr);
				const double Step = V.Rate * 48000.0 / Sr;
				for (int32 I = 0; I < N; ++I)
				{
					if (V.Pos >= C.N - 1)
					{
						if (!V.In.bLoop) { V.bDone = true; break; }
						V.Pos -= C.N - 1;
					}
					const float X = V.Lp.P(C.At(V.Pos)), U = float(I) / N;
					V.Pos += Step;
					Out[(Base + I) * 2] += X * FMath::Lerp(L0, V.L, U);
					Out[(Base + I) * 2 + 1] += X * FMath::Lerp(R0, V.R, U);
				}
			}
			if (V.bDone && !V.bWanted || !V.bWanted && V.L + V.R < 1e-4f) Voices.RemoveAtSwap(K);
		}
		LastPeak = 0.f;
		for (int32 I = 0; I < Frames; ++I)
		{
			VolS += (Vol - VolS) * 0.0005f;
			Echo.Wet += (WetTo - Echo.Wet) * 0.0001f;
			float L = Out[I * 2], R = Out[I * 2 + 1];
			if (Echo.Wet > 1e-4f) Echo.Next((L + R) * 0.5f, L, R);
			L *= VolS;
			R *= VolS;
			// limiter: at once down, slowly up again
			const float Pk = FMath::Max(FMath::Abs(L), FMath::Abs(R));
			Squeeze = FMath::Min(Squeeze + (1.f - Squeeze) * 0.0001f, Pk > Ceiling ? Ceiling / Pk : 1.f);
			Out[I * 2] = L * Squeeze;
			Out[I * 2 + 1] = R * Squeeze;
			LastPeak = FMath::Max(LastPeak, Pk * Squeeze);
		}
	}
};

// ----------------------------------------------------------------- component

UFortSynth::UFortSynth(const FObjectInitializer& I) : Super(I)
{
	bAllowSpatialization = false;
	bIsUISound = true;              // goes on while the game is paused; the mixer fades itself out
}

bool UFortSynth::Init(int32& SampleRate)
{
	NumChannels = 2;
	if (Mix) Mix->Start(float(SampleRate));
	return true;
}

int32 UFortSynth::OnGenerateAudio(float* Out, int32 N)
{
	if (Mix) Mix->Render(Out, N / 2);
	else FMemory::Memzero(Out, N * sizeof(float));
	return N;
}

// ----------------------------------------------------------------- the calls of the others

UFortSound* UFortSound::Get(const UObject* C)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(C, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UFortSound>() : nullptr;
}

void UFortSound::Play(EFortSfx What, const FVector& Where, float Gain, float Pitch)
{
	if (!Mix || What >= EFortSfx::Num) return;
	const FKind& K = Shots[int32(What)];
	const float D = float(FVector::Dist(Where, Mix->Ear)) * 0.01f;
	if (What == EFortSfx::Bang && D > K.Reach) { Play(EFortSfx::Boom, Where, Gain, Pitch); return; }
	if (D > K.Reach || Mix->Sources.Num() > 200) return;
	if (FFortMix::FSource* S = Mix->AddSource(K, false, Where, Gain, Pitch * Mix->Rnd.Range(0.97f, 1.03f))) S->Delay = FMath::Min(D / 343.f, K.Wait);
	if (What == EFortSfx::Bang) Play(EFortSfx::Boom, Where, Gain * FMath::SmoothStep(150.f, 1200.f, D) + 0.25f * Gain);      // from afar only the roll is left
}

void UFortSound::PlayFoot(const TCHAR* Name, const FVector* Where, float Gain, float Pitch)
{
	if (!Mix || Mix->Sources.Num() > 200) return;
	const FKind* K = nullptr;
	for (const FKind& X : Foot) if (FCString::Strcmp(X.Name + 5, Name) == 0) K = &X;
	if (!K) return;
	const FVector At = Where ? *Where : Mix->Ear;
	const float D = float(FVector::Dist(At, Mix->Ear)) * 0.01f;
	if (D > K->Reach) return;
	FFortMix::FSource* S = Mix->AddSource(*K, false, At, Gain, Pitch * Mix->Rnd.Range(0.97f, 1.03f));
	if (!S) return;
	S->bHead = !Where;
	S->Delay = FMath::Min(D / 343.f, K->Wait);
}

void UFortSound::Engine(uint32 Key, EFortLoop What, const FVector& Where, const FVector& Vel, float Rev)
{
	if (!Mix || What >= EFortLoop::Num) return;
	const FKind& K = Loops[int32(What)];
	FFortMix::FSource* S = Mix->Sources.FindByPredicate([Key](const FFortMix::FSource& X) { return X.Seen >= 0.0 && X.Key == Key; });
	if (!S)
	{
		if (FVector::Dist(Where, Mix->Ear) * 0.01 > K.Reach) return;
		S = Mix->AddSource(K, true, Where, 1.f, 1.f);
		if (!S) return;
		S->Key = Key;
	}
	Rev = FMath::Clamp(Rev, 0.f, 1.f);
	S->Seen = Mix->Now;
	S->Pos = Where;
	S->Vel = Vel;
	S->Gain = 0.55f + 0.45f * Rev;
	S->Pitch = What == EFortLoop::Boat ? 0.80f + 1.0f * Rev : 0.72f + 1.25f * Rev;
}

int32 UFortSound::AddLoop(EFortLoop What, const FVector& Where, float Gain)
{
	if (!Mix || What >= EFortLoop::Num) return 0;
	const FFortMix::FSource* S = Mix->AddSource(Loops[int32(What)], true, Where, Gain, 1.f);
	return S ? S->Id : 0;
}

void UFortSound::RemoveLoop(int32 Id)
{
	if (Mix) Mix->Sources.RemoveAll([Id](const FFortMix::FSource& S) { return S.Id == Id; });
}

void UFortSound::Move(uint32 Key, EFortLoop What, const FVector& Where, const FVector& Vel, float Gain, float Pitch, bool bHead)
{
	const FKind& K = Loops[int32(What)];
	FFortMix::FSource* S = Mix->Sources.FindByPredicate([Key](const FFortMix::FSource& X) { return X.Seen >= 0.0 && X.Key == Key; });
	if (!S)
	{
		if (!bHead && FVector::Dist(Where, Mix->Ear) * 0.01 > K.Reach) return;
		S = Mix->AddSource(K, true, Where, Gain, Pitch);
		if (!S) return;
		S->Key = Key;
		S->bHead = bHead;
	}
	S->Seen = Mix->Now;
	S->Pos = Where;
	S->Vel = Vel;
	S->Gain = Gain;
	S->Pitch = Pitch;
}

void UFortSound::Fight(float Dt)
{
	const UFortState* St = UFortState::Get(this);
	if (!St || Dt <= 0.f) return;
	// the siren winds up and runs down; after the first long wail it only comes back now and then
	const bool bAlarm = St->Alert == EFortAlert::Alarm;
	AlarmFor = bAlarm ? AlarmFor + Dt : 0.f;
	if (!bAlarm) bSirenOff = false;
	const bool bWail = bAlarm && !bSirenOff && (AlarmFor < 48.f || FMath::Fmod(AlarmFor, 75.f) < 19.2f);
	SirenLevel = FMath::FInterpConstantTo(SirenLevel, bWail ? 1.f : 0.f, Dt, bWail ? 0.45f : 0.22f);
	if (SirenLevel > 0.01f) Move(0x51E40000u, EFortLoop::Siren, UFortState::Centre + FVector(-48000.0, 12000.0, 3800.0), FVector::ZeroVector, FMath::Square(SirenLevel), 0.45f + 0.55f * SirenLevel);
	for (const FFortThreat& T : St->Threats) if (T.bBurning) Move(0x52000000u + T.Id, EFortLoop::Rocket, T.Pos, T.Vel, T.bAtPlayer ? 1.f : 0.6f, T.bAtPlayer ? 1.f : 1.3f);
	if (St->Arms.bCannonOn) Move(0x53000000u, EFortLoop::Cannon, Mix->Ear, FVector::ZeroVector, 1.f, 1.f, true);

	// seen: two notes, soon rarely; aimed at: a steady one; a rocket on its way: faster the nearer it is
	const int32 W = FMath::Clamp(St->Warning, 0, 3);
	if (W != LastWarning) { if (W > LastWarning) ToneIn = 0.f; WarnedFor = 0.f; LastWarning = W; }
	WarnedFor += Dt;
	ToneIn -= Dt;
	if (W && ToneIn <= 0.f)
	{
		float Near = 99.f;
		for (const FFortThreat& T : St->Threats) if (T.bAtPlayer) Near = FMath::Min(Near, T.TimeToGo);
		ToneIn = W == 1 ? (WarnedFor < 8.f ? 4.f : 14.f) : W == 2 ? 1.15f : FMath::GetMappedRangeValueClamped(FVector2f(1.f, 8.f), FVector2f(0.27f, 0.75f), Near);
		if (FFortMix::FSource* S = Mix->AddSource(Shots[int32(W == 1 ? EFortSfx::Seen : W == 2 ? EFortSfx::Aimed : EFortSfx::Incoming)], false, Mix->Ear, W == 1 ? 0.6f : W == 2 ? 0.7f : 0.85f, 1.f)) S->bHead = true;
	}
}

void UFortSound::Hear(FName What, const FVector& Where)
{
	if (What == FName(TEXT("siren_off"))) { bSirenOff = true; return; }
	if (What == FName(TEXT("siren_on"))) { bSirenOff = false; return; }
	for (int32 I = 0; I < int32(EFortSfx::Num); ++I) if (What == FName(Shots[I].Name)) { Play(EFortSfx(I), Where); return; }
}

// ----------------------------------------------------------------- the level

void UFortSound::ReadLevel()
{
	if (!Mix) return;
	Mix->Sources.RemoveAll([](const FFortMix::FSource& S) { return !S.Owner.IsExplicitlyNull(); });
	Mix->Rooms.Reset();
	int32 Found = 0;
	for (const ULevel* L : GetWorld()->GetLevels())
	{
		if (!L || !L->bIsVisible) continue;
		for (const AActor* A : L->Actors)
		{
			if (!A) continue;
			for (const FName& Tag : A->Tags)
			{
				const FString T = Tag.ToString();
				if (!T.StartsWith(TEXT("FortSound:")) && !T.StartsWith(TEXT("FortRoom:")) && T != TEXT("FortFx:weld")) continue;
				TArray<FString> W;
				T.ParseIntoArray(W, TEXT(":"));
				if (T.StartsWith(TEXT("FortRoom:")) && W.Num() >= 5)
				{
					const ERoom K = W[1] == TEXT("pen") ? ERoom::Pen : W[1] == TEXT("hall") ? ERoom::Hall : ERoom::Bunker;
					Mix->Rooms.Add({ FTransform(A->GetActorRotation(), A->GetActorLocation()), FVector(FCString::Atof(*W[2]), FCString::Atof(*W[3]), FCString::Atof(*W[4])) * 100.0, K });
					continue;
				}
				if (W.Num() < 2) continue;
				for (int32 I = 0; I < int32(EFortLoop::Num); ++I)
				{
					if (!W[1].Equals(Loops[I].Name, ESearchCase::IgnoreCase)) continue;
					if (FFortMix::FSource* S = Mix->AddSource(Loops[I], true, A->GetActorLocation(), W.Num() > 2 && W[0] == TEXT("FortSound") ? FCString::Atof(*W[2]) : 1.f, 1.f)) { S->Owner = A; ++Found; }
				}
			}
		}
	}
	for (FFortMix::FSource& S : Mix->Sources) S.Room = -2;
	if (Found || Mix->Rooms.Num()) UE_LOG(LogTemp, Display, TEXT("FortSound: %d sources and %d rooms in the level"), Found, Mix->Rooms.Num());
}

void UFortSound::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	FSampleBank::Get().LoadAll();
	Mix = MakeShared<FFortMix>();
	for (const FClip* C : FSampleBank::Get().FindAll(TEXT("fort_"))) C->TouchAsync(0, C->N);
	ReadLevel();
	FWorldDelegates::LevelAddedToWorld.AddWeakLambda(this, [this](ULevel*, UWorld* W) { if (W == GetWorld()) ReadLevel(); });
	FWorldDelegates::LevelRemovedFromWorld.AddWeakLambda(this, [this](ULevel*, UWorld* W) { if (W == GetWorld()) ReadLevel(); });
	if (UFortState* S = UFortState::Get(&World)) 
	{
		S->OnSound.AddUObject(this, &UFortSound::Hear);
		auto Ears = [this](EFortSfx What) { if (Mix) if (FFortMix::FSource* X = Mix->AddSource(Shots[int32(What)], false, Mix->Ear, 1.f, Mix->Rnd.Range(0.96f, 1.04f))) X->bHead = true; };
		S->OnLaunch.AddWeakLambda(this, [this, Ears](const FFortThreat& T) { if (T.bAtPlayer) Play(EFortSfx::Launch, T.Pos); else Ears(EFortSfx::Missile); });
		S->OnFlares.AddWeakLambda(this, [Ears](const FVector&, const FVector&) { Ears(EFortSfx::Flares); });
		S->OnPlayerHit.AddWeakLambda(this, [Ears](const FVector&, bool) { Ears(EFortSfx::Hit); });
	}
}

void UFortSound::Deinitialize()
{
	FWorldDelegates::LevelAddedToWorld.RemoveAll(this);
	FWorldDelegates::LevelRemovedFromWorld.RemoveAll(this);
	if (Synth) Synth->Stop();
	Super::Deinitialize();
}

TStatId UFortSound::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UFortSound, STATGROUP_Tickables); }

void UFortSound::Tick(float Dt)
{
	Super::Tick(Dt);
	if (!Mix) return;
	Fight(GetWorld()->IsPaused() ? 0.f : Dt);
	if (!Mix->Sources.Num()) return;
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!Cam) return;
	float Mask = 0.f;
	bool bPaused = GetWorld()->IsPaused();
	for (TActorIterator<AFlightSoundscape> It(GetWorld()); It; ++It) { Mask = It->Masking; bPaused |= It->bPaused; break; }
	const FVolumes& Vol = FVolumes::Get();
	Mix->Bus[Ambience] = Vol.Ambience * (1.f - 0.85f * Mask);
	Mix->Bus[Effects] = Vol.Effects * (1.f - 0.35f * Mask);      // the fight is heard over the engine
	Mix->Bus[Ui] = Vol.Ui;
	Mix->Update(Dt, Cam->GetCameraLocation(), FRotationMatrix(Cam->GetCameraRotation()).GetUnitAxis(EAxis::Y), bPaused ? 0.f : Vol.Master);
	if (!Synth && !Mix->bSilent)
	{
		// only once somebody is near the island
		FActorSpawnParameters Sp;
		Sp.ObjectFlags |= RF_Transient;
		Holder = GetWorld()->SpawnActor<AActor>(Sp);
		Synth = NewObject<UFortSynth>(Holder);
		Synth->Mix = Mix;
		Holder->SetRootComponent(Synth);
		Synth->RegisterComponent();
		Synth->Start();
	}
}

// ----------------------------------------------------------------- test

#if WITH_DEV_AUTOMATION_TESTS
/** Walks and flies past the base without a sound card: Saved/AudioRender/fort_*.wav, none may clip. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFortSoundTest, "SpeedSeat.Audio.Fort", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)
bool FFortSoundTest::RunTest(const FString&)
{
	FSampleBank::Get().LoadAll();
	for (const FKind& K : Shots) TestTrue(FString::Printf(TEXT("clips of %s"), K.Name), FSampleBank::Get().FindAll(*FString::Printf(TEXT("fort_%s_"), K.Name)).Num() > 0);
	for (const FKind& K : Foot) TestTrue(FString::Printf(TEXT("clips of %s"), K.Name), FSampleBank::Get().FindAll(*FString::Printf(TEXT("fort_%s_"), K.Name)).Num() > 0);
	for (const FKind& K : Loops) TestTrue(FString::Printf(TEXT("clip of %s"), K.Name), FSampleBank::Get().FindAll(*FString::Printf(TEXT("fort_%s_"), K.Name)).Num() > 0);
	auto Run = [&](const TCHAR* Name, float Seconds, TFunctionRef<void(FFortMix&)> Set, TFunctionRef<FVector(float)> Eye, TFunctionRef<void(FFortMix&, float, int32)> Each)
	{
		FFortMix M;
		M.Start(48000.f);
		Set(M);
		TArray<float> Pcm;
		const int32 Step = 800;
		float Peak = 0.f;
		double Sum = 0.0;
		const double T0 = FPlatformTime::Seconds();
		for (int32 F = 0; F < int32(Seconds * 60); ++F)
		{
			Each(M, F / 60.f, F);
			M.Update(1.f / 60.f, Eye(F / 60.f), FVector(0, 1, 0), 0.9f);
			const int32 At = Pcm.AddZeroed(Step * 2);
			M.Render(Pcm.GetData() + At, Step);
			Peak = FMath::Max(Peak, M.LastPeak);
		}
		const double Took = FPlatformTime::Seconds() - T0;
		for (float X : Pcm) Sum += X * X;
		TArray<uint8> B;
		auto U = [&B](uint32 V, int32 N) { B.Append(reinterpret_cast<const uint8*>(&V), N); };
		B.Append(reinterpret_cast<const uint8*>("RIFF"), 4); U(36 + Pcm.Num() * 2, 4);
		B.Append(reinterpret_cast<const uint8*>("WAVEfmt "), 8); U(16, 4); U(1, 2); U(2, 2); U(48000, 4); U(192000, 4); U(4, 2); U(16, 2);
		B.Append(reinterpret_cast<const uint8*>("data"), 4); U(Pcm.Num() * 2, 4);
		for (float X : Pcm) U(uint16(int16(FMath::Clamp(X, -1.f, 1.f) * 32767.f)), 2);
		FFileHelper::SaveArrayToFile(B, *FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("AudioRender"), FString::Printf(TEXT("fort_%s.wav"), Name)));
		UE_LOG(LogTemp, Display, TEXT("AUDIO fort_%-12s rms %.1f dBFS peak %.3f, %.2f ms of processor per 10 ms"), Name, 10.0 * FMath::LogX(10.0, FMath::Max(Sum / Pcm.Num(), 1e-12)), Peak, Took * 1000.0 / (Seconds * 100.0));
		TestTrue(FString::Printf(TEXT("%s does not clip"), Name), Peak <= Ceiling + 0.001f);
		TestTrue(FString::Printf(TEXT("%s is heard"), Name), Peak > 0.01f);
	};
	auto Loop = [](FFortMix& M, EFortLoop K, const FVector& At, float G = 1.f) { M.AddSource(Loops[int32(K)], true, At, G, 1.f); };
	Run(TEXT("camp_walk"), 40.f, [&](FFortMix& M)
	{
		Loop(M, EFortLoop::Generator, FVector(0, 1500, 0)); Loop(M, EFortLoop::Workshop, FVector(2500, -1500, 0)); Loop(M, EFortLoop::Radio, FVector(4200, 700, 0)); Loop(M, EFortLoop::Harbour, FVector(8000, -2500, 0));
		Loop(M, EFortLoop::Weld, FVector(2700, -1200, 0));
	}, [](float T) { return FVector(T * 200.f, 0, 170); }, [&](FFortMix& M, float T, int32 F)
	{
		if (F % 420 == 100) M.AddSource(Shots[(F / 420) % int32(EFortSfx::Num)], false, FVector(T * 200.f + 900, 900, 100), 1.f, 1.f);
	});
	Run(TEXT("bunker"), 24.f, [&](FFortMix& M)
	{
		M.Rooms.Add({ FTransform(FVector(5000, 0, 0)), FVector(3000, 1500, 600), ERoom::Bunker });
		Loop(M, EFortLoop::Bunker, FVector(5000, 0, 200)); Loop(M, EFortLoop::Generator, FVector(1200, 800, 0));
	}, [](float T) { return FVector(T * 250.f, 0, 170); }, [&](FFortMix& M, float T, int32 F) { if (F % 300 == 60) M.AddSource(Shots[int32(F % 600 == 60 ? EFortSfx::Clank : EFortSfx::Mumble)], false, FVector(T * 250.f + 600, 200, 100), 1.f, 1.f); });
	Run(TEXT("lorry_pass"), 14.f, [](FFortMix&) {}, [](float) { return FVector(0, 0, 170); }, [&](FFortMix& M, float T, int32 F)
	{
		if (F == 0) M.AddSource(Loops[int32(EFortLoop::Lorry)], true, FVector::ZeroVector, 1.f, 1.5f);
		M.Sources[0].Pos = FVector(600, (T - 7.f) * 1200.f, 100);
		M.Sources[0].Vel = FVector(0, 1200, 0);
		if (F == 330) M.AddSource(Shots[int32(EFortSfx::Horn)], false, M.Sources[0].Pos, 1.f, 1.f);
	});
	Run(TEXT("fight"), 22.f, [&](FFortMix& M) { M.AddSource(Loops[int32(EFortLoop::Siren)], true, FVector(90000, -40000, 3000), 1.f, 1.f); M.AddSource(Loops[int32(EFortLoop::Rocket)], true, FVector::ZeroVector, 1.f, 1.f); },
		[](float T) { return FVector(T * 6000.f, 0, 20000); }, [&](FFortMix& M, float T, int32 F)
	{
		M.Sources[1].Pos = FVector(T * 6000.f + 1500, (T - 9.f) * 20000.f, 20600);
		M.Sources[1].Vel = FVector(0, 20000, 0);
		auto Ears = [&](EFortSfx What) { if (FFortMix::FSource* X = M.AddSource(Shots[int32(What)], false, M.Ear, 0.8f, 1.f)) X->bHead = true; };
		if (F == 60) M.AddSource(Shots[int32(EFortSfx::Launch)], false, FVector(90000, -30000, 0), 1.f, 1.f);
		if (F == 30) Ears(EFortSfx::Seen);
		if (F > 90 && F < 180 && F % 60 == 0) Ears(EFortSfx::Aimed);
		if (F >= 180 && F < 560 && F % 30 == 0) Ears(EFortSfx::Incoming);
		if (F == 430) Ears(EFortSfx::Flares);
		if (F == 640) M.AddSource(Shots[int32(EFortSfx::Pop)], false, FVector(90000, 40000, 20000), 1.f, 1.f);
		if (F == 800) Ears(EFortSfx::Missile);
		if (F == 1000) { M.AddSource(Shots[int32(EFortSfx::Bang)], false, FVector(110000, -8000, 0), 1.f, 1.f); M.AddSource(Shots[int32(EFortSfx::Boom)], false, FVector(110000, -8000, 0), 1.f, 1.f); }
	});
	Run(TEXT("everything"), 12.f, [&](FFortMix& M)
	{
		for (int32 I = 0; I < 30; ++I) Loop(M, EFortLoop(I % int32(EFortLoop::Num)), FVector(300, (I - 15) * 60, 0));
	}, [](float) { return FVector(0, 0, 170); }, [&](FFortMix& M, float, int32 F) { if (F % 12 == 0) M.AddSource(Shots[(F / 12) % int32(EFortSfx::Num)], false, FVector(400, 100, 0), 1.f, 1.f); });
	return true;
}
#endif
