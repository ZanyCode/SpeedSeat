#include "FortPeople.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "FortPeopleClips.inl"

namespace
{
	// places in the custom data, the same as in Content/Python/import_fort_people.py
	enum { DSkin = 0, DTop = 3, DLow = 6, DRow = 9, DFrames, DPhase, DRate, DGear, DFromRow, DFromTime };

	float ClipRate(const FFortClip& C, float Speed, float Scale)
	{
		return Speed < 0.f || C.Metres <= 0.f ? C.Rate : Speed / (C.Metres * FMath::Max(Scale, 0.1f));
	}

	int32 Owned(const UInstancedStaticMeshComponent* C)
	{
		const FString Name = C->GetStaticMesh() ? C->GetStaticMesh()->GetName().RightChop(3) : FString();
		for (const FFortGear& G : FortOwned)
			if (Name.Equals(G.Figure, ESearchCase::IgnoreCase)) return G.Gear;
		return 0;
	}

	/** The clip, or standing if this figure has not got what it holds. A mechanic can do without the wrench. */
	const FFortClip& ClipFor(const UInstancedStaticMeshComponent* C, const TCHAR* Clip)
	{
		const FFortClip& K = *FFortPeople::Find(Clip);
		bool bOptional = false;
		for (const TCHAR* N : { TEXT("work"), TEXT("kneel"), TEXT("sunbathe"), TEXT("engine"), TEXT("pass") }) bOptional |= FCString::Stricmp(Clip, N) == 0;
		return K.Item == 0 || bOptional || (Owned(C) & K.Item) ? K : *FFortPeople::Find(TEXT("stand"));
	}

	float WithItem(const UInstancedStaticMeshComponent* C, int32 Gear, const FFortClip& K) { return float((Gear & ~FortHands) | (K.Item & Owned(C))); }
}

TArrayView<const FFortClip> FFortPeople::Clips() { return FortClips; }
TArrayView<const TCHAR* const> FFortPeople::Soldiers() { return MakeArrayView(FortFigures, NumFortSoldiers); }
TArrayView<const TCHAR* const> FFortPeople::Figures() { return FortFigures; }

const FFortClip* FFortPeople::Find(const TCHAR* Clip)
{
	for (const FFortClip& C : FortClips)
		if (FCString::Stricmp(C.Name, Clip) == 0) return &C;
	ensureMsgf(false, TEXT("no clip %s of the garrison"), Clip);
	return &FortClips[0];
}

FFortLook FFortPeople::RandomLook(const TCHAR* Figure, int32 Seed)
{
	FFortLook L;
	FRandomStream R(Seed * 7919 + 13);
	TArray<int32, TInlineAllocator<16>> Mine;
	for (const FFortGear& G : FortLooks)
		if (FCString::Stricmp(G.Figure, Figure) == 0) Mine.Add(G.Gear);
	if (Mine.Num()) L.Gear = Mine[R.RandRange(0, Mine.Num() - 1)];
	int32 Has = 0;
	for (const FFortGear& G : FortOwned)
		if (FCString::Stricmp(G.Figure, Figure) == 0) Has = G.Gear;
	if (R.FRand() < 0.22f) L.Gear |= Has & 128;       // glasses
	if (R.FRand() < 0.18f) L.Gear |= Has & 1024;      // scarf
	if (R.FRand() < 0.7f)       // more or less sun: 0.84 to 1.18 times as bright (the material takes the power 0.45 of it)
		L.Skin = FVector3f(0.17f, 0.085f, 0.05f) * FMath::Pow(R.FRandRange(0.84f, 1.18f), 2.22f);
	if (R.FRand() < 0.8f)       // washed out or nearly new
	{
		for (const FFortCloth& C : FortCloth)
			if (FCString::Stricmp(C.Figure, Figure) == 0)
			{
				const float F = FMath::Min(R.FRandRange(0.66f, 1.36f), 0.85f / FMath::Max3(C.Top[0], C.Low[0], 0.05f)), W = R.FRandRange(0.88f, 1.14f);
				L.Top = FVector3f(C.Top[0] * F * W, C.Top[1] * F, C.Top[2] * F / W);
				L.Low = FVector3f(C.Low[0] * F * W, C.Low[1] * F, C.Low[2] * F / W);
			}
	}
	return L;
}

