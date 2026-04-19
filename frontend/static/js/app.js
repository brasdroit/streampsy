const API = "";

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

function oceanColor(key) {
  return { openness: "bg-blue-500", conscientiousness: "bg-green-500", extraversion: "bg-yellow-500", agreeableness: "bg-pink-500", neuroticism: "bg-red-500" }[key] || "bg-gray-500";
}

function scoreToPercent(v) { return Math.round(Math.max(0, Math.min(1, v)) * 100); }

function renderAccountCard(acc) {
  const hasProfile = acc.has_profile;
  const livesCount = acc.sessions_count;
  const liveNow = acc.is_live_now;
  return `
    <div class="account-card bg-gray-900 border ${liveNow ? "border-red-500/60" : "border-gray-800"} rounded-xl p-5 cursor-pointer relative overflow-hidden" onclick="openProfile('${acc.id}')">
      ${liveNow ? '<div class="absolute inset-0 bg-red-500/5 pointer-events-none"></div>' : ""}
      <div class="flex items-start justify-between mb-3">
        <div>
          <div class="font-semibold text-white flex items-center gap-2">
            @${acc.tiktok_username}
            ${liveNow ? '<span class="inline-flex items-center gap-1 text-xs font-bold text-red-400 bg-red-500/15 px-2 py-0.5 rounded-full animate-pulse">● EN LIVE</span>' : ""}
          </div>
          ${acc.display_name !== acc.tiktok_username ? `<div class="text-xs text-gray-500 mt-0.5">${acc.display_name || ""}</div>` : ""}
        </div>
        <div class="flex gap-2 items-center">
          ${acc.is_monitored ? '<span class="badge-live text-xs text-green-400 bg-green-400/10 px-2 py-0.5 rounded-full">● actif</span>' : '<span class="text-xs text-gray-600 bg-gray-800 px-2 py-0.5 rounded-full">pause</span>'}
        </div>
      </div>
      <div class="text-xs text-gray-500 mb-4">${livesCount} live${livesCount > 1 ? "s" : ""} enregistré${livesCount > 1 ? "s" : ""}</div>
      ${hasProfile && livesCount > 0 ? '<div class="text-xs text-violet-400">Profil psychologique disponible →</div>' : '<div class="text-xs text-gray-600">En attente de lives...</div>'}
      <div class="flex gap-2 mt-4 pt-4 border-t border-gray-800">
        <button onclick="event.stopPropagation(); toggleMonitor('${acc.id}', ${acc.is_monitored})"
          class="flex-1 text-xs py-1.5 rounded-lg transition ${acc.is_monitored ? "bg-gray-700 hover:bg-gray-600 text-gray-300" : "bg-violet-600/20 hover:bg-violet-600/40 text-violet-400"}">
          ${acc.is_monitored ? "Mettre en pause" : "Reprendre"}
        </button>
        <button onclick="event.stopPropagation(); deleteAccount('${acc.id}', '${acc.tiktok_username}')"
          class="text-xs px-3 py-1.5 rounded-lg bg-red-900/20 hover:bg-red-900/40 text-red-400 transition">
          Supprimer
        </button>
      </div>
    </div>`;
}

function openProfile(id) {
  window.location.href = `/profile/${id}`;
}

async function toggleMonitor(id, current) {
  await api(`/api/accounts/${id}/toggle`, { method: "PATCH" });
  loadAccounts();
}

async function deleteAccount(id, username) {
  if (!confirm(`Supprimer @${username} et toutes ses données ?`)) return;
  await api(`/api/accounts/${id}`, { method: "DELETE" });
  loadAccounts();
}

async function loadAccounts() {
  const accounts = await api("/api/accounts/");
  const grid = document.getElementById("accountsGrid");

  if (accounts.length === 0) {
    grid.innerHTML = `<div class="col-span-3 text-gray-600 text-sm py-8 text-center">
      Aucun compte en observation.<br>
      <span class="text-gray-700">Cliquez sur "+ Ajouter un compte" pour commencer.</span>
    </div>`;
  } else {
    grid.innerHTML = accounts.map(renderAccountCard).join("");
  }

  // Stats
  document.getElementById("statAccounts").textContent = accounts.filter(a => a.is_monitored).length;
  const sessions = await api("/api/sessions/");
  document.getElementById("statSessions").textContent = sessions.length;
  document.getElementById("statProfiles").textContent = accounts.filter(a => a.has_profile).length;
  scheduleRefresh(accounts);
}

// Modal add
document.getElementById("btnAddAccount").onclick = () => {
  document.getElementById("modalAdd").classList.remove("hidden");
  document.getElementById("inputUsername").value = "";
  document.getElementById("addError").classList.add("hidden");
  document.getElementById("inputUsername").focus();
};

document.getElementById("btnCancelAdd").onclick = () => {
  document.getElementById("modalAdd").classList.add("hidden");
};

document.getElementById("btnConfirmAdd").onclick = async () => {
  const username = document.getElementById("inputUsername").value.trim();
  if (!username) return;
  const errEl = document.getElementById("addError");
  errEl.classList.add("hidden");
  try {
    await api("/api/accounts/", {
      method: "POST",
      body: JSON.stringify({ tiktok_username: username }),
    });
    document.getElementById("modalAdd").classList.add("hidden");
    loadAccounts();
  } catch (e) {
    errEl.textContent = e.message;
    errEl.classList.remove("hidden");
  }
};

document.getElementById("inputUsername").addEventListener("keydown", (e) => {
  if (e.key === "Enter") document.getElementById("btnConfirmAdd").click();
});

document.getElementById("modalAdd").addEventListener("click", (e) => {
  if (e.target === document.getElementById("modalAdd"))
    document.getElementById("modalAdd").classList.add("hidden");
});

// Init + Auto-refresh adaptatif
let _refreshTimer = null;
function scheduleRefresh(accounts) {
  if (_refreshTimer) clearTimeout(_refreshTimer);
  const hasLive = accounts && accounts.some(a => a.is_live_now);
  _refreshTimer = setTimeout(() => loadAccounts(), hasLive ? 15000 : 30000);
}
loadAccounts();
