// Praja Connect Voice Engine — 3-way (English / Telugu / Tenglish)
// Strict single-channel audio arbiter so multiple AI voices NEVER overlap!
window.VoiceEngine = {
  mediaRecorder: null,
  audioChunks: [],
  audioStream: null,
  recognition: null,
  analyser: null,
  audioCtx: null,
  animId: null,
  timerId: null,
  seconds: 0,
  isRecording: false,
  targetCallback: null,
  activeSmallBtn: null,
  activeTargetEl: null,
  liveTranscript: "",
  finalTranscript: "",
  interimTranscript: "",
  currentAudio: null,
  lastAudioUrl: null,
  recOverrideLang: null,
  speakSeq: 0,
  ttsAbortController: null,
  profileRecordings: { "en-IN": null, "te-IN": null },

  getLang() {
    return document.getElementById("voiceLangSelect")?.value || "te-IN";
  },

  getSpeechRecLang(lang) {
    if (lang === "tenglish") return "en-IN";
    return lang && lang.startsWith("te") ? "te-IN" : "en-IN";
  },

  async ensureVoicesLoaded() {
    if (!("speechSynthesis" in window)) return [];
    const existing = window.speechSynthesis.getVoices();
    if (existing.length) return existing;
    return new Promise((resolve) => {
      const done = () => resolve(window.speechSynthesis.getVoices());
      window.speechSynthesis.addEventListener("voiceschanged", done, { once: true });
      setTimeout(done, 1200);
    });
  },

  pauseAllPageAudio(exceptEl = null) {
    document.querySelectorAll("audio").forEach((el) => {
      if (el !== exceptEl && !el.paused) {
        try {
          el.pause();
        } catch (_) {}
      }
    });
  },

  async toggleRecord({ onTranscript, buttonEl, targetInputEl, langOverride, statusEl } = {}) {
    if (this.isRecording) {
      this.stopRecord();
      return;
    }
    // Always silence any active AI voice before opening the microphone!
    this.stopSpeaking();

    this.targetCallback = onTranscript || null;
    this.activeSmallBtn = buttonEl || null;
    this.activeTargetEl = targetInputEl || null;
    this.recOverrideLang = langOverride || null;
    this.activeStatusEl = statusEl || null;
    this.liveTranscript = "";
    this.finalTranscript = "";
    this.interimTranscript = "";
    this.audioChunks = [];

    const mainBtn = document.getElementById("mainMicBtn");
    const status = this.activeStatusEl || document.getElementById("voiceStatusLabel");
    const timer = document.getElementById("voiceTimer");
    const recLang = this.recOverrideLang || this.getLang();

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      window.showToast("Microphone API not supported in this browser.");
      return;
    }

    try {
      this.audioStream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true },
      });
      this.isRecording = true;
      mainBtn?.classList.add("recording");
      if (this.activeSmallBtn) {
        if (!this.activeSmallBtn.dataset.origLabel) {
          this.activeSmallBtn.dataset.origLabel = this.activeSmallBtn.textContent;
        }
        this.activeSmallBtn.classList.add("recording");
        this.activeSmallBtn.textContent = "⏹ Stop";
      }
      const langName = recLang === "te-IN" ? "Telugu" : recLang === "tenglish" ? "Tenglish" : "English";
      if (status) status.textContent = `Listening (${langName})… speak clearly, then tap Stop.`;
      timer?.classList.remove("hidden");
      this.seconds = 0;
      if (timer) timer.textContent = "00:00";
      this.timerId = setInterval(() => {
        this.seconds += 1;
        const m = String(Math.floor(this.seconds / 60)).padStart(2, "0");
        const s = String(this.seconds % 60).padStart(2, "0");
        if (timer) timer.textContent = `${m}:${s}`;
      }, 1000);

      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? "audio/webm;codecs=opus"
        : MediaRecorder.isTypeSupported("audio/webm")
        ? "audio/webm"
        : "";
      this.mediaRecorder = mimeType
        ? new MediaRecorder(this.audioStream, { mimeType })
        : new MediaRecorder(this.audioStream);
      this.mediaRecorder.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) this.audioChunks.push(ev.data);
      };
      this.mediaRecorder.onstop = () => this.finishRecording(recLang);
      this.mediaRecorder.start(250);

      this.startWaveform(this.audioStream);
      this.startBrowserSpeech(recLang);
    } catch (err) {
      this.isRecording = false;
      window.showToast(`Mic error: ${err.message}. Allow microphone permission or type directly.`);
      if (status) status.textContent = "Mic blocked — allow permission in browser settings.";
    }
  },

  startBrowserSpeech(recLang) {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return;
    try {
      this.recognition = new SR();
      this.recognition.lang = this.getSpeechRecLang(recLang);
      this.recognition.continuous = true;
      this.recognition.interimResults = true;
      this.recognition.maxAlternatives = 1;
      this.recognition.onresult = (event) => {
        let finals = "";
        let interims = "";
        for (let i = 0; i < event.results.length; i++) {
          const chunk = event.results[i][0].transcript;
          if (event.results[i].isFinal) finals += chunk + " ";
          else interims += chunk + " ";
        }
        this.finalTranscript = finals.trim();
        this.interimTranscript = interims.trim();
        const combined = `${this.finalTranscript} ${this.interimTranscript}`.trim();
        this.liveTranscript = combined;
        if (this.activeTargetEl) {
          this.activeTargetEl.value = combined;
        } else {
          const g = document.getElementById("globalVoiceText");
          if (g) g.value = combined;
        }
      };
      this.recognition.onerror = () => {};
      this.recognition.start();
    } catch (_) {}
  },

  startWaveform(stream) {
    const canvas = document.getElementById("waveCanvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    this.audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    const src = this.audioCtx.createMediaStreamSource(stream);
    this.analyser = this.audioCtx.createAnalyser();
    this.analyser.fftSize = 64;
    src.connect(this.analyser);
    const data = new Uint8Array(this.analyser.frequencyBinCount);

    const draw = () => {
      this.animId = requestAnimationFrame(draw);
      this.analyser.getByteFrequencyData(data);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const barW = Math.max(3, canvas.width / data.length - 2);
      for (let i = 0; i < data.length; i++) {
        const h = Math.max(3, (data[i] / 255) * canvas.height);
        ctx.fillStyle = "#22D3EE";
        ctx.fillRect(i * (barW + 2), (canvas.height - h) / 2, barW, h);
      }
    };
    draw();
  },

  stopRecord() {
    if (!this.isRecording) return;
    this.isRecording = false;
    clearInterval(this.timerId);
    cancelAnimationFrame(this.animId);
    document.getElementById("mainMicBtn")?.classList.remove("recording");
    if (this.activeSmallBtn) {
      this.activeSmallBtn.classList.remove("recording");
      this.activeSmallBtn.textContent = this.activeSmallBtn.dataset.origLabel || "Record Voice";
    }
    document.getElementById("voiceTimer")?.classList.add("hidden");
    const status = this.activeStatusEl || document.getElementById("voiceStatusLabel");
    if (status) status.textContent = "Converting voice to text…";

    if (this.recognition) {
      const recRef = this.recognition;
      this.recognition = null;
      try {
        recRef.stop();
      } catch (_) {}
    }

    setTimeout(() => {
      if (this.mediaRecorder && this.mediaRecorder.state !== "inactive") {
        this.mediaRecorder.stop();
      }
      if (this.audioStream) {
        this.audioStream.getTracks().forEach((t) => t.stop());
        this.audioStream = null;
      }
      if (this.audioCtx) {
        try { this.audioCtx.close(); } catch (_) {}
        this.audioCtx = null;
      }
    }, 350);
  },

  async finishRecording(recLang) {
    const status = this.activeStatusEl || document.getElementById("voiceStatusLabel");
    const player = document.getElementById("recordedAudioPlayer");
    let transcript = `${this.finalTranscript} ${this.interimTranscript}`.trim() || this.liveTranscript.trim();
    let audioUrl = null;
    let sttErrorMsg = "";

    if (this.audioChunks.length) {
      const blob = new Blob(this.audioChunks, { type: "audio/webm" });
      audioUrl = URL.createObjectURL(blob);
      this.lastAudioUrl = audioUrl;
      if (player) {
        player.src = audioUrl;
        player.classList.remove("hidden");
      }

      try {
        const fd = new FormData();
        fd.append("audio", blob, "recording.webm");
        fd.append("language", recLang);
        const res = await window.API.postForm("/api/voice/transcribe", fd);
        if (res.ok && res.transcript) {
          transcript = res.transcript;
          window.AgentTrace.addBatch("Voice", [
            { step: `Sarvam STT (${res.engine})`, detail: transcript, status: "done" },
          ]);
        } else if (res.engine === "sarvam_error") {
          sttErrorMsg = res.message || "";
          window.AgentTrace.addBatch("Voice", [
            { step: "Sarvam STT Error", detail: sttErrorMsg, status: "warn" },
          ]);
        } else if (transcript) {
          window.AgentTrace.addBatch("Voice", [
            { step: "Browser Speech STT", detail: transcript, status: "done" },
          ]);
        }
      } catch (err) {
        sttErrorMsg = err.message;
      }
    }

    const cb = this.targetCallback;
    const targetEl = this.activeTargetEl;
    this.targetCallback = null;
    this.activeSmallBtn = null;
    this.activeTargetEl = null;
    this.recOverrideLang = null;
    this.activeStatusEl = null;

    if (transcript) {
      if (status) status.textContent = `Heard: "${transcript.slice(0, 72)}"`;
      if (targetEl) targetEl.value = transcript;
      else {
        const g = document.getElementById("globalVoiceText");
        if (g) g.value = transcript;
      }
      if (cb) cb(transcript, audioUrl);
      else window.handleGlobalVoiceAsk(transcript);
    } else {
      const hint = sttErrorMsg
        ? `Voice recorded, STT error: ${sttErrorMsg}`
        : "Audio saved! Browser didn't transcribe — check Sarvam API key in AI Keys, or type in the box.";
      if (status) status.textContent = hint;
      window.showToast(hint);
      if (cb) cb("", audioUrl);
    }
  },

  async synthesize(text, langOverride, signal) {
    if (!text) return { ok: false };
    const lang = langOverride || this.getLang();
    try {
      const resp = await fetch("/api/voice/speak", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, language: lang }),
        signal,
      });
      if (!resp.ok) return { ok: false, audioUrl: null, engine: "browser_tts", lang };
      const res = await resp.json();
      if (res.ok && res.audio_base64) {
        const url = `data:${res.mime || "audio/wav"};base64,${res.audio_base64}`;
        window.AgentTrace.addBatch("Voice", [
          { step: `Sarvam TTS (${res.engine})`, detail: text.slice(0, 90), status: "done" },
        ]);
        return { ok: true, audioUrl: url, engine: res.engine, lang };
      }
      if (res.message) {
        window.AgentTrace.addBatch("Voice", [
          { step: "TTS Fallback", detail: res.message, status: "warn" },
        ]);
      }
    } catch (err) {
      if (err?.name === "AbortError") {
        return { ok: false, aborted: true };
      }
    }
    return { ok: false, audioUrl: null, engine: "browser_tts", lang };
  },

  async speak(text, langOverride, audioElTarget) {
    if (!text) return;
    // Cancel ALL previous in-flight fetches, HTML audio elements, and speechSynthesis
    this.stopSpeaking();
    const mySeq = ++this.speakSeq;
    const abortCtrl = new AbortController();
    this.ttsAbortController = abortCtrl;

    const stopBtn = document.getElementById("stopSpeakBtn");
    const lang = langOverride || this.getLang();
    const wantsTelugu = lang.startsWith("te") && /[\u0C00-\u0C7F]/.test(text);

    // 1) Try Sarvam AI Bulbul TTS
    const synth = await this.synthesize(text, lang, abortCtrl.signal);
    // Drop stale audio if another agent/button triggered speak() while fetching!
    if (mySeq !== this.speakSeq || synth.aborted) return synth;

    if (synth.ok && synth.audioUrl) {
      this.pauseAllPageAudio(audioElTarget || null);
      if (audioElTarget) {
        audioElTarget.src = synth.audioUrl;
        audioElTarget.classList.remove("hidden");
      }
      const audio = audioElTarget || new Audio(synth.audioUrl);
      audio.dataset.aiVoice = "1";
      this.currentAudio = audio;
      stopBtn?.classList.remove("hidden");
      audio.onended = () => {
        if (this.currentAudio === audio) {
          this.currentAudio = null;
          stopBtn?.classList.add("hidden");
        }
      };
      audio.onpause = () => {
        if (this.currentAudio === audio && audio.paused && !audio.ended) {
          stopBtn?.classList.add("hidden");
        }
      };
      try {
        await audio.play();
      } catch (_) {}
      return synth;
    }

    // 2) Browser SpeechSynthesis fallback
    if ("speechSynthesis" in window) {
      const voices = await this.ensureVoicesLoaded();
      if (mySeq !== this.speakSeq) return synth;

      const targetCode = wantsTelugu ? "te" : "en";
      const match =
        voices.find((v) => v.lang.toLowerCase().startsWith(targetCode + "-in")) ||
        voices.find((v) => v.lang.toLowerCase().startsWith(targetCode)) ||
        (wantsTelugu ? null : voices.find((v) => v.lang.toLowerCase().includes("in")));

      if (wantsTelugu && !match) {
        window.showToast(
          "No Telugu voice pack found in this browser — check Sarvam API key in AI Keys for neural Telugu voice!"
        );
      }

      this.pauseAllPageAudio();
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = wantsTelugu ? "te-IN" : "en-IN";
      utter.rate = 0.96;
      if (match) utter.voice = match;
      stopBtn?.classList.remove("hidden");
      utter.onend = () => {
        if (mySeq === this.speakSeq) stopBtn?.classList.add("hidden");
      };
      utter.onerror = () => {
        if (mySeq === this.speakSeq) stopBtn?.classList.add("hidden");
      };
      window.speechSynthesis.speak(utter);
    }
    return synth;
  },

  stopSpeaking() {
    this.speakSeq += 1;
    if (this.ttsAbortController) {
      try {
        this.ttsAbortController.abort();
      } catch (_) {}
      this.ttsAbortController = null;
    }
    if (this.currentAudio) {
      try {
        this.currentAudio.pause();
        this.currentAudio.currentTime = 0;
      } catch (_) {}
      this.currentAudio = null;
    }
    this.pauseAllPageAudio();
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    document.getElementById("stopSpeakBtn")?.classList.add("hidden");
  },
};

// If the user manually presses Play on any embedded <audio> player, stop all other AI voices immediately
document.addEventListener(
  "play",
  (ev) => {
    const target = ev.target;
    if (!target || target.tagName !== "AUDIO") return;
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    if (window.VoiceEngine) {
      // Cancel any pending TTS fetch if user manually started an audio player
      if (window.VoiceEngine.currentAudio && window.VoiceEngine.currentAudio !== target) {
        try {
          window.VoiceEngine.currentAudio.pause();
        } catch (_) {}
        window.VoiceEngine.currentAudio = target;
      }
      window.VoiceEngine.pauseAllPageAudio(target);
    }
  },
  true
);
