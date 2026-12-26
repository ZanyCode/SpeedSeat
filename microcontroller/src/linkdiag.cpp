#include "configuration.h"
#include "linkdiag.h"
#include "Arduino.h"
#include <WiFi.h>
#include "ping/ping_sock.h"

static const uint32_t PING_INTERVAL_MS = 40;

static esp_ping_handle_t pingHandle = nullptr;

#ifdef LINK_DIAGNOSTICS
// Replies slower than this are printed; faster ones are only counted.
static const uint32_t SLOW_PING_MS = 25;
static const uint32_t SUMMARY_INTERVAL_MS = 10000;

static uint32_t pingCount = 0;
static uint32_t slowCount = 0;
static uint32_t lostCount = 0;
static uint32_t lastSummary = 0;

static void printSummaryIfDue()
{
    if (millis() - lastSummary < SUMMARY_INTERVAL_MS)
    {
        return;
    }
    lastSummary = millis();
    Serial.printf("DIAG t=%lu pings=%u slow=%u lost=%u rssi=%d\n", millis(), pingCount, slowCount, lostCount, WiFi.RSSI());
    pingCount = slowCount = lostCount = 0;
}

static void onPingSuccess(esp_ping_handle_t handle, void *args)
{
    uint32_t elapsed;
    esp_ping_get_profile(handle, ESP_PING_PROF_TIMEGAP, &elapsed, sizeof(elapsed));
    pingCount++;
    if (elapsed >= SLOW_PING_MS)
    {
        slowCount++;
        Serial.printf("DIAG t=%lu gwping=%ums\n", millis(), elapsed);
    }
    printSummaryIfDue();
}

static void onPingTimeout(esp_ping_handle_t handle, void *args)
{
    pingCount++;
    lostCount++;
    Serial.printf("DIAG t=%lu gwping=LOST\n", millis());
    printSummaryIfDue();
}
#endif

void startLinkKeepAlive()
{
    // The gateway can be a different one after a reconnect (phone hotspots pick a new subnet)
    if (pingHandle != nullptr)
    {
        esp_ping_stop(pingHandle);
        esp_ping_delete_session(pingHandle);
        pingHandle = nullptr;
    }

    esp_ping_config_t config = ESP_PING_DEFAULT_CONFIG();
    IPAddress gateway = WiFi.gatewayIP();
    config.target_addr.type = IPADDR_TYPE_V4;
    config.target_addr.u_addr.ip4.addr = (uint32_t)gateway;
    config.count = ESP_PING_COUNT_INFINITE;
    config.interval_ms = PING_INTERVAL_MS;
    config.timeout_ms = 1000;

    esp_ping_callbacks_t callbacks = {};
#ifdef LINK_DIAGNOSTICS
    callbacks.on_ping_success = onPingSuccess;
    callbacks.on_ping_timeout = onPingTimeout;
#endif

    if (esp_ping_new_session(&config, &callbacks, &pingHandle) == ESP_OK)
    {
        esp_ping_start(pingHandle);
        Serial.printf("WiFi keep-alive: pinging gateway %s every %ums\n", gateway.toString().c_str(), PING_INTERVAL_MS);
    }
    else
    {
        pingHandle = nullptr;
        Serial.println("WiFi keep-alive: could not start ping session");
    }
}
