"use strict";

const LABELS_VINCULO = {
  graduacao: "Graduação",
  pos_graduacao: "Pós-Graduação",
  docente: "Docente",
};

const LABELS_TIPO = {
  modulo_aquisicao: "Módulo de Aquisição",
  acelerometro: "Acelerômetro",
  martelo_impacto: "Martelo de Impacto",
  cabo: "Cabo",
  notebook: "Notebook",
};

const LABELS_SITUACAO_EQ = {
  disponivel: ["Disponível", "badge-green"],
  em_manutencao: ["Em Manutenção", "badge-yellow"],
  inativo: ["Inativo", "badge-red"],
};

const LABELS_SITUACAO_RES = {
  ativa: ["Ativa", "badge-blue"],
  concluida: ["Concluída", "badge-green"],
  cancelada: ["Cancelada", "badge-gray"],
};

const state = {
  usuarios: [],
  equipamentos: [],
  reservas: [],
  ensaios: [],
};

// ---------------------------------------------------------------------------
// UTILITÁRIOS
// ---------------------------------------------------------------------------
function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function formatDateTime(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function badgeSituacaoEq(sit) {
  const [label, cls] = LABELS_SITUACAO_EQ[sit] || [sit, "badge-gray"];
  return `<span class="badge ${cls}">${escapeHtml(label)}</span>`;
}

function badgeSituacaoRes(sit) {
  const [label, cls] = LABELS_SITUACAO_RES[sit] || [sit, "badge-gray"];
  return `<span class="badge ${cls}">${escapeHtml(label)}</span>`;
}

function showAlert(message, type = "info") {
  const container = document.getElementById("alertContainer");
  const el = document.createElement("div");
  el.className = `alert alert-${type}`;
  el.innerHTML = `<span>${escapeHtml(message)}</span><button aria-label="Fechar">&times;</button>`;
  el.querySelector("button").addEventListener("click", () => el.remove());
  container.prepend(el);
  setTimeout(() => el.remove(), 7000);
}

async function apiFetch(url, options = {}) {
  const opts = {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  };
  const resp = await fetch(url, opts);
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.erro || `Erro HTTP ${resp.status}`);
  }
  return data;
}

// ---------------------------------------------------------------------------
// NAVEGAÇÃO POR ABAS
// ---------------------------------------------------------------------------
function switchTab(tabName) {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  });
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });
  if (tabName === "painel") loadDashboard();
  if (tabName === "historico") loadHistorico();
}
window.switchTab = switchTab;

// ---------------------------------------------------------------------------
// PAINEL
// ---------------------------------------------------------------------------
async function loadDashboard() {
  try {
    const data = await apiFetch("/api/dashboard");
    const r = data.resumo;
    document.getElementById("kpiEquipDisp").textContent = `${r.equipamentos_disponiveis}/${r.total_equipamentos}`;
    document.getElementById("kpiEquipSub").textContent = `${r.equipamentos_manutencao} em manutenção`;
    document.getElementById("kpiReservasAtivas").textContent = r.reservas_ativas;
    document.getElementById("kpiEnsaios").textContent = r.total_ensaios;
    document.getElementById("kpiResultados").textContent = r.total_resultados;
    document.getElementById("kpiUsuariosSub").textContent = `${r.usuarios_ativos} usuários cadastrados`;

    const resBody = document.getElementById("painelReservasBody");
    if (!data.proximas_reservas.length) {
      resBody.innerHTML = `<tr><td colspan="4" class="muted center">Nenhuma reserva ativa no momento.</td></tr>`;
    } else {
      resBody.innerHTML = data.proximas_reservas
        .map(
          (item) => `
          <tr>
            <td><strong>#${item.id_reserva}</strong></td>
            <td>${formatDateTime(item.data_hora_inicio)}<br><small class="muted">até ${formatDateTime(item.data_hora_fim)}</small></td>
            <td>${escapeHtml(item.usuario_nome)}<br><small class="muted">${escapeHtml(LABELS_VINCULO[item.usuario_vinculo] || item.usuario_vinculo)}</small></td>
            <td>${escapeHtml(item.equipamentos || "—")}</td>
          </tr>`
        )
        .join("");
    }

    const ensBody = document.getElementById("painelEnsaiosBody");
    if (!data.ultimos_ensaios.length) {
      ensBody.innerHTML = `<tr><td colspan="4" class="muted center">Nenhum ensaio registrado ainda.</td></tr>`;
    } else {
      ensBody.innerHTML = data.ultimos_ensaios
        .map(
          (item) => `
          <tr>
            <td>${formatDateTime(item.data_ensaio)}</td>
            <td>${escapeHtml(item.corpo_prova)}</td>
            <td>${escapeHtml(item.responsavel)}</td>
            <td><span class="badge badge-blue">${item.qtd_resultados}</span></td>
          </tr>`
        )
        .join("");
    }
  } catch (err) {
    showAlert(`Erro ao carregar painel: ${err.message}`, "error");
  }
}

