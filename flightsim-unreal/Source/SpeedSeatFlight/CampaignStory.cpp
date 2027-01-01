// "Omas Stuhl": what happens in the campaign and what is said. The rules are in Campaign.cpp, what each goal means in Campaign.h.
//
// Oma Hilde has invented the SpeedSeat. The garrison of Isla Tormenta has stolen it together with the plan, and because General
// Gewitter overlooked a comma he is building it ten times too large. Nobody gets hurt: soldiers see stars, the general has two
// parachutes, and everybody is fed up with beans.
//
// Rules for the lines: at most 120 characters, they stand in two lines on the screen. Who is addressed stays open ("Kind",
// "das fliegende Ärgernis"): the player can be anybody.

#include "Campaign.h"

namespace CampStory      // named: Unreal compiles several files as one
{
	using enum ECampWho;
	using P = ECampPlace;
	using G = ECampGoal;

	// ------------------------------------------------------------------ 1 ---
	FCampMission IceCream()
	{
		FCampMission M;
		M.Key = TEXT("eis");
		M.Name = TEXT("Das beste Eis der Insel");
		M.Brief = TEXT("Ein ruhiger Mittag auf Isla Velocidad. Oma Hilde bittet um einen Gefallen: einmal zur Eisdiele fliegen und nachsehen, ob es heute Pistazie gibt. Mehr ist es wirklich nicht. Zuerst.");
		M.Craft = ECraft::Cessna;
		M.Hour = 12.f;
		M.ParTime = 420.f;
		M.Bonus = ECampBonus::FirstTry;
		M.BonusText = TEXT("Ohne Neustart");

		M.Step(TEXT("start"), TEXT("Gib Gas und heb ab")).To(G::Height, P::None, 0.f, 50.f).Begin(ECraft::Cessna, P::HomeRunway)
			.Says(Oma, TEXT("Kind? Hier ist Oma. Ich habe mir ein Funkgerät gebaut. Aus dem Toaster. Hörst du mich?"))
			.Says(Oma, TEXT("Flieg doch kurz zur Eisdiele und schau, ob sie Pistazie haben. Ich rühre hier solange im Kaffee."))
			.Hint(Oma, TEXT("Vollgas, und bei sechzig Knoten sanft ziehen. Sanft! Das ist ein Flugzeug und keine Kaugummidose."));
		M.Step(TEXT("eis"), TEXT("Flieg tief über die Eisdiele")).To(G::Reach, P::IceCream, 350.f).Low(150.f)
			.Ends(Oma, TEXT("Und? Pistazie? Wunderbar. Ich hole nur schnell den Stuhl aus der Werkstatt, dann … Moment."))
			.Ends(Oma, TEXT("Der Stuhl ist weg! Mein SpeedSeat! Zwölf Jahre Arbeit, drei Spindeln, ein Lenkrad aus der Spielwarenabteilung!"))
			.Ends(Oma, TEXT("Und der Bauplan auch. Hier liegt nur noch eine Bohne. Eine einzelne Bohne, Kind."))
			.Hint(Oma, TEXT("Die Eisdiele ist im Dorf, im Südwesten der Insel. Schön tief, sonst kann man die Tafel nicht lesen."));
		M.Step(TEXT("spur"), TEXT("Folge der Bohnenspur nach Osten")).To(G::Route)
			.Via(P::IceCream, 700, 1500, 130, 260).Via(P::EastCoast, 0, -1200, 150, 260).Via(P::EastCoast, 0, 300, 120, 260)
			.Says(Oma, TEXT("Da liegen noch mehr Bohnen! Eine richtige Spur, quer über die Insel. Hinterher!"))
			.Each(Oma, TEXT("Wer verliert denn so viele Bohnen? Da muss ein Loch in der Dose sein."))
			.Each(Oma, TEXT("Immer weiter nach Osten. Da ist doch nur noch Wasser … und Isla Tormenta."))
			.Each(Oma, TEXT("Isla Tormenta! General Gewitter! Der hat schon im Kindergarten fremde Sachen genommen."))
			.Hint(Oma, TEXT("Die Ringe zeigen dir, wo die nächsten Bohnen liegen."));
		M.Step(TEXT("bunker"), TEXT("Fotografiere den U-Boot-Bunker")).To(G::Photo, P::SubPen, 2600.f, 1.5f)
			.Begin(ECraft::Cessna, P::Harbour, 90.f, 260.f, 3200.f)
			.Says(Oma, TEXT("Da liegt sie. Keine Angst, es ist zwölf Uhr. Mittags schießt dort niemand, das ist die Hausordnung."))
			.Says(Oma, TEXT("Halte die Nase auf den U-Boot-Bunker, am Nordufer der Lagune. Ich habe eine Kamera ins Flugzeug geklebt."))
			.Ends(Oma, TEXT("Hab ich. Ein U-Boot mit Sonnenschirm. Nun gut."))
			.Hint(Oma, TEXT("Näher heran und dann geradeaus darauf zu. Die Kamera klebt am Motor, sie sieht nur nach vorn."));
		M.Step(TEXT("radar"), TEXT("Fotografiere die Radarkuppel")).To(G::Photo, P::Radar, 2200.f, 1.5f)
			.Says(Oma, TEXT("Jetzt die Kuppel auf dem Berg. Damit sehen sie jeden, der höher fliegt als eine Möwe."))
			.Ends(Pauli, TEXT("Hier Gefreiter Pauli, Radar. Unbekanntes Flugzeug, bitte … ach nein, das ist wieder eine Möwe. Mahlzeit."))
			.Ends(Oma, TEXT("Eine Möwe! Merk dir das, das können wir noch brauchen."));
		M.Step(TEXT("silo"), TEXT("Fotografiere den Raketenschacht")).To(G::Photo, P::Silo, 2200.f, 1.5f)
			.Says(Oma, TEXT("Und zum Schluss das runde Loch weiter westlich. Ich will wissen, wie tief der Unsinn hier geht."))
			.Ends(Oma, TEXT("Eine Rakete. Und auf der Spitze sitzt ein Vogel. Ich drucke das aus und hänge es an den Kühlschrank."))
			.Hint(Oma, TEXT("Der Schacht liegt zwischen der Lagune und dem Gipfel. Rund, groß, nicht zu übersehen."));
		M.Step(TEXT("weg"), TEXT("Flieg weg von Isla Tormenta")).To(G::Leave, P::Island, 2800.f)
			.Says(Oma, TEXT("Jetzt aber weg da, gleich ist die Mittagspause um. Ich habe einen Plan. Er hat mit Bohnen zu tun."))
			.Ends(Oma, TEXT("Gut geflogen. Hast du die Kurven im Rücken gemerkt? Genau dafür habe ich den Stuhl gebaut."));
		return M;
	}

