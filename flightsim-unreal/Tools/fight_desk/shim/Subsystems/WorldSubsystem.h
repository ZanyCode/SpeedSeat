// Stand-in for the parts of the engine that the headers of the arcade fight name; the rules themselves need none of it.
#pragma once
#include "CoreMinimal.h"
#define UCLASS(...)
#define GENERATED_BODY()
#define UPROPERTY(...)
#define SPEEDSEATFLIGHT_API
#define RETURN_QUICK_DECLARE_CYCLE_STAT(A, B) return TStatId()
template <typename... A> struct TNoDelegate { void Broadcast(A...) {} };
#define DECLARE_MULTICAST_DELEGATE_OneParam(N, A) using N = TNoDelegate<A>
#define DECLARE_MULTICAST_DELEGATE_TwoParams(N, A, B) using N = TNoDelegate<A, B>
using FSimpleMulticastDelegate = TNoDelegate<>;
using FName = std::string;
struct TStatId {};
class UWorld; class UObject;
struct UWorldSubsystem { virtual ~UWorldSubsystem() = default; virtual bool ShouldCreateSubsystem(UObject*) const { return true; } virtual void OnWorldBeginPlay(UWorld&) {} };
struct UTickableWorldSubsystem : UWorldSubsystem { virtual void Tick(float) {} virtual TStatId GetStatId() const { return {}; } };