// ---------------------------------------------------------------------------
// USUÁRIOS
// ---------------------------------------------------------------------------
async function loadUsuarios() {
  const vinculo = document.getElementById("filtroUsuarioVinculo").value;
  const qs = new URLSearchParams();
  if (vinculo) qs.set("vinculo", vinculo);

  const lista = await apiFetch(`/api/usuarios?${qs.toString()}`);
  const listaCompleta = !vinculo ? lista : await apiFetch("/api/usuarios");
  state.usuarios = listaCompleta;

  const tbody = document.getElementById("usuariosBody");
  if (!lista.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="muted center">Nenhum usuário encontrado.</td></tr>`;
  } else {
    tbody.innerHTML = lista
      .map((u) => {
        const sitBadge = u.ativo
          ? `<span class="badge badge-green">Ativo</span>`
          : `<span class="badge badge-red">Inativo</span>`;
        const acaoBtn = u.ativo
          ? `<button class="btn btn-sm btn-danger" onclick="alterarAtivoUsuario(${u.id_usuario}, false)">Desativar</button>`
          : `<button class="btn btn-sm btn-success" onclick="alterarAtivoUsuario(${u.id_usuario}, true)">Reativar</button>`;
        return `
        <tr>
          <td>#${u.id_usuario}</td>
          <td><strong>${escapeHtml(u.nome)}</strong></td>
          <td>${escapeHtml(u.email)}</td>
          <td><span class="badge badge-blue">${escapeHtml(LABELS_VINCULO[u.vinculo] || u.vinculo)}</span></td>
          <td>${escapeHtml(u.orientador_projeto || "—")}</td>
          <td>${sitBadge}</td>
          <td><div class="actions-cell">${acaoBtn}</div></td>
        </tr>`;
      })
      .join("");
  }

  // Atualiza selects que dependem de usuários preservando filtros ativos
  const optionsHtml = state.usuarios
    .map((u) => {
      const sufixo = u.ativo ? "" : " [Inativo]";
      return `<option value="${u.id_usuario}">${escapeHtml(u.nome)} (${LABELS_VINCULO[u.vinculo] || u.vinculo})${sufixo}</option>`;
    })
    .join("");
  const resUsuarioEl = document.getElementById("resUsuario");
  const prevResUsuario = resUsuarioEl.value;
  resUsuarioEl.innerHTML = `<option value="">Selecione um usuário...</option>${optionsHtml}`;
  resUsuarioEl.value = prevResUsuario;

  const filtroResUsuarioEl = document.getElementById("filtroReservaUsuario");
  const prevFiltroResUsuario = filtroResUsuarioEl.value;
  filtroResUsuarioEl.innerHTML = `<option value="">Todos os usuários</option>${optionsHtml}`;
  filtroResUsuarioEl.value = prevFiltroResUsuario;

  const histUsuarioEl = document.getElementById("histUsuario");
  const prevHistUsuario = histUsuarioEl.value;
  histUsuarioEl.innerHTML = `<option value="">Todos</option>${optionsHtml}`;
  histUsuarioEl.value = prevHistUsuario;
}

async function alterarAtivoUsuario(idUsuario, novoAtivo) {
  try {
    await apiFetch(`/api/usuarios/${idUsuario}/ativo`, {
      method: "PATCH",
      body: JSON.stringify({ ativo: novoAtivo }),
    });
    showAlert(
      `Usuário #${idUsuario} ${novoAtivo ? "reativado" : "desativado"} com sucesso no PostgreSQL.`,
      "success"
    );
    await refreshAll();
  } catch (err) {
    showAlert(err.message, "error");
  }
}
window.alterarAtivoUsuario = alterarAtivoUsuario;