	// ------------------------------------------------------------------ 2 ---
	FCampMission BeanDelivery()
	{
		FCampMission M;
		M.Key = TEXT("bohnen");
		M.Name = TEXT("Bohnen frei Haus");
		M.Brief = TEXT("Jeden Morgen landet auf Isla Tormenta das Bohnenflugzeug. Heute sitzt jemand anderes darin. Liefere die Bohnen ab, finde heraus, was mit Omas Stuhl geschieht, und sei weg, bevor es jemand merkt.");
		M.Craft = ECraft::Cessna;
		M.Hour = 8.5f;
		M.ParTime = 840.f;
		M.Bonus = ECampBonus::Visit;
		M.BonusText = TEXT("Schau beim Fußball zu");
		M.BonusPlace = P::Pitch;
		M.BonusRadius = 45.f;

		M.Step(TEXT("landen"), TEXT("Lande auf Isla Tormenta")).To(G::Land, P::Runway, 1100.f).Begin(ECraft::Cessna, P::Runway, 90.f, 200.f, 3600.f)
			.Says(Pauli, TEXT("Hier Tower Isla Tormenta, Gefreiter Pauli. Wer da?"))
			.Says(Oma, TEXT("Hier ist der Bohnenlieferdienst Hilde und Enkel. Zweihundert Dosen, frisch aus der Dose."))
			.Says(Pauli, TEXT("Schon wieder Bohnen. Na gut. Lieferscheine stempelt die Werkstatt. Bitte nicht auf den Möwen landen."))
			.Ends(Pauli, TEXT("Willkommen auf Isla Tormenta. Erst stempeln, dann Kantine. Baden ist verboten, außer donnerstags."))
			.Hint(Oma, TEXT("Gas raus, Klappen raus, und dann einfach aufhören zu fliegen, kurz über der Bahn."));
		M.Step(TEXT("aussteigen"), TEXT("Steig aus")).To(G::GetOut)
			.Says(Oma, TEXT("Steig aus und geh zur Werkstatt. Brust raus, Kinn hoch. Wer Bohnen bringt, wird nie nach dem Ausweis gefragt."));
		M.Step(TEXT("werkstatt"), TEXT("Hol dir in der Werkstatt den Stempel")).To(G::Use, P::Workshop, 10.f, 1.5f)
			.Ends(Blitz, TEXT("Lieferschein gestempelt. Und bitte nicht an die Ersatzspindel lehnen, die gehört zu … nichts."))
			.Ends(Oma, TEXT("Eine Ersatzspindel, so lang wie ein Omnibus! Was bauen die denn da?"))
			.Hint(Oma, TEXT("Die Werkstatt ist beim Fuhrpark, nördlich der Landebahn und östlich vom Lager."));
		M.Step(TEXT("kantine"), TEXT("Bring die Bohnen in die Kantine")).To(G::Use, P::Canteen, 9.f, 1.5f).Again(ECraft::Walker, P::Workshop, 90.f).Plane(P::Runway)
			.Ends(Ole, TEXT("Noch mehr Bohnen? Montag Bohnen, Dienstag Bohnen scharf, Mittwoch Bohnensuppe … ich bin Koch, verdammt!"))
			.Ends(Oma, TEXT("Guter Mann, was würden Sie für ein Rezept für Schokoladenpudding tun?"))
			.Ends(Ole, TEXT("Pudding? … Alles. Ich heiße Ole. Ihr Bauplan liegt drüben beim General, unter dem Kaffee."))
			.Hint(Oma, TEXT("Die Kantine ist im Lager, das Tor ist im Norden. Folge dem Geruch. Es riecht nach Bohnen."));
		M.Step(TEXT("plan"), TEXT("Finde den Bauplan im Stabsgebäude")).To(G::Use, P::Office, 7.f, 2.f)
			.Ends(Oma, TEXT("Da ist er! Mein Plan, mit meiner Unterschrift. Aber … neun Meter vierzig? Ich habe 0,940 geschrieben!"))
			.Ends(Oma, TEXT("Der Mann hat das Komma übersehen. Kind, der baut einen Stuhl so hoch wie ein Haus!"))
			.Ends(General, TEXT("ACHTUNG, ACHTUNG! Hier spricht General Gewitter! Wer hat meinen Kaffee umgestellt?"))
			.Hint(Oma, TEXT("Das Stabsgebäude steht im Lager. An der Tür steht: Kommandant, bitte klopfen. Klopf nicht."));
		M.Step(TEXT("zurueck"), TEXT("Schnell zurück zum Flugzeug!")).To(G::GetIn).Again(ECraft::Walker, P::Office, 90.f).Plane(P::Runway).Within(240.f, TEXT("Der General hat bis hundert gezählt. Mit Wiederholungen, aber er hat es geschafft."))
			.Says(General, TEXT("Ich zähle jetzt bis hundert, und dann ist Alarm! Eins. Zwei. Drei. Fünf. Blitz, was kommt nach fünf?"))
			.Says(Blitz, TEXT("Sechs, Herr General. Und davor die Vier."))
			.Says(General, TEXT("Dann fange ich noch einmal von vorn an!"))
			.Says(Oma, TEXT("Er zählt. Das gibt uns etwa vier Minuten. Lauf!"))
			.Hint(General, TEXT("Siebenunddreißig … achtunddreißig … Blitz, habe ich die Siebenunddreißig schon gehabt?"));
		M.Step(TEXT("flucht"), TEXT("Flieg tief über dem Wasser davon")).To(G::Leave, P::Island, 4200.f).Again(ECraft::Cessna, P::Runway, 90.f).Below(110.f).With(ECampMood::Launchers).Fresh()
			.Says(Blitz, TEXT("Hundert, Herr General. Alarm! Alle Werfer besetzen! Werfer drei, nehmen Sie die Möwe da runter!"))
			.Says(Oma, TEXT("Bleib unter hundert Metern, dann hält dich Pauli für eine Möwe. Und fliegt eine Rakete, dreh scharf ab."))
			.Ends(Pauli, TEXT("Radar an alle: nur eine Möwe. Eine sehr laute Möwe. Mit Propeller."))
			.Ends(Oma, TEXT("Mein kluges Kind. Jetzt wissen wir, was er baut. Nur nicht, wo."));
		return M;
	}

