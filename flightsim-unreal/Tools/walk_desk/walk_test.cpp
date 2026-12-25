// Desk test of the person on foot, see README.md. Exit code = failed checks.
#include "WalkScenarios.h"
#include <cstdio>

int main()
{
	int Failed = 0;
	WalkScenarios::All([&Failed](const TCHAR* What, bool bOk, float Value)
	{
		std::printf("%s  %-42s %8.3f\n", bOk ? "ok  " : "FAIL", What, Value);
		Failed += bOk ? 0 : 1;
	});
	std::printf("%d failed\n", Failed);
	return Failed;
}
