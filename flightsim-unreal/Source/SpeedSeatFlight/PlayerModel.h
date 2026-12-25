#pragma once

#include "Craft.h"
#include "WalkModel.h"

/** What the player flies or drives: one object that is the Cessna, the Eurofighter, the model plane, the jeep or a person. */
class FPlayerModel : public FWalkModel
{
public:
	ECraft Craft = ECraft::Cessna;
	bool bJet = false;        // Craft == ECraft::Jet
	void SetCraft(ECraft C) { Craft = C; bJet = C == ECraft::Jet; }
	bool IsToy() const { return Craft == ECraft::Toy; }
	bool IsJeep() const { return Craft == ECraft::Jeep; }
	bool IsWalker() const { return Craft == ECraft::Walker; }
	/** The jet's extra values, or nothing while something else is flown. */
	const FJetModel* Jet() const { return bJet ? this : nullptr; }

	virtual void ResetOnRunway(const FVector& P, float HeadingDeg) override
	{
		if (IsWalker()) FWalkModel::ResetOnRunway(P, HeadingDeg);
		else if (IsJeep()) FJeepModel::ResetOnRunway(P, HeadingDeg);
		else if (IsToy()) FToyModel::ResetOnRunway(P, HeadingDeg);
		else if (bJet) FJetModel::ResetOnRunway(P, HeadingDeg);
		else FFlightModel::ResetOnRunway(P, HeadingDeg);
	}
	virtual void ResetAirborne(const FVector& P, float HeadingDeg, float SpeedMs) override
	{
		if (IsWalker()) FWalkModel::ResetAirborne(P, HeadingDeg, SpeedMs);
		else if (IsJeep()) FJeepModel::ResetAirborne(P, HeadingDeg, SpeedMs);
		else if (IsToy()) FToyModel::ResetAirborne(P, HeadingDeg, SpeedMs);
		else if (bJet) FJetModel::ResetAirborne(P, HeadingDeg, SpeedMs);
		else FFlightModel::ResetAirborne(P, HeadingDeg, SpeedMs);
	}
	/** Hides the fixed steps of FFlightModel::Step for the model plane and the person: the camera is close. */
	void Step(float Dt) { if (IsToy() || IsWalker()) StepWhole(Dt); else FFlightModel::Step(Dt); }

protected:
	virtual void SubStepOnce(float H) override
	{
		if (IsWalker()) FWalkModel::SubStepOnce(H);
		else if (IsJeep()) FJeepModel::SubStepOnce(H);
		else if (IsToy()) FToyModel::SubStepOnce(H);
		else if (bJet) FJetModel::SubStepOnce(H);
		else FFlightModel::SubStepOnce(H);
	}
};