	// ------------------------------------------------------------------ 3 ---
	FCampMission BoilerRoom()
	{
		FCampMission M;
		M.Key = TEXT("keller");
		M.Name = TEXT("Heizungskeller, ganz langweilig");
		M.Brief = TEXT("Ole hat eine Bohnendose in den Kommandobunker gerollt. Darin sitzt ein ferngesteuertes Auto, 42 Zentimeter lang. Im Keller gibt es eine Tür mit einem verdächtig langweiligen Schild.");
		M.Craft = ECraft::RcCar;
		M.Hour = 22.f;
		M.ParTime = 120.f;
		M.Bonus = ECampBonus::FirstTry;
		M.BonusText = TEXT("Nicht erwischen lassen");

		M.Step(TEXT("hinein"), TEXT("Fahr durch den Tunnel in den Bunker")).To(G::Touch, P::BunkerHall, 9.f).Begin(ECraft::RcCar, P::BunkerGate)
			.Says(Ole, TEXT("Die Dose steht am Tor. Deckel ist ab. Ich muss zurück, die Bohnen brennen an. Zum Glück."))
			.Says(Oma, TEXT("Leise fahren, Kind. Und nicht hupen. Hat das Ding eine Hupe? Ich hoffe nicht."))
			.Ends(Pauli, TEXT("Leutnant? Da fährt ein Auto. Ein ganz kleines."))
			.Ends(Blitz, TEXT("Pauli, Sie haben seit neunzehn Stunden Dienst. Legen Sie sich hin."))
			.Hint(Oma, TEXT("Immer dem Tunnel nach. Große Leute schauen nie nach unten."));
		M.Step(TEXT("keller"), TEXT("Finde den Heizungskeller")).To(G::Touch, P::SecretSeat, 5.f)
			.Says(Oma, TEXT("Heizungskeller, ganz langweilig, kein Zutritt. Auf einer warmen Insel. Wer heizt denn hier?"))
			.Ends(Oma, TEXT("Ach du meine Güte. Da steht er. Neun Meter vierzig. Der hat ja eine Leiter!"))
			.Ends(Oma, TEXT("Und daneben, der Kleine … nein, das ist nur das Modell. Wo ist mein echter Stuhl?"))
			.Ends(General, TEXT("… und wenn ich da oben sitze, Blitz, dann wackelt nicht der Stuhl. Dann wackelt die Welt!"));
		M.Step(TEXT("still"), TEXT("Nicht bewegen! Der General kommt")).To(G::Still, P::None, 0.f, 16.f).Within(75.f, TEXT("Zu viel Gezappel. Der General hat das Auto entdeckt und spielt jetzt selbst damit."))
			.Says(Blitz, TEXT("Herr General, wozu brauchen wir das alles? Wir könnten einfach einen Ausflug machen."))
			.Says(General, TEXT("Null zu vierzehn, Blitz! Gegen die FISCHER! Ich will einmal gewinnen. Ein einziges Mal!"))
			.Says(General, TEXT("Das kleine Original geht heute Nacht ins U-Boot. Und der Große kommt auf die Rakete!"))
			.Hint(Oma, TEXT("Hände vom Gas. Du bist ein ganz normales Spielzeug in einem ganz normalen Bunker."));
		M.Step(TEXT("hinaus"), TEXT("Raus hier! Zurück zum Tor")).To(G::Touch, P::BunkerGate, 10.f).Within(80.f, TEXT("Das Tor ist zu. Das Auto wohnt jetzt im Bunker, Zimmer 4, mit Frühstück."))
			.Says(General, TEXT("Was brummt hier so? BLITZ! Der Keller brummt!"))
			.Says(Blitz, TEXT("Das ist die Heizung, Herr General. Steht doch an der Tür."))
			.Says(Oma, TEXT("Jetzt Vollgas, Kind! Das Tor geht gleich zu!"))
			.Ends(Oma, TEXT("Einen Riesenstuhl auf eine Rakete schrauben. Der Mann ist nicht böse, der ist nur schlecht im Fußball."))
			.Ends(Oma, TEXT("Zieh dir morgen etwas Warmes an. Ich habe da noch einen Eurofighter in der Garage."));
		return M;
	}

