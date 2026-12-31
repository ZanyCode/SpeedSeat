// Minimal stand-in for the parts of Unreal's CoreMinimal.h that FlightModel.* uses, so the flight model and its
// tests compile with a plain C++ compiler (Linux/CI, no engine, no GPU). Semantics follow UE 5 (double FVector/FQuat,
// FRandomStream's generator, FMath interpolation helpers). Only add what engine-independent code really needs.
#pragma once
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <initializer_list>
#include <memory>
#include <string>
#include <type_traits>
#include <unordered_map>
#include <vector>

using int32 = int32_t;
using uint32 = uint32_t;
using uint8 = uint8_t;
using int64 = int64_t;
using uint64 = uint64_t;
#define UE_ARRAY_COUNT(A) (sizeof(A) / sizeof((A)[0]))
#define TEXT(x) x
#define SMALL_NUMBER (1.e-8f)
#define KINDA_SMALL_NUMBER (1.e-4f)
#define UE_SMALL_NUMBER SMALL_NUMBER
#define PI (3.1415926535897932f)
typedef char TCHAR;
#define TCHAR_TO_UTF8(x) (x)
#define WITH_DEV_AUTOMATION_TESTS 1

template <typename F> using TFunction = std::function<F>;
template <typename F> using TFunctionRef = std::function<F>;

template <typename T> class TArray
{
	// not vector<T> directly: vector<bool> has no bool& to hand out
	struct FItem { T V; };
	std::vector<FItem> Items;
public:
	TArray() = default;
	TArray(std::initializer_list<T> L) { for (const T& V : L) Add(V); }
	template <typename I> struct TIt { I P; auto& operator*() const { return P->V; } TIt& operator++() { ++P; return *this; } bool operator!=(const TIt& O) const { return P != O.P; } };
	auto begin() { return TIt<decltype(Items.begin())>{ Items.begin() }; } auto end() { return TIt<decltype(Items.end())>{ Items.end() }; }
	auto begin() const { return TIt<decltype(Items.begin())>{ Items.begin() }; } auto end() const { return TIt<decltype(Items.end())>{ Items.end() }; }
	const T* GetData() const { return Items.empty() ? nullptr : &Items[0].V; }
	T* GetData() { return Items.empty() ? nullptr : &Items[0].V; }
	T& Last() { return Items.back().V; }
	void SetNum(int32 N) { Items.resize(N); }
	void RemoveAt(int32 i) { Items.erase(Items.begin() + i); }
	template <typename P> T* FindByPredicate(P Is) { for (FItem& I : Items) if (Is(I.V)) return &I.V; return nullptr; }
	template <typename P> const T* FindByPredicate(P Is) const { for (const FItem& I : Items) if (Is(I.V)) return &I.V; return nullptr; }
	template <typename P> bool ContainsByPredicate(P Is) const { return FindByPredicate(Is) != nullptr; }
	void Init(const T& Value, int32 Count) { Items.assign(Count, FItem{ Value }); }
	void Reset() { Items.clear(); }
	void Empty() { Items.clear(); }
	int32 Add(const T& Value) { Items.push_back(FItem{ Value }); return Num() - 1; }
	int32 Num() const { return (int32)Items.size(); }
	T& operator[](int32 i) { return Items[i].V; }
	const T& operator[](int32 i) const { return Items[i].V; }
};

template <typename K, typename V> class TMap
{
	std::unordered_map<K, V> Items;
public:
	void Reset() { Items.clear(); }
	void Empty() { Items.clear(); }
	int32 Num() const { return (int32)Items.size(); }
	V FindRef(const K& Key) const { const auto It = Items.find(Key); return It == Items.end() ? V() : It->second; }
	V& FindOrAdd(const K& Key) { return Items[Key]; }
	V& FindOrAdd(const K& Key, const V& New) { return Items.try_emplace(Key, New).first->second; }
	void Remove(const K& Key) { Items.erase(Key); }
};

