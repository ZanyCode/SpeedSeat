// Stand-in for UE's automation-test macros: IMPLEMENT_SIMPLE_AUTOMATION_TEST registers the test in a list that
// run_tests.cpp executes. TestTrue/TestFalse/TestEqual record failures like the engine does.
#pragma once
#include "CoreMinimal.h"
#include <vector>

namespace EAutomationTestFlags { enum { EditorContext = 1, ClientContext = 16, EngineFilter = 2, ProductFilter = 4, ApplicationContextMask = 8 }; }

struct FAutomationTestBase
{
	const char* Name;
	int32 Failures = 0;
	explicit FAutomationTestBase(const char* InName);
	virtual ~FAutomationTestBase() = default;
	virtual bool RunTest(const FString& Parameters) = 0;
	bool TestTrue(const char* What, bool b) { if (!b) { ++Failures; std::printf("  FAIL: %s\n", What); } return b; }
	bool TestTrue(const FString& What, bool b) { return TestTrue(*What, b); }
	bool TestFalse(const char* What, bool b) { return TestTrue(What, !b); }
	template <typename A, typename B> bool TestEqual(const char* What, A X, B Y) { return TestTrue(What, X == Y); }
	void AddError(const FString& Msg) { ++Failures; std::printf("  ERROR: %s\n", *Msg); }
	void AddInfo(const FString& Msg) { std::printf("  %s\n", *Msg); }
	static std::vector<FAutomationTestBase*>& All() { static std::vector<FAutomationTestBase*> V; return V; }
};
inline FAutomationTestBase::FAutomationTestBase(const char* InName) : Name(InName) { All().push_back(this); }

#define IMPLEMENT_SIMPLE_AUTOMATION_TEST(TClass, PrettyName, Flags) \
	struct TClass : FAutomationTestBase { TClass() : FAutomationTestBase(PrettyName) {} bool RunTest(const FString& Parameters) override; }; \
	static TClass TClass##Instance;
