const API = "";
const accountId = location.pathname.split("/").pop();

async function api(path, opts = {}) {
  const r = await fetch(API + path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!r.ok) {
    const err = await r.json().catch(() => ({ detail: r.statusText }));
    throw new Error(err.detail || r.statusText);
  }
  return r.status === 204 ? null : r.json();
}

function oceanLabel(key) {
  return { openness: "Ouverture", conscientiousness: "Conscienciosité", extraversion: "Extraversion", agreeableness: "Agréabilité", neuroticism: "Névrosisme" }[key] || key;
}

function oceanDesc(key) {
  return {
    openness: "curiosité, créativité, ouverture aux nouvelles expériences",
    conscientiousness: "rigueur, organisation, autodiscipline",
    extraversion: "sociabilité, assertivité, énergie dans les interactions",
    agreeableness: "coopération, empathie, bienveillance",
    neuroticism: "instabilité émotionnelle, anxiété, réactivité au stress"
  }[key] || "";
}

function oceanColor(key) {
  return { openness: "#3b82f6", conscientiousness: "#22c55e", extraversion: "#eab308", agreeableness: "#ec4899", neuroticism: "#ef4444" }[key] || "#6b7280";
}

function confidenceLabel(v) {
  if (v < 0.2) return "très faible (1 live)";
  if (v < 0.4) return "faible";
  if (v < 0.6) return "modérée";
  if (v < 0.8) return "bonne";
  return "élevée";
}

function renderOcean(profile) {
  const keys = ["openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"];
  return keys.map(k => {
    const val = profile.ocean[k];
    const pct = Math.round(val * 100);
    const color = oceanColor(k);
    return `
      <div class="mb-4">
        <div class="flex justify-between items-baseline mb-1">
          <span class="text-sm font-medium text-gray-200">${oceanLabel(k)}</span>
          <span class="text-sm font-bold" style="color:${color}">${pct}%</span>
        </div>
        <div class="text-xs text-gray-600 mb-1.5">${oceanDesc(k)}</div>
        <div class="h-2 bg-gray-800 rounded-full overflow-hidden">
          <div class="h-full rounded-full ocean-bar" style="width:${pct}%; background:${color}"></div>
        </div>
      </div>`;
  }).join("");
}

function renderTriggers(triggers) {
  if (!triggers || triggers.length === 0) return '<p class="text-gray-600 text-sm">Aucun déclencheur identifié.</p>';
  return triggers.map(t => `
    <div class="bg-gray-800 rounded-lg p-3 mb-2">
      <div class="flex items-start gap-2">
        <span class="text-red-400 text-xs mt-0.5">⚡</span>
        <div>
          <div class="text-sm font-medium text-gray-200">${t.trigger || t}</div>
          ${t.reaction ? `<div class="text-xs text-gray-500 mt-0.5">→ ${t.reaction}</div>` : ""}
        </div>
      </div>
    </div>`).join("");
}

function statusLabel(status) {
  return { done: "analysé", processing: "en cours...", recording: "en live", recorded: "audio prêt", error: "erreur" }[status] || status;
}