struct FVector;
struct FMath
{
	static float Sign(float X) { return X > 0.f ? 1.f : X < 0.f ? -1.f : 0.f; }
	static float Exp(float X) { return std::exp(X); }
	static void SegmentDistToSegmentSafe(const FVector& A1, const FVector& B1, const FVector& A2, const FVector& B2, FVector& P1, FVector& P2);
	template <typename A, typename B, typename C> static auto Clamp(A X, B Lo, C Hi) { using T = std::common_type_t<A, B, C>; return X < (T)Lo ? (T)Lo : (X > (T)Hi ? (T)Hi : (T)X); }
	template <typename A, typename B> static auto Max(A X, B Y) { using T = std::common_type_t<A, B>; return (T)X > (T)Y ? (T)X : (T)Y; }
	template <typename A, typename B> static auto Min(A X, B Y) { using T = std::common_type_t<A, B>; return (T)X < (T)Y ? (T)X : (T)Y; }
	template <typename A> static A Abs(A X) { return X < 0 ? -X : X; }
	static bool IsNearlyEqual(float A, float B, float Tol = 1e-8f) { return (A > B ? A - B : B - A) <= Tol; }
	template <typename A> static A Square(A X) { return X * X; }
	template <typename A, typename B, typename C> static auto Lerp(A X, B Y, C Alpha) { using T = std::common_type_t<A, B, C>; return (T)X + (T)Alpha * ((T)Y - (T)X); }
	template <typename A> static auto DegreesToRadians(A D) { return D * (A)(3.14159265358979323846 / 180.0); }
	template <typename A> static auto RadiansToDegrees(A R) { return R * (A)(180.0 / 3.14159265358979323846); }
	static float Sin(float X) { return std::sin(X); } static double Sin(double X) { return std::sin(X); }
	static float Cos(float X) { return std::cos(X); } static double Cos(double X) { return std::cos(X); }
	static float Tan(float X) { return std::tan(X); } static double Tan(double X) { return std::tan(X); }
	static float SmoothStep(float A, float B, float X) { if (X < A) return 0.f; if (X >= B) return 1.f; const float F = (X - A) / (B - A); return F * F * (3.f - 2.f * F); }
	static float Atan(float X) { return std::atan(X); } static double Atan(double X) { return std::atan(X); }
	static float Acos(float X) { return std::acos(X); } static double Acos(double X) { return std::acos(X); }
	static int32 CeilToInt(float X) { return (int32)std::ceil(X); } static int32 FloorToInt32(float X) { return (int32)std::floor(X); }
	static float FindDeltaAngleDegrees(float A, float B) { return UnwindDegrees(B - A); }
	static float Asin(float X) { return std::asin(X); } static double Asin(double X) { return std::asin(X); }
	template <typename A, typename B> static auto Atan2(A Y, B X) { using T = std::common_type_t<A, B, float>; return (T)std::atan2((T)Y, (T)X); }
	static float Sqrt(float X) { return std::sqrt(X); } static double Sqrt(double X) { return std::sqrt(X); }
	template <typename A, typename B> static auto Pow(A X, B Y) { using T = std::common_type_t<A, B, float>; return (T)std::pow((T)X, (T)Y); }
	static float Loge(float X) { return std::log(X); } static double Loge(double X) { return std::log(X); }
	template <typename A, typename B> static auto Fmod(A X, B Y) { using T = std::common_type_t<A, B, float>; return (T)std::fmod((T)X, (T)Y); }
	template <typename A> static A UnwindDegrees(A D) { while (D > 180) D -= 360; while (D < -180) D += 360; return D; }
	template <typename A, typename B> static auto FindDeltaAngleDegrees(A From, B To) { return UnwindDegrees(To - From); }
	template <typename A, typename B, typename C, typename D> static auto FInterpTo(A Cur, B Tgt, C Dt, D Speed)
	{ using T = std::common_type_t<A, B, C, D>; if (Speed <= 0) return (T)Tgt; const T Dist = (T)Tgt - (T)Cur; if (Dist * Dist < SMALL_NUMBER) return (T)Tgt; return (T)Cur + Dist * Clamp((T)Dt * (T)Speed, (T)0, (T)1); }
	template <typename A, typename B, typename C, typename D> static auto FInterpConstantTo(A Cur, B Tgt, C Dt, D Speed)
	{ using T = std::common_type_t<A, B, C, D>; const T Dist = (T)Tgt - (T)Cur; if (Dist * Dist < SMALL_NUMBER) return (T)Tgt; const T S = (T)Speed * (T)Dt; return (T)Cur + Clamp(Dist, -S, S); }
	static bool IsNaN(double X) { return std::isnan(X); }
	static bool IsFinite(double X) { return std::isfinite(X); }
};

