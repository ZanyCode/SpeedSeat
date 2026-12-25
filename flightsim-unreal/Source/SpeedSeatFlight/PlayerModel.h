#pragma once

#include "JetModel.h"

/** The player's aircraft: one object that flies as the Cessna or as the Eurofighter. */
class FPlayerModel : public FJetModel
{
public:
	bool bJet = false;
	/** The jet's extra values, or nothing while the Cessna is flown. */
	const FJetModel* Jet() const { return bJet ? this : nullptr; }

	virtual void ResetOnRunway(const FVector& P, float HeadingDeg) override
	{
		if (bJet) FJetModel::ResetOnRunway(P, HeadingDeg); else FFlightModel::ResetOnRunway(P, HeadingDeg);
	}
	virtual void ResetAirborne(const FVector& P, float HeadingDeg, float SpeedMs) override
	{
		if (bJet) FJetModel::ResetAirborne(P, HeadingDeg, SpeedMs); else FFlightModel::ResetAirborne(P, HeadingDeg, SpeedMs);
	}

protected:
	virtual void SubStepOnce(float H) override
	{
		if (bJet) FJetModel::SubStepOnce(H); else FFlightModel::SubStepOnce(H);
	}
};
