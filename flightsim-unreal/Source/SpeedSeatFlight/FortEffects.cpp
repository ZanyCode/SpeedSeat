#include "FortEffects.h"
#include "Engine/Engine.h"
#include "Engine/World.h"

// Stand-ins: the interface is final, the look follows.
struct FFortFx {};

UFortEffects* UFortEffects::Get(const UObject* WorldContext)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UFortEffects>() : nullptr;
}
void UFortEffects::Launch(const FVector&, const FVector&, bool) {}
int32 UFortEffects::BeginTrail(EFortTrail, const FVector&, const FVector&) { return 1; }
void UFortEffects::MoveTrail(int32, const FVector&, const FVector&, float) {}
void UFortEffects::EndTrail(int32) {}
void UFortEffects::Flare(const FVector&, const FVector&) {}
FVector UFortEffects::FlareAt(const FVector& From, const FVector& Vel, float T, float* Heat)
{
	const float K = 0.9f;                                   // the air stops it, then it falls with 60 m/s at most
	const float E = (1.f - FMath::Exp(-K * T)) / K;
	if (Heat) *Heat = T < 0.f || T >= FlareSeconds ? 0.f : FMath::Clamp((FlareSeconds - T) / 1.2f, 0.f, 1.f);
	return From + Vel * E - FVector(0, 0, 981.f / K * (T - E));
}
void UFortEffects::Cannon(bool, const FVector&, const FVector&, const FVector&) {}
void UFortEffects::Tracer(const FVector&, const FVector&, float) {}
void UFortEffects::Impact(const FVector&, const FVector&, EFortGround) {}
void UFortEffects::PlayerSmoke(float, const FVector&, const FVector&) {}
void UFortEffects::Burst(const FVector&, const FVector&) {}
void UFortEffects::Explosion(const FVector&, EFortGround, float) {}
void UFortEffects::DestroyLauncher(const FVector&) {}
void UFortEffects::Fire(const FVector&, float, float) {}
void UFortEffects::Dust(uint32, const FVector&, const FVector&, float) {}
void UFortEffects::Reset() {}
bool UFortEffects::IsBusy() const { return false; }
void UFortEffects::OnWorldBeginPlay(UWorld& World) { Super::OnWorldBeginPlay(World); }
void UFortEffects::Deinitialize() { Super::Deinitialize(); }
void UFortEffects::Tick(float Dt) { Super::Tick(Dt); }
TStatId UFortEffects::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UFortEffects, STATGROUP_Tickables); }
