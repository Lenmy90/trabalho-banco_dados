"""Camada de serviços e regras de negócio do Sistema do LPI."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.db import AppError, Database

VINCULOS_VALIDOS = {"graduacao", "pos_graduacao", "docente"}
TIPOS_EQUIPAMENTO_VALIDOS = {
    "modulo_aquisicao",
    "acelerometro",
    "martelo_impacto",
    "cabo",
    "notebook",
}
SITUACOES_EQUIPAMENTO_VALIDAS = {"disponivel", "em_manutencao", "inativo"}
SITUACOES_RESERVA_VALIDAS = {"ativa", "concluida", "cancelada"}

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _clean_str(value: Any) -> str:
    """Converte entrada opcional para string limpa, evitando que None vire 'None'."""
    if value is None:
        return ""
    return str(value).strip()


def _parse_positive_int(value: Any, error_message: str) -> int:
    """Converte um identificador inteiro positivo, rejeitando booleanos e valores <= 0."""
    if isinstance(value, bool) or value is None:
        raise AppError(error_message)
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(error_message) from exc
    if parsed <= 0:
        raise AppError(error_message)
    return parsed


def _parse_datetime(value: Any, field_label: str) -> datetime:
    """Converte strings ISO-8601 (incluindo formato de input datetime-local) para datetime."""
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if not isinstance(value, str) or not value.strip():
        raise AppError(f"O campo '{field_label}' é obrigatório.")
    raw = value.strip().replace("Z", "")
    # Suporta formatos 'YYYY-MM-DDTHH:MM', 'YYYY-MM-DD HH:MM:SS', etc.
    try:
        dt = datetime.fromisoformat(raw)
        return dt.replace(tzinfo=None)
    except ValueError as exc:
        raise AppError(
            f"Formato de data/hora inválido em '{field_label}'. Use AAAA-MM-DD HH:MM."
        ) from exc


def _parse_optional_decimal(
    value: Any,
    field_label: str,
    *,
    min_value: Decimal | None = None,
    strictly_positive: bool = False,
    max_value: Decimal | None = None,
) -> Decimal | None:
    """Valida e converte números decimais opcionais (frequência, amortecimento)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        normalized = str(value).strip().replace(",", ".")
        num = Decimal(normalized)
    except (InvalidOperation, ValueError) as exc:
        raise AppError(f"Valor numérico inválido para '{field_label}'.") from exc

    if strictly_positive and num <= 0:
        raise AppError(f"O campo '{field_label}' deve ser maior que zero.")
    if min_value is not None and num < min_value:
        raise AppError(f"O campo '{field_label}' deve ser maior ou igual a {min_value}.")
    if max_value is not None and num > max_value:
        raise AppError(f"O campo '{field_label}' deve ser menor ou igual a {max_value}.")
    return num


def _serialize_row(row: dict[str, Any]) -> dict[str, Any]:
    """Serializa tipos datetime/Decimal para resposta JSON limpa."""
    result: dict[str, Any] = {}
    for key, val in row.items():
        if isinstance(val, datetime):
            result[key] = val.strftime("%Y-%m-%dT%H:%M:%S")
        elif isinstance(val, Decimal):
            result[key] = float(val)
        elif isinstance(val, list):
            result[key] = [
                _serialize_row(item) if isinstance(item, dict) else item for item in val
            ]
        else:
            result[key] = val
    return result