	// ------------------------------------------------------------------ 4 ---
	FCampMission SixTimesQuiet()
	{
		FCampMission M;
		M.Key = TEXT("werfer");
		M.Name = TEXT("Sechsmal Ruhe, bitte");
		M.Brief = TEXT("Sechs Raketenwerfer bewachen Isla Tormenta. Oma holt den Eurofighter aus der Garage. Wer wissen will, warum Oma einen Eurofighter hat, bekommt einen Keks und keine Antwort.");
		M.Craft = ECraft::Jet;
		M.Hour = 7.f;
		M.ParTime = 240.f;
		M.Bonus = ECampBonus::NoHit;
		M.BonusText = TEXT("Kein einziger Treffer");

		M.Step(TEXT("werfer"), TEXT("Schalte alle sechs Werfer aus")).To(G::Launchers, P::None, 0.f, 6.f).Begin(ECraft::Jet, P::Island, 90.f, 700.f, 7500.f).With(ECampMood::Launchers).Fresh()
			.Says(Oma, TEXT("Guten Morgen, Kind. Sechs Werfer, sechs Knöpfe. Die Besatzungen frühstücken gerade, es ist niemand in der Nähe."))
			.Says(Blitz, TEXT("Herr General, ein Düsenjäger! Aus Richtung Eisdiele!"))
			.Says(General, TEXT("Feuer frei! Und wenn ihr nicht trefft, will ich eine Ausrede hören, die ich noch nicht kenne!"))
			.Each(Pauli, TEXT("Werfer ausgefallen! Ausrede Nummer eins: Die Sonne hat geblendet."))
			.Each(Pauli, TEXT("Noch einer! Ausrede Nummer acht: Der Gegner war unfair schnell."))
			.Each(Blitz, TEXT("Die Hälfte ist weg, Herr General. Und für Werfer fünf finden wir immer noch den Schlüssel nicht."))
			.Each(General, TEXT("Das war mein Lieblingswerfer! Der hatte einen Sonnenschirm!"))
			.Each(Pauli, TEXT("Ausrede Nummer zehn, Herr General: Welcher Werfer?"))
			.Each(Oma, TEXT("Hörst du das? Nichts. Herrlich."))
			.Hint(Oma, TEXT("Sieh auf die Karte: Die roten Punkte sind Werfer. Kommt eine Rakete, dreh scharf ab oder wirf Fackeln."))
			.Hint(Oma, TEXT("Anfliegen, warten, bis der Kreis zu ist, abdrücken. Wie früher beim Dosenwerfen."));
		M.Step(TEXT("kuppel"), TEXT("Flieg tief über die Radarkuppel")).To(G::Reach, P::Radar, 300.f).Low(220.f)
			.Says(Oma, TEXT("Jetzt noch ein Gruß an Pauli. Ganz tief über die Kuppel, damit die Discokugel wackelt."))
			.Ends(Pauli, TEXT("Radar an alle: Das war keine Möwe. Ich wiederhole: KEINE Möwe."))
			.Ends(Blitz, TEXT("Die Mannschaft hängt Bettlaken aus dem Fenster, Herr General. Weiße. Frisch gewaschen."))
			.Ends(General, TEXT("Bettlaken sind kein Argument! Meine Leibwache schläft ohnehin ohne Laken!"));
		return M;
	}

