#!/usr/bin/env python3
"""Generate test_wait_manager.tjs (UTF-16LE BOM) for live Steam testing of WaitManager.tjs."""
from pathlib import Path

TJS_CODE = r'''// Stage A.3 Live Test Suite for WaitManager.tjs
var _wmLog = [];
var _wmPass = 0;
var _wmFail = 0;
var _wmDone = false;
var _wmTimer = void;
var _wmTicks = 0;
var _wmRoot = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";

function _o(s) { _wmLog.add(s); }
function _a(name, cond, detail = "") {
    if (cond) { _wmPass++; _o("[PASS] " + name + (detail != "" ? (" | " + detail) : "")); }
    else { _wmFail++; _o("[FAIL] " + name + (detail != "" ? (" | " + detail) : "")); }
}

class _WMLogger {
    var root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
    var WaitStoryBridgeClass = void;
    var WaitManagerClass = void;
    var CommandRegistryClass = void;
    var StoryEngineClass = void;
    function _WMLogger() {}
    function log(lv, msg) { _o("  [" + lv + "] " + msg); }
    function logInfo(msg) { log("INFO", msg); }
    function logWarn(msg) { log("WARN", msg); }
    function logError(msg) { log("ERROR", msg); }
}

class _CounterCb {
    var doneCount = 0;
    var cancelCount = 0;
    var lastPayload = void;
    function _CounterCb() {}
    function onDone(p = void) { doneCount++; lastPayload = p; }
}

class _CancelCb {
    var cancelCount = 0;
    var lastReason = "";
    function _CancelCb() {}
    function onDone(r = void) { cancelCount++; lastReason = "" + r; }
}

class _DummyCmd {
    var calls = 0;
    function _DummyCmd() {}
    function handle(eng, node) { calls++; return "continue"; }
}

function _runAll() {
    if (_wmDone) return;
    _wmDone = true;
    _o("=== WAITMANAGER LIVE TEST SUITE ===");

    var ns = new _WMLogger();
    global.SenrenCustomMod = ns;
    Scripts.execStorage(_wmRoot + "bootstrap/loader.tjs");
    Scripts.execStorage(_wmRoot + "engine/CommandRegistry.tjs");
    Scripts.execStorage(_wmRoot + "engine/StoryEngine.tjs");
    Scripts.execStorage(_wmRoot + "engine/WaitManager.tjs");

    var wm = new ns.WaitManagerClass(ns);

    // 1. Timed wait via manual step (deterministic) + single-fire guard
    var cb1 = new _CounterCb();
    var id1 = wm.waitTimeout(200, cb1);
    _a("T1a.timeoutCreated", wm.hasTask(id1) && wm.getActiveCount() == 1, "id=" + id1);
    wm.stepManual(100);
    _a("T1b.timeoutNotYet", cb1.doneCount == 0 && wm.getRemainingMs(id1) == 100, "rem=" + wm.getRemainingMs(id1));
    wm.stepManual(150);
    wm.stepManual(100); // extra tick must NOT double-fire
    _a("T1c.timeoutSingleFire", cb1.doneCount == 1 && !wm.hasTask(id1) && wm.getActiveCount() == 0, "done=" + cb1.doneCount);

    // 2. Pause freezes remaining time; resume completes
    var cb2 = new _CounterCb();
    var id2 = wm.waitTimeout(300, cb2);
    wm.stepManual(100);
    wm.pause();
    var remBefore = wm.getRemainingMs(id2);
    wm.stepManual(500); // paused: must NOT advance
    _a("T2a.pauseFreezes", cb2.doneCount == 0 && wm.getTaskState(id2) == "paused" && wm.getRemainingMs(id2) == remBefore, "rem=" + wm.getRemainingMs(id2));
    wm.resume();
    wm.stepManual(250);
    _a("T2b.resumeCompletes", cb2.doneCount == 1 && wm.getTaskState(id2) == "done", "done=" + cb2.doneCount);

    // 3. Skip fires ONCE; cancel prevents onComplete and fires onCancel
    var cb3 = new _CounterCb();
    var id3 = wm.waitTimeout(5000, cb3, %[ "skippable" => true ]);
    var sk = wm.skip(id3);
    var sk2 = wm.skip(id3);
    _a("T3a.skipSingleFire", sk && !sk2 && cb3.doneCount == 1 && cb3.lastPayload == "skipped", "done=" + cb3.doneCount);

    var cb4 = new _CounterCb();
    var ccb4 = new _CancelCb();
    var id4 = wm.waitTimeout(5000, cb4, %[ "onCancel" => ccb4 ]);
    var ca = wm.cancel(id4, "user_esc");
    wm.stepManual(9999);
    _a("T3b.cancelNeverCompletes", ca && cb4.doneCount == 0 && ccb4.cancelCount == 1 && ccb4.lastReason == "user_esc", "done=" + cb4.doneCount + " cancel=" + ccb4.cancelCount);

    // 4. Click / dialogue / animation / audio / event notifications
    var cbEv = new _CounterCb();
    wm.waitEvent("shrine_bell", cbEv);
    wm.emitEvent("other_event", 1);
    var ev0 = cbEv.doneCount;
    wm.emitEvent("shrine_bell", 42);
    _a("T4a.eventWait", ev0 == 0 && cbEv.doneCount == 1 && cbEv.lastPayload == 42, "payload=" + cbEv.lastPayload);

    var cbAud = new _CounterCb();
    wm.waitAudio("voice", cbAud);
    wm.notifyAudioComplete("bgm");
    var a0 = cbAud.doneCount;
    wm.notifyAudioComplete("voice", "eof");
    _a("T4b.audioWait", a0 == 0 && cbAud.doneCount == 1, "done=" + cbAud.doneCount);

    var cbAnim = new _CounterCb();
    wm.waitAnimation("crossfade", cbAnim);
    wm.notifyAnimationComplete("crossfade");
    _a("T4c.animWait", cbAnim.doneCount == 1, "done=" + cbAnim.doneCount);

    // 5. StoryEngine integration: wait returns "wait", completing advances cursor ONCE (no duplicate exec!)
    var reg = new ns.CommandRegistryClass(ns);
    var eng = new ns.StoryEngineClass(reg, ns);
    eng.attachWaitManager(wm);
    wm.registerCommands(reg);
    var mark = new _DummyCmd();
    reg.register("mark", mark.handle);

    var data = %[
        "id" => "wm_story_test",
        "script" => [
            %[ "type" => "mark" ],
            %[ "type" => "wait", "mode" => "timeout", "duration" => 200, "skippable" => true ],
            %[ "type" => "mark" ],
            %[ "type" => "end", "endingId" => "ok" ]
        ]
    ];
    eng.loadStoryFromData(data, "");
    eng.start();
    _a("T5a.engineWaits", eng.state == "waiting" && eng.cursor == 1 && mark.calls == 1, "state=" + eng.state + " cur=" + eng.cursor + " marks=" + mark.calls);
    // Pause engine -> pauses WaitManager too!
    eng.pause();
    wm.stepManual(500);
    _a("T5b.enginePauseFreezesWait", eng.state == "paused" && mark.calls == 1, "marks=" + mark.calls);
    eng.resume();
    wm.stepManual(250);
    _a("T5c.engineResumesAndCompletesOnce", eng.state == "ended" && mark.calls == 2, "state=" + eng.state + " marks=" + mark.calls);

    // 6. cancelAll on ESC exit leaves 0 active tasks and timer stopped
    var cbX1 = new _CounterCb();
    var cbX2 = new _CounterCb();
    wm.waitTimeout(10000, cbX1);
    wm.waitClick(cbX2);
    wm.cancelAll("esc");
    _a("T6.cancelAllCleanup", wm.getActiveCount() == 0 && !wm.isTimerRunning() && cbX1.doneCount == 0 && cbX2.doneCount == 0,
       "active=" + wm.getActiveCount() + " timerRunning=" + wm.isTimerRunning());

    wm.dispose();
    _o("=== SUMMARY: PASS=" + _wmPass + " FAIL=" + _wmFail + " ===");
    try { _wmLog.save(_wmRoot + "diagnostics/wait_manager_test.log"); } catch (e) {}
    try { global.kag.closeByScript(%[ask: false]); } catch (e) {}
}

function _tick() {
    _wmTicks++;
    if (_wmDone) { if (_wmTimer !== void) _wmTimer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _wmTicks >= 8) {
        try { _runAll(); } catch (e) {
            _o("UNCAUGHT ERR=" + e.message);
            try { _wmLog.save(_wmRoot + "diagnostics/wait_manager_test.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_wmTimer !== void) _wmTimer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) {}
try { _wmTimer = new Timer(_tick, ""); _wmTimer.interval = 400; _wmTimer.enabled = true; } catch (e) {}
'''
out = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics\test_wait_manager.tjs")
out.write_bytes(b"\xff\xfe" + TJS_CODE.replace("\r\n", "\n").encode("utf-16le"))
print(f"Wrote {out}")
