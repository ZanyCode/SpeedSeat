// Just enough of Unreal's basics to run the rules without the engine (only for trying them out).
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <functional>
#include <string>
#include <vector>
using int32 = int32_t; using uint32 = uint32_t; using uint8 = uint8_t; using TCHAR = wchar_t;
#define TEXT(x) L##x
#define INDEX_NONE (-1)
#define PI 3.1415926535897932f
template <class F> using TFunction = std::function<F>;
template <class T> T&& MoveTemp(T& X) { return static_cast<T&&>(X); }
struct FName { std::wstring S; FName() {} explicit FName(const TCHAR* X) : S(X) {} bool operator==(const FName& O) const { return S == O.S; } };
struct FVector
{
	double X = 0, Y = 0, Z = 0;
	FVector() {} FVector(double x, double y, double z) : X(x), Y(y), Z(z) {}
	static const FVector ZeroVector, ForwardVector;
	FVector operator+(const FVector& O) const { return { X + O.X, Y + O.Y, Z + O.Z }; }
	FVector operator-(const FVector& O) const { return { X - O.X, Y - O.Y, Z - O.Z }; }
	FVector operator*(double S) const { return { X * S, Y * S, Z * S }; }
	FVector& operator*=(double S) { X *= S; Y *= S; Z *= S; return *this; }
	double operator|(const FVector& O) const { return X * O.X + Y * O.Y + Z * O.Z; }
	double SizeSquared() const { return *this | *this; }
	double Size() const { return std::sqrt(SizeSquared()); }
	double Size2D() const { return std::sqrt(X * X + Y * Y); }
	FVector GetSafeNormal() const { const double L = Size(); return L < 1e-4 ? FVector() : *this * (1 / L); }
	static FVector CrossProduct(const FVector& A, const FVector& B) { return { A.Y * B.Z - A.Z * B.Y, A.Z * B.X - A.X * B.Z, A.X * B.Y - A.Y * B.X }; }
	static double Dist(const FVector& A, const FVector& B) { return (A - B).Size(); }
	static double DistSquared(const FVector& A, const FVector& B) { return (A - B).SizeSquared(); }
	static double Dist2D(const FVector& A, const FVector& B) { return (A - B).Size2D(); }
};
inline const FVector FVector::ZeroVector{}, FVector::ForwardVector{ 1, 0, 0 };
struct FMath
{
	template <class T> static T Max(T A, T B) { return A > B ? A : B; }
	template <class T> static T Min(T A, T B) { return A < B ? A : B; }
	template <class T> static T Clamp(T V, T A, T B) { return V < A ? A : V > B ? B : V; }
	template <class T> static T Abs(T V) { return V < 0 ? -V : V; }
	template <class T> static T Sqrt(T V) { return std::sqrt(V); }
	template <class T> static T Cos(T V) { return std::cos(V); }
	template <class T> static T Sin(T V) { return std::sin(V); }
	template <class T> static T Tan(T V) { return std::tan(V); }
	static float Atan2(float A, float B) { return std::atan2(A, B); }
	template <class T> static T Lerp(T A, T B, float F) { return T(A + (B - A) * F); }
	static float SmoothStep(float A, float B, float X) { X = Clamp((X - A) / (B - A), 0.f, 1.f); return X * X * (3 - 2 * X); }
	static float DegreesToRadians(float D) { return D * PI / 180.f; }
	static float RadiansToDegrees(float D) { return D * 180.f / PI; }
	static float FindDeltaAngleDegrees(float A, float B) { float D = std::fmod(B - A, 360.f); return D > 180 ? D - 360 : D < -180 ? D + 360 : D; }
	static void SegmentDistToSegment(FVector A1, FVector B1, FVector A2, FVector B2, FVector& P1, FVector& P2)
	{
		// by trying: exact enough here
		double Best = 1e30;
		for (int i = 0; i <= 24; ++i) for (int k = 0; k <= 24; ++k)
		{
			const FVector P = A1 + (B1 - A1) * (i / 24.0), Q = A2 + (B2 - A2) * (k / 24.0);
			const double D = FVector::DistSquared(P, Q);
			if (D < Best) { Best = D; P1 = P; P2 = Q; }
		}
	}
};
struct FRotator { static float NormalizeAxis(float A) { A = std::fmod(A, 360.f); return A > 180 ? A - 360 : A < -180 ? A + 360 : A; } };
struct FRandomStream
{
	uint32 S; FRandomStream(int32 X) : S(X) {} void Initialize(int32 X) { S = X; }
	float FRand() { S = S * 196314165u + 907633515u; return float(S >> 9) / float(1 << 23); }
	float FRandRange(float A, float B) { return A + (B - A) * FRand(); }
};
template <class T> struct TArray : std::vector<T>
{
	using V = std::vector<T>;
	int32 Num() const { return int32(V::size()); }
	void Add(const T& X) { V::push_back(X); }
	T& AddDefaulted_GetRef() { V::emplace_back(); return V::back(); }
	void AddDefaulted() { V::emplace_back(); }
	void Reset() { V::clear(); }
	void RemoveAt(int32 I) { V::erase(V::begin() + I); }
	T Pop() { T X = V::back(); V::pop_back(); return X; }
	T& Last() { return V::back(); }
	const T& Last() const { return V::back(); }
	bool IsValidIndex(int32 I) const { return I >= 0 && I < Num(); }
	template <class P> T* FindByPredicate(P F) { for (T& X : *this) if (F(X)) return &X; return nullptr; }
	template <class P> int32 IndexOfByPredicate(P F) const { for (int32 I = 0; I < Num(); ++I) if (F((*this)[I])) return I; return INDEX_NONE; }
};
