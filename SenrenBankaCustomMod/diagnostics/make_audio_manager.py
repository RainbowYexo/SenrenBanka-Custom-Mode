#!/usr/bin/env python3
"""Generate engine/AudioManager.tjs (UTF-16LE BOM) & diagnostics/test_audio_manager.tjs."""
from pathlib import Path

ROOT = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod")

AUDIO_MGR_TJS = r'''// SenrenBanka Custom Mode - Phase 4 Step 3 AudioManager
// Full async BGM / multi-SE / Voice manager built on verified WaveSoundBuffer(null)
// with subclass onStatusChanged detection, non-blocking fades, cross-switch,
// pause/resume, volume control, voice replay/skip/completion callbacks, and clean disposal.
// Strictly separates load state, play state, and completed state.

class _SCMManagedSoundBuf extends WaveSoundBuffer {
    var owner = void;
    var channel = "";
    var slotId = "";
    var lastStatus = "unload";
    var wasPlaying = false;

    function _SCMManagedSoundBuf(mgr, ch, sid = "") {
        super.WaveSoundBuffer(null);
        owner = mgr;
        channel = ch;
        slotId = sid;
    }

    function onStatusChanged(st) {
        var prev = lastStatus;
        lastStatus = st;
        if (st == "play") {
            wasPlaying = true;
        } else if (st == "stop" && prev == "play" && wasPlaying) {
            wasPlaying = false;
            if (owner !== void && typeof owner._onBufferStopped == "Object") {
                owner._onBufferStopped(this, channel, slotId);
            }
        }
    }
}

class _SCMAudioManager {
    var logger = void;
    var waitMgr = void;

    // BGM slots (reusable primary + fade-out secondary for smooth cross-switch)
    var bgmBuf = void;
    var bgmFadeOutBuf = void;
    var bgmState = "idle";      // idle | loaded | playing | paused | stopped | error
    var bgmSrc = "";
    var bgmSource = "original";
    var bgmVolPct = 70;         // logical target volume 0..100
    var bgmCurrentVol = 0;      // current internal 0..100000
    var bgmLoop = true;

    // BGM fade animation state
    var fadeTimer = void;
    var fadeActive = false;
    var fadePaused = false;
    var fadeMode = "";          // fadein | fadeout | volume | switch_cross | switch_seq
    var fadeStartTick = 0;
    var fadeDuration = 0;
    var fadeFromVol = 0;
    var fadeToVol = 0;
    var fadeOutFromVol = 0;
    var fadeOnComplete = void;
    var pendingSwitchSpec = void;

    // SE concurrent pool (keyed by seId, auto-reclaimed, cap 16)
    var sePool = void;
    var seOrder = [];
    var seNextId = 1;
    var maxConcurrentSe = 16;

    // Voice slot (single reusable slot + replay metadata)
    var voiceBuf = void;
    var voiceState = "idle";    // idle | loaded | playing | paused | completed | skipped | stopped | error
    var voiceSrc = "";
    var voiceCharacter = "";
    var voiceOnComplete = void;
    var lastVoiceSpec = void;
    var suppressNaturalVoiceCb = false;

    // Original game BGM mute/restore
    var savedOrigBgmVol = -1;

    // Telemetry
    var lastError = "";
    var bgmPlayCount = 0;
    var sePlayCount = 0;
    var voicePlayCount = 0;
    var voiceCompleteCount = 0;
    var voiceSkipCount = 0;

    function _SCMAudioManager(logObj = void, waitManager = void) {
        logger = logObj;
        waitMgr = waitManager;
        sePool = %[];
        seOrder = [];
    }

    function attachWaitManager(wm) {
        waitMgr = wm;
    }

    function _log(level, msg) {
        if (logger !== void && typeof logger.log == "Object") {
            logger.log(level, "[AudioManager] " + msg);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.log == "Object") {
            global.SenrenCustomMod.log(level, "[AudioManager] " + msg);
        }
    }

    function _clampPct(v) {
        var n = int(v);
        if (n < 0) n = 0;
        if (n > 100) n = 100;
        return n;
    }

    function _pctToRaw(pct) {
        return _clampPct(pct) * 1000;
    }

    function _resolveAudioPath(engine, src, source = "original") {
        if (typeof src != "String" || src == "") return void;
        if (source == "original") {
            if (engine !== void && typeof engine.resolveOriginalStorage == "Object") {
                return engine.resolveOriginalStorage(src);
            }
            if (Storages.isExistentStorage(src)) return src;
            return void;
        }
        if (engine !== void && typeof engine.resolveAssetPath == "Object") {
            return engine.resolveAssetPath(src);
        }
        if (Storages.isExistentStorage(src)) return src;
        return void;
    }

    function _invokeCb(cb, payload = void) {
        if (cb === void) return;
        try {
            if (typeof cb == "Object") {
                if (typeof cb.onDone == "Object") cb.onDone(payload);
                else cb(payload);
            }
        } catch (e) {
            _log("ERROR", "Audio callback error: " + e.message);
        }
    }

    // Original game BGM mute/restore
    function muteOriginalGameBgm() {
        try {
            if (savedOrigBgmVol < 0 && typeof global.kag != "undefined" && global.kag !== void &&
                typeof global.kag.bgm == "Object" && global.kag.bgm !== void) {
                savedOrigBgmVol = global.kag.bgm.volume;
                global.kag.bgm.volume = 0;
                _log("INFO", "Muted original kag.bgm (saved=" + savedOrigBgmVol + ")");
            }
        } catch (e) {}
    }

    function restoreOriginalGameBgm() {
        try {
            if (savedOrigBgmVol >= 0 && typeof global.kag != "undefined" && global.kag !== void &&
                typeof global.kag.bgm == "Object" && global.kag.bgm !== void) {
                global.kag.bgm.volume = savedOrigBgmVol;
                _log("INFO", "Restored original kag.bgm.volume=" + savedOrigBgmVol);
                savedOrigBgmVol = -1;
            }
        } catch (e) {}
    }

    // Internal fade timer management
    function _stopFadeTimer() {
        if (fadeTimer !== void && isvalid fadeTimer) {
            fadeTimer.enabled = false;
            invalidate fadeTimer;
        }
        fadeTimer = void;
        fadeActive = false;
    }

    function _destroyBuf(buf) {
        if (buf !== void && isvalid buf) {
            try { buf.wasPlaying = false; buf.stop(); } catch (e) {}
            try { invalidate buf; } catch (e2) {}
        }
    }

    function _startFade(mode, durMs, fromV, toV, outFromV = 0, onDone = void) {
        _stopFadeTimer();
        fadeMode = mode;
        fadeDuration = (durMs > 0) ? int(durMs) : 1;
        fadeFromVol = int(fromV);
        fadeToVol = int(toV);
        fadeOutFromVol = int(outFromV);
        fadeOnComplete = onDone;
        fadeStartTick = System.getTickCount();
        fadeActive = true;
        fadePaused = false;
        fadeTimer = new Timer(_onFadeTick, "");
        fadeTimer.interval = 16;
        fadeTimer.enabled = true;
    }

    function _onFadeTick() {
        if (!fadeActive || fadePaused) return;
        var elapsed = System.getTickCount() - fadeStartTick;
        var t = (fadeDuration > 0) ? (real(elapsed) / real(fadeDuration)) : 1.0;
        if (t > 1.0) t = 1.0;
        if (t < 0.0) t = 0.0;

        if (fadeMode == "fadein" || fadeMode == "volume") {
            if (bgmBuf !== void && isvalid bgmBuf) {
                bgmCurrentVol = int(Math.round(fadeFromVol + (fadeToVol - fadeFromVol) * t));
                bgmBuf.volume = bgmCurrentVol;
            }
        } else if (fadeMode == "fadeout") {
            if (bgmBuf !== void && isvalid bgmBuf) {
                bgmCurrentVol = int(Math.round(fadeFromVol + (0 - fadeFromVol) * t));
                bgmBuf.volume = bgmCurrentVol;
            }
        } else if (fadeMode == "switch_cross") {
            if (bgmFadeOutBuf !== void && isvalid bgmFadeOutBuf) {
                bgmFadeOutBuf.volume = int(Math.round(fadeOutFromVol * (1.0 - t)));
            }
            if (bgmBuf !== void && isvalid bgmBuf) {
                bgmCurrentVol = int(Math.round(fadeToVol * t));
                bgmBuf.volume = bgmCurrentVol;
            }
        }

        if (t >= 1.0) {
            var m = fadeMode;
            var cb = fadeOnComplete;
            fadeOnComplete = void;
            _stopFadeTimer();
            if (m == "fadeout") {
                _destroyBuf(bgmBuf);
                bgmBuf = void;
                bgmCurrentVol = 0;
                bgmState = "stopped";
                if (waitMgr !== void) waitMgr.notifyAudioComplete("bgm", "fadeout");
            } else if (m == "switch_cross") {
                _destroyBuf(bgmFadeOutBuf);
                bgmFadeOutBuf = void;
            }
            _invokeCb(cb, m);
        }
    }

    // Callback from _SCMManagedSoundBuf when natural playback ends (or stop)
    function _onBufferStopped(buf, channel, slotId) {
        if (channel == "voice") {
            if (!suppressNaturalVoiceCb && buf === voiceBuf) {
                voiceState = "completed";
                voiceCompleteCount++;
                var vcb = voiceOnComplete;
                voiceOnComplete = void;
                _log("INFO", "VOICE completed naturally: " + voiceSrc);
                if (waitMgr !== void) waitMgr.notifyAudioComplete("voice", "completed");
                _invokeCb(vcb, "completed");
            }
        } else if (channel == "bgm") {
            if (buf === bgmBuf && !bgmLoop && bgmState == "playing") {
                bgmState = "stopped";
                if (waitMgr !== void) waitMgr.notifyAudioComplete("bgm", "completed");
            }
        } else if (channel == "se") {
            _reclaimSeSlot(slotId);
        }
    }

    // === BGM API ===
    function playBgm(path, opts = %[]) {
        lastError = "";
        if (typeof path != "String" || path == "") {
            lastError = "Empty BGM path";
            bgmState = "error";
            return false;
        }
        if (!Storages.isExistentStorage(path)) {
            lastError = "BGM storage not found: " + path;
            bgmState = "error";
            _log("ERROR", lastError);
            return false;
        }
        var volPct = (typeof opts.volume != "undefined") ? _clampPct(opts.volume) : 70;
        var loopFlag = (typeof opts.loop != "undefined") ? (opts.loop ? true : false) : true;
        var fadeInMs = (typeof opts.fadeIn != "undefined") ? int(opts.fadeIn) : 0;

        // Avoid duplicate instance if identical BGM is already playing
        if (bgmBuf !== void && isvalid bgmBuf && bgmSrc == path && bgmState == "playing") {
            setBgmVolume(volPct, fadeInMs);
            return true;
        }

        _stopFadeTimer();
        _destroyBuf(bgmFadeOutBuf);
        bgmFadeOutBuf = void;
        _destroyBuf(bgmBuf);

        try {
            bgmBuf = new _SCMManagedSoundBuf(this, "bgm", "primary");
            bgmBuf.open(path);
            bgmState = "loaded";
            bgmSrc = path;
            bgmLoop = loopFlag;
            bgmVolPct = volPct;
            var targetRaw = _pctToRaw(volPct);
            bgmCurrentVol = (fadeInMs > 0) ? 0 : targetRaw;
            bgmBuf.looping = loopFlag;
            bgmBuf.volume = bgmCurrentVol;
            bgmBuf.play();
            bgmState = (bgmBuf.status == "play") ? "playing" : "loaded";
            bgmPlayCount++;

            if (fadeInMs > 0) {
                _startFade("fadein", fadeInMs, 0, targetRaw, 0, void);
            }
            _log("INFO", "BGM play: " + path + " state=" + bgmState + " vol=" + volPct + "% fadeIn=" + fadeInMs + "ms totalMs=" + bgmBuf.totalTime + " freq=" + bgmBuf.frequency);
            return true;
        } catch (e) {
            lastError = "playBgm failed (" + path + "): " + e.message;
            bgmState = "error";
            _log("ERROR", lastError);
            return false;
        }
    }

    function switchBgm(newPath, fadeMs = 600, opts = %[]) {
        lastError = "";
        if (typeof newPath != "String" || !Storages.isExistentStorage(newPath)) {
            lastError = "switchBgm storage not found: " + newPath;
            _log("ERROR", lastError);
            return false;
        }
        var volPct = (typeof opts.volume != "undefined") ? _clampPct(opts.volume) : bgmVolPct;
        var loopFlag = (typeof opts.loop != "undefined") ? (opts.loop ? true : false) : true;
        if (fadeMs <= 0 || bgmBuf === void || !isvalid bgmBuf || bgmState != "playing") {
            return playBgm(newPath, %[ "volume" => volPct, "loop" => loopFlag, "fadeIn" => fadeMs ]);
        }

        _stopFadeTimer();
        _destroyBuf(bgmFadeOutBuf);
        bgmFadeOutBuf = bgmBuf;
        var oldVol = bgmCurrentVol;

        try {
            bgmBuf = new _SCMManagedSoundBuf(this, "bgm", "primary");
            bgmBuf.open(newPath);
            bgmSrc = newPath;
            bgmLoop = loopFlag;
            bgmVolPct = volPct;
            bgmCurrentVol = 0;
            bgmBuf.looping = loopFlag;
            bgmBuf.volume = 0;
            bgmBuf.play();
            bgmState = "playing";
            bgmPlayCount++;
            _startFade("switch_cross", fadeMs, 0, _pctToRaw(volPct), oldVol, void);
            _log("INFO", "BGM cross-switch -> " + newPath + " fadeMs=" + fadeMs + " totalMs=" + bgmBuf.totalTime);
            return true;
        } catch (e) {
            lastError = "switchBgm failed: " + e.message;
            _log("ERROR", lastError);
            return false;
        }
    }

    function stopBgm(fadeOutMs = 0, onComplete = void) {
        if (bgmBuf === void || !isvalid bgmBuf) {
            bgmState = "stopped";
            _stopFadeTimer();
            _invokeCb(onComplete, "stopped");
            return true;
        }
        if (fadeOutMs > 0 && (bgmState == "playing" || bgmState == "paused")) {
            bgmBuf.paused = false;
            bgmState = "playing";
            _startFade("fadeout", fadeOutMs, bgmCurrentVol, 0, 0, onComplete);
            _log("INFO", "BGM fadeOut start: " + fadeOutMs + "ms");
            return true;
        }
        _stopFadeTimer();
        _destroyBuf(bgmFadeOutBuf);
        bgmFadeOutBuf = void;
        _destroyBuf(bgmBuf);
        bgmBuf = void;
        bgmCurrentVol = 0;
        bgmState = "stopped";
        _log("INFO", "BGM stop");
        if (waitMgr !== void) waitMgr.notifyAudioComplete("bgm", "stopped");
        _invokeCb(onComplete, "stopped");
        return true;
    }

    function setBgmVolume(pct, fadeMs = 0) {
        bgmVolPct = _clampPct(pct);
        var raw = _pctToRaw(bgmVolPct);
        if (bgmBuf === void || !isvalid bgmBuf) return false;
        if (fadeMs > 0) {
            _startFade("volume", fadeMs, bgmCurrentVol, raw, 0, void);
        } else {
            bgmCurrentVol = raw;
            bgmBuf.volume = raw;
        }
        _log("INFO", "BGM volume=" + bgmVolPct + "% (raw=" + raw + ")");
        return true;
    }

    function pauseBgm() {
        if (bgmBuf !== void && isvalid bgmBuf && bgmState == "playing") {
            bgmBuf.paused = true;
            bgmState = "paused";
            fadePaused = true;
            _log("INFO", "BGM paused");
            return true;
        }
        return false;
    }

    function resumeBgm() {
        if (bgmBuf !== void && isvalid bgmBuf && bgmState == "paused") {
            bgmBuf.paused = false;
            bgmState = "playing";
            if (fadeActive && fadePaused) {
                fadePaused = false;
                fadeStartTick = System.getTickCount();
            }
            _log("INFO", "BGM resumed");
            return true;
        }
        return false;
    }

    function getBgmInfo() {
        var totalMs = 0;
        var freq = 0;
        var rawStatus = "";
        var rawVol = bgmCurrentVol;
        if (bgmBuf !== void && isvalid bgmBuf) {
            try { totalMs = bgmBuf.totalTime; } catch (e) {}
            try { freq = bgmBuf.frequency; } catch (e2) {}
            try { rawStatus = bgmBuf.status; } catch (e3) {}
            try { rawVol = bgmBuf.volume; } catch (e4) {}
        }
        return %[
            "state" => bgmState,
            "src" => bgmSrc,
            "status" => rawStatus,
            "totalMs" => totalMs,
            "frequency" => freq,
            "volumePct" => bgmVolPct,
            "volumeRaw" => rawVol
        ];
    }

    // === SE API (concurrent pool) ===
    function _reclaimSeSlot(seId) {
        if (typeof sePool[seId] != "undefined") {
            var b = sePool[seId];
            delete sePool[seId];
            for (var i = seOrder.count - 1; i >= 0; i--) {
                if (seOrder[i] == seId) seOrder.erase(i);
            }
            if (b !== void && isvalid b) {
                try { b.wasPlaying = false; invalidate b; } catch (e) {}
            }
        }
    }

    function _reclaimFinishedSe() {
        var snap = [];
        for (var i = 0; i < seOrder.count; i++) snap.add(seOrder[i]);
        for (var j = 0; j < snap.count; j++) {
            var id = snap[j];
            var b = sePool[id];
            if (b === void || !isvalid b || b.status != "play") {
                _reclaimSeSlot(id);
            }
        }
    }

    function playSe(path, opts = %[]) {
        lastError = "";
        if (typeof path != "String" || !Storages.isExistentStorage(path)) {
            lastError = "SE storage not found: " + path;
            _log("ERROR", lastError);
            return "";
        }
        _reclaimFinishedSe();
        // Enforce pool cap (evict oldest if full)
        while (seOrder.count >= maxConcurrentSe) {
            stopSe(seOrder[0]);
        }
        var seId = (typeof opts.id == "String" && opts.id != "") ? opts.id : ("se_" + seNextId++);
        if (typeof sePool[seId] != "undefined") {
            stopSe(seId);
        }
        var volPct = (typeof opts.volume != "undefined") ? _clampPct(opts.volume) : 90;
        var loopFlag = (typeof opts.loop != "undefined") ? (opts.loop ? true : false) : false;

        try {
            var buf = new _SCMManagedSoundBuf(this, "se", seId);
            buf.open(path);
            buf.looping = loopFlag;
            buf.volume = _pctToRaw(volPct);
            buf.play();
            sePool[seId] = buf;
            seOrder.add(seId);
            sePlayCount++;
            _log("INFO", "SE play [" + seId + "]: " + path + " status=" + buf.status + " totalMs=" + buf.totalTime + " active=" + seOrder.count);
            return seId;
        } catch (e) {
            lastError = "playSe failed (" + path + "): " + e.message;
            _log("ERROR", lastError);
            return "";
        }
    }

    function stopSe(seId) {
        if (typeof sePool[seId] == "undefined") return false;
        var b = sePool[seId];
        delete sePool[seId];
        for (var i = seOrder.count - 1; i >= 0; i--) {
            if (seOrder[i] == seId) seOrder.erase(i);
        }
        _destroyBuf(b);
        _log("INFO", "SE stop [" + seId + "]");
        return true;
    }

    function stopAllSe() {
        var snap = [];
        for (var i = 0; i < seOrder.count; i++) snap.add(seOrder[i]);
        for (var j = 0; j < snap.count; j++) stopSe(snap[j]);
        sePool = %[];
        seOrder = [];
    }

    function getActiveSeCount() {
        _reclaimFinishedSe();
        return seOrder.count;
    }

    function getSeInfo(seId) {
        var b = sePool[seId];
        if (b === void || !isvalid b) return void;
        return %[
            "id" => seId,
            "status" => b.status,
            "totalMs" => b.totalTime,
            "frequency" => b.frequency,
            "volumeRaw" => b.volume
        ];
    }

    // === VOICE API ===
    function playVoice(path, opts = %[]) {
        lastError = "";
        if (typeof path != "String" || !Storages.isExistentStorage(path)) {
            lastError = "Voice storage not found: " + path;
            voiceState = "error";
            _log("ERROR", lastError);
            return false;
        }
        var chName = (typeof opts.character == "String") ? opts.character : "";
        var volPct = (typeof opts.volume != "undefined") ? _clampPct(opts.volume) : 100;
        var cb = (typeof opts.onComplete == "Object") ? opts.onComplete : void;

        stopVoice(false);
        try {
            voiceBuf = new _SCMManagedSoundBuf(this, "voice", "main");
            voiceBuf.open(path);
            voiceState = "loaded";
            voiceSrc = path;
            voiceCharacter = chName;
            voiceOnComplete = cb;
            voiceBuf.looping = false;
            voiceBuf.volume = _pctToRaw(volPct);
            suppressNaturalVoiceCb = false;
            voiceBuf.play();
            voiceState = (voiceBuf.status == "play") ? "playing" : "loaded";
            voicePlayCount++;
            lastVoiceSpec = %[ "src" => path, "character" => chName, "volume" => volPct ];
            _log("INFO", "VOICE play [" + chName + "]: " + path + " state=" + voiceState + " totalMs=" + voiceBuf.totalTime + " freq=" + voiceBuf.frequency);
            return true;
        } catch (e) {
            lastError = "playVoice failed (" + path + "): " + e.message;
            voiceState = "error";
            _log("ERROR", lastError);
            return false;
        }
    }

    function replayLastVoice() {
        if (lastVoiceSpec === void) return false;
        return playVoice(lastVoiceSpec.src, %[
            "character" => lastVoiceSpec.character,
            "volume" => lastVoiceSpec.volume
        ]);
    }

    function stopVoice(asSkip = false) {
        if (voiceBuf === void || !isvalid voiceBuf) {
            voiceBuf = void;
            if (asSkip) voiceState = "skipped";
            else if (voiceState == "playing" || voiceState == "paused") voiceState = "stopped";
            return false;
        }
        suppressNaturalVoiceCb = true;
        _destroyBuf(voiceBuf);
        voiceBuf = void;
        suppressNaturalVoiceCb = false;
        var cb = voiceOnComplete;
        voiceOnComplete = void;
        if (asSkip) {
            voiceState = "skipped";
            voiceSkipCount++;
            _log("INFO", "VOICE skipped: " + voiceSrc);
        } else {
            voiceState = "stopped";
            _log("INFO", "VOICE stopped: " + voiceSrc);
        }
        if (waitMgr !== void) waitMgr.notifyAudioComplete("voice", voiceState);
        _invokeCb(cb, voiceState);
        return true;
    }

    function skipVoice() {
        return stopVoice(true);
    }

    function pauseVoice() {
        if (voiceBuf !== void && isvalid voiceBuf && voiceState == "playing") {
            voiceBuf.paused = true;
            voiceState = "paused";
            return true;
        }
        return false;
    }

    function resumeVoice() {
        if (voiceBuf !== void && isvalid voiceBuf && voiceState == "paused") {
            voiceBuf.paused = false;
            voiceState = "playing";
            return true;
        }
        return false;
    }

    function getVoiceInfo() {
        var totalMs = 0;
        var freq = 0;
        var rawStatus = "";
        if (voiceBuf !== void && isvalid voiceBuf) {
            try { totalMs = voiceBuf.totalTime; } catch (e) {}
            try { freq = voiceBuf.frequency; } catch (e2) {}
            try { rawStatus = voiceBuf.status; } catch (e3) {}
        }
        return %[
            "state" => voiceState,
            "src" => voiceSrc,
            "character" => voiceCharacter,
            "status" => rawStatus,
            "totalMs" => totalMs,
            "frequency" => freq
        ];
    }

    function pauseAll() {
        pauseBgm();
        pauseVoice();
    }

    function resumeAll() {
        resumeBgm();
        resumeVoice();
    }

    // === CommandRegistry Integration ===
    function registerCommands(registry) {
        registry.register("audio", handleAudio, %[ "module" => "AudioManager" ]);
        registry.register("sound", handleSound, %[ "module" => "AudioManager" ]);
        registry.register("voice", handleVoice, %[ "module" => "AudioManager" ]);
    }

    function handleAudio(engine, node) {
        var action = (typeof node.action == "String") ? node.action : "play";
        var source = (typeof node.source == "String") ? node.source : "original";
        var fadeIn = (typeof node.fadeIn != "undefined") ? int(node.fadeIn) : 0;
        var fadeOut = (typeof node.fadeOut != "undefined") ? int(node.fadeOut) : ((typeof node.duration != "undefined") ? int(node.duration) : 0);

        if (action == "stop") {
            var waitEnd = (typeof node.waitForEnd != "undefined" && node.waitForEnd);
            if (waitEnd && fadeOut > 0 && waitMgr !== void) {
                var bridge = new global.SenrenCustomMod.WaitStoryBridgeClass(engine, engine.cursor, "bgm_fadeout");
                waitMgr.waitAudio("bgm", bridge);
                stopBgm(fadeOut, void);
                return "wait";
            }
            stopBgm(fadeOut, void);
            return "continue";
        }
        if (action == "pause") { pauseBgm(); return "continue"; }
        if (action == "resume") { resumeBgm(); return "continue"; }
        if (action == "volume" || action == "fade") {
            var v = (typeof node.volume != "undefined") ? int(node.volume) : bgmVolPct;
            var ms = (typeof node.duration != "undefined") ? int(node.duration) : fadeIn;
            setBgmVolume(v, ms);
            return "continue";
        }

        var path = _resolveAudioPath(engine, node.src, source);
        if (path === void) throw new Exception("Invalid audio src: " + node.src);
        var opts = %[
            "volume" => (typeof node.volume != "undefined") ? int(node.volume) : 70,
            "loop" => (typeof node.loop != "undefined") ? (node.loop ? true : false) : true,
            "fadeIn" => fadeIn
        ];
        if (bgmState == "playing" && bgmSrc != "" && bgmSrc != path && fadeIn > 0) {
            if (!switchBgm(path, fadeIn, opts)) throw new Exception(lastError);
        } else {
            if (!playBgm(path, opts)) throw new Exception(lastError);
        }
        return "continue";
    }

    function handleSound(engine, node) {
        var action = (typeof node.action == "String") ? node.action : "play";
        if (action == "stopAll") { stopAllSe(); return "continue"; }
        if (action == "stop") {
            if (typeof node.id == "String") stopSe(node.id);
            return "continue";
        }
        var source = (typeof node.source == "String") ? node.source : "original";
        var path = _resolveAudioPath(engine, node.src, source);
        if (path === void) throw new Exception("Invalid sound src: " + node.src);
        var id = playSe(path, %[
            "id" => (typeof node.id == "String") ? node.id : "",
            "volume" => (typeof node.volume != "undefined") ? int(node.volume) : 90,
            "loop" => (typeof node.loop != "undefined") ? (node.loop ? true : false) : false
        ]);
        if (id == "") throw new Exception(lastError);
        return "continue";
    }

    function handleVoice(engine, node) {
        var action = (typeof node.action == "String") ? node.action : "play";
        if (action == "stop") { stopVoice(false); return "continue"; }
        if (action == "skip") { skipVoice(); return "continue"; }
        var source = (typeof node.source == "String") ? node.source : "original";
        var path = _resolveAudioPath(engine, node.src, source);
        if (path === void) throw new Exception("Invalid voice src: " + node.src);
        var waitEnd = (typeof node.waitForEnd != "undefined" && node.waitForEnd);
        var opts = %[
            "character" => (typeof node.character == "String") ? node.character : "",
            "volume" => (typeof node.volume != "undefined") ? int(node.volume) : 100
        ];
        if (!playVoice(path, opts)) throw new Exception(lastError);
        if (waitEnd && waitMgr !== void) {
            var bridge = new global.SenrenCustomMod.WaitStoryBridgeClass(engine, engine.cursor, "voice_end");
            waitMgr.waitAudio("voice", bridge);
            return "wait";
        }
        return "continue";
    }

    function getStats() {
        return %[
            "bgmState" => bgmState,
            "bgmSrc" => bgmSrc,
            "bgmPlayCount" => bgmPlayCount,
            "activeSeCount" => getActiveSeCount(),
            "sePlayCount" => sePlayCount,
            "voiceState" => voiceState,
            "voicePlayCount" => voicePlayCount,
            "voiceCompleteCount" => voiceCompleteCount,
            "voiceSkipCount" => voiceSkipCount,
            "fadeActive" => fadeActive
        ];
    }

    function stopAll() {
        stopVoice(false);
        stopAllSe();
        stopBgm(0, void);
    }

    function dispose() {
        stopAll();
        restoreOriginalGameBgm();
        _log("INFO", "AudioManager disposed cleanly.");
    }
}

if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
    global.SenrenCustomMod = %[];
}
global.SenrenCustomMod.AudioManagerClass = _SCMAudioManager;
if (typeof global.SenrenCustomMod.logInfo == "Object") {
    global.SenrenCustomMod.logInfo("engine/AudioManager.tjs loaded.");
}
'''