struct FVector
{
	double X = 0, Y = 0, Z = 0;
	FVector() = default;
	FVector(double InX, double InY, double InZ) : X(InX), Y(InY), Z(InZ) {}
	static const FVector ZeroVector, UpVector;
	FVector operator+(const FVector& V) const { return { X + V.X, Y + V.Y, Z + V.Z }; }
	FVector operator-(const FVector& V) const { return { X - V.X, Y - V.Y, Z - V.Z }; }
	FVector operator*(const FVector& V) const { return { X * V.X, Y * V.Y, Z * V.Z }; }
	FVector operator-() const { return { -X, -Y, -Z }; }
	FVector operator*(double S) const { return { X * S, Y * S, Z * S }; }
	FVector operator/(double S) const { return { X / S, Y / S, Z / S }; }
	FVector operator/(const FVector& V) const { return { X / V.X, Y / V.Y, Z / V.Z }; }
	FVector& operator+=(const FVector& V) { X += V.X; Y += V.Y; Z += V.Z; return *this; }
	FVector& operator-=(const FVector& V) { X -= V.X; Y -= V.Y; Z -= V.Z; return *this; }
	FVector& operator*=(double S) { X *= S; Y *= S; Z *= S; return *this; }
	FVector& operator/=(double S) { X /= S; Y /= S; Z /= S; return *this; }
	double operator|(const FVector& V) const { return X * V.X + Y * V.Y + Z * V.Z; }
	FVector operator^(const FVector& V) const { return CrossProduct(*this, V); }
	double SizeSquared() const { return X * X + Y * Y + Z * Z; }
	double Size() const { return std::sqrt(SizeSquared()); }
	double Size2D() const { return std::sqrt(X * X + Y * Y); }
	bool IsZero() const { return X == 0 && Y == 0 && Z == 0; }
	FVector GetClampedToMaxSize(double Max) const { if (Max < KINDA_SMALL_NUMBER) return ZeroVector; const double S = SizeSquared(); return S > Max * Max ? *this * (Max / std::sqrt(S)) : *this; }
	bool IsNearlyZero(double Tol = KINDA_SMALL_NUMBER) const { return std::fabs(X) <= Tol && std::fabs(Y) <= Tol && std::fabs(Z) <= Tol; }
	FVector GetSafeNormal(double Tol = SMALL_NUMBER) const { return GetSafeNormal(Tol, ZeroVector); }
	FVector GetSafeNormal(double Tol, const FVector& Else) const { const double S = SizeSquared(); if (S == 1.0) return *this; if (S < Tol) return Else; return *this * (1.0 / std::sqrt(S)); }
	bool ContainsNaN() const { return !std::isfinite(X) || !std::isfinite(Y) || !std::isfinite(Z); }
	static double DistSquared(const FVector& A, const FVector& B) { return (A - B).SizeSquared(); }
	static double Dist(const FVector& A, const FVector& B) { return (A - B).Size(); }
	static double Dist2D(const FVector& A, const FVector& B) { return (A - B).Size2D(); }
	static double DistSquared2D(const FVector& A, const FVector& B) { const double D = Dist2D(A, B); return D * D; }
	inline FVector RotateAngleAxis(double Deg, const FVector& Axis) const;
	static double DotProduct(const FVector& A, const FVector& B) { return A | B; }
	static FVector CrossProduct(const FVector& A, const FVector& B) { return { A.Y * B.Z - A.Z * B.Y, A.Z * B.X - A.X * B.Z, A.X * B.Y - A.Y * B.X }; }
};
inline const FVector FVector::ZeroVector(0, 0, 0);
inline const FVector FVector::UpVector(0, 0, 1);
inline FVector operator*(double S, const FVector& V) { return V * S; }

struct FQuat
{
	double X = 0, Y = 0, Z = 0, W = 1;
	FQuat() = default;
	FQuat(double InX, double InY, double InZ, double InW) : X(InX), Y(InY), Z(InZ), W(InW) {}
	FQuat(const FVector& Axis, double Angle) { const double H = 0.5 * Angle, S = std::sin(H); X = S * Axis.X; Y = S * Axis.Y; Z = S * Axis.Z; W = std::cos(H); }
	static const FQuat Identity;
	FQuat operator*(const FQuat& Q) const  // UE: (A * B) applies B first, then A
	{
		return { W * Q.X + X * Q.W + Y * Q.Z - Z * Q.Y, W * Q.Y - X * Q.Z + Y * Q.W + Z * Q.X,
		         W * Q.Z + X * Q.Y - Y * Q.X + Z * Q.W, W * Q.W - X * Q.X - Y * Q.Y - Z * Q.Z };
	}
	FVector RotateVector(const FVector& V) const { const FVector Q(X, Y, Z); const FVector T = FVector::CrossProduct(Q, V) * 2.0; return V + T * W + FVector::CrossProduct(Q, T); }
	FVector UnrotateVector(const FVector& V) const { const FVector Q(-X, -Y, -Z); const FVector T = FVector::CrossProduct(Q, V) * 2.0; return V + T * W + FVector::CrossProduct(Q, T); }
	FQuat Inverse() const { return { -X, -Y, -Z, W }; }
	void Normalize(double Tol = SMALL_NUMBER) { const double S = X * X + Y * Y + Z * Z + W * W; if (S >= Tol) { const double K = 1.0 / std::sqrt(S); X *= K; Y *= K; Z *= K; W *= K; } else *this = Identity; }
	bool ContainsNaN() const { return !std::isfinite(X) || !std::isfinite(Y) || !std::isfinite(Z) || !std::isfinite(W); }
};
inline const FQuat FQuat::Identity(0, 0, 0, 1);
inline FVector FVector::RotateAngleAxis(double Deg, const FVector& Axis) const { return FQuat(Axis, Deg * 3.14159265358979323846 / 180.0).RotateVector(*this); }

