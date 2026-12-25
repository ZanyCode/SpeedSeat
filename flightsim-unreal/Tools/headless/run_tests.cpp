// Runs every test registered with IMPLEMENT_SIMPLE_AUTOMATION_TEST. Optional argument: name prefix filter.
#include "Misc/AutomationTest.h"
#include <chrono>
#include <cstring>

int main(int Argc, char** Argv)
{
	const char* Filter = Argc > 1 ? Argv[1] : "";
	int Failed = 0, Run = 0;
	for (FAutomationTestBase* T : FAutomationTestBase::All())
	{
		if (std::strncmp(T->Name, Filter, std::strlen(Filter)) != 0) continue;
		std::printf("TEST %s\n", T->Name);
		const auto T0 = std::chrono::steady_clock::now();
		T->RunTest(FString());
		const double Ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - T0).count();
		std::printf("  %s (%.0f ms)\n", T->Failures ? "FAILED" : "passed", Ms);
		++Run; if (T->Failures) ++Failed;
	}
	std::printf("\n%d of %d tests passed\n", Run - Failed, Run);
	return Failed ? 1 : 0;
}