TEST_AUDIO_TJS = r'''// Stage B Live Test Suite for AudioManager.tjs (using verified original_asset_catalog.json entries)
var _amLog = [];
var _amPass = 0;
var _amFail = 0;
var _amDone = false;
var _amTimer = void;
var _amTicks = 0;
var _amRoot = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";

function _o(s) { _amLog.add(s); }
function _a(name, cond, detail = "") {
    if (cond) { _amPass++; _o("[PASS] " + name + (detail != "" ? (" | " + detail) : "")); }
    else { _amFail++; _o("[FAIL] " + name + (detail != "" ? (" | " + detail) : "")); }
}

class _AMLogger {
    var root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
    var WaitStoryBridgeClass = void;
    var WaitManagerClass = void;
    var AudioManagerClass = void;
    function _AMLogger() {}
    function log(lv, msg) { _o("  [" + lv + "] " + msg); }
    function logInfo(msg) { log("INFO", msg); }
    function logWarn(msg) { log("WARN", msg); }
    function logError(msg) { log("ERROR", msg); }
}

class _VCb {
    var count = 0;
    var last = "";
    function _VCb() {}
    function onDone(r = void) { count++; last = "" + r; }
}

function _runAll() {
    if (_amDone) return;
    _amDone = true;
    _o("=== AUDIOMANAGER LIVE TEST SUITE ===");

    var ns = new _AMLogger();
    global.SenrenCustomMod = ns;
    Scripts.execStorage(_amRoot + "bootstrap/loader.tjs");
    Scripts.execStorage(_amRoot + "engine/WaitManager.tjs");
    Scripts.execStorage(_amRoot + "engine/AudioManager.tjs");

    var origKagVol = kag.bgm.volume;
    var wm = new ns.WaitManagerClass(ns);
    var am = new ns.AudioManagerClass(ns, wm);
    am.muteOriginalGameBgm();
    _a("T0.muteOrigBgm", kag.bgm.volume == 0, "saved=" + am.savedOrigBgmVol);

    // 1. BGM play (volume 0 so automated test is silent)
    var ok1 = am.playBgm("BGM01.opus", %[ "volume" => 60, "loop" => true ]);
    // immediately lower actual buffer vol? Check logical vol then test setBgmVolume
    var bi1 = am.getBgmInfo();
    _a("T1.bgmPlay", ok1 && bi1.state == "playing" && bi1.totalMs > 0 && bi1.frequency == 48000,
       "src=" + bi1.src + " totalMs=" + bi1.totalMs + " freq=" + bi1.frequency + " vol=" + bi1.volumeRaw);

    // 2. BGM volume adjustment
    am.setBgmVolume(35, 0);
    var biV = am.getBgmInfo();
    _a("T2.bgmVolumeAdjust", biV.volumePct == 35 && biV.volumeRaw == 35000, "pct=" + biV.volumePct + " raw=" + biV.volumeRaw);

    // 3. BGM pause & resume
    var pOk = am.pauseBgm();
    var stP = am.bgmState;
    var rOk = am.resumeBgm();
    _a("T3.bgmPauseResume", pOk && stP == "paused" && rOk && am.bgmState == "playing", "pausedState=" + stP + " resumed=" + am.bgmState);

    // 4. BGM switch (smooth cross-switch)
    var swOk = am.switchBgm("BGM04.opus", 120, %[ "volume" => 50, "loop" => true ]);
    var bi2 = am.getBgmInfo();
    _a("T4.bgmSwitch", swOk && bi2.src == "BGM04.opus" && bi2.totalMs > 0 && am.fadeActive,
       "src=" + bi2.src + " totalMs=" + bi2.totalMs + " fadeActive=" + am.fadeActive);
    am.stopBgm(0, void);

    // 5. Concurrent SEs (3 verified original SEs) + targeted stop
    var s1 = am.playSe("sound/▽ドア開ける／玄関（引き戸）.ogg", %[ "id" => "door", "volume" => 0 ]);
    var s2 = am.playSe("sound/★刀／抜く.ogg", %[ "id" => "blade", "volume" => 0 ]);
    var s3 = am.playSe("sound/≪エフェクト10.ogg", %[ "id" => "fx", "volume" => 0 ]);
    var cnt3 = am.getActiveSeCount();
    var stStop = am.stopSe("blade");
    var cnt2 = am.getActiveSeCount();
    _a("T5.multiSeConcurrent", s1 == "door" && s2 == "blade" && s3 == "fx" && cnt3 == 3 && stStop && cnt2 == 2,
       "beforeStop=" + cnt3 + " afterStop=" + cnt2);
    am.stopAllSe();

    // 6. Yoshino voice play + completion/skip callback
    var vcb1 = new _VCb();
    var v1Ok = am.playVoice("yos001_001.ogg", %[ "character" => "yoshino", "volume" => 0, "onComplete" => vcb1 ]);
    var vi1 = am.getVoiceInfo();
    _a("T6.yoshinoVoicePlay", v1Ok && vi1.state == "playing" && vi1.totalMs == 3042,
       "totalMs=" + vi1.totalMs + " freq=" + vi1.frequency);

    // 7. Voice skip (fires callback with "skipped")
    var skOk = am.skipVoice();
    _a("T7.voiceSkip", skOk && am.voiceState == "skipped" && vcb1.count == 1 && vcb1.last == "skipped",
       "state=" + am.voiceState + " cb=" + vcb1.last);

    // 8. Murasame voice play + replayLastVoice
    var v2Ok = am.playVoice("mur001_001.ogg", %[ "character" => "murasame", "volume" => 0 ]);
    var vi2 = am.getVoiceInfo();
    var rpOk = am.replayLastVoice();
    _a("T8.murasameVoiceAndReplay", v2Ok && vi2.totalMs == 3872 && rpOk && am.voiceSrc == "mur001_001.ogg",
       "totalMs=" + vi2.totalMs + " replay=" + rpOk);

    // 9. Dispose & restore original kag.bgm.volume
    am.dispose();
    wm.dispose();
    _a("T9.disposeAndRestore",
       am.bgmBuf === void && am.voiceBuf === void && am.getActiveSeCount() == 0 && kag.bgm.volume == origKagVol,
       "kagBgmVol=" + kag.bgm.volume + " orig=" + origKagVol);

    _o("=== SUMMARY: PASS=" + _amPass + " FAIL=" + _amFail + " ===");
    try { _amLog.save(_amRoot + "diagnostics/audio_manager_test.log"); } catch (e) {}
    try { global.kag.closeByScript(%[ask: false]); } catch (e) {}
}

function _tick() {
    _amTicks++;
    if (_amDone) { if (_amTimer !== void) _amTimer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _amTicks >= 8) {
        try { _runAll(); } catch (e) {
            _o("UNCAUGHT ERR=" + e.message);
            try { _amLog.save(_amRoot + "diagnostics/audio_manager_test.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_amTimer !== void) _amTimer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) {}
try { _amTimer = new Timer(_tick, ""); _amTimer.interval = 400; _amTimer.enabled = true; } catch (e) {}
'''

(ROOT / "engine/AudioManager.tjs").write_bytes(b"\xff\xfe" + AUDIO_MGR_TJS.replace("\r\n", "\n").encode("utf-16le"))
(ROOT / "diagnostics/test_audio_manager.tjs").write_bytes(b"\xff\xfe" + TEST_AUDIO_TJS.replace("\r\n", "\n").encode("utf-16le"))
print("Wrote AudioManager.tjs and test_audio_manager.tjs (UTF-16LE BOM)")
