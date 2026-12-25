#pragma once

#include "Craft.h"
#include "ToyModel.h"

/** The player's aircraft: one object that flies as the Cessna, the Eurofighter or the model plane. */
class FPlayerModel : public FToyModel
{
public:
	ECraft Craft = ECraft::Cessna;
	bool bJet = false;        // Craft == ECraft::Jet
	void SetCraft(ECraft C) { Craft = C; bJet = C == ECraft::Jet; }
	bool IsToy() const { return Craft == ECraft::Toy; }
	/** The jet's extra values, or nothing while something else is flown. */
	const FJetModel* Jet() const { return bJet ? this : nullptr; }

	virtual void ResetOnRunway(const FVector& P, float HeadingDeg) override
	{
		if (IsToy()) FToyModel::ResetOnRunway(P, HeadingDeg);
		else if (bJet) FJetModel::ResetOnRunway(P, HeadingDeg);
		else FFlightModel::ResetOnRunway(P, HeadingDeg);
	}
	virtual void ResetAirborne(const FVector& P, float HeadingDeg, float SpeedMs) override
	{
		if (IsToy()) FToyModel::ResetAirborne(P, HeadingDeg, SpeedMs);
		else if (bJet) FJetModel::ResetAirborne(P, HeadingDeg, SpeedMs);
		else FFlightModel::ResetAirborne(P, HeadingDeg, SpeedMs);
	}
	/** Hides the fixed steps of FFlightModel::Step for the model plane. */
	void Step(float Dt) { if (IsToy()) StepWhole(Dt); else FFlightModel::Step(Dt); }

protected:
	virtual void SubStepOnce(float H) override
	{
		if (IsToy()) FToyModel::SubStepOnce(H);
		else if (bJet) FJetModel::SubStepOnce(H);
		else FFlightModel::SubStepOnce(H);
	}
};
