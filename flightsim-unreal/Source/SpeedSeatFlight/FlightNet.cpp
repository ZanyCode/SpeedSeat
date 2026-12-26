#include "FlightNet.h"
#include "CessnaPawn.h"
#include "Engine/World.h"
#include "IPAddress.h"
#include "Misc/App.h"
#include "Misc/Guid.h"
#include "SocketSubsystem.h"
#include "Sockets.h"

FFlightNet::FFlightNet(ACessnaPawn& InOwner) : Owner(InOwner)
{
	const FGuid G = FGuid::NewGuid();
	MyId = (uint64(G.A ^ G.C) << 32) | uint64(G.B ^ G.D);
	ISocketSubsystem* Ss = ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM);
	if (!Ss) return;
	Socket = Ss->CreateSocket(NAME_DGram, TEXT("SpeedSeatFlightNet"), false);
	if (!Socket) return;
	Socket->SetNonBlocking(true);
	Socket->SetBroadcast(true);
	int32 Size = 0;
	Socket->SetReceiveBufferSize(256 * 1024, Size);
	TSharedRef<FInternetAddr> Any = Ss->CreateInternetAddr();
	for (int32 i = 0; i < NumPorts && !Port; ++i)
	{
		Any->SetAnyAddress();
		Any->SetPort(FirstPort + i);
		if (Socket->Bind(*Any)) Port = FirstPort + i;
	}
	if (!Port)
	{
		UE_LOG(LogTemp, Warning, TEXT("FlightNet: ports %d-%d are taken, flying alone"), FirstPort, FirstPort + NumPorts - 1);
		Ss->DestroySocket(Socket);
		Socket = nullptr;
		return;
	}
	UE_LOG(LogTemp, Display, TEXT("FlightNet: listening on UDP %d, id %016llx"), Port, MyId);
}

FFlightNet::~FFlightNet()
{
	if (!Socket) return;
	for (const FPeer& P : Peers) SendHead(FNetState::Bye, *P.Addr);
	Socket->Close();
	if (ISocketSubsystem* Ss = ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)) Ss->DestroySocket(Socket);
}

void FFlightNet::Say(const FString& S, bool bGood)
{
	Message = S;
	bMessageGood = bGood;
	MessageTime = FPlatformTime::Seconds();
	UE_LOG(LogTemp, Display, TEXT("FlightNet: %s"), *S);
}

void FFlightNet::FindAdapters()
{
	// 255.255.255.255 leaves only through one adapter: also call into the network of each one (home networks are /24)
	ISocketSubsystem* Ss = ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM);
	TArray<uint32> Ips = { 0xFFFFFFFFu, 0x7F000001u };
	TArray<TSharedPtr<FInternetAddr>> Own;
	Ss->GetLocalAdapterAddresses(Own);
	for (const TSharedPtr<FInternetAddr>& A : Own)
	{
		uint32 Ip = 0;
		if (!A.IsValid() || A->GetProtocolType() != FNetworkProtocolTypes::IPv4) continue;
		A->GetIp(Ip);
		if (Ip && (Ip >> 24) != 127) Ips.AddUnique(Ip | 0xFFu);
	}
	Callees.Reset();
	for (const uint32 Ip : Ips)
	{
		for (int32 i = 0; i < NumPorts; ++i)
		{
			TSharedRef<FInternetAddr> A = Ss->CreateInternetAddr();
			A->SetIp(Ip);
			A->SetPort(FirstPort + i);
			Callees.Add(A);
		}
	}
}

void FFlightNet::SendHead(FNetState::EType Type, const FInternetAddr& To)
{
	FNetState S;
	S.Type = Type;
	S.Id = MyId;
	int32 Sent = 0;
	Socket->SendTo(reinterpret_cast<const uint8*>(&S), FNetState::HeadSize, Sent, To);
}

void FFlightNet::Remove(int32 Index, bool bTell)
{
	if (ACessnaPawn* P = Peers[Index].Pawn.Get()) P->Destroy();
	const bool bHadPawn = Peers[Index].Motion.bValid;
	Peers.RemoveAt(Index);
	if (bTell && bHadPawn) Say(TEXT("Mitspieler ist weg"), false);
}

