#pragma once

#include "FlightNetState.h"

class ACessnaPawn;
class FInternetAddr;
class FSocket;

/**
 * Flying together in the home network, without a host, a menu or an address: every game calls into the local network, whoever
 * answers is shown as another ACessnaPawn (ACessnaPawn::StartRemote). All players are equal and each PC computes only its own
 * flight, so one can join or leave at any time. Off in photo, demo and test runs and with -nonet.
 */
class FFlightNet
{
public:
	explicit FFlightNet(ACessnaPawn& InOwner);
	~FFlightNet();

	/** Every frame, also while the menu is open. */
	void Tick(float Dt);

	struct FPeer
	{
		uint64 Id = 0;
		TSharedPtr<FInternetAddr> Addr;
		double LastSeen = 0.0;
		FNetMotion Motion;
		TWeakObjectPtr<ACessnaPawn> Pawn;
		int32 Number = 1;
	};
	const TArray<FPeer>& GetPeers() const { return Peers; }
	uint64 GetId() const { return MyId; }

	/** Someone came or left: shown by the HUD for a few seconds. */
	FString Message;
	double MessageTime = -100.0;
	bool bMessageGood = true;

	/** Four games on one PC find each other as well. */
	static constexpr int32 FirstPort = 20790, NumPorts = 4;

private:
	ACessnaPawn& Owner;
	FSocket* Socket = nullptr;
	int32 Port = 0;
	uint64 MyId = 0;
	uint32 Seq = 0;
	TArray<FPeer> Peers;
	TArray<TSharedPtr<FInternetAddr>> Callees;
	double NextHello = 0.0, NextAdapters = 0.0, NextState = 0.0, OtherVersionTold = -1000.0;
	static constexpr int32 MaxPeers = 7;
	static constexpr double Timeout = 8.0;

	void Say(const FString& S, bool bGood);
	void FindAdapters();
	void SendHead(FNetState::EType Type, const FInternetAddr& To);
	void Receive(double Now);
	void Remove(int32 Index, bool bTell);
};
