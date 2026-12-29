// Praja Connect — Complete frontend orchestration across all 5 modules + Aha Voice Chat
const PROFILE_KEY = "praja_connect_profile_v2";
const LEGACY_PROFILE_KEY = "grahak_raksha_profile_v1";

let billState = { file: null, sampleId: "" };
let foodState = { file: null };
let pvState = { lang: "en-IN" };
let ahaHistoryLoaded = false;

const PROFILE_AI_PROMPTS = {
  "en-IN":
    "Welcome to Praja Connect. Please state your details one by one: Full Name, Age, Gender, Phone Number, Height in cm, Weight in kg, Blood Group, Allergies, Diseases or Health Problems, Ration Card Number, Aadhaar Number, District, Mandal or Village, and Fair Price Shop FPS Number.",
  "te-IN":
    "ప్రజా కనెక్ట్‌కు స్వాగతం. దయచేసి మీ వివరాలు ఒక్కొక్కటిగా చెప్పండి: పూర్తి పేరు, వయస్సు, లింగం, ఫోన్ నంబర్, ఎత్తు సెంటీమీటర్లలో, బరువు కేజీలలో, బ్లడ్ గ్రూప్, అలర్జీలు, ఆరోగ్య సమస్యలు లేదా వ్యాధులు, రేషన్ కార్డ్ నంబర్, ఆధార్ నంబర్, జిల్లా, మండలం లేదా గ్రామం, మరియు ఫెయిర్ ప్రైస్ షాప్ FPS నంబర్.",
  tenglish:
    "Praja Connect ki swagatham. Mee details okkokkatiga cheppandi: Full Name, Age, Gender, Phone Number, Height, Weight, Blood Group, Allergies, Diseases, Ration Card Number, Aadhaar Number, District, Mandal or Village, mariyu FPS Shop Number.",
};

function showToast(msg) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add("hidden"), 4500);
}
window.showToast = showToast;

function getVoiceLang() {
  return document.getElementById("voiceLangSelect")?.value || "te-IN";
}

function getGuideLang() {
  const v = getVoiceLang();
  if (v === "tenglish") return "tenglish";
  const ui = document.getElementById("uiLangSelect")?.value || "en";
  if (ui === "te" || v.startsWith("te")) return "te";
  return "en";
}

function pickReply(res, langOverride) {
  const lang = langOverride || getVoiceLang();
  if (lang === "tenglish") return res.reply_tenglish || res.reply_en || res.reply_te || res.reply || "";
  if (lang.startsWith("te")) return res.reply_te || res.reply_en || res.reply || "";
  return res.reply_en || res.reply_te || res.reply || "";
}