void FFlightNet::Receive(double Now)
{
	ISocketSubsystem* Ss = ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM);
	TSharedRef<FInternetAddr> From = Ss->CreateInternetAddr();
	uint8 Data[1500];
	for (int32 n = 0; n < 500; ++n)
	{
		int32 Got = 0;
		if (!Socket->RecvFrom(Data, sizeof(Data), Got, *From))
		{
			// "nobody listens there", the answer to an earlier call: the next packet may still be waiting
			if (Ss->GetLastErrorCode() == SE_ECONNRESET) continue;
			break;
		}
		if (Got < FNetState::HeadSize) continue;
		FNetState S;
		FMemory::Memcpy(&S, Data, FMath::Min(Got, int32(sizeof(S))));
		if (S.Magic != FNetState::MagicValue || S.Id == MyId) continue;
		if (S.Version != FNetState::VersionValue)
		{
			if (Now - OtherVersionTold > 60.0) { OtherVersionTold = Now; Say(TEXT("Mitspieler gefunden, aber mit einer anderen Version des Spiels"), false); }
			continue;
		}
		int32 I = Peers.IndexOfByPredicate([&S](const FPeer& P) { return P.Id == S.Id; });
		if (S.Type == FNetState::Bye)
		{
			if (I != INDEX_NONE) Remove(I, true);
			continue;
		}
		if (I == INDEX_NONE)
		{
			if (Peers.Num() >= MaxPeers) continue;
			I = Peers.AddDefaulted();
			FPeer& P = Peers[I];
			P.Id = S.Id;
			P.Addr = From->Clone();
			while (Peers.ContainsByPredicate([&P](const FPeer& Q) { return &Q != &P && Q.Number == P.Number; })) ++P.Number;
			UE_LOG(LogTemp, Display, TEXT("FlightNet: player %016llx at %s"), S.Id, *From->ToString(true));
			SendHead(FNetState::Hello, *From);      // the other one may not hear calls to everybody, but an answer
		}
		FPeer& P = Peers[I];
		// one PC can be heard through several adapters: stay with the first one that works
		if (Now - P.LastSeen > 1.5) P.Addr = From->Clone();
		if (S.Type != FNetState::State || Got != sizeof(S) || !S.IsSane()) { if (S.Type == FNetState::Hello) P.LastSeen = Now; continue; }
		P.LastSeen = Now;
		P.Motion.Push(S, Now);
	}
}

void FFlightNet::Tick(float Dt)
{
	if (!Socket) return;
	const double Now = FApp::GetCurrentTime();
	Receive(Now);

	for (int32 i = Peers.Num() - 1; i >= 0; --i) if (Now - Peers[i].LastSeen > Timeout) Remove(i, true);

	if (Now >= NextAdapters) { NextAdapters = Now + 15.0; FindAdapters(); }
	if (Now >= NextHello)
	{
		NextHello = Now + (Peers.Num() ? 3.0 : 1.0);
		for (const TSharedPtr<FInternetAddr>& A : Callees) SendHead(FNetState::Hello, *A);
	}

	if (Peers.Num() && Now >= NextState)
	{
		NextState = FMath::Max(NextState + 1.0 / 60.0, Now - 1.0 / 60.0);
		FNetState S;
		Owner.FillNetState(S);
		S.Type = FNetState::State;
		S.Id = MyId;
		S.Seq = ++Seq;
		S.Time = Now;
		int32 Sent = 0;
		for (const FPeer& P : Peers) Socket->SendTo(reinterpret_cast<const uint8*>(&S), sizeof(S), Sent, *P.Addr);
	}

	for (FPeer& P : Peers)
	{
		if (!P.Motion.bValid) continue;
		if (!P.Pawn.IsValid())
		{
			P.Pawn = ACessnaPawn::SpawnRemote(Owner);
			if (!P.Pawn.IsValid()) continue;
			Say(FString::Printf(TEXT("Mitspieler ist da: %s"), CraftInfo(ECraft(P.Motion.Last.Craft)).Name), true);
		}
		FVector Pos;
		FQuat Att;
		bool bJump = false;
		P.Motion.Sample(Now, Dt, Pos, Att, bJump);
		P.Pawn->ShowRemote(P.Motion.Last, Pos, Att, bJump, Dt, Owner);
	}
	Owner.LeaveSharedStart();
}
