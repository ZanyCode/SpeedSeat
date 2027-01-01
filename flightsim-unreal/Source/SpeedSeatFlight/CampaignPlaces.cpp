// Where the places of the campaign are. Isla Tormenta: metres from its middle as in Tools/fort_layout.json, fort_buildings_places.py and
// fort_inside.py (north, east, metres above the sea); where a house is meant, the point lies in front of its door. Isla Velocidad: world metres, map.json.

#include "Campaign.h"

const FCampMap& FCampMap::Islands()
{
	static const FCampMap Map = []
	{
		using P = ECampPlace;
		FCampMap M;
		auto Fort = [&M](P At, double N, double E, double Up) { M[At] = FVector(1500.0 + N, 11000.0 + E, -Up); };
		M[P::None] = FVector::ZeroVector;
		M[P::HomeRunway] = FVector(-650, -2700, -30);
		M[P::IceCream] = FVector(-2250, -1260, -12);
		M[P::EastCoast] = FVector(250, 3950, 0);                // the east bay
		Fort(P::Island, 0, 0, 0);
		Fort(P::Runway, -900, 150, 16);
		Fort(P::Canteen, -501.5, 130, 22);
		Fort(P::Workshop, -501.5, 520, 22);
		Fort(P::Office, -440, -5, 22);
		Fort(P::GuardHouse, -389, 184, 22);
		Fort(P::CampGate, -345, 202, 22);
		Fort(P::Camp, -470, 130, 22);
		Fort(P::Pitch, -535, 225, 22);
		Fort(P::MotorPool, -456, 490, 22);
		Fort(P::CampRoad, -368, 541, 18.5);                     // on the ring road; the motor pool itself is full of crates
		Fort(P::Harbour, -230, -260, 3);
		Fort(P::PenHouse, 600, -290, 62.6);
		Fort(P::SubPen, 500, -330, 10);                         // the mouth, seen from the sea
		Fort(P::SubLever, 548, -317, 2);                        // on the quay beside the gangway
		Fort(P::Radar, 841, 640, 270);
		Fort(P::Silo, 760, 60, 150);
		Fort(P::SiloRoad, 885, 58, 162);                        // on the road, 125 m in front of the shaft: time to get the feel of the plane
		Fort(P::SiloButton, 760, 52.3, 101.5);                  // on the wall across from the tunnel, 50 m below
		Fort(P::BunkerGate, 462, 330, 60);
		Fort(P::BunkerHall, 512, 330, 60);
		Fort(P::SecretSeat, 563, 325, 46.4);                    // at the foot of the secret stairs; the seat itself stands at 573, 322.5, 6 m all round
		return M;
	}();
	return Map;
}
