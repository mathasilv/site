/* ==========================================================================
   assets/radio.js — Winamp Chromecore Synthwave Radio + LCD Spectrum Analyzer
   Uses Web Audio AnalyserNode for real-time FFT spectrum & oscilloscope on
   Nightride.FM, with graceful non-CORS fallback so playback never breaks.
   ========================================================================== */
(function () {
  "use strict";

  function initRadio() {
    var audio = document.getElementById("rp-audio");
    var playBtn = document.getElementById("rp-play");
    var pauseBtn = document.getElementById("rp-pause");
    var stopBtn = document.getElementById("rp-stop");
    var vol = document.getElementById("rp-vol");
    var volPct = document.getElementById("rp-vol-pct");
    var statusEl = document.getElementById("rp-status");
    var live = document.getElementById("live-indicator");
    var clockEl = document.getElementById("rp-time");
    var canvas = document.getElementById("rp-spectrum");
    var well = document.getElementById("rp-spectrum-well");
    var modeTag = document.getElementById("rp-mode-tag");
    var fftChip = document.getElementById("rp-fft-chip");

    if (!audio || !playBtn || !canvas) return;

    var ctx = canvas.getContext("2d");
    var STREAM_URL = "https://stream.nightride.fm/nightride.mp3";

    var audioCtx = null;
    var analyser = null;
    var sourceNode = null;
    var freqData = null;
    var timeData = null;

    var isPlaying = false;
    var corsFailed = false;
    var realFftActive = false;
    var mode = "spec"; // "spec" | "wave"
    var elapsedSec = 0;
    var timerHandle = null;

    var BANDS = 16;
    var peaks = new Array(BANDS).fill(0);
    var levels = new Array(BANDS).fill(0);
    var simPhase = 0;

    function pad2(n) {
      return String(Math.floor(n)).padStart(2, "0");
    }

    function updateClock() {
      if (!clockEl) return;
      var m = Math.floor(elapsedSec / 60);
      var s = elapsedSec % 60;
      clockEl.textContent = pad2(m) + ":" + pad2(s);
    }

    function startTimer() {
      stopTimer();
      timerHandle = setInterval(function () {
        elapsedSec += 1;
        updateClock();
      }, 1000);
    }

    function stopTimer() {
      if (timerHandle) {
        clearInterval(timerHandle);
        timerHandle = null;
      }
    }

    function setStatus(s) {
      if (statusEl) statusEl.textContent = "STATUS: " + s;
    }

    function setLive(on) {
      isPlaying = on;
      if (live) {
        live.classList.toggle("live-on", on);
        live.classList.toggle("live-off", !on);
      }
      playBtn.classList.toggle("is-pressed", on);
      if (pauseBtn) pauseBtn.classList.remove("is-pressed");
    }

    function setVolume(v) {
      var clamped = Math.max(0, Math.min(1, Number(v)));
      audio.volume = clamped;
      if (volPct) volPct.textContent = Math.round(clamped * 100) + "%";
    }

    function ensureWebAudio() {
      if (corsFailed || audioCtx) return;
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      try {
        audioCtx = new AC();
        analyser = audioCtx.createAnalyser();
        analyser.fftSize = 256;
        analyser.smoothingTimeConstant = 0.76;
        sourceNode = audioCtx.createMediaElementSource(audio);
        sourceNode.connect(analyser);
        analyser.connect(audioCtx.destination);
        freqData = new Uint8Array(analyser.frequencyBinCount);
        timeData = new Uint8Array(analyser.fftSize);
        realFftActive = true;
        if (fftChip) {
          fftChip.textContent = "FFT";
          fftChip.classList.add("lcd-chip--active");
        }
      } catch (e) {
        realFftActive = false;
      }
    }

    function fallbackWithoutCors() {
      if (corsFailed) return;
      corsFailed = true;
      realFftActive = false;
      if (fftChip) {
        fftChip.textContent = "EQ";
        fftChip.classList.remove("lcd-chip--active");
      }
      audio.pause();
      audio.removeAttribute("crossorigin");
      audio.src = STREAM_URL;
      audio.load();
      setStatus("RECONNECTING...");
      audio.play().catch(function () {
        setStatus("CLICK PLAY AGAIN");
        setLive(false);
      });
    }

    // Resize canvas crisply for HiDPI
    function syncCanvasSize() {
      var rect = canvas.getBoundingClientRect();
      var dpr = Math.min(window.devicePixelRatio || 1, 2);
      var w = Math.max(180, Math.floor(rect.width * dpr));
      var h = Math.max(54, Math.floor(rect.height * dpr));
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
      }
    }

    function computeBands() {
      var hasSignal = false;
      if (isPlaying && realFftActive && analyser && freqData) {
        analyser.getByteFrequencyData(freqData);
        // Log-ish spread across lower/mid musical bins (bins 1..84)
        var maxBin = Math.min(freqData.length - 1, 84);
        for (var i = 0; i < BANDS; i++) {
          var start = Math.floor(1 + Math.pow(i / BANDS, 1.35) * maxBin);
          var end = Math.max(start + 1, Math.floor(1 + Math.pow((i + 1) / BANDS, 1.35) * maxBin));
          var sum = 0;
          var count = 0;
          for (var b = start; b < end && b < freqData.length; b++) {
            sum += freqData[b];
            count++;
          }
          var v = count ? sum / (count * 255) : 0;
          if (v > 0.01) hasSignal = true;
          levels[i] = levels[i] * 0.35 + v * 0.65;
        }
      }

      // If playing without CORS FFT (or muted zero-FFT stream), animate smooth synthwave EQ
      if (isPlaying && !hasSignal) {
        simPhase += 0.085;
        for (var k = 0; k < BANDS; k++) {
          var bassWeight = 1 - (k / BANDS) * 0.45;
          var wave =
            0.42 +
            0.28 * Math.sin(simPhase * 1.4 + k * 0.55) +
            0.18 * Math.cos(simPhase * 2.3 - k * 0.9) +
            0.12 * Math.sin(simPhase * 3.7 + k * 1.4);
          var target = Math.max(0.08, Math.min(0.95, wave * bassWeight));
          levels[k] = levels[k] * 0.55 + target * 0.45;
        }
      } else if (!isPlaying) {
        // Gentle idle standby shimmer
        simPhase += 0.03;
        for (var j = 0; j < BANDS; j++) {
          var idle = 0.06 + 0.04 * Math.sin(simPhase + j * 0.45);
          levels[j] = levels[j] * 0.85 + idle * 0.15;
        }
      }

      for (var p = 0; p < BANDS; p++) {
        if (levels[p] >= peaks[p]) {
          peaks[p] = levels[p];
        } else {
          peaks[p] = Math.max(0, peaks[p] - 0.014);
        }
      }
    }

    function drawBackground(w, h) {
      ctx.clearRect(0, 0, w, h);
      // Subtle LCD dot-grid lines
      ctx.strokeStyle = "rgba(78, 175, 255, 0.09)";
      ctx.lineWidth = 1;
      for (var y = 6; y < h; y += 8) {
        ctx.beginPath();
        ctx.moveTo(0, y + 0.5);
        ctx.lineTo(w, y + 0.5);
        ctx.stroke();
      }
    }

    function drawSpectrum(w, h) {
      var padX = 8;
      var padY = 6;
      var usableW = w - padX * 2;
      var usableH = h - padY * 2;
      var gap = Math.max(2, Math.floor(usableW * 0.015));
      var barW = (usableW - gap * (BANDS - 1)) / BANDS;
      var segCount = 12;
      var segGap = 2;
      var segH = (usableH - segGap * (segCount - 1)) / segCount;

      for (var i = 0; i < BANDS; i++) {
        var x = padX + i * (barW + gap);
        var activeSegs = Math.round(levels[i] * segCount);
        var peakSeg = Math.min(segCount - 1, Math.floor(peaks[i] * segCount));

        for (var s = 0; s < segCount; s++) {
          var y = h - padY - (s + 1) * segH - s * segGap;
          if (s < activeSegs) {
            // Gradient from deep electric blue at base to ice cyan / white at peaks
            var ratio = s / (segCount - 1);
            if (ratio > 0.8) {
              ctx.fillStyle = "#e3fcff";
            } else if (ratio > 0.5) {
              ctx.fillStyle = "#5eeeff";
            } else if (ratio > 0.25) {
              ctx.fillStyle = "#18b8f0";
            } else {
              ctx.fillStyle = "#0b6dc4";
            }
            ctx.fillRect(x, y, barW, segH);
          } else {
            ctx.fillStyle = "rgba(40, 102, 168, 0.16)";
            ctx.fillRect(x, y, barW, segH);
          }
        }

        // Floating peak-hold cap
        if (peaks[i] > 0.08) {
          var py = h - padY - (peakSeg + 1) * segH - peakSeg * segGap;
          ctx.fillStyle = "#ffffff";
          ctx.fillRect(x, py, barW, Math.max(2, segH * 0.75));
        }
      }
    }

    function drawWave(w, h) {
      var mid = h / 2;
      ctx.lineWidth = 2;
      ctx.strokeStyle = "#6ef2ff";
      ctx.shadowColor = "rgba(110, 242, 255, 0.85)";
      ctx.shadowBlur = 6;
      ctx.beginPath();

      var drewReal = false;
      if (isPlaying && realFftActive && analyser && timeData) {
        analyser.getByteTimeDomainData(timeData);
        var variance = 0;
        for (var k = 0; k < timeData.length; k += 8) {
          variance += Math.abs(timeData[k] - 128);
        }
        if (variance > 8) {
          drewReal = true;
          var slice = w / timeData.length;
          for (var i = 0; i < timeData.length; i++) {
            var v = (timeData[i] - 128) / 128;
            var x = i * slice;
            var y = mid + v * (h * 0.42);
            if (i === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
          }
        }
      }

      if (!drewReal) {
        var amp = isPlaying ? h * 0.3 : h * 0.06;
        for (var px = 0; px <= w; px += 3) {
          var norm = px / w;
          var yPos =
            mid +
            Math.sin(norm * Math.PI * 6 + simPhase * 2.2) * amp * 0.65 +
            Math.sin(norm * Math.PI * 13 - simPhase * 3.1) * amp * 0.35;
          if (px === 0) ctx.moveTo(px, yPos);
          else ctx.lineTo(px, yPos);
        }
      }

      ctx.stroke();
      ctx.shadowBlur = 0;
    }

    function renderLoop() {
      syncCanvasSize();
      computeBands();
      drawBackground(canvas.width, canvas.height);
      if (mode === "spec") drawSpectrum(canvas.width, canvas.height);
      else drawWave(canvas.width, canvas.height);
      requestAnimationFrame(renderLoop);
    }

    if (well) {
      well.addEventListener("click", function () {
        mode = mode === "spec" ? "wave" : "spec";
        if (modeTag) modeTag.textContent = mode === "spec" ? "SPEC" : "WAVE";
      });
    }

    if (vol) {
      setVolume(vol.value);
      vol.addEventListener("input", function () {
        setVolume(vol.value);
      });
    }

    playBtn.addEventListener("click", async function () {
      try {
        ensureWebAudio();
        if (audioCtx && audioCtx.state === "suspended") {
          await audioCtx.resume();
        }
        setStatus("CONNECTING...");
        await audio.play();
      } catch (e) {
        if (!corsFailed) {
          fallbackWithoutCors();
        } else {
          setStatus("CLICK PLAY AGAIN");
          setLive(false);
        }
      }
    });

    if (pauseBtn) {
      pauseBtn.addEventListener("click", function () {
        audio.pause();
        pauseBtn.classList.add("is-pressed");
      });
    }

    if (stopBtn) {
      stopBtn.addEventListener("click", function () {
        audio.pause();
        audio.load();
        elapsedSec = 0;
        stopTimer();
        updateClock();
        setStatus("STOPPED");
        setLive(false);
      });
    }

    audio.addEventListener("playing", function () {
      setStatus("ON AIR");
      setLive(true);
      startTimer();
    });

    audio.addEventListener("pause", function () {
      stopTimer();
      setStatus("PAUSED");
      setLive(false);
    });

    audio.addEventListener("waiting", function () {
      setStatus("BUFFERING...");
    });

    audio.addEventListener("error", function () {
      if (!corsFailed && audio.hasAttribute("crossorigin")) {
        fallbackWithoutCors();
      } else {
        stopTimer();
        setStatus("STREAM OFFLINE");
        setLive(false);
      }
    });

    setLive(false);
    updateClock();
    requestAnimationFrame(renderLoop);
  }

  if (document.readyState !== "loading") initRadio();
  else document.addEventListener("DOMContentLoaded", initRadio);
})();