class LPIService:
    """Implementa todas as operações e regras de negócio sobre o PostgreSQL."""

    def __init__(self, db: Database) -> None:
        self.db = db

    # -------------------------------------------------------------------------
    # PAINEL / RESUMO
    # -------------------------------------------------------------------------
    def get_dashboard(self) -> dict[str, Any]:
        """Retorna métricas gerais, próximas reservas ativas e últimos ensaios."""
        with self.db.transaction() as cur:
            cur.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM usuario WHERE ativo = TRUE) AS usuarios_ativos,
                    (SELECT COUNT(*) FROM equipamento) AS total_equipamentos,
                    (SELECT COUNT(*) FROM equipamento WHERE situacao = 'disponivel') AS equipamentos_disponiveis,
                    (SELECT COUNT(*) FROM equipamento WHERE situacao = 'em_manutencao') AS equipamentos_manutencao,
                    (SELECT COUNT(*) FROM reserva WHERE situacao = 'ativa') AS reservas_ativas,
                    (SELECT COUNT(*) FROM ensaio) AS total_ensaios,
                    (SELECT COUNT(*) FROM resultado) AS total_resultados;
                """
            )
            resumo = _serialize_row(cur.fetchone())

            cur.execute(
                """
                SELECT
                    r.id_reserva,
                    r.data_hora_inicio,
                    r.data_hora_fim,
                    r.finalidade,
                    r.situacao,
                    u.nome AS usuario_nome,
                    u.vinculo AS usuario_vinculo,
                    COALESCE(
                        STRING_AGG(e.identificacao, ', ' ORDER BY e.identificacao),
                        ''
                    ) AS equipamentos
                  FROM reserva r
                  JOIN usuario u ON u.id_usuario = r.id_usuario
                  LEFT JOIN reserva_equipamento re ON re.id_reserva = r.id_reserva
                  LEFT JOIN equipamento e ON e.id_equipamento = re.id_equipamento
                 WHERE r.situacao = 'ativa'
                 GROUP BY r.id_reserva, u.nome, u.vinculo
                 ORDER BY r.data_hora_inicio ASC
                 LIMIT 8;
                """
            )
            proximas_reservas = [_serialize_row(r) for r in cur.fetchall()]

            cur.execute(
                """
                SELECT
                    en.id_ensaio,
                    en.id_reserva,
                    en.data_ensaio,
                    en.corpo_prova,
                    u.nome AS responsavel,
                    COUNT(res.id_resultado) AS qtd_resultados
                  FROM ensaio en
                  JOIN reserva r ON r.id_reserva = en.id_reserva
                  JOIN usuario u ON u.id_usuario = r.id_usuario
                  LEFT JOIN resultado res ON res.id_ensaio = en.id_ensaio
                 GROUP BY en.id_ensaio, u.nome
                 ORDER BY en.data_ensaio DESC
                 LIMIT 6;
                """
            )
            ultimos_ensaios = [_serialize_row(r) for r in cur.fetchall()]

        return {
            "resumo": resumo,
            "proximas_reservas": proximas_reservas,
            "ultimos_ensaios": ultimos_ensaios,
        }

    # -------------------------------------------------------------------------
    # USUÁRIOS
    # -------------------------------------------------------------------------
    def list_usuarios(self, vinculo: str | None = None) -> list[dict[str, Any]]:
        """Lista usuários cadastrados, opcionalmente filtrados por vínculo."""
        with self.db.transaction() as cur:
            if vinculo and vinculo in VINCULOS_VALIDOS:
                cur.execute(
                    """
                    SELECT id_usuario, nome, email, vinculo, orientador_projeto, ativo, criado_em
                      FROM usuario
                     WHERE vinculo = %s
                     ORDER BY nome ASC;
                    """,
                    (vinculo,),
                )
            else:
                cur.execute(
                    """
                    SELECT id_usuario, nome, email, vinculo, orientador_projeto, ativo, criado_em
                      FROM usuario
                     ORDER BY nome ASC;
                    """
                )
            return [_serialize_row(row) for row in cur.fetchall()]

    def create_usuario(self, data: dict[str, Any]) -> dict[str, Any]:
        """Valida e cadastra um novo usuário no LPI."""
        nome = _clean_str(data.get("nome"))
        email = _clean_str(data.get("email")).lower()
        vinculo = _clean_str(data.get("vinculo"))
        orientador_projeto = _clean_str(data.get("orientador_projeto")) or None

        if len(nome) < 3:
            raise AppError("O nome do usuário deve ter pelo menos 3 caracteres.")
        if not EMAIL_REGEX.match(email):
            raise AppError("Informe um endereço de e-mail válido.")
        if vinculo not in VINCULOS_VALIDOS:
            raise AppError(
                "Vínculo inválido. Escolha entre: graduacao, pos_graduacao ou docente."
            )
        if vinculo in {"graduacao", "pos_graduacao"} and not orientador_projeto:
            raise AppError(
                "Para alunos de graduação ou pós-graduação, informe o orientador/projeto."
            )

        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO usuario (nome, email, vinculo, orientador_projeto)
                VALUES (%s, %s, %s, %s)
                RETURNING id_usuario, nome, email, vinculo, orientador_projeto, ativo, criado_em;
                """,
                (nome, email, vinculo, orientador_projeto),
            )
            return _serialize_row(cur.fetchone())

    def update_usuario_ativo(self, id_usuario: int, ativo: Any) -> dict[str, Any]:
        """Ativa ou desativa um usuário para controle de novas reservas."""
        if not isinstance(ativo, bool):
            raise AppError("Informe o campo 'ativo' como booleano (true ou false).")

        with self.db.transaction() as cur:
            cur.execute(
                """
                UPDATE usuario
                   SET ativo = %s
                 WHERE id_usuario = %s
                RETURNING id_usuario, nome, email, vinculo, orientador_projeto, ativo, criado_em;
                """,
                (ativo, id_usuario),
            )
            row = cur.fetchone()
            if not row:
                raise AppError("Usuário não encontrado.", status_code=404)
            return _serialize_row(row)

    # -------------------------------------------------------------------------
    # EQUIPAMENTOS
    # -------------------------------------------------------------------------
    def list_equipamentos(
        self,
        tipo: str | None = None,
        situacao: str | None = None,
    ) -> list[dict[str, Any]]:
        """Lista equipamentos com contadores de uso histórico."""
        clauses: list[str] = []
        params: list[Any] = []

        if tipo and tipo in TIPOS_EQUIPAMENTO_VALIDOS:
            clauses.append("e.tipo = %s")
            params.append(tipo)
        if situacao and situacao in SITUACOES_EQUIPAMENTO_VALIDAS:
            clauses.append("e.situacao = %s")
            params.append(situacao)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with self.db.transaction() as cur:
            cur.execute(
                f"""
                SELECT
                    e.id_equipamento,
                    e.identificacao,
                    e.tipo,
                    e.modelo,
                    e.numero_serie,
                    e.situacao,
                    e.observacoes,
                    e.criado_em,
                    COUNT(r.id_reserva) FILTER (WHERE r.situacao <> 'cancelada') AS total_usos
                  FROM equipamento e
                  LEFT JOIN reserva_equipamento re ON re.id_equipamento = e.id_equipamento
                  LEFT JOIN reserva r ON r.id_reserva = re.id_reserva
                  {where_sql}
                 GROUP BY e.id_equipamento
                 ORDER BY e.tipo ASC, e.identificacao ASC;
                """,
                params,
            )
            return [_serialize_row(row) for row in cur.fetchall()]

    def create_equipamento(self, data: dict[str, Any]) -> dict[str, Any]:
        """Valida e cadastra um novo equipamento do laboratório."""
        identificacao = _clean_str(data.get("identificacao")).upper()
        tipo = _clean_str(data.get("tipo"))
        modelo = _clean_str(data.get("modelo"))
        numero_serie = _clean_str(data.get("numero_serie"))
        situacao = _clean_str(data.get("situacao")) or "disponivel"
        observacoes = _clean_str(data.get("observacoes")) or None

        if not identificacao:
            raise AppError("A identificação do equipamento é obrigatória (ex: LPI-ACEL-05).")
        if tipo not in TIPOS_EQUIPAMENTO_VALIDOS:
            raise AppError(
                "Tipo de equipamento inválido. Use: modulo_aquisicao, acelerometro, "
                "martelo_impacto, cabo ou notebook."
            )
        if not modelo:
            raise AppError("O modelo do equipamento é obrigatório.")
        if not numero_serie:
            raise AppError("O número de série do equipamento é obrigatório.")
        if situacao not in SITUACOES_EQUIPAMENTO_VALIDAS:
            raise AppError("Situação inválida. Use: disponivel, em_manutencao ou inativo.")

        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO equipamento (
                    identificacao, tipo, modelo, numero_serie, situacao, observacoes
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id_equipamento, identificacao, tipo, modelo, numero_serie,
                          situacao, observacoes, criado_em;
                """,
                (identificacao, tipo, modelo, numero_serie, situacao, observacoes),
            )
            return _serialize_row(cur.fetchone())

    def update_equipamento_situacao(
        self, id_equipamento: int, situacao: str, observacoes: str | None = None
    ) -> dict[str, Any]:
        """Atualiza a situação operacional (e observações) de um equipamento."""
        situacao = _clean_str(situacao)
        if situacao not in SITUACOES_EQUIPAMENTO_VALIDAS:
            raise AppError("Situação inválida. Use: disponivel, em_manutencao ou inativo.")

        with self.db.transaction() as cur:
            if observacoes is not None:
                cur.execute(
                    """
                    UPDATE equipamento
                       SET situacao = %s,
                           observacoes = %s
                     WHERE id_equipamento = %s
                    RETURNING id_equipamento, identificacao, tipo, modelo,
                              numero_serie, situacao, observacoes, criado_em;
                    """,
                    (situacao, _clean_str(observacoes) or None, id_equipamento),
                )
            else:
                cur.execute(
                    """
                    UPDATE equipamento
                       SET situacao = %s
                     WHERE id_equipamento = %s
                    RETURNING id_equipamento, identificacao, tipo, modelo,
                              numero_serie, situacao, observacoes, criado_em;
                    """,
                    (situacao, id_equipamento),
                )
            row = cur.fetchone()
            if not row:
                raise AppError("Equipamento não encontrado.", status_code=404)

            result = _serialize_row(row)
            if situacao != "disponivel":
                cur.execute(
                    """
                    SELECT COUNT(*) AS total
                      FROM reserva r
                      JOIN reserva_equipamento re ON re.id_reserva = r.id_reserva
                     WHERE re.id_equipamento = %s
                       AND r.situacao = 'ativa';
                    """,
                    (id_equipamento,),
                )
                contagem = cur.fetchone()
                result["reservas_ativas_afetadas"] = contagem["total"] if contagem else 0
            else:
                result["reservas_ativas_afetadas"] = 0
            return result

    def check_disponibilidade(
        self, inicio_raw: str, fim_raw: str
    ) -> list[dict[str, Any]]:
        """Retorna todos os equipamentos indicando se estão livres no intervalo informado."""
        inicio = _parse_datetime(inicio_raw, "Data/hora de início")
        fim = _parse_datetime(fim_raw, "Data/hora de término")
        if fim <= inicio:
            raise AppError("A data/hora de término deve ser posterior à data/hora de início.")

        with self.db.transaction() as cur:
            cur.execute(
                """
                SELECT
                    e.id_equipamento,
                    e.identificacao,
                    e.tipo,
                    e.modelo,
                    e.situacao,
                    conflito.id_reserva AS reserva_conflitante_id,
                    conflito.usuario_nome AS reservado_por,
                    conflito.data_hora_inicio AS conflito_inicio,
                    conflito.data_hora_fim AS conflito_fim
                  FROM equipamento e
                  LEFT JOIN LATERAL (
                      SELECT r.id_reserva, u.nome AS usuario_nome,
                             r.data_hora_inicio, r.data_hora_fim
                        FROM reserva_equipamento re
                        JOIN reserva r ON r.id_reserva = re.id_reserva
                        JOIN usuario u ON u.id_usuario = r.id_usuario
                       WHERE re.id_equipamento = e.id_equipamento
                         AND r.situacao = 'ativa'
                         AND r.data_hora_inicio < %s
                         AND r.data_hora_fim > %s
                       ORDER BY r.data_hora_inicio ASC
                       LIMIT 1
                  ) conflito ON TRUE
                 ORDER BY e.tipo ASC, e.identificacao ASC;
                """,
                (fim, inicio),
            )
            rows = []
            for row in cur.fetchall():
                item = _serialize_row(row)
                item["disponivel_no_periodo"] = (
                    item["situacao"] == "disponivel"
                    and item["reserva_conflitante_id"] is None
                )
                rows.append(item)
            return rows

    # -------------------------------------------------------------------------
    # RESERVAS
    # -------------------------------------------------------------------------
    def list_reservas(
        self,
        situacao: str | None = None,
        id_usuario: int | None = None,
    ) -> list[dict[str, Any]]:
        """Lista reservas com usuário responsável, equipamentos associados e contagem de ensaios."""
        clauses: list[str] = []
        params: list[Any] = []

        if situacao and situacao in SITUACOES_RESERVA_VALIDAS:
            clauses.append("r.situacao = %s")
            params.append(situacao)
        if id_usuario:
            clauses.append("r.id_usuario = %s")
            params.append(id_usuario)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with self.db.transaction() as cur:
            cur.execute(
                f"""
                SELECT
                    r.id_reserva,
                    r.id_usuario,
                    u.nome AS usuario_nome,
                    u.email AS usuario_email,
                    u.vinculo AS usuario_vinculo,
                    r.data_hora_inicio,
                    r.data_hora_fim,
                    r.finalidade,
                    r.situacao,
                    r.criado_em,
                    (SELECT COUNT(*) FROM ensaio en WHERE en.id_reserva = r.id_reserva) AS qtd_ensaios
                  FROM reserva r
                  JOIN usuario u ON u.id_usuario = r.id_usuario
                  {where_sql}
                 ORDER BY r.data_hora_inicio DESC;
                """,
                params,
            )
            reservas = [_serialize_row(r) for r in cur.fetchall()]
            if not reservas:
                return []

            ids = [r["id_reserva"] for r in reservas]
            cur.execute(
                """
                SELECT
                    re.id_reserva,
                    e.id_equipamento,
                    e.identificacao,
                    e.tipo,
                    e.modelo,
                    e.situacao
                  FROM reserva_equipamento re
                  JOIN equipamento e ON e.id_equipamento = re.id_equipamento
                 WHERE re.id_reserva = ANY(%s)
                 ORDER BY e.tipo ASC, e.identificacao ASC;
                """,
                (ids,),
            )
            equip_by_reserva: dict[int, list[dict[str, Any]]] = {rid: [] for rid in ids}
            for eq in cur.fetchall():
                equip_by_reserva[eq["id_reserva"]].append(_serialize_row(eq))

            for reserva in reservas:
                reserva["equipamentos"] = equip_by_reserva.get(reserva["id_reserva"], [])
            return reservas

    def create_reserva(self, data: dict[str, Any]) -> dict[str, Any]:
        """Cria uma reserva garantindo ausência de conflitos e disponibilidade dos equipamentos."""
        id_usuario = _parse_positive_int(
            data.get("id_usuario"), "Selecione um usuário válido para a reserva."
        )

        inicio = _parse_datetime(data.get("data_hora_inicio"), "Data/hora de início")
        fim = _parse_datetime(data.get("data_hora_fim"), "Data/hora de término")
        finalidade = _clean_str(data.get("finalidade"))
        raw_equips = data.get("equipamentos_ids") or []

        if fim <= inicio:
            raise AppError("A data/hora de término deve ser posterior à data/hora de início.")
        if len(finalidade) < 5:
            raise AppError("Descreva a finalidade da reserva (mínimo de 5 caracteres).")
        if not isinstance(raw_equips, list) or len(raw_equips) == 0:
            raise AppError("Selecione pelo menos um equipamento para a reserva.")

        equipamentos_ids = sorted(
            {_parse_positive_int(eid, "Lista de equipamentos inválida.") for eid in raw_equips}
        )

        with self.db.transaction() as cur:
            # Verifica existência do usuário ativo
            cur.execute(
                "SELECT id_usuario, nome, ativo FROM usuario WHERE id_usuario = %s;",
                (id_usuario,),
            )
            usuario = cur.fetchone()
            if not usuario:
                raise AppError("Usuário informado não foi encontrado.", status_code=404)
            if not usuario["ativo"]:
                raise AppError("Este usuário está inativo e não pode realizar reservas.")

            # Bloqueia linhas dos equipamentos solicitados para evitar condição de corrida
            cur.execute(
                """
                SELECT id_equipamento, identificacao, situacao
                  FROM equipamento
                 WHERE id_equipamento = ANY(%s)
                 ORDER BY id_equipamento
                   FOR UPDATE;
                """,
                (equipamentos_ids,),
            )
            equips = cur.fetchall()
            if len(equips) != len(equipamentos_ids):
                raise AppError("Um ou mais equipamentos selecionados não existem.", status_code=404)

            indisponiveis = [
                f"{e['identificacao']} ({e['situacao']})"
                for e in equips
                if e["situacao"] != "disponivel"
            ]
            if indisponiveis:
                raise AppError(
                    "Não é possível reservar equipamentos fora de operação: "
                    + ", ".join(indisponiveis)
                    + ".",
                    status_code=409,
                )

            # Verifica conflito de horário com reservas ativas
            cur.execute(
                """
                SELECT
                    e.identificacao,
                    r.id_reserva,
                    r.data_hora_inicio,
                    r.data_hora_fim,
                    u.nome AS usuario_nome
                  FROM reserva r
                  JOIN reserva_equipamento re ON re.id_reserva = r.id_reserva
                  JOIN equipamento e ON e.id_equipamento = re.id_equipamento
                  JOIN usuario u ON u.id_usuario = r.id_usuario
                 WHERE re.id_equipamento = ANY(%s)
                   AND r.situacao = 'ativa'
                   AND r.data_hora_inicio < %s
                   AND r.data_hora_fim > %s
                 ORDER BY e.identificacao, r.data_hora_inicio;
                """,
                (equipamentos_ids, fim, inicio),
            )
            conflitos = cur.fetchall()
            if conflitos:
                detalhes = [
                    (
                        f"{c['identificacao']} (Reserva #{c['id_reserva']} de {c['usuario_nome']}, "
                        f"{c['data_hora_inicio'].strftime('%d/%m/%Y %H:%M')} a "
                        f"{c['data_hora_fim'].strftime('%d/%m/%Y %H:%M')})"
                    )
                    for c in conflitos
                ]
                raise AppError(
                    "Conflito de horário detectado para: " + "; ".join(detalhes) + ".",
                    status_code=409,
                )

            # Insere a reserva e seus equipamentos (reforçado também pelos triggers do PostgreSQL)
            cur.execute(
                """
                INSERT INTO reserva (id_usuario, data_hora_inicio, data_hora_fim, finalidade, situacao)
                VALUES (%s, %s, %s, %s, 'ativa')
                RETURNING id_reserva, id_usuario, data_hora_inicio, data_hora_fim,
                          finalidade, situacao, criado_em;
                """,
                (id_usuario, inicio, fim, finalidade),
            )
            nova_reserva = _serialize_row(cur.fetchone())

            for eid in equipamentos_ids:
                cur.execute(
                    """
                    INSERT INTO reserva_equipamento (id_reserva, id_equipamento)
                    VALUES (%s, %s);
                    """,
                    (nova_reserva["id_reserva"], eid),
                )

            nova_reserva["equipamentos_ids"] = equipamentos_ids
            return nova_reserva

    def update_reserva_situacao(self, id_reserva: int, situacao: str) -> dict[str, Any]:
        """Altera a situação da reserva (ativa, concluida ou cancelada)."""
        situacao = _clean_str(situacao)
        if situacao not in SITUACOES_RESERVA_VALIDAS:
            raise AppError("Situação inválida. Use: ativa, concluida ou cancelada.")

        with self.db.transaction() as cur:
            cur.execute(
                "SELECT id_reserva, situacao FROM reserva WHERE id_reserva = %s FOR UPDATE;",
                (id_reserva,),
            )
            atual = cur.fetchone()
            if not atual:
                raise AppError("Reserva não encontrada.", status_code=404)

            if situacao == "cancelada":
                cur.execute(
                    "SELECT COUNT(*) AS total FROM ensaio WHERE id_reserva = %s;",
                    (id_reserva,),
                )
                if cur.fetchone()["total"] > 0:
                    raise AppError(
                        "Não é possível cancelar uma reserva que já possui ensaios registrados.",
                        status_code=409,
                    )

            cur.execute(
                """
                UPDATE reserva
                   SET situacao = %s
                 WHERE id_reserva = %s
                RETURNING id_reserva, id_usuario, data_hora_inicio, data_hora_fim,
                          finalidade, situacao, criado_em;
                """,
                (situacao, id_reserva),
            )
            return _serialize_row(cur.fetchone())

    # -------------------------------------------------------------------------
    # ENSAIOS E RESULTADOS
    # -------------------------------------------------------------------------
    def list_ensaios(self) -> list[dict[str, Any]]:
        """Lista todos os ensaios com dados da reserva, responsável, equipamentos e resultados."""
        with self.db.transaction() as cur:
            cur.execute(
                """
                SELECT
                    en.id_ensaio,
                    en.id_reserva,
                    en.data_ensaio,
                    en.descricao,
                    en.corpo_prova,
                    en.condicoes_ensaio,
                    en.criado_em,
                    r.situacao AS reserva_situacao,
                    r.finalidade AS reserva_finalidade,
                    u.id_usuario,
                    u.nome AS responsavel_nome,
                    u.vinculo AS responsavel_vinculo,
                    COALESCE(
                        STRING_AGG(DISTINCT eq.identificacao, ', ' ORDER BY eq.identificacao),
                        ''
                    ) AS equipamentos_utilizados
                  FROM ensaio en
                  JOIN reserva r ON r.id_reserva = en.id_reserva
                  JOIN usuario u ON u.id_usuario = r.id_usuario
                  LEFT JOIN reserva_equipamento re ON re.id_reserva = r.id_reserva
                  LEFT JOIN equipamento eq ON eq.id_equipamento = re.id_equipamento
                 GROUP BY en.id_ensaio, r.id_reserva, u.id_usuario
                 ORDER BY en.data_ensaio DESC, en.id_ensaio DESC;
                """
            )
            ensaios = [_serialize_row(row) for row in cur.fetchall()]
            if not ensaios:
                return []

            ensaio_ids = [e["id_ensaio"] for e in ensaios]
            cur.execute(
                """
                SELECT
                    id_resultado,
                    id_ensaio,
                    modo_vibracao,
                    frequencia_natural_hz,
                    fator_amortecimento_pct,
                    outras_grandezas,
                    observacoes,
                    caminho_arquivo_dados,
                    registrado_em
                  FROM resultado
                 WHERE id_ensaio = ANY(%s)
                 ORDER BY frequencia_natural_hz ASC NULLS LAST, id_resultado ASC;
                """,
                (ensaio_ids,),
            )
            res_by_ensaio: dict[int, list[dict[str, Any]]] = {eid: [] for eid in ensaio_ids}
            for res in cur.fetchall():
                res_by_ensaio[res["id_ensaio"]].append(_serialize_row(res))

            for ensaio in ensaios:
                ensaio["resultados"] = res_by_ensaio.get(ensaio["id_ensaio"], [])
            return ensaios

    def create_ensaio(self, data: dict[str, Any]) -> dict[str, Any]:
        """Registra um novo ensaio de análise modal associado a uma reserva válida."""
        id_reserva = _parse_positive_int(
            data.get("id_reserva"), "Selecione uma reserva válida para vincular o ensaio."
        )

        data_ensaio = _parse_datetime(data.get("data_ensaio"), "Data/hora do ensaio")
        descricao = _clean_str(data.get("descricao"))
        corpo_prova = _clean_str(data.get("corpo_prova"))
        condicoes_ensaio = _clean_str(data.get("condicoes_ensaio"))

        if len(descricao) < 5:
            raise AppError("Informe uma descrição do ensaio (mínimo de 5 caracteres).")
        if len(corpo_prova) < 3:
            raise AppError("Informe o corpo de prova ou estrutura ensaiada.")
        if len(condicoes_ensaio) < 5:
            raise AppError("Informe as condições do ensaio (ex: fixação, taxa de amostragem).")

        with self.db.transaction() as cur:
            cur.execute(
                "SELECT id_reserva, situacao FROM reserva WHERE id_reserva = %s;",
                (id_reserva,),
            )
            reserva = cur.fetchone()
            if not reserva:
                raise AppError("Reserva informada não foi encontrada.", status_code=404)
            if reserva["situacao"] == "cancelada":
                raise AppError(
                    "Não é permitido registrar ensaio para uma reserva cancelada.",
                    status_code=409,
                )

            cur.execute(
                """
                INSERT INTO ensaio (
                    id_reserva, data_ensaio, descricao, corpo_prova, condicoes_ensaio
                )
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id_ensaio, id_reserva, data_ensaio, descricao,
                          corpo_prova, condicoes_ensaio, criado_em;
                """,
                (id_reserva, data_ensaio, descricao, corpo_prova, condicoes_ensaio),
            )
            return _serialize_row(cur.fetchone())

    def create_resultado(self, id_ensaio: int, data: dict[str, Any]) -> dict[str, Any]:
        """Registra grandezas modais e o caminho dos dados brutos para um ensaio."""
        modo_vibracao = _clean_str(data.get("modo_vibracao")) or None
        freq = _parse_optional_decimal(
            data.get("frequencia_natural_hz"),
            "Frequência natural (Hz)",
            strictly_positive=True,
            max_value=Decimal("999999.9999"),
        )
        amort = _parse_optional_decimal(
            data.get("fator_amortecimento_pct"),
            "Fator de amortecimento (%)",
            min_value=Decimal("0"),
            max_value=Decimal("100"),
        )
        outras_grandezas = _clean_str(data.get("outras_grandezas")) or None
        observacoes = _clean_str(data.get("observacoes")) or None
        caminho_arquivo = _clean_str(data.get("caminho_arquivo_dados"))

        if freq is None and amort is None and not outras_grandezas:
            raise AppError(
                "Informe ao menos uma grandeza registrada (frequência natural, "
                "fator de amortecimento ou outras grandezas)."
            )
        if not caminho_arquivo:
            raise AppError("Informe o caminho do arquivo com os dados brutos do ensaio.")

        with self.db.transaction() as cur:
            cur.execute("SELECT id_ensaio FROM ensaio WHERE id_ensaio = %s;", (id_ensaio,))
            if not cur.fetchone():
                raise AppError("Ensaio não encontrado.", status_code=404)

            cur.execute(
                """
                INSERT INTO resultado (
                    id_ensaio, modo_vibracao, frequencia_natural_hz,
                    fator_amortecimento_pct, outras_grandezas, observacoes,
                    caminho_arquivo_dados
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id_resultado, id_ensaio, modo_vibracao, frequencia_natural_hz,
                          fator_amortecimento_pct, outras_grandezas, observacoes,
                          caminho_arquivo_dados, registrado_em;
                """,
                (
                    id_ensaio,
                    modo_vibracao,
                    freq,
                    amort,
                    outras_grandezas,
                    observacoes,
                    caminho_arquivo,
                ),
            )
            return _serialize_row(cur.fetchone())

    # -------------------------------------------------------------------------
    # HISTÓRICO CONSOLIDADO E CONSULTAS FILTRADAS
    # -------------------------------------------------------------------------
    def search_historico(
        self,
        id_usuario: int | None = None,
        id_equipamento: int | None = None,
        termo: str | None = None,
        data_inicio: str | None = None,
        data_fim: str | None = None,
    ) -> list[dict[str, Any]]:
        """Consulta consolidada de reservas, equipamentos, ensaios e resultados."""
        clauses: list[str] = []
        params: list[Any] = []

        if id_usuario:
            clauses.append("u.id_usuario = %s")
            params.append(id_usuario)
        if id_equipamento:
            clauses.append(
                """
                EXISTS (
                    SELECT 1 FROM reserva_equipamento re_f
                     WHERE re_f.id_reserva = r.id_reserva
                       AND re_f.id_equipamento = %s
                )
                """
            )
            params.append(id_equipamento)
        if termo and termo.strip():
            like_term = f"%{termo.strip()}%"
            clauses.append(
                """
                (
                    r.finalidade ILIKE %s
                    OR COALESCE(en.corpo_prova, '') ILIKE %s
                    OR COALESCE(en.descricao, '') ILIKE %s
                    OR COALESCE(res.modo_vibracao, '') ILIKE %s
                    OR COALESCE(res.outras_grandezas, '') ILIKE %s
                    OR COALESCE(res.caminho_arquivo_dados, '') ILIKE %s
                    OR u.nome ILIKE %s
                )
                """
            )
            params.extend([like_term] * 7)
        dt_ini: datetime | None = None
        dt_fim: datetime | None = None
        if data_inicio and data_inicio.strip():
            dt_ini = _parse_datetime(data_inicio, "Data inicial do filtro")
            clauses.append("r.data_hora_inicio >= %s")
            params.append(dt_ini)
        if data_fim and data_fim.strip():
            dt_fim = _parse_datetime(data_fim, "Data final do filtro")
            clauses.append("r.data_hora_fim <= %s")
            params.append(dt_fim)
        if dt_ini and dt_fim and dt_fim < dt_ini:
            raise AppError("A data final do filtro não pode ser anterior à data inicial.")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with self.db.transaction() as cur:
            cur.execute(
                f"""
                SELECT
                    r.id_reserva,
                    r.data_hora_inicio,
                    r.data_hora_fim,
                    r.finalidade,
                    r.situacao AS situacao_reserva,
                    u.nome AS responsavel,
                    u.vinculo,
                    en.id_ensaio,
                    en.data_ensaio,
                    en.corpo_prova,
                    res.id_resultado,
                    res.modo_vibracao,
                    res.frequencia_natural_hz,
                    res.fator_amortecimento_pct,
                    res.outras_grandezas,
                    res.caminho_arquivo_dados,
                    (
                        SELECT STRING_AGG(eq.identificacao, ', ' ORDER BY eq.identificacao)
                          FROM reserva_equipamento re2
                          JOIN equipamento eq ON eq.id_equipamento = re2.id_equipamento
                         WHERE re2.id_reserva = r.id_reserva
                    ) AS equipamentos
                  FROM reserva r
                  JOIN usuario u ON u.id_usuario = r.id_usuario
                  LEFT JOIN ensaio en ON en.id_reserva = r.id_reserva
                  LEFT JOIN resultado res ON res.id_ensaio = en.id_ensaio
                  {where_sql}
                 ORDER BY r.data_hora_inicio DESC, en.id_ensaio DESC NULLS LAST, res.id_resultado ASC NULLS LAST;
                """,
                params,
            )
            return [_serialize_row(row) for row in cur.fetchall()]
