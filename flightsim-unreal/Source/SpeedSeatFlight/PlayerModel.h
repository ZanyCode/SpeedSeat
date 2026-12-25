#pragma once

#include "JeepModel.h"

/** The player's vehicle: one object that flies as the Cessna or as the Eurofighter, or drives as the jeep. */
class FPlayerModel : public FJeepModel
{
public:
	bool bJet = false;
	bool bJeep = false;
	bool IsJeep() const { return bJeep; }
	/** The jet's extra values, or nothing while the Cessna is flown. */
	const FJetModel* Jet() const { return bJet ? this : nullptr; }

	virtual void ResetOnRunway(const FVector& P, float HeadingDeg) override
	{
		if (bJeep) FJeepModel::ResetOnRunway(P, HeadingDeg);
		else if (bJet) FJetModel::ResetOnRunway(P, HeadingDeg); else FFlightModel::ResetOnRunway(P, HeadingDeg);
	}
	virtual void ResetAirborne(const FVector& P, float HeadingDeg, float SpeedMs) override
	{
		if (bJeep) FJeepModel::ResetAirborne(P, HeadingDeg, SpeedMs);
		else if (bJet) FJetModel::ResetAirborne(P, HeadingDeg, SpeedMs); else FFlightModel::ResetAirborne(P, HeadingDeg, SpeedMs);
	}

protected:
	virtual void SubStepOnce(float H) override
	{
		if (bJeep) FJeepModel::SubStepOnce(H);
		else if (bJet) FJetModel::SubStepOnce(H); else FFlightModel::SubStepOnce(H);
	}
};