// ---------------------------------------------------------------------------
// EQUIPAMENTOS E DISPONIBILIDADE
// ---------------------------------------------------------------------------
async function loadEquipamentos() {
  const tipo = document.getElementById("filtroEqTipo").value;
  const situacao = document.getElementById("filtroEqSituacao").value;
  const qs = new URLSearchParams();
  if (tipo) qs.set("tipo", tipo);
  if (situacao) qs.set("situacao", situacao);

  const lista = await apiFetch(`/api/equipamentos?${qs.toString()}`);
  const listaCompleta = !tipo && !situacao ? lista : await apiFetch("/api/equipamentos");
  state.equipamentos = listaCompleta;
  renderEquipPicker(listaCompleta);
  const histEqEl = document.getElementById("histEquipamento");
  const prevHistEq = histEqEl.value;
  const eqOpts = listaCompleta
    .map((e) => `<option value="${e.id_equipamento}">${escapeHtml(e.identificacao)} — ${escapeHtml(e.modelo)}</option>`)
    .join("");
  histEqEl.innerHTML = `<option value="">Todos</option>${eqOpts}`;
  histEqEl.value = prevHistEq;

  const tbody = document.getElementById("equipamentosBody");
  if (!lista.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="muted center">Nenhum equipamento encontrado.</td></tr>`;
    return;
  }

  tbody.innerHTML = lista
    .map(
      (e) => `
      <tr>
        <td><strong>${escapeHtml(e.identificacao)}</strong></td>
        <td>${escapeHtml(LABELS_TIPO[e.tipo] || e.tipo)}</td>
        <td>${escapeHtml(e.modelo)}${e.observacoes ? `<br><small class="muted">${escapeHtml(e.observacoes)}</small>` : ""}</td>
        <td><span class="code-path">${escapeHtml(e.numero_serie)}</span></td>
        <td>${e.total_usos}</td>
        <td>${badgeSituacaoEq(e.situacao)}</td>
        <td>
          <select class="eq-status-select" data-id="${e.id_equipamento}" aria-label="Alterar situação de ${escapeHtml(e.identificacao)}">
            <option value="disponivel" ${e.situacao === "disponivel" ? "selected" : ""}>Disponível</option>
            <option value="em_manutencao" ${e.situacao === "em_manutencao" ? "selected" : ""}>Em Manutenção</option>
            <option value="inativo" ${e.situacao === "inativo" ? "selected" : ""}>Inativo</option>
          </select>
        </td>
      </tr>`
    )
    .join("");

  tbody.querySelectorAll(".eq-status-select").forEach((sel) => {
    sel.addEventListener("change", async (ev) => {
      const id = ev.target.dataset.id;
      const novaSit = ev.target.value;
      try {
        const atualizado = await apiFetch(`/api/equipamentos/${id}/situacao`, {
          method: "PATCH",
          body: JSON.stringify({ situacao: novaSit }),
        });
        if (atualizado.reservas_ativas_afetadas > 0) {
          showAlert(
            `Situação atualizada para '${novaSit}'. Atenção: há ${atualizado.reservas_ativas_afetadas} reserva(s) ativa(s) utilizando este equipamento.`,
            "info"
          );
        } else {
          showAlert("Situação do equipamento atualizada no PostgreSQL.", "success");
        }
        await refreshAll();
      } catch (err) {
        showAlert(err.message, "error");
        await loadEquipamentos();
      }
    });
  });
}

function renderEquipPicker(equipamentos, disponibilidadeInfo = null) {
  const grid = document.getElementById("equipCheckboxGrid");
  const selectedIds = new Set(
    Array.from(grid.querySelectorAll("input[type='checkbox']:checked")).map((c) => Number(c.value))
  );

  const items = disponibilidadeInfo || equipamentos;
  if (!items.length) {
    grid.innerHTML = `<p class="muted">Nenhum equipamento cadastrado.</p>`;
    return;
  }

  grid.innerHTML = items
    .map((e) => {
      const hasDispCheck = disponibilidadeInfo !== null;
      const livre = hasDispCheck ? e.disponivel_no_periodo : e.situacao === "disponivel";
      const disabledAttr = livre ? "" : "disabled";
      const checkedAttr = livre && selectedIds.has(e.id_equipamento) ? "checked" : "";

      let aviso = "";
      if (e.situacao !== "disponivel") {
        aviso = `<div class="equip-option-conflict">Indisponível (${LABELS_SITUACAO_EQ[e.situacao]?.[0] || e.situacao})</div>`;
      } else if (hasDispCheck && e.reserva_conflitante_id) {
        aviso = `<div class="equip-option-conflict">Ocupado na Reserva #${e.reserva_conflitante_id} (${escapeHtml(e.reservado_por)}: ${formatDateTime(e.conflito_inicio)} – ${formatDateTime(e.conflito_fim)})</div>`;
      } else if (hasDispCheck) {
        aviso = `<div class="equip-option-meta" style="color:#0f6b43;font-weight:600;">Livre no período selecionado</div>`;
      }

      return `
        <label class="equip-option ${livre ? "" : "unavailable"}">
          <input type="checkbox" name="equip_ids" value="${e.id_equipamento}" ${disabledAttr} ${checkedAttr} />
          <div>
            <div class="equip-option-title">${escapeHtml(e.identificacao)} • ${escapeHtml(LABELS_TIPO[e.tipo] || e.tipo)}</div>
            <div class="equip-option-meta">${escapeHtml(e.modelo)}</div>
            ${aviso}
          </div>
        </label>`;
    })
    .join("");
}

