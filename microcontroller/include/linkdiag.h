#ifndef LINKDIAG_H
#define LINKDIAG_H

// Pings the WiFi gateway from the ESP in a background task, all the time. A seat that sends
// nothing on its own became unreachable behind a phone hotspot although it stayed logged in
// (2026-12-25: it answered for ~1 s every 8-12 s); with steady outgoing traffic it stays
// reachable. Call after every (re)connect.
// With LINK_DIAGNOSTICS (see configuration.h) slow/lost replies and RSSI are also printed to
// USB serial, so a latency problem can be attributed to the ESP<->router hop.
void startLinkKeepAlive();

#endif
