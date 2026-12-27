// Tiny stand-in for the few Unreal types the flight model and the sound generator use (desk tests without the engine).
#pragma once
#include <algorithm>
#include <cfloat>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <functional>
#include <initializer_list>
#include <type_traits>
#include <string>
#include <unordered_map>
#include <vector>
#define TEXT(x) x
#define PI 3.14159265358979f
typedef uint8_t uint8; typedef uint32_t uint32; typedef int32_t int32; typedef uint64_t uint64;
#define UE_ARRAY_COUNT(a) int32(sizeof(a) / sizeof((a)[0]))
struct FString { std::string S; FString() {} FString(const char* C) : S(C) {} void Reset() { S.clear(); } bool Equals(const FString& o, int = 0) const { return S == o.S; } bool operator==(const char* o) const { return S == o; } const char* operator*() const { return S.c_str(); } };
struct ESearchCase { enum Type { CaseSensitive, IgnoreCase }; };
template <class T> using TFunction = std::function<T>;
typedef char TCHAR;
template <class T> struct TArray
{
	typedef std::conditional_t<std::is_same_v<T, bool>, char, T> E; std::vector<E> V;      // no packed vector<bool>
	TArray() {} TArray(std::initializer_list<T> L) { for (const T& x : L) V.push_back(E(x)); }
	int32 Num() const { return int32(V.size()); } void Init(T x, int32 n) { V.assign(n, E(x)); }
	T& operator[](int32 i) { return reinterpret_cast<T&>(V[i]); } const T& operator[](int32 i) const { return reinterpret_cast<const T&>(V[i]); }
	auto begin() const { return V.begin(); } auto end() const { return V.end(); }
};
template <class K, class T> struct TMap { std::unordered_map<K, T> M; int32 Num() const { return int32(M.size()); } void Reset() { M.clear(); } T FindRef(const K& k) const { auto i = M.find(k); return i == M.end() ? T() : i->second; } T& FindOrAdd(const K& k) { return M[k]; } };
struct FMemory { static void Memzero(void* P, size_t N) { std::memset(P, 0, N); } };
struct FMath {
	template <class A, class B> static auto Max(A a, B b) { return a > b ? a : b; }
	template <class A, class B> static auto Min(A a, B b) { return a < b ? a : b; }
	template <class A, class B, class C> static A Clamp(A x, B a, C b) { return x < a ? A(a) : (x > b ? A(b) : x); }
	template <class A> static A Abs(A x) { return x < 0 ? -x : x; }
	template <class A> static A Square(A x) { return x * x; }
	static float Sin(float x) { return std::sin(x); } static float Cos(float x) { return std::cos(x); }
	static float Asin(float x) { return std::asin(x); } static float Atan2(float y, float x) { return std::atan2(y, x); }
	static float Tan(float x) { return std::tan(x); }
	static float Sqrt(float x) { return std::sqrt(x); } static float Exp(float x) { return std::exp(x); }
	static float Loge(float x) { return std::log(x); } static float Pow(float x, float y) { return std::pow(x, y); }
	static float Acos(float x) { return std::acos(x); } static float Fmod(float x, float y) { return std::fmod(x, y); } static float FloorToFloat(float x) { return std::floor(x); }
	static float DegreesToRadians(float x) { return x * PI / 180.f; } static float RadiansToDegrees(float x) { return x * 180.f / PI; }
	static float Sign(float x) { return x > 0 ? 1.f : x < 0 ? -1.f : 0.f; }
	template <class T> static T Lerp(T a, T b, float t) { return T(a + (b - a) * t); }
	static float SmoothStep(float a, float b, float x) { float t = Clamp((x - a) / (b - a), 0.f, 1.f); return t * t * (3 - 2 * t); }
	static float FInterpTo(float c, float t, float dt, float s) { return s <= 0 ? t : c + (t - c) * Clamp(dt * s, 0.f, 1.f); }
	static float FInterpConstantTo(float c, float t, float dt, float s) { return c + Clamp(t - c, -s * dt, s * dt); }
};
struct FVector {
	double X = 0, Y = 0, Z = 0; static const FVector ZeroVector;
	FVector() {} FVector(double x, double y, double z) : X(x), Y(y), Z(z) {}
	FVector operator+(const FVector& o) const { return { X + o.X, Y + o.Y, Z + o.Z }; } FVector operator-(const FVector& o) const { return { X - o.X, Y - o.Y, Z - o.Z }; }
	FVector operator-() const { return { -X, -Y, -Z }; } FVector operator*(double k) const { return { X * k, Y * k, Z * k }; } FVector operator/(double k) const { return *this * (1 / k); }
	FVector& operator+=(const FVector& o) { return *this = *this + o; } FVector& operator*=(double k) { return *this = *this * k; }
	FVector operator/(const FVector& o) const { return { X / o.X, Y / o.Y, Z / o.Z }; } FVector& operator-=(const FVector& o) { return *this = *this - o; } bool IsZero() const { return X == 0 && Y == 0 && Z == 0; }
	FVector GetClampedToMaxSize(double m) const { double n = Size(); return n > m ? *this * (m / n) : *this; }
	double Size() const { return std::sqrt(SizeSquared()); } double SizeSquared() const { return X * X + Y * Y + Z * Z; }
	FVector GetSafeNormal() const { double n = Size(); return n > 1e-8 ? *this / n : FVector(); }
	static double DotProduct(const FVector& a, const FVector& b) { return a.X * b.X + a.Y * b.Y + a.Z * b.Z; }
	static FVector CrossProduct(const FVector& a, const FVector& b) { return { a.Y * b.Z - a.Z * b.Y, a.Z * b.X - a.X * b.Z, a.X * b.Y - a.Y * b.X }; }
};
inline const FVector FVector::ZeroVector;
struct FVector2D { double X = 0, Y = 0; FVector2D() {} FVector2D(double x, double y) : X(x), Y(y) {} FVector2D operator*(double k) const { return { X * k, Y * k }; } FVector2D operator+(const FVector2D& o) const { return { X + o.X, Y + o.Y }; } FVector2D operator-(const FVector2D& o) const { return { X - o.X, Y - o.Y }; } double Size() const { return std::sqrt(X * X + Y * Y); } };
struct FQuat {
	double X = 0, Y = 0, Z = 0, W = 1; static const FQuat Identity; FQuat() {}
	FQuat(double x, double y, double z, double w) : X(x), Y(y), Z(z), W(w) {}
	FQuat(const FVector& a, double r) { double s = std::sin(r / 2); X = a.X * s; Y = a.Y * s; Z = a.Z * s; W = std::cos(r / 2); }
	FQuat operator*(const FQuat& b) const { return { W * b.X + X * b.W + Y * b.Z - Z * b.Y, W * b.Y - X * b.Z + Y * b.W + Z * b.X, W * b.Z + X * b.Y - Y * b.X + Z * b.W, W * b.W - X * b.X - Y * b.Y - Z * b.Z }; }
	void Normalize() { double n = std::sqrt(X * X + Y * Y + Z * Z + W * W); X /= n; Y /= n; Z /= n; W /= n; }
	FVector RotateVector(const FVector& v) const { FVector q(X, Y, Z), t = FVector::CrossProduct(q, v) * 2; return v + t * W + FVector::CrossProduct(q, t); }
	FVector UnrotateVector(const FVector& v) const { return FQuat(-X, -Y, -Z, W).RotateVector(v); }
};
inline const FQuat FQuat::Identity;
struct FRandomStream { uint32 S; FRandomStream(int32 s) : S(s) {} float FRand() { return FRandRange(0, 1); } float FRandRange(float a, float b) { S = S * 196314165u + 907633515u; return a + (b - a) * float(S >> 8) / 16777216.f; } };