async function verificarDisponibilidadePeriodo() {
  const inicio = document.getElementById("resInicio").value;
  const fim = document.getElementById("resFim").value;
  if (!inicio || !fim) {
    showAlert("Informe data/hora de início e término para verificar a disponibilidade.", "error");
    return;
  }
  try {
    const qs = new URLSearchParams({ inicio, fim });
    const disp = await apiFetch(`/api/disponibilidade?${qs.toString()}`);
    renderEquipPicker(state.equipamentos, disp);
    const livres = disp.filter((d) => d.disponivel_no_periodo).length;
    showAlert(`Disponibilidade verificada: ${livres} de ${disp.length} equipamentos livres neste período.`, "info");
  } catch (err) {
    showAlert(err.message, "error");
  }
}

// ---------------------------------------------------------------------------
// RESERVAS
// ---------------------------------------------------------------------------
async function loadReservas() {
  const sit = document.getElementById("filtroReservaSituacao").value;
  const uid = document.getElementById("filtroReservaUsuario").value;
  const qs = new URLSearchParams();
  if (sit) qs.set("situacao", sit);
  if (uid) qs.set("id_usuario", uid);

  const lista = await apiFetch(`/api/reservas?${qs.toString()}`);
  const listaCompleta = !sit && !uid ? lista : await apiFetch("/api/reservas");
  state.reservas = listaCompleta;
  const validas = listaCompleta.filter((r) => r.situacao !== "cancelada");
  const ensResEl = document.getElementById("ensReserva");
  const prevEnsRes = ensResEl.value;
  ensResEl.innerHTML =
    `<option value="">Selecione a reserva...</option>` +
    validas
      .map(
        (r) =>
          `<option value="${r.id_reserva}">#${r.id_reserva} — ${escapeHtml(r.usuario_nome)} (${formatDateTime(r.data_hora_inicio)}) [${r.situacao}]</option>`
      )
      .join("");
  ensResEl.value = prevEnsRes;

  const tbody = document.getElementById("reservasBody");
  if (!lista.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="muted center">Nenhuma reserva encontrada.</td></tr>`;
    return;
  }

  tbody.innerHTML = lista
    .map((r) => {
      const eqs = r.equipamentos.map((e) => e.identificacao).join(", ");
      const botoes = [];
      if (r.situacao === "ativa") {
        botoes.push(
          `<button class="btn btn-sm btn-success" onclick="alterarSituacaoReserva(${r.id_reserva}, 'concluida')">Concluir</button>`
        );
        botoes.push(
          `<button class="btn btn-sm btn-danger" onclick="alterarSituacaoReserva(${r.id_reserva}, 'cancelada')">Cancelar</button>`
        );
      } else {
        botoes.push(`<span class="muted">—</span>`);
      }

      return `
        <tr>
          <td><strong>#${r.id_reserva}</strong><br><small class="muted">${r.qtd_ensaios} ensaio(s)</small></td>
          <td>${escapeHtml(r.usuario_nome)}<br><small class="muted">${escapeHtml(LABELS_VINCULO[r.usuario_vinculo] || r.usuario_vinculo)}</small></td>
          <td>${formatDateTime(r.data_hora_inicio)}<br><small class="muted">até ${formatDateTime(r.data_hora_fim)}</small></td>
          <td>${escapeHtml(eqs || "—")}</td>
          <td>${escapeHtml(r.finalidade)}</td>
          <td>${badgeSituacaoRes(r.situacao)}</td>
          <td><div class="actions-cell">${botoes.join("")}</div></td>
        </tr>`;
    })
    .join("");
}

async function alterarSituacaoReserva(idReserva, novaSituacao) {
  try {
    await apiFetch(`/api/reservas/${idReserva}/situacao`, {
      method: "PATCH",
      body: JSON.stringify({ situacao: novaSituacao }),
    });
    showAlert(`Reserva #${idReserva} marcada como '${novaSituacao}'.`, "success");
    await refreshAll();
  } catch (err) {
    showAlert(err.message, "error");
  }
}
window.alterarSituacaoReserva = alterarSituacaoReserva;

