// PhysicsScenarios.h without Unreal. Prints one line per measured value with the worst frame rates; argument: folder for the CSV files.
#include "PhysicsScenarios.h"
#include <cstdio>
#include <map>
#include <string>
#include <vector>

int main(int argc, char** argv)
{
	struct Row { float Fps, V, Lo, Hi; };
	std::vector<std::string> Order;
	std::map<std::string, std::vector<Row>> Rows;
	std::map<std::string, FILE*> Files;
	const std::string Dir = argc > 1 ? argv[1] : "";
	PhysicsScenarios::FLog Log = [&](const TCHAR* Run, float Fps, float T, const FPlayerModel& M, const FVector2D& S)
	{
		const std::string N = Dir + "/" + Run + "_" + std::to_string(int(Fps)) + ".csv";
		FILE*& F = Files[N];
		if (!F) { F = fopen(N.c_str(), "w"); if (!F) return; fprintf(F, "t,n,e,h,ias,vs,roll,pitch,heading,alpha,gx,gy,gz,ground,seat_side,seat_front\n"); }
		float r, p, h; M.GetEulerDeg(r, p, h);
		const FVector V = M.VelWorld();
		fprintf(F, "%.4f,%.3f,%.3f,%.3f,%.2f,%.3f,%.2f,%.2f,%.2f,%.2f,%.3f,%.3f,%.3f,%d,%.3f,%.3f\n", T, M.PosNed.X, M.PosNed.Y, -M.PosNed.Z, M.IasMs, -V.Z, r, p, h, M.AlphaDeg,
			M.SpecificForceAvg.X, M.SpecificForceAvg.Y, M.SpecificForceAvg.Z, M.bOnGround ? 1 : 0, S.X, S.Y);
	};
	PhysicsScenarios::All([&](const TCHAR* What, float Fps, float V, float Lo, float Hi)
	{
		auto& R = Rows[What];
		if (R.empty()) Order.push_back(What);
		// several runs with the same name and frame rate: the worst one counts
		for (Row& O : R) if (O.Fps == Fps && O.Lo == Lo && O.Hi == Hi) { if (V > O.V || !(V >= Lo)) O.V = V; return; }
		R.push_back({ Fps, V, Lo, Hi });
	}, Dir.empty() ? nullptr : &Log);
	int Bad = 0;
	for (const std::string& W : Order)
	{
		bool Ok = true; std::string L; char B[64];
		for (const Row& R : Rows[W]) { const bool K = R.V >= R.Lo && R.V <= R.Hi; Ok &= K; snprintf(B, sizeof B, "%s%9.2f", K ? " " : "!", R.V); L += B; }
		snprintf(B, sizeof B, "   [%g .. %g]", Rows[W][0].Lo, Rows[W][0].Hi);
		printf("%s  %-72s%s%s\n", Ok ? "ok  " : "FAIL", W.c_str(), L.c_str(), B);
		Bad += !Ok;
	}
	for (auto& F : Files) if (F.second) fclose(F.second);
	printf("%d failed\n", Bad);
	return Bad;
}
