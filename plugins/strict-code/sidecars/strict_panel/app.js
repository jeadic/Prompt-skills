(function () {
  const lockCard = document.getElementById('lockCard');
  const lockBadge = document.getElementById('lockBadge');
  const lockDesc = document.getElementById('lockDesc');
  const toggleBtn = document.getElementById('toggleLockBtn');
  const searchInput = document.getElementById('searchInput');
  const extraPrompt = document.getElementById('extraPrompt');
  const toastEl = document.getElementById('statusToast');
  const skillsContainer = document.getElementById('skillsContainer');

  let state = { conversationId: 'default', locked: false, categories: [] };
  let lastSkillsSig = '';

  function apiFetch(url, options) {
    if (window.sidecar && typeof window.sidecar.fetch === 'function') {
      return window.sidecar.fetch(url, options);
    }
    return fetch(url, options);
  }

  function showToast(msg, isError) {
    toastEl.textContent = msg;
    toastEl.style.color = isError ? '#f87171' : '#34d399';
    if (msg) {
      setTimeout(() => {
        if (toastEl.textContent === msg) toastEl.textContent = '';
      }, 3500);
    }
  }

  function renderLock() {
    const locked = Boolean(state.locked);
    lockCard.classList.toggle('is-locked', locked);
    lockBadge.className = 'badge ' + (locked ? 'is-locked' : 'is-open');
    lockBadge.textContent = locked ? 'BLOQUEADO' : 'LIBRE';
    lockDesc.textContent = locked
      ? 'Strict-Code activo: write_file y edit_file bloqueados hasta desbloquear.'
      : 'Modo normal: la IA puede editar archivos cuando se lo pidas.';
    toggleBtn.classList.toggle('is-locked', locked);
    toggleBtn.textContent = locked ? 'Desbloquear Código (unlock-code)' : 'Bloquear Código (strict-code)';
  }

  async function launchSkill(skillName) {
    const extra = extraPrompt.value.trim();
    const msg = extra
      ? `Usa la skill \`${skillName}\`: ${extra}`
      : `Usa la skill \`${skillName}\``;

    if (window.sidecar?.agent?.sendMessage && state.conversationId !== 'default') {
      try {
        await window.sidecar.agent.sendMessage(msg, state.conversationId);
        showToast(`Lanzada: ${skillName}`, false);
        extraPrompt.value = '';
        return;
      } catch (err) {
        showToast(`Error enviando al chat (${err.message}); copiado al portapapeles`, true);
      }
    }
    try {
      await navigator.clipboard.writeText(msg);
      showToast(`Copiado: ${msg}`, false);
    } catch {
      showToast(msg, false);
    }
  }

  function renderSkills() {
    const q = searchInput.value.trim().toLowerCase();
    skillsContainer.replaceChildren();

    for (const cat of state.categories) {
      const filtered = cat.skills.filter((s) =>
        !q || s.name.toLowerCase().includes(q) || s.description.toLowerCase().includes(q) || cat.name.toLowerCase().includes(q)
      );
      if (!filtered.length) continue;

      const box = document.createElement('div');
      box.className = 'cat-group';

      const title = document.createElement('h3');
      title.className = 'cat-title';
      title.textContent = cat.name;
      box.appendChild(title);

      const grid = document.createElement('div');
      grid.className = 'skill-grid';

      for (const skill of filtered) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'skill-btn';
        btn.textContent = skill.name;
        btn.title = skill.description || skill.name;
        btn.addEventListener('click', () => launchSkill(skill.name));
        grid.appendChild(btn);
      }

      box.appendChild(grid);
      skillsContainer.appendChild(box);
    }
  }

  async function refreshState() {
    const conv = window.sidecar?.conversationId || '';
    const qs = conv ? `?conversationId=${encodeURIComponent(conv)}` : '';
    const res = await apiFetch(`/api/state${qs}`, { method: 'GET' });
    state = await res.json();
    const nextSig = JSON.stringify(state.categories);
    renderLock();
    if (nextSig !== lastSkillsSig) {
      lastSkillsSig = nextSig;
      renderSkills();
    }
  }

  toggleBtn.addEventListener('click', async () => {
    const next = !state.locked;
    const res = await apiFetch('/api/strict', {
      method: 'POST',
      body: JSON.stringify({ conversationId: state.conversationId, active: next }),
    });
    const updated = await res.json();
    state.locked = Boolean(updated.locked);
    renderLock();
    showToast(state.locked ? 'Strict-Code activado' : 'Strict-Code desbloqueado', false);
  });

  searchInput.addEventListener('input', renderSkills);

  refreshState();
  setInterval(refreshState, 3000);
})();