// ---------------------------------------------------------------------------
// ENSAIOS E RESULTADOS
// ---------------------------------------------------------------------------
async function loadEnsaios() {
  state.ensaios = await apiFetch("/api/ensaios");
  document.getElementById("resEnsaioId").innerHTML =
    `<option value="">Selecione o ensaio...</option>` +
    state.ensaios
      .map(
        (e) =>
          `<option value="${e.id_ensaio}">Ensaio #${e.id_ensaio} — ${escapeHtml(e.corpo_prova)} (${formatDateTime(e.data_ensaio)})</option>`
      )
      .join("");

  const container = document.getElementById("ensaiosLista");
  if (!state.ensaios.length) {
    container.innerHTML = `<p class="muted">Nenhum ensaio registrado ainda.</p>`;
    return;
  }

  container.innerHTML = state.ensaios
    .map((e) => {
      const resultadosHtml = e.resultados.length
        ? `<div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Modo</th>
                  <th>Freq. Natural (Hz)</th>
                  <th>Amortecimento (%)</th>
                  <th>Outras Grandezas / Obs.</th>
                  <th>Arquivo de Dados Brutos</th>
                </tr>
              </thead>
              <tbody>
                ${e.resultados
                  .map(
                    (res) => `
                    <tr>
                      <td><strong>${escapeHtml(res.modo_vibracao || "Geral")}</strong></td>
                      <td>${res.frequencia_natural_hz !== null ? Number(res.frequencia_natural_hz).toFixed(2) + " Hz" : "—"}</td>
                      <td>${res.fator_amortecimento_pct !== null ? Number(res.fator_amortecimento_pct).toFixed(2) + "%" : "—"}</td>
                      <td>
                        ${res.outras_grandezas ? `<div>${escapeHtml(res.outras_grandezas)}</div>` : ""}
                        ${res.observacoes ? `<small class="muted">${escapeHtml(res.observacoes)}</small>` : ""}
                      </td>
                      <td><span class="code-path">${escapeHtml(res.caminho_arquivo_dados)}</span></td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>`
        : `<p class="muted" style="margin:6px 0 0;">Nenhum resultado modal vinculado a este ensaio ainda.</p>`;

      return `
        <div class="ensaio-card">
          <div class="ensaio-top">
            <div class="ensaio-title">Ensaio #${e.id_ensaio} — ${escapeHtml(e.corpo_prova)}</div>
            <div><span class="badge badge-blue">Reserva #${e.id_reserva}</span></div>
          </div>
          <div class="ensaio-meta">
            <strong>Data:</strong> ${formatDateTime(e.data_ensaio)} •
            <strong>Responsável:</strong> ${escapeHtml(e.responsavel_nome)} •
            <strong>Equipamentos:</strong> ${escapeHtml(e.equipamentos_utilizados || "—")}
          </div>
          <p style="margin:0 0 6px;font-size:0.88rem;"><strong>Descrição:</strong> ${escapeHtml(e.descricao)}</p>
          <p style="margin:0 0 10px;font-size:0.85rem;" class="muted"><strong>Condições:</strong> ${escapeHtml(e.condicoes_ensaio)}</p>
          ${resultadosHtml}
        </div>`;
    })
    .join("");
}

// ---------------------------------------------------------------------------
// HISTÓRICO CONSOLIDADO
// ---------------------------------------------------------------------------
async function loadHistorico() {
  const qs = new URLSearchParams();
  const uid = document.getElementById("histUsuario").value;
  const eqid = document.getElementById("histEquipamento").value;
  const termo = document.getElementById("histTermo").value.trim();
  const inicio = document.getElementById("histInicio").value;
  const fim = document.getElementById("histFim").value;

  if (uid) qs.set("id_usuario", uid);
  if (eqid) qs.set("id_equipamento", eqid);
  if (termo) qs.set("termo", termo);
  if (inicio) qs.set("data_inicio", inicio);
  if (fim) qs.set("data_fim", fim);

  try {
    const rows = await apiFetch(`/api/historico?${qs.toString()}`);
    document.getElementById("histCount").textContent = `${rows.length} registro(s)`;
    const tbody = document.getElementById("historicoBody");
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="6" class="muted center">Nenhum registro encontrado com os filtros aplicados.</td></tr>`;
      return;
    }

    tbody.innerHTML = rows
      .map((row) => {
        const grandezas = [];
        if (row.modo_vibracao) grandezas.push(`<strong>${escapeHtml(row.modo_vibracao)}</strong>`);
        if (row.frequencia_natural_hz !== null) grandezas.push(`f = ${Number(row.frequencia_natural_hz).toFixed(2)} Hz`);
        if (row.fator_amortecimento_pct !== null) grandezas.push(`ζ = ${Number(row.fator_amortecimento_pct).toFixed(2)}%`);
        if (row.outras_grandezas) grandezas.push(escapeHtml(row.outras_grandezas));

        return `
          <tr>
            <td>
              <strong>#${row.id_reserva}</strong> ${badgeSituacaoRes(row.situacao_reserva)}<br>
              <small class="muted">${formatDateTime(row.data_hora_inicio)}</small>
            </td>
            <td>${escapeHtml(row.responsavel)}<br><small class="muted">${escapeHtml(LABELS_VINCULO[row.vinculo] || row.vinculo)}</small></td>
            <td>${escapeHtml(row.equipamentos || "—")}</td>
            <td>${row.corpo_prova ? escapeHtml(row.corpo_prova) : `<span class="muted">Sem ensaio</span>`}</td>
            <td>${grandezas.length ? grandezas.join(" • ") : `<span class="muted">—</span>`}</td>
            <td>${row.caminho_arquivo_dados ? `<span class="code-path">${escapeHtml(row.caminho_arquivo_dados)}</span>` : `<span class="muted">—</span>`}</td>
          </tr>`;
      })
      .join("");
  } catch (err) {
    showAlert(`Erro na consulta de histórico: ${err.message}`, "error");
  }
}

