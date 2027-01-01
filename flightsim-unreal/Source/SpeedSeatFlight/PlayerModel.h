#pragma once

#include "Craft.h"
#include "HeliModel.h"

/** What the player flies or drives: one object that is the Cessna, the Eurofighter, the model plane, the jeep, the radio-controlled car, the helicopter or a person. */
class FPlayerModel : public FHeliModel
{
public:
	ECraft Craft = ECraft::Cessna;
	bool bJet = false;        // Craft == ECraft::Jet
	void SetCraft(ECraft C) { Craft = C; bJet = C == ECraft::Jet; }
	bool IsToy() const { return Craft == ECraft::Toy; }
	bool IsJeep() const { return Craft == ECraft::Jeep; }
	bool IsRcCar() const { return Craft == ECraft::RcCar; }
	bool IsHeli() const { return Craft == ECraft::Heli; }
	bool IsDriven() const { return IsJeep() || IsRcCar(); }
	/** The two small ones that a person can also start from where they stand. */
	bool IsModel() const { return IsToy() || IsRcCar(); }
	bool IsWalker() const { return Craft == ECraft::Walker; }
	/** The person throws the model plane: from the hand it flies on level by itself, also where there is no room to take off. */
	void ThrowToy(const FVector& HandNed, float HeadingDeg)
	{
		SetCraft(ECraft::Toy);
		ResetOnRunway(HandNed, HeadingDeg);      // forgets where the last one flew, or a wreck would go on over there
		ResetAirborne(HandNed, HeadingDeg, 7.f);
		Controls = FFlightControls();
		Controls.Throttle = ToyThrowThrottle;
	}
	static constexpr float ToyThrowThrottle = 0.55f;      // level flight
	/** The jet's extra values, or nothing while something else is flown. */
	const FJetModel* Jet() const { return bJet ? this : nullptr; }

	virtual void ResetOnRunway(const FVector& P, float HeadingDeg) override
	{
		if (IsHeli()) FHeliModel::ResetOnRunway(P, HeadingDeg);
		else if (IsRcCar()) FRcCarModel::ResetOnRunway(P, HeadingDeg);
		else if (IsWalker()) FWalkModel::ResetOnRunway(P, HeadingDeg);
		else if (IsJeep()) FJeepModel::ResetOnRunway(P, HeadingDeg);
		else if (IsToy()) FToyModel::ResetOnRunway(P, HeadingDeg);
		else if (bJet) FJetModel::ResetOnRunway(P, HeadingDeg);
		else FFlightModel::ResetOnRunway(P, HeadingDeg);
	}
	virtual void ResetAirborne(const FVector& P, float HeadingDeg, float SpeedMs) override
	{
		if (IsHeli()) FHeliModel::ResetAirborne(P, HeadingDeg, SpeedMs);
		else if (IsRcCar()) FRcCarModel::ResetAirborne(P, HeadingDeg, SpeedMs);
		else if (IsWalker()) FWalkModel::ResetAirborne(P, HeadingDeg, SpeedMs);
		else if (IsJeep()) FJeepModel::ResetAirborne(P, HeadingDeg, SpeedMs);
		else if (IsToy()) FToyModel::ResetAirborne(P, HeadingDeg, SpeedMs);
		else if (bJet) FJetModel::ResetAirborne(P, HeadingDeg, SpeedMs);
		else FFlightModel::ResetAirborne(P, HeadingDeg, SpeedMs);
	}

protected:
	virtual void SubStepOnce(float H) override
	{
		if (IsHeli()) FHeliModel::SubStepOnce(H);
		else if (IsRcCar()) FRcCarModel::SubStepOnce(H);
		else if (IsWalker()) FWalkModel::SubStepOnce(H);
		else if (IsJeep()) FJeepModel::SubStepOnce(H);
		else if (IsToy()) FToyModel::SubStepOnce(H);
		else if (bJet) FJetModel::SubStepOnce(H);
		else FFlightModel::SubStepOnce(H);
	}
};
