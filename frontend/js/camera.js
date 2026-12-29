// Praja Connect Camera & QR/Barcode Scanner (WebRTC + native BarcodeDetector)
window.CameraScanner = {
  stream: null,
  facingMode: "environment",
  onCapture: null,
  onQrDetected: null,
  scanTimer: null,
  detector: null,
  lastDetectedCode: "",
  scanMode: false,

  async open(title, onCapture, { enableQr = false, onQrDetected = null } = {}) {
    this.onCapture = onCapture;
    this.onQrDetected = onQrDetected;
    this.scanMode = enableQr;
    this.lastDetectedCode = "";

    document.getElementById("cameraModalTitle").textContent = title || "Scan Photo / QR";
    document.getElementById("cameraErrorMsg").classList.add("hidden");
    const badge = document.getElementById("qrDetectedBadge");
    if (badge) {
      badge.classList.add("hidden");
      badge.textContent = "";
    }
    document.getElementById("cameraModal").classList.remove("hidden");
    await this.startStream();
  },

  async startStream() {
    this.stopStream();
    const video = document.getElementById("cameraVideo");
    const errEl = document.getElementById("cameraErrorMsg");
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      errEl.textContent = "Camera API not supported in this browser. Please use Upload Photo instead.";
      errEl.classList.remove("hidden");
      return;
    }
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: this.facingMode }, width: { ideal: 1280 }, height: { ideal: 960 } },
        audio: false,
      });
      video.srcObject = this.stream;
      await video.play();
      errEl.classList.add("hidden");

      if (this.scanMode) {
        this.startQrDetection(video);
      }
    } catch (err) {
      errEl.textContent = `Camera permission unavailable (${err.message}). Allow camera access or use Upload Photo.`;
      errEl.classList.remove("hidden");
    }
  },

  startQrDetection(video) {
    const badge = document.getElementById("qrDetectedBadge");
    if (!("BarcodeDetector" in window)) {
      if (badge) {
        badge.textContent = "Tip: Capture photo or type barcode/QR text below (live QR detector requires Chrome/Edge).";
        badge.classList.remove("hidden");
      }
      return;
    }
    try {
      this.detector = new BarcodeDetector({
        formats: ["qr_code", "ean_13", "ean_8", "upc_a", "upc_e", "code_128", "code_39"],
      });
    } catch {
      try { this.detector = new BarcodeDetector(); } catch { return; }
    }

    this.scanTimer = setInterval(async () => {
      if (!this.detector || !video.videoWidth || this.lastDetectedCode) return;
      try {
        const codes = await this.detector.detect(video);
        if (codes && codes.length && codes[0].rawValue) {
          const val = codes[0].rawValue.trim();
          this.lastDetectedCode = val;
          if (badge) {
            badge.textContent = `✓ Detected (${codes[0].format}): ${val.slice(0, 60)}`;
            badge.classList.remove("hidden");
          }
          window.showToast(`QR/Barcode scanned: ${val}`);
          if (this.onQrDetected) {
            const snapData = this.snapFrameData();
            this.close();
            this.onQrDetected(val, snapData?.file || null, snapData?.dataUrl || "");
          }
        }
      } catch (_) {}
    }, 380);
  },

  snapFrameData() {
    const video = document.getElementById("cameraVideo");
    const canvas = document.getElementById("cameraCanvas");
    if (!video.videoWidth) return null;
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
    const dataUrl = canvas.toDataURL("image/jpeg", 0.88);
    // Sync file build from dataURL
    const arr = dataUrl.split(",");
    const mime = arr[0].match(/:(.*?);/)[1];
    const bstr = atob(arr[1]);
    let n = bstr.length;
    const u8arr = new Uint8Array(n);
    while (n--) u8arr[n] = bstr.charCodeAt(n);
    const file = new File([u8arr], `camera_${Date.now()}.jpg`, { type: mime });
    return { file, dataUrl };
  },

  async switchCamera() {
    this.facingMode = this.facingMode === "environment" ? "user" : "environment";
    await this.startStream();
  },

  capture() {
    const snap = this.snapFrameData();
    if (!snap) {
      window.showToast("Camera not ready yet — try Upload Photo if no webcam is attached.");
      return;
    }
    const detected = this.lastDetectedCode;
    this.close();
    if (this.onCapture) this.onCapture(snap.file, snap.dataUrl, detected);
  },

  stopStream() {
    if (this.scanTimer) {
      clearInterval(this.scanTimer);
      this.scanTimer = null;
    }
    if (this.stream) {
      this.stream.getTracks().forEach((t) => t.stop());
      this.stream = null;
    }
  },

  close() {
    this.stopStream();
    document.getElementById("cameraModal").classList.add("hidden");
  },
};