// ---------------------------------------------------------------------------
// SUBMISSÃO DE FORMULÁRIOS
// ---------------------------------------------------------------------------
function bindEvents() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  document.getElementById("btnChecarDisp").addEventListener("click", verificarDisponibilidadePeriodo);
  document.getElementById("btnFiltrarReservas").addEventListener("click", loadReservas);
  document.getElementById("btnFiltrarEq").addEventListener("click", loadEquipamentos);
  document.getElementById("btnFiltrarUsuarios").addEventListener("click", loadUsuarios);

  document.getElementById("btnResetReserva").addEventListener("click", () => {
    setTimeout(() => renderEquipPicker(state.equipamentos), 0);
  });

  // Criar Reserva
  document.getElementById("formReserva").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const checked = Array.from(
      document.querySelectorAll("#equipCheckboxGrid input[type='checkbox']:checked")
    ).map((c) => Number(c.value));

    if (!checked.length) {
      showAlert("Selecione pelo menos um equipamento disponível para a reserva.", "error");
      return;
    }

    try {
      const criada = await apiFetch("/api/reservas", {
        method: "POST",
        body: JSON.stringify({
          id_usuario: Number(document.getElementById("resUsuario").value),
          data_hora_inicio: document.getElementById("resInicio").value,
          data_hora_fim: document.getElementById("resFim").value,
          finalidade: document.getElementById("resFinalidade").value,
          equipamentos_ids: checked,
        }),
      });
      showAlert(`Reserva #${criada.id_reserva} registrada com sucesso no PostgreSQL!`, "success");
      ev.target.reset();
      await refreshAll();
    } catch (err) {
      showAlert(err.message, "error");
    }
  });

  // Criar Ensaio
  document.getElementById("formEnsaio").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const criado = await apiFetch("/api/ensaios", {
        method: "POST",
        body: JSON.stringify({
          id_reserva: Number(document.getElementById("ensReserva").value),
          data_ensaio: document.getElementById("ensData").value,
          corpo_prova: document.getElementById("ensCorpoProva").value,
          descricao: document.getElementById("ensDescricao").value,
          condicoes_ensaio: document.getElementById("ensCondicoes").value,
        }),
      });
      showAlert(`Ensaio #${criado.id_ensaio} registrado com sucesso!`, "success");
      ev.target.reset();
      await refreshAll();
    } catch (err) {
      showAlert(err.message, "error");
    }
  });

  // Criar Resultado
  document.getElementById("formResultado").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const idEnsaio = Number(document.getElementById("resEnsaioId").value);
    if (!idEnsaio) {
      showAlert("Selecione o ensaio ao qual o resultado pertence.", "error");
      return;
    }
    try {
      const criado = await apiFetch(`/api/ensaios/${idEnsaio}/resultados`, {
        method: "POST",
        body: JSON.stringify({
          modo_vibracao: document.getElementById("resModo").value,
          frequencia_natural_hz: document.getElementById("resFreq").value,
          fator_amortecimento_pct: document.getElementById("resAmort").value,
          outras_grandezas: document.getElementById("resOutras").value,
          caminho_arquivo_dados: document.getElementById("resCaminho").value,
          observacoes: document.getElementById("resObs").value,
        }),
      });
      showAlert(`Resultado #${criado.id_resultado} vinculado ao Ensaio #${idEnsaio}!`, "success");
      ev.target.reset();
      await refreshAll();
    } catch (err) {
      showAlert(err.message, "error");
    }
  });

  // Criar Equipamento
  document.getElementById("formEquipamento").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const criado = await apiFetch("/api/equipamentos", {
        method: "POST",
        body: JSON.stringify({
          identificacao: document.getElementById("eqIdent").value,
          tipo: document.getElementById("eqTipo").value,
          modelo: document.getElementById("eqModelo").value,
          numero_serie: document.getElementById("eqSerie").value,
          situacao: document.getElementById("eqSituacao").value,
          observacoes: document.getElementById("eqObs").value,
        }),
      });
      showAlert(`Equipamento ${criado.identificacao} cadastrado com sucesso!`, "success");
      ev.target.reset();
      await refreshAll();
    } catch (err) {
      showAlert(err.message, "error");
    }
  });

  const usrVinculoEl = document.getElementById("usrVinculo");
  const usrOrientadorEl = document.getElementById("usrOrientador");
  const usrOrientadorLabel = document.getElementById("usrOrientadorLabel");
  const syncOrientadorHint = () => {
    const isDocente = usrVinculoEl.value === "docente";
    usrOrientadorLabel.textContent = isDocente
      ? "Orientador / Projeto (opcional para docente)"
      : "Orientador / Projeto *";
    usrOrientadorEl.placeholder = isDocente
      ? "Opcional para docente (Ex.: Linha de pesquisa ou projeto)"
      : "Obrigatório para alunos (Ex.: Prof. Carlos Mendes / IC)";
  };
  usrVinculoEl.addEventListener("change", syncOrientadorHint);
  syncOrientadorHint();

  // Criar Usuário
  document.getElementById("formUsuario").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const criado = await apiFetch("/api/usuarios", {
        method: "POST",
        body: JSON.stringify({
          nome: document.getElementById("usrNome").value,
          email: document.getElementById("usrEmail").value,
          vinculo: document.getElementById("usrVinculo").value,
          orientador_projeto: document.getElementById("usrOrientador").value,
        }),
      });
      showAlert(`Usuário ${criado.nome} cadastrado com sucesso!`, "success");
      ev.target.reset();
      syncOrientadorHint();
      await refreshAll();
    } catch (err) {
      showAlert(err.message, "error");
    }
  });

  // Consultar Histórico
  document.getElementById("formHistorico").addEventListener("submit", (ev) => {
    ev.preventDefault();
    loadHistorico();
  });

  document.getElementById("btnLimparHist").addEventListener("click", () => {
    document.getElementById("formHistorico").reset();
    loadHistorico();
  });
}

async function refreshAll() {
  await Promise.all([
    loadDashboard(),
    loadUsuarios(),
    loadEquipamentos(),
    loadReservas(),
    loadEnsaios(),
    loadHistorico(),
  ]);
}

document.addEventListener("DOMContentLoaded", () => {
  bindEvents();
  refreshAll().catch((err) => showAlert(`Erro inicial: ${err.message}`, "error"));
});
