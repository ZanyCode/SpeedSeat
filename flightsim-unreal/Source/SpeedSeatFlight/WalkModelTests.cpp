#include "WalkScenarios.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FWalkModelTest, "SpeedSeat.Walk.Model", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)
bool FWalkModelTest::RunTest(const FString&)
{
	WalkScenarios::All([this](const TCHAR* What, bool bOk, float Value) { TestTrue(FString::Printf(TEXT("%s (%.3f)"), What, Value), bOk); });
	return true;
}

#endif