	// ------------------------------------------------------------------ 5 ---
	FCampMission Coconuts()
	{
		FCampMission M;
		M.Key = TEXT("kokos");
		M.Name = TEXT("Kokosnuss-Diplomatie");
		M.Brief = TEXT("Ole sitzt in der Wache. Sein Verbrechen: Pudding an einem Dienstag. Hol ihn heraus. Die Leibwache des Generals hat etwas dagegen, du hast Knallkokosnüsse. Am Ende sehen alle nur Sterne.");
		M.Craft = ECraft::Walker;
		M.Hour = 10.f;
		M.ParTime = 420.f;
		M.Bonus = ECampBonus::FirstTry;
		M.BonusText = TEXT("Nie umgehauen werden");

		M.Step(TEXT("lager"), TEXT("Geh durch das Tor ins Lager")).To(G::Reach, P::Camp, 90.f).Begin(ECraft::Walker, P::CampGate, 180.f).With(ECampMood::Friendly)
			.Says(Oma, TEXT("Die meisten haben aufgegeben und sind beim Frühstück. Nur die Leibwache ist noch im Dienst."))
			.Says(Oma, TEXT("Linke Maustaste macht Lärm, F wirft Kokosnüsse. Nicht auf die Wäsche zielen, die kann nichts dafür."))
			.Hint(Oma, TEXT("Gleich hinter dem Tor, da, wo die Wäsche hängt."));
		M.Step(TEXT("wache1"), TEXT("Setz die Leibwache außer Gefecht")).To(G::Soldiers, P::None, 0.f, 8.f).Again(ECraft::Walker, P::CampGate, 180.f).With(ECampMood::Soldiers).Fresh()
			.Says(General, TEXT("Leibwache! Da steht das fliegende Ärgernis! Und es fliegt gerade nicht! ANGRIFF!"))
			.Each(Pauli, TEXT("Mann mit Sternen um den Kopf! Ich wiederhole: schöne Sterne!"))
			.Ends(Ole, TEXT("He! Hier drüben, in der Wache! Ich rieche Freiheit. Oder sind das meine Socken?"))
			.Hint(Oma, TEXT("Hinter Kisten ducken sie sich gern. Kokosnüsse fliegen auch über Kisten."));
		M.Step(TEXT("ole"), TEXT("Befreie Ole aus der Wache")).To(G::Use, P::GuardHouse, 7.f, 2.f).With(ECampMood::Friendly)
			.Ends(Ole, TEXT("Danke! Drei Tage Zelle, und wissen Sie, was es gab? … Genau."))
			.Ends(Ole, TEXT("Ich habe in der letzten Dose einen Schlüssel gefunden. Da steht Werfer fünf drauf. Will den jemand?"))
			.Ends(Blitz, TEXT("Halt! Im Namen des Generals … ach, hallo Ole. Die zweite Leibwache ist unterwegs. Nur damit ihr es wisst."))
			.Hint(Ole, TEXT("Das kleine Haus mit dem Schild Wache! Ich winke! Sie sehen es nicht, aber ich winke!"));
		M.Step(TEXT("wache2"), TEXT("Halte die zweite Leibwache auf")).To(G::Soldiers, P::None, 0.f, 16.f).Again(ECraft::Walker, P::GuardHouse, 180.f).With(ECampMood::Soldiers)
			.Says(General, TEXT("Zweite Leibwache vor! Wer trifft, bekommt am Sonntag Nachtisch!"))
			.Says(Ole, TEXT("Es gibt sonntags keinen Nachtisch! Sonntags ist geschlossen!"))
			.Ends(General, TEXT("Dann eben ohne Leibwache! Blitz, das U-Boot! Wir bringen das Original in Sicherheit!"))
			.Hint(Oma, TEXT("In Bewegung bleiben, Kind. Wer steht, ist eine Zielscheibe. Das gilt auch beim Tanzen."));
		M.Step(TEXT("fuhrpark"), TEXT("Lauf mit Ole zum Fuhrpark")).To(G::Reach, P::MotorPool, 25.f).With(ECampMood::Friendly)
			.Says(Ole, TEXT("Zum Fuhrpark! Der Jeep vom General steht immer mit laufendem Motor da. Er findet den Schlüssel sonst nicht wieder."))
			.Ends(Ole, TEXT("Da steht er. Ich fahre nicht mit, mir wird schlecht. Außerdem muss ich einen Pudding kochen."));
		return M;
	}