struct FRotator
{
	double Pitch = 0, Yaw = 0, Roll = 0;
	FRotator(double P, double Y, double R) : Pitch(P), Yaw(Y), Roll(R) {}
	FVector Vector() const { const double P = FMath::DegreesToRadians(Pitch), Y = FMath::DegreesToRadians(Yaw); return { std::cos(P) * std::cos(Y), std::cos(P) * std::sin(Y), std::sin(P) }; }
	template <typename A> static A NormalizeAxis(A D) { return FMath::UnwindDegrees(D); }
};
template <typename T> std::remove_reference_t<T>&& MoveTemp(T&& V) { return static_cast<std::remove_reference_t<T>&&>(V); }
template <typename T> using TSharedPtr = std::shared_ptr<T>;

/** Same generator as UE's FRandomStream, so seeded gusts match the engine run bit for bit (in float). */
struct FRandomStream
{
	int32 Seed = 0;
	FRandomStream() = default;
	explicit FRandomStream(int32 InSeed) : Seed(InSeed) {}
	void Initialize(int32 InSeed) { Seed = InSeed; }
	void MutateSeed() { Seed = (int32)((uint32)Seed * 196314165u + 907633515u); }
	float GetFraction() { MutateSeed(); float R; const uint32 Bits = 0x3F800000u | ((uint32)Seed >> 9); std::memcpy(&R, &Bits, 4); return R - 1.f; }
	float FRand() { return GetFraction(); }
	float FRandRange(float Lo, float Hi) { return Lo + (Hi - Lo) * FRand(); }
	int32 RandRange(int32 Lo, int32 Hi) { const int32 R = Hi - Lo + 1; return Lo + (R > 0 ? (int32)(FRand() * R) % R : 0); }
};

class FString
{
public:
	std::string S;
	FString() = default;
	FString(const char* C) : S(C ? C : "") {}
	FString(std::string In) : S(std::move(In)) {}
	const char* operator*() const { return S.c_str(); }
	void Reset() { S.clear(); }
	void Empty() { S.clear(); }
	bool IsEmpty() const { return S.empty(); }
	int32 Len() const { return (int32)S.size(); }
	FString& operator+=(const FString& O) { S += O.S; return *this; }
	FString operator+(const FString& O) const { return FString(S + O.S); }
	bool operator==(const FString& O) const { return S == O.S; }
	static FString Printf(const char* Fmt, ...)
	{
		char Buf[2048];
		va_list A; va_start(A, Fmt); std::vsnprintf(Buf, sizeof Buf, Fmt, A); va_end(A);
		return FString(Buf);
	}
};

struct FPlatformTime { static double Seconds() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); } };

#define UE_LOG(Cat, Verb, Fmt, ...) do { std::printf(Fmt, ##__VA_ARGS__); std::printf("\n"); } while (0)

struct FVector2D
{
	double X = 0, Y = 0;
	FVector2D() {}
	FVector2D(double InX, double InY) : X(InX), Y(InY) {}
	FVector2D operator+(const FVector2D& V) const { return { X + V.X, Y + V.Y }; }
	FVector2D operator-(const FVector2D& V) const { return { X - V.X, Y - V.Y }; }
	FVector2D operator*(double S) const { return { X * S, Y * S }; }
	FVector2D& operator+=(const FVector2D& V) { X += V.X; Y += V.Y; return *this; }
};

/** Nearest points of two segments. */
inline void FMath::SegmentDistToSegmentSafe(const FVector& A1, const FVector& B1, const FVector& A2, const FVector& B2, FVector& P1, FVector& P2)
{
	const FVector D1 = B1 - A1, D2 = B2 - A2, R = A1 - A2;
	const double A = FVector::DotProduct(D1, D1), E = FVector::DotProduct(D2, D2), F = FVector::DotProduct(D2, R), C = FVector::DotProduct(D1, R), B = FVector::DotProduct(D1, D2);
	auto Unit = [](double V) { return V < 0.0 ? 0.0 : V > 1.0 ? 1.0 : V; };
	const double Den = A * E - B * B;
	double S = Den > 1e-12 ? Unit((B * F - C * E) / Den) : 0.0;
	double T = E > 1e-12 ? (B * S + F) / E : 0.0;
	if (T < 0.0 || T > 1.0) { T = Unit(T); S = A > 1e-12 ? Unit((B * T - C) / A) : 0.0; }
	P1 = A1 + D1 * S;
	P2 = A2 + D2 * T;
}