UInstancedStaticMeshComponent* FFortPeople::Make(AActor* Owner, const TCHAR* Figure)
{
	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Flight/Fort/People/SM_%s.SM_%s"), Figure, Figure), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Mesh || !Owner) return nullptr;
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Owner);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(Mesh);
	C->NumCustomDataFloats = NumData;
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->bAffectDistanceFieldLighting = false;      // it would be the shadow of the rest pose
	C->SetCullDistances(0, 70000);
	if (Owner->GetRootComponent()) C->SetupAttachment(Owner->GetRootComponent());
	C->RegisterComponent();
	return C;
}

int32 FFortPeople::Add(UInstancedStaticMeshComponent* C, const FTransform& World, const FFortLook& Look, const TCHAR* Clip, float Speed, float Phase)
{
	if (!C) return INDEX_NONE;
	const FFortClip& K = ClipFor(C, Clip);
	const int32 I = C->AddInstance(World, true);
	const float D[NumData] = { Look.Skin.X, Look.Skin.Y, Look.Skin.Z, Look.Top.X, Look.Top.Y, Look.Top.Z, Look.Low.X, Look.Low.Y, Look.Low.Z,
		float(K.Row), float(K.Frames), Phase < 0.f ? FMath::FRand() : Phase, ClipRate(K, Speed, float(World.GetScale3D().X)), WithItem(C, Look.Gear, K), -1.f, -1.f };
	C->SetCustomData(I, MakeArrayView(D), true);
	return I;
}

void FFortPeople::Play(UInstancedStaticMeshComponent* C, int32 I, const TCHAR* Clip, float Speed, float Phase)
{
	if (!C || !C->IsValidInstance(I)) return;
	const FFortClip& K = ClipFor(C, Clip);
	const float* Old = &C->PerInstanceSMCustomData[I * NumData];
	const float Now = C->GetWorld() ? float(C->GetWorld()->GetTimeSeconds()) : 0.f;
	FTransform T;
	C->GetInstanceTransform(I, T, true);
	const float Rate = ClipRate(K, Speed, float(T.GetScale3D().X));
	const float Was = FMath::Frac(Old[DPhase] + FMath::Max(Old[DRate], 0.f) * Now);      // where the old clip is in this moment
	const bool bSame = int32(Old[DRow]) == K.Row;
	if (bSame && FMath::IsNearlyEqual(Old[DRate], Rate, 0.001f) && Phase < 0.f) return;

	const bool bSteps = K.Metres > 0.f && Old[DFrames] >= 16.f;      // from walking to running the feet keep step
	const float Start = Phase >= 0.f ? Phase : bSame || bSteps ? Was : FMath::FRand();
	float D[NumData];
	FMemory::Memcpy(D, Old, sizeof(D));
	if (!bSame)
	{
		D[DFromRow] = Old[DRow] + FMath::Min(FMath::FloorToFloat(Was * Old[DFrames]), Old[DFrames] - 1.f);
		D[DFromTime] = Now;
	}
	D[DRow] = float(K.Row);
	D[DGear] = WithItem(C, int32(Old[DGear]), K);
	D[DFrames] = float(K.Frames);
	D[DRate] = Rate;
	D[DPhase] = FMath::Frac(Start - FMath::Frac(Rate * Now) + 1.f);
	C->SetCustomData(I, MakeArrayView(D), true);
}

void FFortPeople::SetLook(UInstancedStaticMeshComponent* C, int32 I, const FFortLook& Look)
{
	if (!C || !C->IsValidInstance(I)) return;
	float D[NumData];
	FMemory::Memcpy(D, &C->PerInstanceSMCustomData[I * NumData], sizeof(D));
	const FVector3f V[3] = { Look.Skin, Look.Top, Look.Low };
	for (int32 K = 0; K < 9; ++K) D[K] = V[K / 3][K % 3];
	D[DGear] = float((Look.Gear & ~FortHands) | (int32(D[DGear]) & FortHands));      // what is in the hands stays there
	C->SetCustomData(I, MakeArrayView(D), true);
}