	// ------------------------------------------------------------------ 6 ---
	FCampMission Submarine()
	{
		FCampMission M;
		M.Key = TEXT("uboot");
		M.Name = TEXT("Das U-Boot hat einen Stöpsel");
		M.Brief = TEXT("Omas echter Stuhl liegt im U-Boot, und das U-Boot läuft gleich aus. Du hast den Jeep des Generals, seine Straße und sehr wenig Zeit. Das U-Boot hat, wie jede Badewanne, einen Stöpsel.");
		M.Craft = ECraft::Jeep;
		M.Hour = 16.f;
		M.ParTime = 270.f;
		M.Bonus = ECampBonus::FirstTry;
		M.BonusText = TEXT("Beim ersten Versuch");

		M.Step(TEXT("fahrt"), TEXT("Fahr zum U-Boot-Bunker")).To(G::Route).Begin(ECraft::Jeep, P::CampRoad, 285.f)
			// along the road to the bunker, then across country over the hill to the cliff above the submarine
			.Via(P::Island, -338, 418, 22, 45).Via(P::Island, -190, 470, 19, 45).Via(P::Island, -70, 521, 30, 45).Via(P::Island, 50, 520, 41, 45)
			.Via(P::Island, 170, 486, 54, 45).Via(P::Island, 300, 395, 59, 45).Via(P::Island, 400, 300, 60, 45).Via(P::Island, 500, 180, 46, 45)
			.Via(P::Island, 500, 60, 57, 45).Via(P::Island, 520, -60, 58, 45).Via(P::Island, 550, -180, 55, 45).Via(P::PenHouse, -6, 12, 0, 30)
			.Within(240.f, TEXT("Das U-Boot ist weg. Man hört nur noch leise ein Akkordeon."))
			.Says(Oma, TEXT("Das U-Boot läuft in vier Minuten aus! Gib Gas, und lass dir von Schlaglöchern nichts gefallen!"))
			.Says(General, TEXT("Hier spricht der General! Wer fährt da mit meinem Jeep? Der ist frisch gewachst!"))
			.Each(Oma, TEXT("Spürst du das im Sitz? Genau so muss sich das anfühlen!"))
			.Each(Pauli, TEXT("Radar an alle: Die Möwe fährt jetzt Jeep."))
			.Each(Pauli, TEXT("Sie blinkt sogar."))
			.Each(Blitz, TEXT("Herr General, der Jeep fährt ohne Sie schneller. Nur eine Beobachtung."))
			.Each(Oma, TEXT("Oben am Bunker scharf nach links, und dann über die Wiese. Straßen sind nur Vorschläge."))
			.Each(General, TEXT("Die Handbremse klemmt! Und der zweite Gang! Und wehe, es ist ein Kratzer dran!"))
			.Each(Oma, TEXT("Gleich da, Kind! Ich kann das Akkordeon schon hören!"))
			.Hint(Oma, TEXT("Die Ringe zeigen den kürzesten Weg. Im Zweifel geradeaus, es ist ja nicht unser Jeep."));
		M.Step(TEXT("aussteigen"), TEXT("Steig aus")).To(G::GetOut).Again(ECraft::Jeep, P::PenHouse, 180.f)
			.Says(Oma, TEXT("Raus aus dem Jeep! In dem Häuschen ist eine Treppe, die geht hinunter zum U-Boot."));
		M.Step(TEXT("stoepsel"), TEXT("Zieh den Stöpsel aus dem U-Boot")).To(G::Use, P::SubLever, 12.f, 3.f).Within(200.f, TEXT("Das U-Boot ist weg. Der Stöpsel auch, aber erst draußen."))
			.Says(Oma, TEXT("Am Kai neben dem Turm muss ein Hebel sein. Rot, mit einem Schild: Auf keinen Fall ziehen."))
			.Ends(Blitz, TEXT("Herr General, wir sinken!"))
			.Ends(General, TEXT("Das ist ein U-Boot, Blitz! Das SOLL sinken!"))
			.Ends(Blitz, TEXT("Wir liegen im Hafen, Herr General. Das Wasser ist zwei Meter tief. Wir sitzen auf."))
			.Ends(Oma, TEXT("Und da ist mein Stuhl, trocken und heil! Alle drei Spindeln! Sogar das Lenkrad quietscht noch!"))
			.Ends(General, TEXT("Behaltet euer Spielzeug! Ich habe ja noch den Großen. Und die Rakete. HA! … Blitz, wo war noch der Knopf?"))
			.Hint(Oma, TEXT("Die Wendeltreppe ganz hinunter, dann am Kai bis zum Turm vom U-Boot. Ziehen und nicht loslassen!"));
		return M;
	}

