#!/usr/bin/env python3
"""Generate engine/WaitManager.tjs (UTF-16LE BOM) and minimally wire StoryEngine.tjs."""
from pathlib import Path

ROOT = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod")

WAIT_MGR_TJS = r'''// SenrenBanka Custom Mode - Phase 4 Step 3 WaitManager
// Non-blocking async task & wait scheduler.
// Uses a single shared 16ms Timer (created/enabled only while timed tasks exist).
// Enforces unique task IDs, strict single-fire idempotency, pause/resume freezing
// of remaining time, skip (fire once), cancel (never fire onComplete), and full cleanup.

class _SCMWaitStoryBridge {
    var engine = void;
    var expectedCursor = -1;
    var taskLabel = "";
    function _SCMWaitStoryBridge(eng, cur, lbl = "") {
        engine = eng;
        expectedCursor = cur;
        taskLabel = lbl;
    }
    function onDone(payload = void) {
        if (engine !== void && engine.state == "waiting" && engine.cursor == expectedCursor) {
            engine.notifyCommandComplete();
        }
    }
}

class _SCMWaitManager {
    var logger = void;
    var tasks = void;       // taskId -> task dict
    var taskOrder = [];     // ordered array of active taskIds
    var nextId = 1;
    var timer = void;
    var lastTick = 0;
    var isPaused = false;
    var tickIntervalMs = 16;

    // Telemetry counters
    var totalCreated = 0;
    var totalCompleted = 0;
    var totalSkipped = 0;
    var totalCancelled = 0;

    function _SCMWaitManager(logObj = void) {
        logger = logObj;
        tasks = %[];
        taskOrder = [];
    }

    function _log(level, msg) {
        if (logger !== void && typeof logger.log == "Object") {
            logger.log(level, "[WaitManager] " + msg);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.log == "Object") {
            global.SenrenCustomMod.log(level, "[WaitManager] " + msg);
        }
    }

    function _hasTimedActive() {
        for (var i = 0; i < taskOrder.count; i++) {
            var id = taskOrder[i];
            var t = tasks[id];
            if (t !== void && t.kind == "timeout" && t.state == "active") {
                return true;
            }
        }
        return false;
    }

    function _ensureTimer() {
        if (isPaused || !_hasTimedActive()) {
            _stopTimerIfIdle();
            return;
        }
        if (timer === void || !isvalid timer) {
            timer = new Timer(_onTick, "");
            timer.interval = tickIntervalMs;
        }
        lastTick = System.getTickCount();
        timer.enabled = true;
    }

    function _stopTimerIfIdle() {
        if (timer !== void && isvalid timer) {
            if (isPaused || !_hasTimedActive()) {
                timer.enabled = false;
            }
        }
    }

    function _destroyTimer() {
        if (timer !== void && isvalid timer) {
            timer.enabled = false;
            invalidate timer;
        }
        timer = void;
    }

    function _registerTask(kind, onComplete, opts = %[]) {
        var id = "wait_" + nextId;
        nextId++;
        var pausable = (typeof opts.pausable != "undefined") ? (opts.pausable ? true : false) : true;
        var skippable = (typeof opts.skippable != "undefined") ? (opts.skippable ? true : false) : true;
        var tag = (typeof opts.tag == "String") ? opts.tag : "";
        var channel = (typeof opts.channel == "String") ? opts.channel : "";
        var eventName = (typeof opts.eventName == "String") ? opts.eventName : "";
        var durationMs = (typeof opts.durationMs != "undefined") ? real(opts.durationMs) : 0.0;
        var onCancel = (typeof opts.onCancel == "Object") ? opts.onCancel : void;

        var st = (isPaused && pausable && kind == "timeout") ? "paused" : "active";
        var task = %[
            "id" => id,
            "kind" => kind,
            "state" => st,
            "pausable" => pausable,
            "skippable" => skippable,
            "fired" => false,
            "tag" => tag,
            "channel" => channel,
            "eventName" => eventName,
            "durationMs" => durationMs,
            "remainingMs" => durationMs,
            "onComplete" => onComplete,
            "onCancel" => onCancel,
            "createdAt" => System.getTickCount()
        ];
        tasks[id] = task;
        taskOrder.add(id);
        totalCreated++;

        if (kind == "timeout") {
            if (durationMs <= 0) {
                _completeTask(id, void, false);
                return id;
            }
            _ensureTimer();
        }
        return id;
    }

    function _removeFromOrder(id) {
        for (var i = taskOrder.count - 1; i >= 0; i--) {
            if (taskOrder[i] == id) taskOrder.erase(i);
        }
    }

    function _invokeCb(cb, payload = void) {
        if (cb === void) return;
        try {
            if (typeof cb == "Object") {
                if (typeof cb.onDone == "Object") {
                    cb.onDone(payload);
                } else {
                    cb(payload);
                }
            }
        } catch (e) {
            _log("ERROR", "Callback threw: " + e.message);
        }
    }

    function _completeTask(id, payload = void, asSkip = false) {
        var t = tasks[id];
        if (t === void || t.fired) return false;
        t.fired = true;
        t.state = "done";
        t.remainingMs = 0;
        _removeFromOrder(id);
        if (asSkip) totalSkipped++;
        else totalCompleted++;
        var cb = t.onComplete;
        t.onComplete = void;
        t.onCancel = void;
        _stopTimerIfIdle();
        _log("INFO", (asSkip ? "SKIP " : "DONE ") + id + " (" + t.kind + (t.tag != "" ? (":" + t.tag) : "") + ")");
        _invokeCb(cb, payload);
        return true;
    }

    // Public wait APIs
    function waitTimeout(ms, onComplete, opts = %[]) {
        var o = %[];
        o.assign(opts);
        o.durationMs = real(ms);
        return _registerTask("timeout", onComplete, o);
    }

    function waitClick(onComplete, opts = %[]) {
        return _registerTask("click", onComplete, opts);
    }

    function waitDialogue(onComplete, opts = %[]) {
        return _registerTask("dialogue", onComplete, opts);
    }

    function waitAnimation(tag, onComplete, opts = %[]) {
        var o = %[];
        o.assign(opts);
        o.tag = tag;
        return _registerTask("animation", onComplete, o);
    }

    function waitAudio(channel, onComplete, opts = %[]) {
        var o = %[];
        o.assign(opts);
        o.channel = channel;
        return _registerTask("audio", onComplete, o);
    }

    function waitEvent(eventName, onComplete, opts = %[]) {
        var o = %[];
        o.assign(opts);
        o.eventName = eventName;
        return _registerTask("event", onComplete, o);
    }

    // Timer tick (non-blocking, advances only active timeout tasks)
    function _onTick() {
        if (isPaused) {
            _stopTimerIfIdle();
            return;
        }
        var now = System.getTickCount();
        var dt = now - lastTick;
        if (dt < 0) dt = 0;
        if (dt > 250) dt = 250; // clamp stall spikes so waits stay fair
        lastTick = now;

        // Snapshot order so callbacks adding/removing tasks stay safe
        var snapshot = [];
        for (var i = 0; i < taskOrder.count; i++) snapshot.add(taskOrder[i]);

        for (var j = 0; j < snapshot.count; j++) {
            var id = snapshot[j];
            var t = tasks[id];
            if (t === void || t.fired || t.kind != "timeout" || t.state != "active") continue;
            t.remainingMs -= dt;
            if (t.remainingMs <= 0) {
                _completeTask(id, void, false);
            }
        }
        _stopTimerIfIdle();
    }

    // Manual advance helper for deterministic tests
    function stepManual(elapsedMs) {
        if (isPaused) return;
        var dt = real(elapsedMs);
        var snapshot = [];
        for (var i = 0; i < taskOrder.count; i++) snapshot.add(taskOrder[i]);
        for (var j = 0; j < snapshot.count; j++) {
            var id = snapshot[j];
            var t = tasks[id];
            if (t === void || t.fired || t.kind != "timeout" || t.state != "active") continue;
            t.remainingMs -= dt;
            if (t.remainingMs <= 0) _completeTask(id, void, false);
        }
        _stopTimerIfIdle();
    }

    // Event notifications
    function _notifyByKind(kind, matchKey = "", matchVal = "", payload = void) {
        var snapshot = [];
        for (var i = 0; i < taskOrder.count; i++) snapshot.add(taskOrder[i]);
        var count = 0;
        for (var j = 0; j < snapshot.count; j++) {
            var id = snapshot[j];
            var t = tasks[id];
            if (t === void || t.fired || t.kind != kind) continue;
            if (matchKey != "" && t[matchKey] != matchVal) continue;
            if (_completeTask(id, payload, false)) count++;
        }
        return count;
    }

    function notifyClick(payload = void) {
        return _notifyByKind("click", "", "", payload);
    }

    function notifyDialogueComplete(payload = void) {
        return _notifyByKind("dialogue", "", "", payload);
    }

    function notifyAnimationComplete(tag, payload = void) {
        return _notifyByKind("animation", "tag", tag, payload);
    }

    function notifyAudioComplete(channel, payload = void) {
        return _notifyByKind("audio", "channel", channel, payload);
    }

    function emitEvent(eventName, payload = void) {
        return _notifyByKind("event", "eventName", eventName, payload);
    }

    // Skip / Cancel / Pause / Resume
    function skip(taskId) {
        var t = tasks[taskId];
        if (t === void || t.fired) return false;
        if (!t.skippable) return false;
        return _completeTask(taskId, "skipped", true);
    }

    function skipActiveSkippable() {
        var snapshot = [];
        for (var i = 0; i < taskOrder.count; i++) snapshot.add(taskOrder[i]);
        var skipped = 0;
        for (var j = 0; j < snapshot.count; j++) {
            var id = snapshot[j];
            var t = tasks[id];
            if (t !== void && !t.fired && t.skippable) {
                if (_completeTask(id, "skipped", true)) skipped++;
            }
        }
        return skipped;
    }

    function cancel(taskId, reason = "cancelled") {
        var t = tasks[taskId];
        if (t === void || t.fired) return false;
        t.fired = true;
        t.state = "cancelled";
        _removeFromOrder(taskId);
        totalCancelled++;
        var ccb = t.onCancel;
        t.onComplete = void;
        t.onCancel = void;
        _stopTimerIfIdle();
        _log("INFO", "CANCEL " + taskId + " (" + t.kind + ") reason=" + reason);
        _invokeCb(ccb, reason);
        return true;
    }

    function cancelAll(reason = "exit") {
        var snapshot = [];
        for (var i = 0; i < taskOrder.count; i++) snapshot.add(taskOrder[i]);
        var cnt = 0;
        for (var j = 0; j < snapshot.count; j++) {
            if (cancel(snapshot[j], reason)) cnt++;
        }
        _destroyTimer();
        isPaused = false;
        _log("INFO", "cancelAll(" + reason + ") cancelled=" + cnt);
        return cnt;
    }

    function pause() {
        if (isPaused) return;
        // Flush elapsed time up to now before freezing
        if (timer !== void && isvalid timer && timer.enabled) {
            _onTick();
        }
        isPaused = true;
        for (var i = 0; i < taskOrder.count; i++) {
            var t = tasks[taskOrder[i]];
            if (t !== void && !t.fired && t.pausable && t.state == "active") {
                t.state = "paused";
            }
        }
        _stopTimerIfIdle();
        _log("INFO", "Paused (activeTasks=" + taskOrder.count + ")");
    }

    function resume() {
        if (!isPaused) return;
        isPaused = false;
        for (var i = 0; i < taskOrder.count; i++) {
            var t = tasks[taskOrder[i]];
            if (t !== void && !t.fired && t.state == "paused") {
                t.state = "active";
            }
        }
        lastTick = System.getTickCount();
        _ensureTimer();
        _log("INFO", "Resumed (activeTasks=" + taskOrder.count + ")");
    }

    // CommandRegistry integration (`wait` node)
    function registerCommands(registry) {
        registry.register("wait", handleWait, %[ "module" => "WaitManager" ]);
    }

    function handleWait(engine, node) {
        var mode = (typeof node.mode == "String" && node.mode != "") ? node.mode : "timeout";
        var skippable = (typeof node.skippable != "undefined") ? (node.skippable ? true : false) : true;
        var pausable = (typeof node.pausable != "undefined") ? (node.pausable ? true : false) : true;
        var bridge = new _SCMWaitStoryBridge(engine, engine.cursor, mode);
        var opts = %[ "skippable" => skippable, "pausable" => pausable ];

        if (mode == "timeout") {
            var ms = (typeof node.duration != "undefined") ? int(node.duration) : 0;
            if (ms <= 0) return "continue";
            waitTimeout(ms, bridge, opts);
            _log("INFO", "CMD wait timeout=" + ms + "ms cursor=" + engine.cursor);
            return "wait";
        } else if (mode == "click") {
            waitClick(bridge, opts);
            _log("INFO", "CMD wait click cursor=" + engine.cursor);
            return "wait";
        } else if (mode == "dialogue") {
            waitDialogue(bridge, opts);
            _log("INFO", "CMD wait dialogue cursor=" + engine.cursor);
            return "wait";
        } else if (mode == "audio") {
            var ch = (typeof node.channel == "String" && node.channel != "") ? node.channel : "voice";
            waitAudio(ch, bridge, opts);
            _log("INFO", "CMD wait audio channel=" + ch + " cursor=" + engine.cursor);
            return "wait";
        } else if (mode == "event") {
            var ev = (typeof node.event == "String" && node.event != "") ? node.event : "";
            if (ev == "") throw new Exception("wait mode='event' missing 'event' name");
            waitEvent(ev, bridge, opts);
            _log("INFO", "CMD wait event='" + ev + "' cursor=" + engine.cursor);
            return "wait";
        } else if (mode == "animation") {
            var tag = (typeof node.tag == "String" && node.tag != "") ? node.tag : "transition";
            waitAnimation(tag, bridge, opts);
            _log("INFO", "CMD wait animation='" + tag + "' cursor=" + engine.cursor);
            return "wait";
        }
        throw new Exception("Unsupported wait mode: " + mode);
    }

    // Query APIs
    function getActiveCount() { return taskOrder.count; }
    function hasTask(id) { return (tasks[id] !== void && !tasks[id].fired); }
    function getTaskState(id) { return (tasks[id] !== void) ? tasks[id].state : "unknown"; }
    function getRemainingMs(id) { return (tasks[id] !== void) ? tasks[id].remainingMs : -1; }
    function isTimerRunning() { return (timer !== void && isvalid timer && timer.enabled); }

    function getStats() {
        return %[
            "activeCount" => taskOrder.count,
            "totalCreated" => totalCreated,
            "totalCompleted" => totalCompleted,
            "totalSkipped" => totalSkipped,
            "totalCancelled" => totalCancelled,
            "paused" => isPaused,
            "timerRunning" => isTimerRunning()
        ];
    }

    function dispose() {
        cancelAll("dispose");
        tasks = %[];
        taskOrder = [];
        _destroyTimer();
    }
}

if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
    global.SenrenCustomMod = %[];
}
global.SenrenCustomMod.WaitStoryBridgeClass = _SCMWaitStoryBridge;
global.SenrenCustomMod.WaitManagerClass = _SCMWaitManager;
if (typeof global.SenrenCustomMod.logInfo == "Object") {
    global.SenrenCustomMod.logInfo("engine/WaitManager.tjs loaded.");
}
'''

