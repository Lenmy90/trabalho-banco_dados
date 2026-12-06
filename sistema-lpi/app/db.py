"""Camada de acesso ao banco de dados PostgreSQL com psycopg3."""

from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from typing import Any, Iterator

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # pragma: no cover - permite testes unitários sem driver instalado
    psycopg = None  # type: ignore[assignment]
    dict_row = None  # type: ignore[assignment]

from app.config import Settings, load_settings

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Erro de domínio/validação devolvido de forma amigável ao usuário."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class Database:
    """Gerencia conexões e transações com o PostgreSQL."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or load_settings()

    def connect(self) -> Any:
        """Abre uma conexão com retorno de linhas como dicionários."""
        if psycopg is None:
            raise RuntimeError(
                "Driver 'psycopg' não instalado. Execute: pip install -r requirements.txt"
            )
        return psycopg.connect(self.settings.dsn, row_factory=dict_row)

    def wait_until_ready(self) -> None:
        """Aguarda o PostgreSQL ficar pronto com retentativas (essencial no Docker)."""
        last_error: Exception | None = None
        for attempt in range(1, self.settings.db_connect_retries + 1):
            try:
                with self.connect() as conn:
                    with conn.cursor() as cur:
                        cur.execute("SELECT 1;")
                logger.info("Conexão com PostgreSQL estabelecida na tentativa %s.", attempt)
                return
            except Exception as exc:  # pragma: no cover - depende de indisponibilidade real
                last_error = exc
                logger.warning(
                    "PostgreSQL ainda indisponível (tentativa %s/%s): %s",
                    attempt,
                    self.settings.db_connect_retries,
                    exc,
                )
                time.sleep(self.settings.db_connect_delay)
        raise RuntimeError(
            f"Não foi possível conectar ao PostgreSQL após "
            f"{self.settings.db_connect_retries} tentativas: {last_error}"
        )

    @contextmanager
    def transaction(self) -> Iterator[Any]:
        """Executa um bloco em transação atômica e traduz erros do PostgreSQL."""
        if psycopg is None:
            raise RuntimeError(
                "Driver 'psycopg' não instalado. Execute: pip install -r requirements.txt"
            )
        try:
            with self.connect() as conn:
                with conn.cursor() as cur:
                    yield cur
                conn.commit()
        except AppError:
            raise
        except psycopg.errors.UniqueViolation as exc:
            detail = _translate_unique_error(exc)
            raise AppError(detail, status_code=409) from exc
        except psycopg.errors.ForeignKeyViolation as exc:
            raise AppError(
                "Operação bloqueada por integridade referencial: verifique se os "
                "registros relacionados existem ou estão vinculados a reservas/ensaios.",
                status_code=409,
            ) from exc
        except psycopg.errors.CheckViolation as exc:
            raise AppError(
                f"Dados inválidos segundo as restrições do banco: {exc.diag.constraint_name or exc}",
                status_code=400,
            ) from exc
        except psycopg.errors.StringDataRightTruncation as exc:
            raise AppError(
                "Um dos campos de texto excede o tamanho máximo permitido pelo banco de dados.",
                status_code=400,
            ) from exc
        except psycopg.errors.NumericValueOutOfRange as exc:
            raise AppError(
                "Um valor numérico informado está fora do limite aceito pelo banco de dados.",
                status_code=400,
            ) from exc
        except psycopg.errors.RaiseException as exc:
            # Erros disparados pelos triggers PL/pgSQL do banco (ex: conflito de horário)
            msg = (exc.diag.message_primary or str(exc)).strip()
            raise AppError(msg, status_code=409) from exc
        except psycopg.OperationalError as exc:
            raise AppError(
                "Falha de comunicação com o banco de dados PostgreSQL. "
                "Verifique se o serviço do banco está em execução.",
                status_code=503,
            ) from exc

    def check_health(self) -> dict:
        """Verifica conectividade e versão do PostgreSQL."""
        if psycopg is None:
            raise RuntimeError(
                "Driver 'psycopg' não instalado. Execute: pip install -r requirements.txt"
            )
        try:
            with self.connect() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT current_database() AS banco, version() AS versao;")
                    row = cur.fetchone()
                    return {
                        "status": "ok",
                        "banco": row["banco"],
                        "postgresql": row["versao"].split(",")[0],
                    }
        except psycopg.OperationalError as exc:
            raise AppError(
                "Falha de comunicação com o banco de dados PostgreSQL. "
                "Verifique se o serviço do banco está em execução.",
                status_code=503,
            ) from exc


def _translate_unique_error(exc: psycopg.errors.UniqueViolation) -> str:
    """Converte violações de unicidade em mensagens claras em português."""
    constraint = (exc.diag.constraint_name or "").lower()
    if "email" in constraint:
        return "Já existe um usuário cadastrado com este endereço de e-mail."
    if "identificacao" in constraint:
        return "Já existe um equipamento cadastrado com esta identificação."
    if "numero_serie" in constraint:
        return "Já existe um equipamento cadastrado com este número de série."
    if "reserva_equipamento" in constraint:
        return "Este equipamento já está associado à reserva informada."
    return "Já existe um registro com os mesmos dados únicos informados."