function renderSessions(sessions) {
  if (!sessions || sessions.length === 0) return '<p class="text-gray-600 text-sm">Aucun live enregistré.</p>';
  return sessions.map(s => {
    const date = new Date(s.started_at).toLocaleDateString("fr-FR", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
    const dur = s.duration_seconds ? `${Math.round(s.duration_seconds / 60)} min` : "—";
    const statusColor = { done: "text-green-400", processing: "text-yellow-400 animate-pulse", recording: "text-blue-400", recorded: "text-violet-400", error: "text-red-400" }[s.status] || "text-gray-400";
    const canAnalyze = s.status === "recorded" || (s.status === "error" && !s.has_analysis);
    return `
      <div class="bg-gray-800 rounded-lg p-4 mb-3" id="session-${s.id}">
        <div class="flex items-start justify-between mb-2">
          <div class="text-sm text-gray-300">${date}</div>
          <div class="flex items-center gap-2">
            <span class="text-xs ${statusColor}">${statusLabel(s.status)}</span>
            <span class="text-xs text-gray-600">${dur}</span>
          </div>
        </div>
        ${s.summary ? `<p class="text-sm text-gray-400 mb-2">${s.summary}</p>` : ""}
        ${s.emotion_dominant ? `<span class="text-xs bg-violet-900/30 text-violet-400 px-2 py-0.5 rounded-full">${s.emotion_dominant}</span>` : ""}
        ${s.topics && s.topics.length ? `<div class="flex flex-wrap gap-1 mt-2">${s.topics.map(t => `<span class="text-xs bg-gray-700 text-gray-400 px-2 py-0.5 rounded">${t}</span>`).join("")}</div>` : ""}
        <div class="mt-3 flex gap-2">
          ${canAnalyze ? `
          <button onclick="analyzeSession('${s.id}', this)"
            class="flex-1 text-xs px-3 py-1.5 rounded-lg bg-violet-600/20 hover:bg-violet-600/40 text-violet-400 transition">
            ✦ Analyser ce live
          </button>` : ""}
          ${s.status === "recorded" || s.status === "done" ? `
          <button onclick="togglePlayer('${s.id}', this)"
            class="text-xs px-3 py-1.5 rounded-lg bg-gray-700 hover:bg-gray-600 text-gray-300 transition">
            ▶ Écouter
          </button>` : ""}
        </div>
        <div id="player-${s.id}" class="hidden mt-2">
          <audio controls class="w-full h-8" style="filter: invert(0.9) hue-rotate(180deg);">
            <source src="/api/sessions/${s.id}/audio" type="audio/mpeg">
          </audio>
        </div>
      </div>`;
  }).join("");
}

function togglePlayer(sessionId, btn) {
  const player = document.getElementById(`player-${sessionId}`);
  if (player.classList.contains("hidden")) {
    player.classList.remove("hidden");
    btn.textContent = "■ Fermer";
    btn.className = "text-xs px-3 py-1.5 rounded-lg bg-gray-600 text-gray-300 transition";
  } else {
    player.classList.add("hidden");
    const audio = player.querySelector("audio");
    audio.pause();
    btn.textContent = "▶ Écouter";
    btn.className = "text-xs px-3 py-1.5 rounded-lg bg-gray-700 hover:bg-gray-600 text-gray-300 transition";
  }
}

async function analyzeSession(sessionId, btn) {
  btn.disabled = true;
  btn.textContent = "Lancement de l'analyse...";
  btn.className = btn.className.replace("hover:bg-violet-600/40", "").replace("bg-violet-600/20", "bg-violet-600/10");
  try {
    await api(`/api/sessions/${sessionId}/analyze`, { method: "POST" });
    btn.textContent = "Analyse en cours... (rafraîchis dans 1-2 min)";
    btn.className = "mt-3 text-xs px-3 py-1.5 rounded-lg bg-yellow-900/20 text-yellow-400 w-full cursor-default";
    // Rafraîchir la page dans 90s pour voir le résultat
    setTimeout(() => loadProfile(), 90000);
  } catch (e) {
    btn.disabled = false;
    btn.textContent = `Erreur : ${e.message}`;
    btn.className = "mt-3 text-xs px-3 py-1.5 rounded-lg bg-red-900/20 text-red-400 w-full";
  }
}

async function loadProfile() {
  const main = document.getElementById("profileMain");
  try {
    const [profile, sessions] = await Promise.all([
      api(`/api/profiles/${accountId}`),
      api(`/api/sessions/?account_id=${accountId}`),
    ]);

    document.title = `@${profile.tiktok_username} — Streampsy`;
    document.getElementById("navUsername").textContent = `@${profile.tiktok_username}`;

    const confidence = confidenceLabel(profile.ocean.confidence);
    const analyzedCount = profile.sessions_analyzed;

    main.innerHTML = `
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">

        <!-- Colonne gauche : OCEAN + identité -->
        <div class="lg:col-span-1 space-y-6">

          <!-- En-tête compte -->
          <div class="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <div class="text-2xl font-bold text-white mb-0.5">@${profile.tiktok_username}</div>
            ${profile.display_name ? `<div class="text-sm text-gray-500">${profile.display_name}</div>` : ""}
            <div class="mt-3 text-xs text-gray-600">${analyzedCount} live${analyzedCount > 1 ? "s" : ""} analysé${analyzedCount > 1 ? "s" : ""} · confiance ${confidence}</div>
            ${analyzedCount === 0 ? `<div class="mt-3 text-xs text-yellow-600 bg-yellow-900/20 rounded-lg p-2">En attente du premier live pour construire le profil.</div>` : ""}
          </div>

          <!-- OCEAN -->
          <div class="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <h3 class="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-4">Big Five (OCEAN)</h3>
            ${renderOcean(profile)}
            <div class="mt-3 text-xs text-gray-700">Confiance : ${confidence}</div>
          </div>

          <!-- Valeurs -->
          ${profile.core_values && profile.core_values.length ? `
          <div class="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <h3 class="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-3">Valeurs profondes</h3>
            <div class="flex flex-wrap gap-2">
              ${profile.core_values.map(v => `<span class="text-sm bg-violet-900/30 text-violet-300 px-3 py-1 rounded-full">${v}</span>`).join("")}
            </div>
          </div>` : ""}

        </div>

        <!-- Colonne droite : analyse qualitative -->
        <div class="lg:col-span-2 space-y-6">

          <!-- Narratif -->
          ${profile.narrative ? `
          <div class="bg-violet-900/20 border border-violet-800/30 rounded-xl p-5">
            <h3 class="text-sm font-semibold text-violet-400 uppercase tracking-wider mb-3">Synthèse psychologique</h3>
            <p class="text-gray-200 leading-relaxed">${profile.narrative}</p>
          </div>` : ""}

          <!-- Guide d'interaction -->
          ${profile.interaction_guide ? `
          <div class="bg-green-900/10 border border-green-800/20 rounded-xl p-5">
            <h3 class="text-sm font-semibold text-green-400 uppercase tracking-wider mb-3">Guide d'interaction</h3>
            <p class="text-gray-200 leading-relaxed whitespace-pre-line">${profile.interaction_guide}</p>
          </div>` : ""}

          <!-- 2 colonnes : style comm + patterns émotionnels -->
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            ${profile.communication_style ? `
            <div class="bg-gray-900 border border-gray-800 rounded-xl p-5">
              <h3 class="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-3">Style de communication</h3>
              <p class="text-sm text-gray-300 leading-relaxed">${profile.communication_style}</p>
            </div>` : ""}

            ${profile.emotional_patterns ? `
            <div class="bg-gray-900 border border-gray-800 rounded-xl p-5">
              <h3 class="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-3">Patterns émotionnels</h3>
              <p class="text-sm text-gray-300 leading-relaxed">${profile.emotional_patterns}</p>
            </div>` : ""}
          </div>

          <!-- Déclencheurs -->
          ${profile.triggers && profile.triggers.length ? `
          <div class="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <h3 class="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-3">Déclencheurs émotionnels</h3>
            ${renderTriggers(profile.triggers)}
          </div>` : ""}

          <!-- Forces / Vulnérabilités -->
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            ${profile.strengths && profile.strengths.length ? `
            <div class="bg-gray-900 border border-gray-800 rounded-xl p-5">
              <h3 class="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-3">Forces</h3>
              <ul class="space-y-1">${profile.strengths.map(s => `<li class="text-sm text-gray-300 flex gap-2"><span class="text-green-400">+</span>${s}</li>`).join("")}</ul>
            </div>` : ""}

            ${profile.vulnerabilities && profile.vulnerabilities.length ? `
            <div class="bg-gray-900 border border-gray-800 rounded-xl p-5">
              <h3 class="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-3">Vulnérabilités</h3>
              <ul class="space-y-1">${profile.vulnerabilities.map(v => `<li class="text-sm text-gray-300 flex gap-2"><span class="text-red-400">−</span>${v}</li>`).join("")}</ul>
            </div>` : ""}
          </div>

          <!-- Lives -->
          <div class="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <h3 class="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-4">Historique des lives (${sessions.length})</h3>
            ${renderSessions(sessions)}
          </div>

        </div>
      </div>`;

  } catch (e) {
    main.innerHTML = `<div class="text-red-400">Erreur : ${e.message}</div>`;
  }
}

loadProfile();