function switchTab(tab) {
  document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tab}`));
}

function renderFilingGuides() {
  const lang = getGuideLang();
  ["ration", "complaint"].forEach((kind) => {
    const el = document.getElementById(kind === "ration" ? "rationSideGuide" : "complaintSideGuide");
    if (!el || !window.FILING_GUIDES?.[kind]) return;
    const cfg = window.FILING_GUIDES[kind];
    const g = cfg[lang] || cfg.en;
    el.innerHTML = `
      <div class="flex-between">
        <h3 style="margin:0;">📋 ${escapeHtml(g.title)}</h3>
      </div>
      <p class="tiny-note mt-1">${escapeHtml(g.subtitle)}</p>
      <div class="mt-2 tiny-note"><strong>Helpline:</strong> ${escapeHtml(cfg.helpline)}</div>
      <ol class="guide-steps">
        ${g.steps.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}
      </ol>
      <div class="guide-docs">${escapeHtml(g.docs)}</div>
      <div class="btn-row mt-3">
        <a href="${escapeHtml(cfg.portalUrl)}" target="_blank" rel="noopener" class="btn-primary link-btn">Open Portal ↗</a>
        <a href="${escapeHtml(cfg.altUrl)}" target="_blank" rel="noopener" class="btn-secondary link-btn">Alternate Portal ↗</a>
      </div>
    `;
  });
}
window.renderFilingGuides = renderFilingGuides;

function escalateToComplaint({ category, subject, description, evidence }) {
  switchTab("complaint");
  document.getElementById("compCategory").value = category || "general";
  document.getElementById("compSubject").value = subject || "";
  document.getElementById("compDesc").value = description || "";
  document.getElementById("compEvidence").value = evidence || "";
  const p = getProfile();
  if (p.name) document.getElementById("compName").value = p.name;
  if (p.phone) document.getElementById("compPhone").value = p.phone;
  if (p.ration_card_no) document.getElementById("compRationCard").value = p.ration_card_no;
  if (p.fps_number) document.getElementById("compFps").value = p.fps_number;
  if (p.district || p.mandal_village) {
    document.getElementById("compLocation").value = [p.mandal_village, p.district].filter(Boolean).join(", ");
  }
  showToast("Details loaded into Complaint Center — review & follow the Side Guide!");
}

// ---------- Profile (localStorage ONLY) ----------
function getProfile() {
  try {
    const raw = localStorage.getItem(PROFILE_KEY) || localStorage.getItem(LEGACY_PROFILE_KEY) || "{}";
    return JSON.parse(raw);
  } catch {
    return {};
  }
}

function updateBmiDisplay() {
  const h = parseFloat(document.getElementById("pfHeight").value);
  const w = parseFloat(document.getElementById("pfWeight").value);
  const out = document.getElementById("pfBmiDisplay");
  if (h > 50 && w > 5) {
    const bmi = (w / ((h / 100) ** 2)).toFixed(1);
    const cat = bmi < 18.5 ? "Underweight" : bmi < 25 ? "Normal" : bmi < 30 ? "Overweight" : "Obese";
    out.value = `${bmi} (${cat})`;
  } else {
    out.value = "";
  }
}

function populateProfileForm(p) {
  document.getElementById("pfName").value = p.name || "";
  document.getElementById("pfAge").value = p.age || "";
  document.getElementById("pfGender").value = p.gender || "";
  document.getElementById("pfPhone").value = p.phone || "";
  document.getElementById("pfHeight").value = p.height_cm || "";
  document.getElementById("pfWeight").value = p.weight_kg || "";
  document.getElementById("pfBlood").value = p.blood_group || "";
  document.getElementById("pfRationCard").value = p.ration_card_no || "";
  document.getElementById("pfAadhaar").value = p.aadhaar_no || "";
  document.getElementById("pfDistrict").value = p.district || "";
  document.getElementById("pfMandal").value = p.mandal_village || "";
  document.getElementById("pfFps").value = p.fps_number || "";
  document.getElementById("pfAllergies").value = p.allergies || "";
  document.getElementById("pfDiseases").value = p.diseases || "";
  updateBmiDisplay();
  // Keep Ration lookup prefilled if saved
  if (p.ration_card_no && !document.getElementById("rationLookupInput").value) {
    document.getElementById("rationLookupInput").value = p.ration_card_no;
  }
}

function readProfileForm() {
  return {
    name: document.getElementById("pfName").value.trim(),
    age: document.getElementById("pfAge").value.trim(),
    gender: document.getElementById("pfGender").value,
    phone: document.getElementById("pfPhone").value.trim(),
    height_cm: parseFloat(document.getElementById("pfHeight").value) || null,
    weight_kg: parseFloat(document.getElementById("pfWeight").value) || null,
    blood_group: document.getElementById("pfBlood").value,
    ration_card_no: document.getElementById("pfRationCard").value.trim().toUpperCase(),
    aadhaar_no: document.getElementById("pfAadhaar").value.trim(),
    district: document.getElementById("pfDistrict").value,
    mandal_village: document.getElementById("pfMandal").value.trim(),
    fps_number: document.getElementById("pfFps").value.trim().toUpperCase(),
    allergies: document.getElementById("pfAllergies").value.trim(),
    diseases: document.getElementById("pfDiseases").value.trim(),
  };
}

function saveProfile() {
  const p = readProfileForm();
  localStorage.setItem(PROFILE_KEY, JSON.stringify(p));
  const msg = document.getElementById("profileSavedMsg");
  msg.textContent = "Saved locally on device!";
  setTimeout(() => (msg.textContent = ""), 2600);
}

// ---------- Profile Guided Voice Recorder (Separate English & Telugu) ----------
function setPvLang(lang) {
  pvState.lang = lang;
  document.querySelectorAll("[data-pv-lang]").forEach((b) => {
    b.classList.toggle("active-chip", b.dataset.pvLang === lang);
  });
  document.getElementById("pvPromptText").textContent = PROFILE_AI_PROMPTS[lang] || PROFILE_AI_PROMPTS["en-IN"];
}

async function applyProfileVoiceTranscript() {
  const text = document.getElementById("pvTranscriptBox").value.trim();
  if (!text) {
    showToast("Record or type your profile details first.");
    return;
  }
  try {
    const res = await window.API.postJson("/api/profile/parse-voice", { text });
    const ext = res.extracted || {};
    if (!Object.keys(ext).length) {
      showToast("Could not match field labels — try saying 'Name Ramesh, Age 52, Ration card WAP1234567890, District Guntur'.");
      return;
    }
    const cur = readProfileForm();
    populateProfileForm({ ...cur, ...ext });
    saveProfile();
    window.AgentTrace.addBatch("ProfileVoice", [
      { step: "Extracted Profile Fields", detail: JSON.stringify(ext), status: "done" },
    ]);
    showToast(`Auto-filled ${Object.keys(ext).length} profile field(s) & saved privately on device!`);
  } catch (err) {
    showToast(`Profile parse error: ${err.message}`);
  }
}

// ---------- Module 1: Bill Guard ----------
function showBillPreview(src) {
  document.getElementById("billPreviewImg").src = src;
  document.getElementById("billPreviewWrap").classList.remove("hidden");
}

function clearBillImage() {
  billState = { file: null, sampleId: "" };
  document.getElementById("billPreviewImg").src = "";
  document.getElementById("billPreviewWrap").classList.add("hidden");
  document.getElementById("billFileInput").value = "";
}

async function runBillAnalysis() {
  const card = document.getElementById("billResultCard");
  card.innerHTML = `<div class="empty-state"><p>Analyzing bill charges and math…</p></div>`;
  try {
    const fd = new FormData();
    if (billState.file) fd.append("image", billState.file);
    if (billState.sampleId) fd.append("sample_id", billState.sampleId);
    fd.append("bill_text", document.getElementById("billManualText").value.trim());
    fd.append("voice_note", document.getElementById("billVoiceNote").value.trim());

    const res = await window.API.postForm("/api/bill/analyze", fd);
    window.AgentTrace.addBatch("BillGuard", res.trace);
    renderBillResult(res);
    window.VoiceEngine.speak(pickReply(res), getVoiceLang());
  } catch (err) {
    card.innerHTML = `<div class="verdict-banner verdict-danger">Error: ${escapeHtml(err.message)}</div>`;
  }
}

function renderBillResult(res) {
  const isBad = res.status === "ISSUES_FOUND";
  const rowsHtml = res.items
    .map((it) => {
      const flagged = it.flags && it.flags.length;
      const badges = (it.flags || []).map((f) => `<span class="tag">${escapeHtml(f)}</span>`).join("");
      return `<tr class="${flagged ? "row-flagged" : ""}">
        <td>${escapeHtml(it.name)} ${badges}</td>
        <td>${it.qty}</td>
        <td>₹${it.unit_price}${it.mrp ? ` <small>(MRP ₹${it.mrp})</small>` : ""}</td>
        <td>₹${it.amount}</td>
      </tr>`;
    })
    .join("");

  const findingsHtml = res.findings.length
    ? `<div class="finding-list">${res.findings
        .map(
          (f) => `<div class="finding-item ${f.severity}">
            <strong>${escapeHtml(f.type)} — ${escapeHtml(f.item)}</strong> (₹${f.amount})<br/>
            <span>${escapeHtml(f.detail)}</span>
          </div>`
        )
        .join("")}</div>`
    : `<p class="muted mt-2">No wrong charges, duplicates, or over-MRP issues detected.</p>`;

  document.getElementById("billResultCard").innerHTML = `
    <div class="verdict-banner ${isBad ? "verdict-danger" : "verdict-ok"}">
      <span>${isBad ? `⚠ ${res.findings.length} Issue(s) Found` : "✓ Bill Verified Clean"} — ${escapeHtml(res.shop_name)}</span>
      <span>${isBad ? `Disputed: ₹${res.extra_recoverable_rs}` : `Total: ₹${res.printed_total}`}</span>
    </div>
    <p class="tiny-note">OCR Engine: <strong>${escapeHtml(res.ocr_engine)}</strong> · ${escapeHtml(res.voice_context)}</p>
    <div class="spoken-box">
      <strong>AI Explanation (Spoken):</strong> ${escapeHtml(res.reply_en)}
      <span class="te-text">${escapeHtml(res.reply_te)}</span>
    </div>
    <table class="data-table">
      <thead><tr><th>Item</th><th>Qty</th><th>Rate</th><th>Amt</th></tr></thead>
      <tbody>${rowsHtml}</tbody>
    </table>
    <p class="tiny-note mt-2">
      Computed Sum: <strong>₹${res.computed_items_sum}</strong> + Tax: <strong>₹${res.printed_tax}</strong> = <strong>₹${res.computed_grand_total}</strong>
      &nbsp;|&nbsp; Printed Total: <strong>₹${res.printed_total}</strong>
      ${Math.abs(res.total_mismatch) > 1 ? `<span class="tag">Mismatch ₹${res.total_mismatch}</span>` : ""}
    </p>
    ${findingsHtml}
    ${isBad ? `<button id="escalateBillBtn" class="btn-primary mt-3">Escalate to Complaint Center →</button>` : ""}
  `;

  if (isBad) {
    document.getElementById("escalateBillBtn").onclick = () =>
      escalateToComplaint({
        category: "bill",
        subject: res.shop_name,
        description: `Found ${res.findings.length} billing issue(s) totaling approx ₹${res.extra_recoverable_rs}. ${res.voice_context}`,
        evidence: res.findings.map((f) => `${f.type}: ${f.item} (${f.detail})`).join(" | "),
      });
  }
}

// ---------- Module 2: Food & Health Guard (with Voice Note Verdict!) ----------
function showFoodPreview(src) {
  document.getElementById("foodPreviewImg").src = src;
  document.getElementById("foodPreviewWrap").classList.remove("hidden");
}

function clearFoodImage() {
  foodState.file = null;
  document.getElementById("foodPreviewImg").src = "";
  document.getElementById("foodPreviewWrap").classList.add("hidden");
  document.getElementById("foodFileInput").value = "";
}

async function runFoodAnalysis() {
  const card = document.getElementById("foodResultCard");
  card.innerHTML = `<div class="empty-state"><p>Checking product/QR ingredients against your saved health profile & preparing voice verdict…</p></div>`;
  try {
    const profile = readProfileForm();
    localStorage.setItem(PROFILE_KEY, JSON.stringify(profile));
    const fd = new FormData();
    fd.append("profile_json", JSON.stringify(profile));
    fd.append("product_name", document.getElementById("foodProductName").value.trim());
    fd.append("ingredients_text", document.getElementById("foodIngredientsText").value.trim());
    fd.append("qr_data", document.getElementById("foodQrInput").value.trim());
    if (foodState.file) fd.append("image", foodState.file);

    const res = await window.API.postForm("/api/food/analyze", fd);
    window.AgentTrace.addBatch("FoodGuard", res.trace);
    renderFoodResult(res);

    // Auto-play final verdict as Voice Note in user's selected voice language!
    const spokenText = pickReply(res, getVoiceLang());
    const audioEl = document.getElementById("foodVerdictAudio");
    await window.VoiceEngine.speak(spokenText, getVoiceLang(), audioEl);
  } catch (err) {
    card.innerHTML = `<div class="verdict-banner verdict-danger">Error: ${escapeHtml(err.message)}</div>`;
  }
}

function renderFoodResult(res) {
  const vClass = res.verdict === "AVOID" ? "verdict-danger" : res.verdict === "CAUTION" ? "verdict-warn" : "verdict-ok";
  const ringClass = res.safety_score < 40 ? "low" : res.safety_score < 72 ? "mid" : "";
  const voiceLang = getVoiceLang();
  const chosenVerdictText = pickReply(res, voiceLang);

  const allergenHtml = res.allergen_harms.length
    ? res.allergen_harms
        .map(
          (h) => `<div class="finding-item critical">
            <strong>ALLERGEN ALERT: ${escapeHtml(h.allergen)} (${escapeHtml(h.allergen_te)})</strong><br/>
            Matched: <em>${escapeHtml(h.matched_ingredients.join(", "))}</em> — ${escapeHtml(h.harm)}
          </div>`
        )
        .join("")
    : "";

  const diseaseHtml = res.disease_harms
    .map(
      (h) => `<div class="finding-item">
        <strong>Health Profile Risk: ${escapeHtml(h.condition)}</strong><br/>
        ${escapeHtml(h.harm)}
        ${h.matched_ingredients?.length ? `<br/>Triggers: <em>${escapeHtml(h.matched_ingredients.join(", "))}</em>` : ""}
        ${h.nutrition_flags?.length ? `<br/>${escapeHtml(h.nutrition_flags.join(" · "))}` : ""}
      </div>`
    )
    .join("");

  const junkHtml = res.junk_harms
    .map(
      (j) => `<div class="finding-item ${j.severity === "high" ? "" : "medium"}">
        <strong>Junk / Risky Ingredient: ${escapeHtml(j.ingredient)}</strong>
        <span class="tag ${j.severity === "high" ? "" : "tag-amber"}">${escapeHtml(j.severity.toUpperCase())}</span><br/>
        ${escapeHtml(j.harm)}
      </div>`
    )
    .join("");

  const adviceHtml = (res.advice_points || [])
    .map((pt) => `<li>${escapeHtml(pt)}</li>`)
    .join("");

  const profileNote = res.bmi ? `BMI: <strong>${res.bmi.value} (${res.bmi.category})</strong>` : "Add height/weight for BMI context";

  document.getElementById("foodResultCard").innerHTML = `
    <div class="verdict-banner ${vClass}">
      <div>
        <div>${escapeHtml(res.verdict)}: ${escapeHtml(res.product_name)}</div>
        <small style="font-weight:500;">${profileNote} · Source: ${escapeHtml(res.source)}${res.barcode ? ` · Code: ${escapeHtml(res.barcode)}` : ""}</small>
      </div>
      <div class="score-ring ${ringClass}">${res.safety_score}</div>
    </div>

    <!-- Dedicated AI Voice Note Final Verdict Player -->
    <div class="voice-note-card">
      <div style="font-size:12px;">
        <strong>🔊 AI Final Verdict Voice Note</strong>
        <div style="color:#67E8F9;">Language: ${escapeHtml(voiceLang === "te-IN" ? "తెలుగు (Telugu)" : voiceLang === "tenglish" ? "Tenglish" : "English")}</div>
      </div>
      <audio id="foodVerdictAudio" controls class="hidden"></audio>
      <button id="replayFoodVerdictBtn" class="btn-secondary" style="padding:6px 11px; font-size:12px;">▶ Replay Verdict</button>
    </div>

    <div class="spoken-box">
      <strong>AI Explanation:</strong> ${escapeHtml(res.reply_en)}
      <span class="te-text">${escapeHtml(res.reply_te)}</span>
    </div>
    <div class="mt-2">
      <strong>Personalized Advice for Your Profile:</strong>
      <ul class="tiny-note" style="padding-left:18px; margin-top:4px;">${adviceHtml}</ul>
    </div>
    <p class="tiny-note mt-2"><strong>Ingredients checked:</strong> ${escapeHtml(res.ingredients)}</p>
    ${res.general_allergens_present.length ? `<p class="tiny-note mt-1"><strong>Allergens present on label:</strong> ${escapeHtml(res.general_allergens_present.join(", "))}</p>` : ""}
    <div class="finding-list">${allergenHtml}${diseaseHtml}${junkHtml || `<p class="muted">No risky additives or junk-ingredient flags detected.</p>`}</div>
    <div class="mt-3">
      <strong>Safer Alternatives:</strong>
      <ul class="tiny-note" style="padding-left:18px; margin-top:4px;">
        ${res.safer_alternatives.map((a) => `<li>${escapeHtml(a)}</li>`).join("")}
      </ul>
    </div>
    <p class="tiny-note mt-2"><em>${escapeHtml(res.disclaimer)}</em></p>
    ${res.verdict !== "SAFE" ? `<button id="escalateFoodBtn" class="btn-primary mt-3">Report Unsafe / Misleading Food →</button>` : ""}
  `;

  document.getElementById("replayFoodVerdictBtn").onclick = () => {
    window.VoiceEngine.speak(chosenVerdictText, getVoiceLang(), document.getElementById("foodVerdictAudio"));
  };

  if (res.verdict !== "SAFE") {
    document.getElementById("escalateFoodBtn").onclick = () =>
      escalateToComplaint({
        category: "food",
        subject: res.product_name,
        description: `Concern regarding safety/ingredients of ${res.product_name} (Verdict ${res.verdict}, Score ${res.safety_score}/100).`,
        evidence: [
          ...res.allergen_harms.map((h) => `Allergen: ${h.allergen}`),
          ...res.disease_harms.map((h) => `Health risk: ${h.condition}`),
          ...res.junk_harms.map((j) => `Junk: ${j.ingredient}`),
        ].join(" | "),
      });
  }
}

// ---------- Module 3: Ration Guard & Card Lookup ----------
async function runRationLookup(cardOverride) {
  const num = (cardOverride || document.getElementById("rationLookupInput").value).trim();
  const out = document.getElementById("rationLookupResult");
  if (!num) {
    showToast("Enter a Ration / Rice Card number to check!");
    return;
  }
  document.getElementById("rationLookupInput").value = num;
  out.innerHTML = `<p class="tiny-note">Checking card ${escapeHtml(num)}…</p>`;
  try {
    const res = await window.API.postJson("/api/ration/lookup", { card_number: num });
    window.AgentTrace.addBatch("RationLookup", res.trace);
    if (res.found && res.card) {
      const c = res.card;
      const t = c.last_month_txn || {};
      out.innerHTML = `
        <div class="lookup-card-box">
          <strong>✓ Sample Card Verified: ${escapeHtml(c.ration_card_no)}</strong> — ${escapeHtml(c.holder_name)} (${escapeHtml(c.status)}, e-KYC: ${escapeHtml(c.e_kyc_status)})<br/>
          Card Type: <strong>${escapeHtml(c.card_type.toUpperCase())}</strong> · Members: <strong>${c.members}</strong> (${escapeHtml((c.member_names || []).join(", "))})<br/>
          District: <strong>${escapeHtml(c.district)}</strong> · Mandal/Village: <strong>${escapeHtml(c.mandal_village)}</strong><br/>
          FPS Shop: <strong>${escapeHtml(c.fps_number)}</strong> — ${escapeHtml(c.fps_dealer)}<br/>
          Last Txn (${escapeHtml(t.month || "")}): Rice ${t.rice_issued_kg}/${t.rice_entitled_kg} kg, Sugar ${t.sugar_issued_kg} kg, Dal ${t.dal_issued_kg} kg — <em>${escapeHtml(t.note || "")}</em>
          <div class="tiny-note mt-1"><em>${escapeHtml(res.dataset_note)}</em></div>
        </div>
      `;
      // Auto-sync into calculator & profile!
      document.getElementById("rationCardType").value = c.card_type;
      document.getElementById("rationMembers").value = c.members;
      if (t.rice_issued_kg !== undefined) document.getElementById("rationRice").value = t.rice_issued_kg;
      if (t.sugar_issued_kg !== undefined) document.getElementById("rationSugar").value = t.sugar_issued_kg;
      if (t.dal_issued_kg !== undefined) document.getElementById("rationDal").value = t.dal_issued_kg;

      const prof = readProfileForm();
      populateProfileForm({
        ...prof,
        name: prof.name || c.holder_name,
        ration_card_no: c.ration_card_no,
        district: c.district,
        mandal_village: c.mandal_village,
        fps_number: c.fps_number,
      });
      saveProfile();
      await runRationCheck();
    } else {
      const msg = getVoiceLang() === "tenglish" ? res.message_tenglish : (getVoiceLang().startsWith("te") ? res.message_te : res.message_en);
      out.innerHTML = `
        <div class="lookup-warn-box">
          <strong>${res.valid_format ? "ℹ Valid AP Card Format" : "⚠ Check Card Number Format"}: ${escapeHtml(res.card_number)}</strong><br/>
          ${escapeHtml(msg)}
          <div class="btn-row mt-2">
            <a href="https://epds1.ap.gov.in/" target="_blank" rel="noopener" class="btn-primary link-btn">Check Live on epds1.ap.gov.in ↗</a>
            <a href="https://aepos.ap.gov.in/" target="_blank" rel="noopener" class="btn-secondary link-btn">aepos.ap.gov.in ↗</a>
          </div>
        </div>
      `;
    }
  } catch (err) {
    out.innerHTML = `<div class="lookup-warn-box">Error: ${escapeHtml(err.message)}</div>`;
  }
}

async function runRationCheck() {
  const card = document.getElementById("rationResultCard");
  card.innerHTML = `<div class="empty-state"><p>Calculating monthly ration quota…</p></div>`;
  try {
    const numOrNull = (id) => {
      const v = document.getElementById(id).value.trim();
      return v === "" ? null : parseFloat(v);
    };
    const res = await window.API.postJson("/api/ration/check", {
      card_type: document.getElementById("rationCardType").value,
      members: parseInt(document.getElementById("rationMembers").value, 10) || 1,
      received_rice_kg: numOrNull("rationRice"),
      received_sugar_kg: numOrNull("rationSugar"),
      received_dal_kg: numOrNull("rationDal"),
      extra_cash_demanded: parseFloat(document.getElementById("rationExtraCash").value) || 0,
    });
    window.AgentTrace.addBatch("RationGuard", res.trace);
    renderRationResult(res);
    window.VoiceEngine.speak(pickReply(res), getVoiceLang());
  } catch (err) {
    card.innerHTML = `<div class="verdict-banner verdict-danger">Error: ${escapeHtml(err.message)}</div>`;
  }
}

function renderRationResult(res) {
  const bad = res.status === "SHORTFALL_FOUND";
  const rows = res.items
    .map(
      (i) => `<tr class="${i.shortfall > 0 ? "row-flagged" : ""}">
        <td>${escapeHtml(i.item)}</td>
        <td>${i.entitled} ${i.unit}</td>
        <td>${i.received} ${i.unit}</td>
        <td>${i.shortfall > 0 ? `<strong>-${i.shortfall} ${i.unit}</strong> (₹${i.est_loss_rs})` : `<span class="tag tag-ok">OK</span>`}</td>
      </tr>`
    )
    .join("");

  document.getElementById("rationResultCard").innerHTML = `
    <div class="verdict-banner ${bad ? "verdict-danger" : "verdict-ok"}">
      <span>${bad ? "⚠ Ration Shortfall Detected" : "✓ Full Ration Received"}</span>
      <span>${bad ? `Est. Loss: ₹${res.estimated_loss_rs}` : `Sub. Cost: ₹${res.official_total_cost_rs}`}</span>
    </div>
    <p class="tiny-note"><strong>${escapeHtml(res.card_label)}</strong> · ${res.members} member(s)</p>
    <div class="spoken-box">
      <strong>AI Explanation (Spoken):</strong> ${escapeHtml(res.reply_en)}
      <span class="te-text">${escapeHtml(res.reply_te)}</span>
    </div>
    <table class="data-table">
      <thead><tr><th>Commodity</th><th>Entitled</th><th>Received</th><th>Shortfall</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>
    ${res.extra_cash_demanded > 0 ? `<div class="finding-item mt-2">Extra Cash Demanded: <strong>₹${res.extra_cash_demanded}</strong></div>` : ""}
    <p class="tiny-note mt-2"><em>${escapeHtml(res.dataset_note)}</em></p>
    ${bad ? `<button id="escalateRationBtn" class="btn-primary mt-3">File Ration Shortfall Complaint →</button>` : ""}
  `;

  if (bad) {
    document.getElementById("escalateRationBtn").onclick = () => {
      const p = getProfile();
      escalateToComplaint({
        category: "ration",
        subject: `Fair Price Shop ${p.fps_number ? `(${p.fps_number})` : `(${res.card_label})`}`,
        description: `Monthly ration shortfall detected for ${res.members} members${p.ration_card_no ? ` (Card: ${p.ration_card_no})` : ""}. Estimated loss ₹${res.estimated_loss_rs}.`,
        evidence: res.items
          .filter((i) => i.shortfall > 0)
          .map((i) => `${i.item}: Entitled ${i.entitled}${i.unit}, Received ${i.received}${i.unit}`)
          .join(" | "),
      });
    };
  }
}

// ---------- Module 4: Fair-Price Check ----------
async function runPriceCheck() {
  const card = document.getElementById("priceResultCard");
  const query = document.getElementById("priceProduct").value.trim();
  if (!query) {
    showToast("Please enter or speak a product name!");
    return;
  }
  card.innerHTML = `<div class="empty-state"><p>Comparing price with AP market benchmarks…</p></div>`;
  try {
    const qpVal = document.getElementById("priceQuoted").value.trim();
    const res = await window.API.postJson("/api/price/check", {
      product_query: query,
      quoted_price: qpVal === "" ? null : parseFloat(qpVal),
      district: document.getElementById("priceDistrict").value,
    });
    window.AgentTrace.addBatch("PriceCheck", res.trace);
    renderPriceResult(res);
    window.VoiceEngine.speak(pickReply(res), getVoiceLang());
  } catch (err) {
    card.innerHTML = `<div class="verdict-banner verdict-danger">Error: ${escapeHtml(err.message)}</div>`;
  }
}

function renderPriceResult(res) {
  if (!res.found) {
    document.getElementById("priceResultCard").innerHTML = `
      <div class="verdict-banner verdict-warn">Product Not Found in Sample List</div>
      <div class="spoken-box">${escapeHtml(res.reply_en)}<span class="te-text">${escapeHtml(res.reply_te)}</span></div>
      <p class="tiny-note">Try: ${escapeHtml((res.suggestions || []).join(", "))}</p>
    `;
    return;
  }

  const bad = res.status === "UNUSUAL_SPIKE" || res.status === "HIGH_PRICE";
  const vClass = res.status === "UNUSUAL_SPIKE" ? "verdict-danger" : res.status === "HIGH_PRICE" ? "verdict-warn" : "verdict-ok";
  const pinPct = res.quoted_price
    ? Math.max(4, Math.min(96, ((res.quoted_price - res.fair_min * 0.7) / (res.fair_max * 1.6 - res.fair_min * 0.7)) * 100))
    : 40;

  document.getElementById("priceResultCard").innerHTML = `
    <div class="verdict-banner ${vClass}">
      <span>${escapeHtml(res.item)} (${escapeHtml(res.item_te)}) — ${escapeHtml(res.status.replace("_", " "))}</span>
      <span>${res.quoted_price ? `₹${res.quoted_price} (${res.variance_pct > 0 ? "+" : ""}${res.variance_pct}%)` : `Avg ₹${res.benchmark_price}/${res.unit}`}</span>
    </div>
    <p class="tiny-note">${escapeHtml(res.district)} · Fair Range: <strong>₹${res.fair_min}–₹${res.fair_max} / ${escapeHtml(res.unit)}</strong> · Avg: <strong>₹${res.benchmark_price}</strong></p>
    <div class="price-meter"><div class="price-pin" style="left:${pinPct}%;"></div></div>
    <div class="flex-between tiny-note"><span>Fair Deal</span><span>Normal</span><span>High</span><span>Unusual Spike!</span></div>
    <div class="spoken-box">
      <strong>AI Explanation (Spoken):</strong> ${escapeHtml(res.reply_en)}
      <span class="te-text">${escapeHtml(res.reply_te)}</span>
    </div>
    <p class="tiny-note"><em>${escapeHtml(res.dataset_note)}</em></p>
    ${bad ? `<button id="escalatePriceBtn" class="btn-primary mt-3">Report Overpricing →</button>` : ""}
  `;

  if (bad) {
    document.getElementById("escalatePriceBtn").onclick = () =>
      escalateToComplaint({
        category: "price spike",
        subject: `${res.item} overpricing`,
        description: `Shop quoted ₹${res.quoted_price}/${res.unit} for ${res.item} in ${res.district}, which is ${res.variance_pct}% above benchmark ₹${res.benchmark_price}.`,
        evidence: `Fair Range: ₹${res.fair_min}–₹${res.fair_max}/${res.unit} | Quoted: ₹${res.quoted_price} | Excess: ₹${res.excess_rs}/${res.unit}`,
      });
  }
}

// ---------- Module 5: Complaint Center ----------
async function runComplaintDraft() {
  const desc = document.getElementById("compDesc").value.trim();
  if (!desc) {
    showToast("Please describe the problem by voice or text first!");
    return;
  }
  try {
    const p = getProfile();
    const res = await window.API.postJson("/api/complaint/draft", {
      category: document.getElementById("compCategory").value,
      subject_name: document.getElementById("compSubject").value.trim() || "Local Shop / Product",
      location: document.getElementById("compLocation").value.trim() || "Andhra Pradesh",
      complainant_name: document.getElementById("compName").value.trim(),
      complainant_phone: document.getElementById("compPhone").value.trim(),
      description: desc,
      evidence_summary: document.getElementById("compEvidence").value.trim(),
      ration_card_no: document.getElementById("compRationCard").value.trim() || p.ration_card_no || "",
      fps_number: document.getElementById("compFps").value.trim() || p.fps_number || "",
      district: p.district || "",
      mandal_village: p.mandal_village || "",
    });
    window.AgentTrace.addBatch("Complaint", res.trace);
    renderComplaintResult(res);
    loadComplaintHistory();
    window.VoiceEngine.speak(pickReply(res), getVoiceLang());
  } catch (err) {
    showToast(`Complaint error: ${err.message}`);
  }
}

function renderComplaintResult(res) {
  const card = document.getElementById("complaintResultCard");
  card.innerHTML = `
    <div class="verdict-banner verdict-ok">
      <span>✓ Draft Ready: ${escapeHtml(res.id)}</span>
      <span>SLA: ${res.sla_days} days (Due ${escapeHtml(res.sla_due_date)})</span>
    </div>
    <p class="tiny-note">
      <strong>Routed Authority:</strong> ${escapeHtml(res.authority_name)} (${escapeHtml(res.authority_te)})<br/>
      <strong>Helpline:</strong> ${escapeHtml(res.helpline)} &nbsp;|&nbsp;
      <strong>Official Portal:</strong> <a href="${escapeHtml(res.portal_url)}" target="_blank" rel="noopener">${escapeHtml(res.portal_url)}</a>
    </p>
    <div class="spoken-box">
      <strong>AI Explanation (Spoken):</strong> ${escapeHtml(res.reply_en)}
      <span class="te-text">${escapeHtml(res.reply_te)}</span>
    </div>
    <div class="formal-pre" id="formalDraftPre">${escapeHtml(res.formal_text_en)}</div>
    <div class="btn-row mt-2">
      <button id="copyDraftBtn" class="btn-secondary">Copy Formal Draft</button>
      <a href="/api/complaint/${encodeURIComponent(res.id)}/pdf" target="_blank" class="btn-accent link-btn">Download PDF + QR</a>
      <a href="${escapeHtml(res.portal_url)}" target="_blank" rel="noopener" class="btn-primary link-btn">Open Portal ↗</a>
    </div>
    <div class="qr-box">
      <img src="${res.qr_data_url}" alt="Tracking QR Code" />
      <div class="tiny-note">
        <strong>Scannable Tracking QR</strong><br/>
        Draft ID: <strong>${escapeHtml(res.id)}</strong><br/>
        Follow the Side Guide → to submit directly on the official portal.
      </div>
    </div>
    <div id="complaintHistoryWrap" class="mt-4"></div>
  `;
  document.getElementById("copyDraftBtn").onclick = async () => {
    await navigator.clipboard.writeText(res.formal_text_en);
    showToast("Formal complaint copied to clipboard!");
  };
}

async function loadComplaintHistory() {
  try {
    const res = await window.API.get("/api/complaint/list");
    const wrap = document.getElementById("complaintHistoryWrap");
    if (!wrap) return;
    if (!res.complaints.length) {
      wrap.innerHTML = "";
      return;
    }
    wrap.innerHTML =
      `<h4>Saved Drafts (${res.complaints.length})</h4>` +
      res.complaints
        .slice(0, 6)
        .map(
          (c) => `<div class="history-item">
            <div><strong>${escapeHtml(c.id)}</strong> · ${escapeHtml(c.subject_name)}<br/><small class="muted">${escapeHtml(c.authority_name)} · Due ${escapeHtml(c.sla_due_date)}</small></div>
            <a class="chip-btn" style="text-decoration:none;" href="/api/complaint/${encodeURIComponent(c.id)}/pdf" target="_blank">PDF</a>
          </div>`
        )
        .join("");
  } catch (_) {}
}

// ---------- Aha Floating Robot Voice Chatbox ----------
function appendAhaMsg(role, text, langForVoice) {
  const box = document.getElementById("ahaMessages");
  const div = document.createElement("div");
  div.className = `aha-msg ${role}`;
  if (role === "bot") {
    div.innerHTML = `<div>${escapeHtml(text)}</div>
      <div class="aha-msg-actions">
        <button class="aha-play-mini">🔊 Listen</button>
      </div>`;
    div.querySelector(".aha-play-mini").onclick = () =>
      window.VoiceEngine.speak(text, langForVoice || document.getElementById("ahaLangSelect").value);
  } else {
    div.textContent = text;
  }
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
}

async function sendAhaMessage(rawText) {
  const inp = document.getElementById("ahaInput");
  const text = (rawText !== undefined ? rawText : inp.value).trim();
  if (!text) return;
  inp.value = "";
  const lang = document.getElementById("ahaLangSelect").value;
  appendAhaMsg("user", text, lang);
  try {
    const res = await window.API.postJson("/api/aha/chat", {
      message: text,
      language: lang,
      profile: readProfileForm(),
    });
    const reply = res.reply || pickReply(res, lang);
    appendAhaMsg("bot", reply, lang);
    window.AgentTrace.addBatch("Aha", [
      { step: `Aha Reply (${res.engine})`, detail: reply.slice(0, 100), status: "done" },
    ]);
    window.VoiceEngine.speak(reply, lang);
  } catch (err) {
    appendAhaMsg("bot", `Sorry, error reaching Aha: ${err.message}`, lang);
  }
}

// ---------- Global Voice Intent Router ----------
async function handleGlobalVoiceAsk(rawText) {
  const text = (rawText || document.getElementById("globalVoiceText").value).trim();
  if (!text) return;
  const lang = getVoiceLang();
  try {
    const res = await window.API.postJson("/api/voice/intent", { text, language: lang });
    window.AgentTrace.addBatch("Router", res.trace);
    switchTab(res.module);
    const s = res.slots || {};
    if (res.module === "ration") {
      if (s.members) document.getElementById("rationMembers").value = s.members;
      if (s.card_type) document.getElementById("rationCardType").value = s.card_type;
      if (s.received_rice_kg !== undefined) document.getElementById("rationRice").value = s.received_rice_kg;
      await runRationCheck();
      return;
    }
    if (res.module === "price") {
      if (s.product_query) document.getElementById("priceProduct").value = s.product_query;
      if (s.quoted_price !== undefined) document.getElementById("priceQuoted").value = s.quoted_price;
      await runPriceCheck();
      return;
    }
    if (res.module === "bill") document.getElementById("billVoiceNote").value = text;
    if (res.module === "food") document.getElementById("foodProductName").value = text;
    if (res.module === "complaint") document.getElementById("compDesc").value = text;

    const spoken = pickReply(res, lang);
    window.VoiceEngine.speak(spoken, lang);
    showToast(spoken);
  } catch (err) {
    showToast(`Agent error: ${err.message}`);
  }
}
window.handleGlobalVoiceAsk = handleGlobalVoiceAsk;

// ---------- Refresh Health Status Pill ----------
async function refreshHealthStatus() {
  const pill = document.getElementById("engineStatusBtn");
  const label = document.getElementById("engineStatusText");
  const keyMsg = document.getElementById("keysStatusMsg");
  try {
    const h = await window.API.get("/api/health");
    pill.classList.remove("warn");
    if (h.sarvam_configured && h.gemini_vision_configured) {
      label.textContent = "Cloud AI Live (Sarvam + Gemini)";
    } else if (h.sarvam_configured) {
      label.textContent = "Sarvam Telugu Voice Live";
    } else {
      pill.classList.add("warn");
      label.textContent = "Local Mode (Add Sarvam Key)";
    }
    if (keyMsg) {
      keyMsg.innerHTML = `Current status — Sarvam: <strong>${h.sarvam_configured ? "✓ Active" : "Not set"}</strong> · Gemini Vision: <strong>${h.gemini_vision_configured ? "✓ Active" : "Not set"}</strong>`;
    }
    pill.onclick = () => document.getElementById("keysModal").classList.remove("hidden");
  } catch {
    label.textContent = "Backend Offline";
  }
}

// ---------- Bootstrap ----------
async function initApp() {
  // Tabs
  document.querySelectorAll(".tab-btn").forEach((btn) =>
    btn.addEventListener("click", () => switchTab(btn.dataset.tab))
  );

  // Website UI Language toggle (English / Telugu)
  const savedUiLang = localStorage.getItem("praja_connect_ui_lang") || "en";
  const uiSel = document.getElementById("uiLangSelect");
  uiSel.value = savedUiLang;
  window.applyUiLanguage(savedUiLang);
  uiSel.onchange = () => window.applyUiLanguage(uiSel.value);

  // Voice Conversation Language (English / Telugu / Tenglish) — sync Aha & guides
  const voiceSel = document.getElementById("voiceLangSelect");
  const savedVoiceLang = localStorage.getItem("praja_connect_voice_lang") || "te-IN";
  voiceSel.value = savedVoiceLang;
  document.getElementById("ahaLangSelect").value = savedVoiceLang;
  voiceSel.onchange = () => {
    localStorage.setItem("praja_connect_voice_lang", voiceSel.value);
    document.getElementById("ahaLangSelect").value = voiceSel.value;
    renderFilingGuides();
  };

  // Render initial side filing guides
  renderFilingGuides();

  // Trace drawer
  document.getElementById("openTraceBtn").onclick = () => document.getElementById("traceDrawer").classList.remove("hidden");
  document.getElementById("closeTraceBtn").onclick = () => document.getElementById("traceDrawer").classList.add("hidden");

  // AI Keys Modal
  document.getElementById("openKeysBtn").onclick = () => document.getElementById("keysModal").classList.remove("hidden");
  document.getElementById("closeKeysBtn").onclick = () => document.getElementById("keysModal").classList.add("hidden");
  document.getElementById("saveKeysBtn").onclick = async () => {
    const sarvam = document.getElementById("keySarvamInput").value.trim();
    const gemini = document.getElementById("keyGeminiInput").value.trim();
    const payload = {};
    if (sarvam) payload.sarvam_api_key = sarvam;
    if (gemini) payload.gemini_api_key = gemini;
    if (!Object.keys(payload).length) {
      showToast("Paste your Sarvam or Gemini API key first.");
      return;
    }
    try {
      await window.API.postJson("/api/config/keys", payload);
      document.getElementById("keySarvamInput").value = "";
      document.getElementById("keyGeminiInput").value = "";
      await refreshHealthStatus();
      document.getElementById("keysModal").classList.add("hidden");
      showToast("API keys saved to .env & activated immediately! Try voice recording now.");
    } catch (err) {
      showToast(`Failed to save keys: ${err.message}`);
    }
  };
  await refreshHealthStatus();

  // Camera modal controls
  document.getElementById("closeCameraBtn").onclick = () => window.CameraScanner.close();
  document.getElementById("switchCameraBtn").onclick = () => window.CameraScanner.switchCamera();
  document.getElementById("snapPhotoBtn").onclick = () => window.CameraScanner.capture();

  // Persistent bottom voice dock
  document.getElementById("mainMicBtn").onclick = () => window.VoiceEngine.toggleRecord();
  document.getElementById("globalAskBtn").onclick = () => handleGlobalVoiceAsk();
  document.getElementById("globalVoiceText").addEventListener("keydown", (e) => {
    if (e.key === "Enter") handleGlobalVoiceAsk();
  });
  document.getElementById("stopSpeakBtn").onclick = () => window.VoiceEngine.stopSpeaking();

  // Inline mic buttons for fields
  document.querySelectorAll(".btn-mic-sm[data-voice-target]").forEach((btn) => {
    btn.dataset.origLabel = btn.textContent;
    btn.onclick = () => {
      const target = document.getElementById(btn.dataset.voiceTarget);
      window.VoiceEngine.toggleRecord({
        buttonEl: btn,
        targetInputEl: target,
        onTranscript: (text) => {
          if (target && text) target.value = text;
        },
      });
    };
  });

  // Bill Guard wiring
  document.getElementById("billCamBtn").onclick = () =>
    window.CameraScanner.open("Scan Bill / Receipt Photo", (file, dataUrl) => {
      billState = { file, sampleId: "" };
      showBillPreview(dataUrl);
      showToast("Bill photo captured! Click Analyze Bill.");
    });
  document.getElementById("billFileInput").onchange = (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    billState = { file: f, sampleId: "" };
    showBillPreview(URL.createObjectURL(f));
  };
  document.getElementById("billClearImg").onclick = clearBillImage;
  document.querySelectorAll("[data-bill-sample]").forEach((btn) => {
    btn.onclick = () => {
      billState = { file: null, sampleId: btn.dataset.billSample };
      showBillPreview(`/samples/${btn.dataset.billSample}`);
      runBillAnalysis();
    };
  });
  document.getElementById("analyzeBillBtn").onclick = runBillAnalysis;

  // Load AP districts for Profile dropdown & Ration Rules
  try {
    const rr = await window.API.get("/api/ration/rules");
    const distEl = document.getElementById("pfDistrict");
    (rr.ap_districts || []).forEach((d) => {
      const opt = document.createElement("option");
      opt.value = d;
      opt.textContent = d;
      distEl.appendChild(opt);
    });
  } catch (_) {}

  // Profile wiring + Top-right Mic Guided Voice Recorder
  populateProfileForm(getProfile());
  document.getElementById("pfHeight").addEventListener("input", updateBmiDisplay);
  document.getElementById("pfWeight").addEventListener("input", updateBmiDisplay);
  document.getElementById("saveProfileBtn").onclick = saveProfile;
  document.getElementById("loadDemoProfileBtn").onclick = () => {
    populateProfileForm({
      name: "Ramesh Kumar",
      age: 52,
      gender: "Male",
      phone: "9876543210",
      height_cm: 168,
      weight_kg: 79,
      blood_group: "B+",
      ration_card_no: "WAP1234567890",
      aadhaar_no: "",
      district: "NTR (Vijayawada)",
      mandal_village: "Ibrahimpatnam / Kondapalli",
      fps_number: "FPS-0614021",
      allergies: "Peanut, Milk",
      diseases: "Diabetes, High BP",
    });
    saveProfile();
    showToast("Demo health & ration profile loaded (stored locally only)!");
  };
  document.getElementById("clearProfileBtn").onclick = () => {
    localStorage.removeItem(PROFILE_KEY);
    localStorage.removeItem(LEGACY_PROFILE_KEY);
    populateProfileForm({});
    showToast("Device profile cleared.");
  };

  setPvLang("en-IN");
  document.getElementById("profileMicBtn").onclick = () => {
    document.getElementById("profileVoicePanel").classList.toggle("hidden");
  };
  document.getElementById("closeProfileVoiceBtn").onclick = () => {
    document.getElementById("profileVoicePanel").classList.add("hidden");
  };
  document.querySelectorAll("[data-pv-lang]").forEach((b) => {
    b.onclick = () => setPvLang(b.dataset.pvLang);
  });
  document.getElementById("pvPlayPromptBtn").onclick = () => {
    const promptText = PROFILE_AI_PROMPTS[pvState.lang] || PROFILE_AI_PROMPTS["en-IN"];
    window.VoiceEngine.speak(promptText, pvState.lang);
  };
  document.getElementById("pvRecordBtn").onclick = function () {
    const langNow = pvState.lang;
    window.VoiceEngine.toggleRecord({
      buttonEl: this,
      targetInputEl: document.getElementById("pvTranscriptBox"),
      langOverride: langNow,
      statusEl: document.getElementById("pvStatusMsg"),
      onTranscript: (text, audioUrl) => {
        if (audioUrl) {
          if (langNow.startsWith("te")) {
            document.getElementById("pvAudioTe").src = audioUrl;
            document.getElementById("pvTeTrackWrap").classList.remove("hidden");
          } else {
            document.getElementById("pvAudioEn").src = audioUrl;
            document.getElementById("pvEnTrackWrap").classList.remove("hidden");
          }
        }
        if (text) {
          document.getElementById("pvTranscriptBox").value = text;
          applyProfileVoiceTranscript();
        }
      },
    });
  };
  document.getElementById("pvApplyBtn").onclick = applyProfileVoiceTranscript;

  // Food & QR Camera Scanner wiring
  document.getElementById("foodCamBtn").onclick = () =>
    window.CameraScanner.open(
      "Scan Product Image, Label, or QR/Barcode",
      (file, dataUrl, detectedCode) => {
        foodState.file = file;
        showFoodPreview(dataUrl);
        if (detectedCode) document.getElementById("foodQrInput").value = detectedCode;
        showToast("Product captured! Running safety check & voice verdict…");
        runFoodAnalysis();
      },
      {
        enableQr: true,
        onQrDetected: (code, file, dataUrl) => {
          document.getElementById("foodQrInput").value = code;
          if (file) foodState.file = file;
          if (dataUrl) showFoodPreview(dataUrl);
          runFoodAnalysis();
        },
      }
    );
  document.getElementById("foodFileInput").onchange = (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    foodState.file = f;
    showFoodPreview(URL.createObjectURL(f));
  };
  document.getElementById("foodClearImg").onclick = clearFoodImage;
  document.getElementById("foodSampleLabelBtn").onclick = () => {
    showFoodPreview("/samples/sample_food_label.png");
    document.getElementById("foodProductName").value = "Choco Peanut Energy Cookies";
    document.getElementById("foodIngredientsText").value = "";
    document.getElementById("foodQrInput").value = "";
    runFoodAnalysis();
  };
  document.getElementById("analyzeFoodBtn").onclick = runFoodAnalysis;

  try {
    const fp = await window.API.get("/api/food/products");
    const sel = document.getElementById("foodSampleSelect");
    fp.products.forEach((p) => {
      const opt = document.createElement("option");
      opt.value = p.name;
      opt.textContent = p.name;
      sel.appendChild(opt);
    });
    sel.onchange = () => {
      if (sel.value) {
        document.getElementById("foodProductName").value = sel.value;
        document.getElementById("foodIngredientsText").value = "";
      }
    };
  } catch (_) {}

  // Ration Guard & Lookup wiring
  document.getElementById("rationLookupBtn").onclick = () => runRationLookup();
  document.getElementById("rationLookupInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") runRationLookup();
  });
  document.getElementById("rationCopyCardBtn").onclick = async () => {
    const val = document.getElementById("rationLookupInput").value.trim();
    if (!val) return showToast("Enter a Ration Card number first.");
    await navigator.clipboard.writeText(val);
    showToast(`Copied card number ${val} for official portal!`);
  };
  document.querySelectorAll("[data-card-sample]").forEach((btn) => {
    btn.onclick = () => runRationLookup(btn.dataset.cardSample);
  });
  document.getElementById("rationShortDemoBtn").onclick = () => {
    document.getElementById("rationCardType").value = "rice_bpl";
    document.getElementById("rationMembers").value = 4;
    document.getElementById("rationRice").value = 16;
    document.getElementById("rationSugar").value = 0.5;
    document.getElementById("rationDal").value = 1.0;
    document.getElementById("rationExtraCash").value = 20;
    runRationCheck();
  };
  document.getElementById("rationFullDemoBtn").onclick = () => {
    document.getElementById("rationCardType").value = "rice_bpl";
    document.getElementById("rationMembers").value = 4;
    document.getElementById("rationRice").value = "";
    document.getElementById("rationSugar").value = "";
    document.getElementById("rationDal").value = "";
    document.getElementById("rationExtraCash").value = 0;
    runRationCheck();
  };
  document.getElementById("checkRationBtn").onclick = runRationCheck;

  // Fair-Price Check wiring
  try {
    const cat = await window.API.get("/api/price/catalog");
    const distSel = document.getElementById("priceDistrict");
    Object.keys(cat.districts).forEach((d) => {
      const o = document.createElement("option");
      o.value = d;
      o.textContent = d;
      distSel.appendChild(o);
    });
    const chips = document.getElementById("priceCatalogChips");
    cat.items.slice(0, 12).forEach((it) => {
      const b = document.createElement("button");
      b.className = "chip-btn";
      b.textContent = `${it.name} (₹${it.benchmark})`;
      b.onclick = () => {
        document.getElementById("priceProduct").value = it.name;
        document.getElementById("priceQuoted").value = it.benchmark;
        runPriceCheck();
      };
      chips.appendChild(b);
    });
  } catch (_) {}

  document.querySelectorAll("[data-price-demo]").forEach((btn) => {
    btn.onclick = () => {
      const [name, p] = btn.dataset.priceDemo.split("|");
      document.getElementById("priceProduct").value = name;
      document.getElementById("priceQuoted").value = p;
      runPriceCheck();
    };
  });
  document.getElementById("checkPriceBtn").onclick = runPriceCheck;

  // Complaint Center wiring
  document.getElementById("draftComplaintBtn").onclick = runComplaintDraft;
  loadComplaintHistory();

  // Floating Aha AI Robot Voice Chatbox wiring
  const ahaBox = document.getElementById("ahaChatBox");
  document.getElementById("ahaFabBtn").onclick = () => {
    ahaBox.classList.toggle("hidden");
    if (!ahaHistoryLoaded && !ahaBox.classList.contains("hidden")) {
      ahaHistoryLoaded = true;
      const lang = document.getElementById("ahaLangSelect").value;
      const welcome =
        lang === "te-IN"
          ? "నమస్కారం! నేను ఆహా (Aha). బిల్లులు, ఫుడ్/QR ఆరోగ్య తనిఖీ, రేషన్ కోటా, ధరలు లేదా ఫిర్యాదుల గురించి మీ సందేహాలను వాయిస్ లేదా టెక్స్ట్‌తో అడగండి!"
          : lang === "tenglish"
          ? "Namaskaram! Nenu Aha. Bills, food/QR scan, ration quota, prices leda complaints gurinchi voice leda text lo adagandi!"
          : "Hello! I am Aha, your Praja Connect AI voice assistant. Ask any doubt about bills, food/QR health checks, ration quotas, prices, or complaints!";
      appendAhaMsg("bot", welcome, lang);
    }
  };
  document.getElementById("ahaCloseBtn").onclick = () => ahaBox.classList.add("hidden");
  document.getElementById("ahaSendBtn").onclick = () => sendAhaMessage();
  document.getElementById("ahaInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") sendAhaMessage();
  });
  document.getElementById("ahaMicBtn").onclick = function () {
    const langNow = document.getElementById("ahaLangSelect").value;
    window.VoiceEngine.toggleRecord({
      buttonEl: this,
      targetInputEl: document.getElementById("ahaInput"),
      langOverride: langNow,
      onTranscript: (text) => {
        if (text) sendAhaMessage(text);
      },
    });
  };
  document.querySelectorAll("[data-aha-q]").forEach((btn) => {
    btn.onclick = () => sendAhaMessage(btn.dataset.ahaQ);
  });
}

document.addEventListener("DOMContentLoaded", initApp);
