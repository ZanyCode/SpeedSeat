#include "PhysicsScenarios.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// The same checks as Tools/physics_desk, inside Unreal. Run: Automation RunTests SpeedSeat.Physics
#define PHYSICS_TEST(Class, Name, Call) \
	IMPLEMENT_SIMPLE_AUTOMATION_TEST(Class, "SpeedSeat.Physics." Name, EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter) \
	bool Class::RunTest(const FString&) \
	{ \
		PhysicsScenarios::Call([this](const TCHAR* What, float Fps, float Value, float Lo, float Hi) \
			{ TestTrue(FString::Printf(TEXT("%s at %.0f fps: %.2f, allowed %.2f .. %.2f"), What, Fps, Value, Lo, Hi), Value >= Lo && Value <= Hi); }); \
		return true; \
	}

PHYSICS_TEST(FPhysicsCessnaTest, "Cessna", Cessna)
PHYSICS_TEST(FPhysicsJetTest, "Eurofighter", Jet)
PHYSICS_TEST(FPhysicsOthersTest, "JeepToyWalk", Others)
PHYSICS_TEST(FPhysicsJudderTest, "EvenMotion", Judder)
PHYSICS_TEST(FPhysicsSeatTest, "SeatChangeovers", Seat)

#endif