wm_path = ROOT / "engine/WaitManager.tjs"
wm_path.write_bytes(b"\xff\xfe" + WAIT_MGR_TJS.replace("\r\n", "\n").encode("utf-16le"))
print(f"Wrote {wm_path} ({wm_path.stat().st_size} bytes, UTF-16LE BOM)")

# Minimally wire optional waitManager into StoryEngine.tjs (zero breakage when void!)
se_path = ROOT / "engine/StoryEngine.tjs"
se = se_path.read_bytes().decode("utf-16").replace("\r\r\n", "\n").replace("\r\n", "\n").replace("\r", "\n")

if "var waitManager = void;" not in se:
    se = se.replace(
        "    var registry = void;\n    var logger = void;",
        "    var registry = void;\n    var waitManager = void;\n    var logger = void;",
        1
    )
    se = se.replace(
        "    function _SCMStoryEngine(reg = void, logObj = void, sharedGlobals = void) {",
        "    function attachWaitManager(wm) {\n        waitManager = wm;\n    }\n\n    function _SCMStoryEngine(reg = void, logObj = void, sharedGlobals = void) {",
        1
    )
    se = se.replace(
        '        _setState("paused");\n        _log("INFO", "Paused (was " + pausedFromState + ", cursor=" + cursor + ")");',
        '        _setState("paused");\n        if (waitManager !== void && typeof waitManager.pause == "Object") waitManager.pause();\n        _log("INFO", "Paused (was " + pausedFromState + ", cursor=" + cursor + ")");',
        1
    )
    se = se.replace(
        '        _setState(pausedFromState);\n        if (state == "running") {',
        '        _setState(pausedFromState);\n        if (waitManager !== void && typeof waitManager.resume == "Object") waitManager.resume();\n        if (state == "running") {',
        1
    )
    se = se.replace(
        '        cursor = 0;\n        _setState("idle");',
        '        if (waitManager !== void && typeof waitManager.cancelAll == "Object") waitManager.cancelAll("stop");\n        cursor = 0;\n        _setState("idle");',
        1
    )
    se_path.write_bytes(b"\xff\xfe" + se.encode("utf-16le"))
    print("Patched StoryEngine.tjs with optional waitManager hook (UTF-16LE BOM)")
else:
    print("StoryEngine.tjs already has waitManager hook")