	// ------------------------------------------------------------------ 7 ---
	FCampMission Breeding()
	{
		FCampMission M;
		M.Key = TEXT("silo");
		M.Name = TEXT("Start verschoben, es wird gebrütet");
		M.Brief = TEXT("Der Countdown läuft, und auf der Raketenspitze brütet Gerda, eine Möwe mit Prinzipien. Der rote Knopf, der alles anhält, liegt unten im Schacht. Kein Mensch passt hinein. Ein Modellflugzeug schon.");
		M.Craft = ECraft::Toy;
		M.Hour = 17.5f;
		M.ParTime = 100.f;
		M.Bonus = ECampBonus::FirstTry;
		M.BonusText = TEXT("Beim ersten Countdown");

		M.Step(TEXT("schacht"), TEXT("Flieg im Schacht auf den Knopf")).To(G::Touch, P::SiloButton, 4.5f).Begin(ECraft::Toy, P::SiloRoad, 180.f)
			.Within(240.f, TEXT("Die Rakete ist weg. Gerda hat vorher noch ihr Nest eingepackt und ist sehr verärgert."))
			.Says(General, TEXT("Zweihundertvierzig … zweihundertneununddreißig … diesmal habe ich geübt, Blitz!"))
			.Says(Gerda, TEXT("Kjau! Kjau kjau!"))
			.Says(Blitz, TEXT("Herr General, da sitzt Gerda! Die Eier schlüpfen heute! Wir müssen das abbrechen!"))
			.Says(General, TEXT("Dann werden es eben die ersten Möwen im Weltall!"))
			.Says(Oma, TEXT("In Kreisen nach unten, Kind, um die Rakete herum. Der Knopf ist groß und rot. Abstürzen ist ausdrücklich erlaubt."))
			.Hint(Oma, TEXT("Motor aus, Nase runter, enge Kreise. Und geht es kaputt: Ich habe Ersatz. Eine ganze Schublade voll."))
			.Hint(Blitz, TEXT("Hier Leutnant Blitz. Ganz inoffiziell: Der Knopf ist unten an der Wand. Ich habe nichts gesagt."))
			.Ends(Blitz, TEXT("Countdown angehalten bei … Herr General, bei welcher Zahl waren wir?"))
			.Ends(Gerda, TEXT("Kjau."))
			.Ends(Pauli, TEXT("Radar an alle: Ich habe drei neue Möwen. Sehr kleine. Herzlichen Glückwunsch, Gerda!"));
		M.Step(TEXT("wut"), TEXT("Hör zu")).To(G::Talk)
			.Says(Blitz, TEXT("Herr General, das reicht. Ich kündige. Ich möchte etwas mit Pudding machen."))
			.Says(General, TEXT("Verrat! Dann starte ich den Großen eben ohne Rakete! Ich habe Düsen drangeschraubt! Viele Düsen!"))
			.Says(Oma, TEXT("An einen Stuhl mit drei Spindeln? Der fliegt doch keine fünf Minuten … oh. Oh je. Er fliegt."));
		return M;
	}

