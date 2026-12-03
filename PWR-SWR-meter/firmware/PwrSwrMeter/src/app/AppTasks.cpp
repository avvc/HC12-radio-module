/**
 * @file        AppTasks.cpp
 * @brief       Task bodies. Each loop does one non-blocking step of its modules, feeds the
 *              watchdog and yields to the scheduler with vTaskDelay (an RTOS sleep that
 *              lets other tasks run, not a busy wait).
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "AppTasks.h"

#include <esp_task_wdt.h>

#include "../config/Config.h"
#include "../core/Logger.h"
#include "../core/NonBlockingTimer.h"
#include "../meter/MeterEngine.h"
#include "../meter/Settings.h"
#include "../net/WebUi.h"
#include "../ui/Display.h"
#include "../ui/Input.h"
#include "../ui/Menu.h"
#include "../ui/Renderer.h"

namespace {

void watchdogSetup() {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
    esp_task_wdt_config_t cfg = {};
    cfg.timeout_ms = WDT_TIMEOUT_MS;
    cfg.idle_core_mask = 0;
    cfg.trigger_panic = true;
    if (esp_task_wdt_reconfigure(&cfg) != ESP_OK) {
        esp_task_wdt_init(&cfg);
    }
#else
    esp_task_wdt_init(WDT_TIMEOUT_MS / 1000UL, true);
#endif
}

void measureTask(void*) {
    esp_task_wdt_add(nullptr);
    MeterEngine::begin();
    for (;;) {
        MeterEngine::service(millis());
        esp_task_wdt_reset();
        vTaskDelay(pdMS_TO_TICKS(PERIOD_MEASURE_MS));
    }
}

void uiTask(void*) {
    esp_task_wdt_add(nullptr);
    Display::begin();
    if (!Input::begin()) {
        Logger::log(LogLevel::Error, "input device init failed");
    }
    Menu::begin();
    Renderer::begin();
    NonBlockingTimer refresh(DISPLAY_REFRESH_MS);
    char netInfo[UI_TEXT_MAX];
    for (;;) {
        const unsigned long now = millis();
        const MeterSnapshot snap = MeterEngine::snapshot();
        const InputEvent ev = Input::poll(now);
        const uint32_t revBefore = Menu::state().revision;
        Menu::handle(ev, snap, now);
        // redraw on the refresh tick, or at once after a key press for a snappy menu
        if (refresh.hasElapsed(now) || Menu::state().revision != revBefore) {
            WebUi::statusText(netInfo, sizeof(netInfo));
            Renderer::draw(Menu::state(), snap, Settings::get(), netInfo, now);
        }
        Settings::service(now);
        esp_task_wdt_reset();
        vTaskDelay(pdMS_TO_TICKS(PERIOD_UI_MS));
    }
}

void netTask(void*) {
    esp_task_wdt_add(nullptr);
    WebUi::begin();
    for (;;) {
        WebUi::service(millis());
        esp_task_wdt_reset();
        vTaskDelay(pdMS_TO_TICKS(PERIOD_NET_MS));
    }
}

bool create(TaskFunction_t fn, const char* name, uint32_t stack, UBaseType_t prio, BaseType_t core) {
    const BaseType_t ok = xTaskCreatePinnedToCore(fn, name, stack, nullptr, prio, nullptr, core);
    if (ok != pdPASS) {
        Logger::log(LogLevel::Error, "task %s: create failed", name);
        return false;
    }
    return true;
}

}  // namespace

bool AppTasks::start() {
    watchdogSetup();
    bool ok = create(measureTask, "measure", STACK_MEASURE, PRIO_MEASURE, CORE_MEASURE);
    ok = create(uiTask, "ui", STACK_UI, PRIO_UI, CORE_UI) && ok;
    ok = create(netTask, "net", STACK_NET, PRIO_NET, CORE_NET) && ok;
    Logger::log(LogLevel::Info, "tasks %s (measure core %d, ui core %d, net core %d)", ok ? "running" : "FAILED",
                (int)CORE_MEASURE, (int)CORE_UI, (int)CORE_NET);
    return ok;
}
