"""Aplicação Web (Flask) e API REST do Sistema do LPI."""

from __future__ import annotations

import logging
import os
from typing import Any

from flask import Flask, jsonify, render_template, request

from app.config import Settings, load_settings
from app.db import AppError, Database
from app.services import LPIService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def _optional_int(value: str | None) -> int | None:
    if value is None or not value.strip():
        return None
    try:
        return int(value)
    except ValueError as exc:
        raise AppError(f"Parâmetro numérico inválido: '{value}'.") from exc


def create_app(
    settings: Settings | None = None,
    service: LPIService | None = None,
    wait_for_db: bool = False,
) -> Flask:
    """Factory da aplicação Flask (facilita execução em produção e testes)."""
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.json.sort_keys = False

    cfg = settings or load_settings()
    db = Database(cfg)
    if wait_for_db:
        db.wait_until_ready()
    svc = service or LPIService(db)

    # -------------------------------------------------------------------------
    # TRATAMENTO DE ERROS
    # -------------------------------------------------------------------------
    @app.errorhandler(AppError)
    def handle_app_error(err: AppError):
        return jsonify({"erro": err.message}), err.status_code

    @app.errorhandler(404)
    def handle_not_found(_err: Any):
        if request.path.startswith("/api/"):
            return jsonify({"erro": "Recurso não encontrado."}), 404
        return render_template("index.html"), 404

    @app.errorhandler(500)
    def handle_internal_error(err: Any):
        app.logger.exception("Erro interno inesperado: %s", err)
        return jsonify({"erro": "Erro interno ao processar a solicitação."}), 500

    # -------------------------------------------------------------------------
    # INTERFACE GRÁFICA WEB
    # -------------------------------------------------------------------------
    @app.get("/")
    def index():
        return render_template("index.html")

    # -------------------------------------------------------------------------
    # API REST - SAÚDE E PAINEL
    # -------------------------------------------------------------------------
    @app.get("/api/health")
    def health():
        return jsonify(db.check_health())

    @app.get("/api/dashboard")
    def dashboard():
        return jsonify(svc.get_dashboard())

    # -------------------------------------------------------------------------
    # API REST - USUÁRIOS
    # -------------------------------------------------------------------------
    @app.get("/api/usuarios")
    def list_usuarios():
        vinculo = request.args.get("vinculo")
        return jsonify(svc.list_usuarios(vinculo=vinculo))

    @app.post("/api/usuarios")
    def create_usuario():
        payload = request.get_json(silent=True) or {}
        usuario = svc.create_usuario(payload)
        return jsonify(usuario), 201

    @app.patch("/api/usuarios/<int:id_usuario>/ativo")
    def update_usuario_ativo(id_usuario: int):
        payload = request.get_json(silent=True) or {}
        atualizado = svc.update_usuario_ativo(
            id_usuario=id_usuario,
            ativo=payload.get("ativo"),
        )
        return jsonify(atualizado)

    # -------------------------------------------------------------------------
    # API REST - EQUIPAMENTOS E DISPONIBILIDADE
    # -------------------------------------------------------------------------
    @app.get("/api/equipamentos")
    def list_equipamentos():
        tipo = request.args.get("tipo")
        situacao = request.args.get("situacao")
        return jsonify(svc.list_equipamentos(tipo=tipo, situacao=situacao))

    @app.post("/api/equipamentos")
    def create_equipamento():
        payload = request.get_json(silent=True) or {}
        equipamento = svc.create_equipamento(payload)
        return jsonify(equipamento), 201

    @app.patch("/api/equipamentos/<int:id_equipamento>/situacao")
    def update_equipamento_situacao(id_equipamento: int):
        payload = request.get_json(silent=True) or {}
        atualizado = svc.update_equipamento_situacao(
            id_equipamento=id_equipamento,
            situacao=payload.get("situacao", ""),
            observacoes=payload.get("observacoes"),
        )
        return jsonify(atualizado)

    @app.get("/api/disponibilidade")
    def disponibilidade():
        inicio = request.args.get("inicio", "")
        fim = request.args.get("fim", "")
        return jsonify(svc.check_disponibilidade(inicio, fim))

    # -------------------------------------------------------------------------
    # API REST - RESERVAS
    # -------------------------------------------------------------------------
    @app.get("/api/reservas")
    def list_reservas():
        situacao = request.args.get("situacao")
        id_usuario = _optional_int(request.args.get("id_usuario"))
        return jsonify(svc.list_reservas(situacao=situacao, id_usuario=id_usuario))

    @app.post("/api/reservas")
    def create_reserva():
        payload = request.get_json(silent=True) or {}
        reserva = svc.create_reserva(payload)
        return jsonify(reserva), 201

    @app.patch("/api/reservas/<int:id_reserva>/situacao")
    def update_reserva_situacao(id_reserva: int):
        payload = request.get_json(silent=True) or {}
        atualizada = svc.update_reserva_situacao(
            id_reserva=id_reserva,
            situacao=payload.get("situacao", ""),
        )
        return jsonify(atualizada)

    # -------------------------------------------------------------------------
    # API REST - ENSAIOS E RESULTADOS
    # -------------------------------------------------------------------------
    @app.get("/api/ensaios")
    def list_ensaios():
        return jsonify(svc.list_ensaios())

    @app.post("/api/ensaios")
    def create_ensaio():
        payload = request.get_json(silent=True) or {}
        ensaio = svc.create_ensaio(payload)
        return jsonify(ensaio), 201

    @app.post("/api/ensaios/<int:id_ensaio>/resultados")
    def create_resultado(id_ensaio: int):
        payload = request.get_json(silent=True) or {}
        resultado = svc.create_resultado(id_ensaio=id_ensaio, data=payload)
        return jsonify(resultado), 201

    # -------------------------------------------------------------------------
    # API REST - HISTÓRICO CONSOLIDADO
    # -------------------------------------------------------------------------
    @app.get("/api/historico")
    def historico():
        return jsonify(
            svc.search_historico(
                id_usuario=_optional_int(request.args.get("id_usuario")),
                id_equipamento=_optional_int(request.args.get("id_equipamento")),
                termo=request.args.get("termo"),
                data_inicio=request.args.get("data_inicio"),
                data_fim=request.args.get("data_fim"),
            )
        )

    return app


def create_wsgi_app() -> Flask:
    """Ponto de entrada WSGI (Gunicorn) aguardando o PostgreSQL no boot."""
    wait_flag = os.getenv("WAIT_FOR_DB", "true").lower() in {"1", "true", "yes"}
    return create_app(wait_for_db=wait_flag)


if __name__ == "__main__":
    settings = load_settings()
    application = create_app(settings=settings, wait_for_db=True)
    application.run(host=settings.app_host, port=settings.app_port, debug=False)