	// ------------------------------------------------------------------ 8 ---
	FCampMission Finale()
	{
		FCampMission M;
		M.Key = TEXT("finale");
		M.Name = TEXT("Donnerwetter");
		M.Brief = TEXT("General Gewitter fliegt, und er hat den Hebel auf XXL gestellt: achtunddreißig Meter Stuhl, mit Düsen und zweihundert Dosen Bohnen an Bord. Drei Spindeln halten ihn zusammen: vorne links, vorne rechts, hinten.");
		M.Craft = ECraft::Jet;
		M.Hour = 17.7f;      // the sun still stands over the sea behind the player and lights the seat; after 18:00 it was a dark spot in front of dark water
		M.ParTime = 400.f;
		M.Bonus = ECampBonus::NoHit;
		M.BonusText = TEXT("Keine Bohnen auf der Scheibe");

		M.Step(TEXT("sitz"), TEXT("Triff die drei Spindeln des Riesensitzes")).To(G::Boss, P::Boss).Begin(ECraft::Jet, P::Island, 90.f, 800.f, 6000.f).With(ECampMood::Friendly).Fresh()
			.Says(General, TEXT("Seht her! Ich habe den Hebel auf XXL gestellt! Ich bremse, und der Ozean bremst mit!"))
			.Says(Oma, TEXT("XXL? Der Hebel war für die Beinlänge! Kind, ziel auf die Spindeln: Ohne die ist es nur ein Sessel."))
			.Says(Oma, TEXT("Wenn er mit Bohnen wirft, flieg eine Kurve. Die Dosen können nur geradeaus."))
			.Each(General, TEXT("Hoppla! Er hängt! Blitz, warum hängt er? … Blitz? Ach ja. Gekündigt."))
			.Each(General, TEXT("Noch eine Spindel! Die ist Omas Lieblingsspindel, das sehe ich am Etikett! Nicht schießen!"))
			.Each(General, TEXT("Mayday! Bohnenday! Wo sind die Fallschirme? … Im FUNDBÜRO?"))
			.Hint(Oma, TEXT("Er fliegt eine große Acht um die Insel. Schneid ihm den Weg ab, statt hinterherzujagen."))
			.Hint(Oma, TEXT("Erst die Raketen, dann die Kanone aus der Nähe. Jede Spindel bricht einzeln."));
		M.Step(TEXT("absturz"), TEXT("Hör zu")).To(G::Talk)
			.Says(Pauli, TEXT("Radar an alle: Der General schwebt an zwei Fallschirmen. Ausrede Nummer neun: Wind."))
			.Says(Ole, TEXT("Er ist im Bohnenlager gelandet. Weich. Ihm geht es gut, er schimpft auf die Dosen."))
			.Says(General, TEXT("Na schön. Ihr habt gewonnen. Ich wollte doch nur … einmal … kein Null zu vierzehn."))
			.Says(Oma, TEXT("Gustav Gewitter, du hättest einfach fragen können. In meinem Stuhl hat noch jeder gewonnen."))
			.Says(Blitz, TEXT("Kommen Sie landen! Heute Abend ist Schwof in der Radarkuppel. Eintritt frei, es gibt Pudding!"));
		M.Step(TEXT("landen"), TEXT("Lande auf Isla Tormenta")).To(G::Land, P::Runway, 1100.f).Begin(ECraft::Jet, P::Runway, 90.f, 260.f, 5500.f)
			.Ends(Ole, TEXT("Schokolade! Auf dem Speiseplan steht SCHOKOLADE! Und sonntags ist ab jetzt geöffnet!"))
			.Ends(Pauli, TEXT("Endstand vom Abendspiel: Garnison eins, Fischer vierzehn. Der General hat das Tor geschossen. Er weint."))
			.Ends(Gerda, TEXT("Kjau!"))
			.Ends(Oma, TEXT("So. Und jetzt setz dich gerade hin, Kind. Der Stuhl hat noch mehr Inseln vor sich."))
			.Hint(Oma, TEXT("Fahrwerk raus, Gas weg. Die Bahn ist lang genug, und heute schießt wirklich niemand."));
		return M;
	}
}

const TArray<FCampMission>& CampMissions()
{
	using namespace CampStory;
	static const TArray<FCampMission> List = { IceCream(), BeanDelivery(), BoilerRoom(), SixTimesQuiet(), Coconuts(), Submarine(), Breeding(), Finale() };
	return List;
}

const TArray<FCampLine>& CampDownLines()
{
	using namespace CampStory;
	static const TArray<FCampLine> L = {
		{ Oma, TEXT("Alles noch dran? Gut. Schütteln, aufstehen, noch einmal. So habe ich auch Fahrradfahren gelernt.") },
		{ Pauli, TEXT("Gegner ausgeschaltet! Ausrede Nummer … Moment, diesmal brauchen wir ja gar keine!") },
		{ General, TEXT("HA! Schreiben Sie das auf, Blitz! Garnison eins!") },
		{ Oma, TEXT("Das zählt nicht, ich habe gerade nicht hingesehen. Noch einmal, Kind.") },
		{ Blitz, TEXT("Herr General, bitte nicht tanzen. Die kommen gleich wieder.") } };
	return L;
}

const TArray<FCampLine>& CampSeenLines()
{
	using namespace CampStory;
	static const TArray<FCampLine> L = {
		{ Pauli, TEXT("Leutnant, die Möwe hat Räder. Dürfen Möwen Räder haben?") },
		{ Blitz, TEXT("Kontakt auf dem Radar! Viel zu hoch für eine Möwe, viel zu laut für eine Wolke!") },
		{ Oma, TEXT("Tiefer, Kind, tiefer! Du sollst den Fischen in die Augen sehen können.") } };
	return L;
}

const TCHAR* CampRank(int32 Cans)
{
	return Cans >= 24 ? TEXT("Omas Liebling") : Cans >= 18 ? TEXT("Bohnenbaronin oder Bohnenbaron") : Cans >= 12 ? TEXT("Schrecken der Ausreden") : Cans >= 6 ? TEXT("Verdächtige Möwe") : TEXT("Aushilfe im Bohnendienst");
}
