"""Configurações da aplicação carregadas via variáveis de ambiente."""

from __future__ import annotations

import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover - opcional caso dotenv não esteja instalado
    pass


@dataclass(frozen=True)
class Settings:
    """Parâmetros de conexão com o PostgreSQL e execução do servidor Web."""

    db_host: str = os.getenv("DB_HOST", "localhost")
    db_port: int = int(os.getenv("DB_PORT", "5432"))
    db_name: str = os.getenv("DB_NAME", "lpi_db")
    db_user: str = os.getenv("DB_USER", "lpi_user")
    db_password: str = os.getenv("DB_PASSWORD", "lpi_dev_pass")
    app_host: str = os.getenv("APP_HOST", "0.0.0.0")
    app_port: int = int(os.getenv("APP_PORT", "8000"))
    db_connect_retries: int = int(os.getenv("DB_CONNECT_RETRIES", "15"))
    db_connect_delay: float = float(os.getenv("DB_CONNECT_DELAY", "1.5"))

    @property
    def dsn(self) -> str:
        """Monta a string de conexão (DSN) para o driver psycopg."""
        database_url = os.getenv("DATABASE_URL")
        if database_url:
            return database_url
        return (
            f"host={self.db_host} port={self.db_port} dbname={self.db_name} "
            f"user={self.db_user} password={self.db_password}"
        )


def load_settings() -> Settings:
    """Retorna uma instância atualizada de Settings a partir do ambiente."""
    return Settings(
        db_host=os.getenv("DB_HOST", "localhost"),
        db_port=int(os.getenv("DB_PORT", "5432")),
        db_name=os.getenv("DB_NAME", "lpi_db"),
        db_user=os.getenv("DB_USER", "lpi_user"),
        db_password=os.getenv("DB_PASSWORD", "lpi_dev_pass"),
        app_host=os.getenv("APP_HOST", "0.0.0.0"),
        app_port=int(os.getenv("APP_PORT", "8000")),
        db_connect_retries=int(os.getenv("DB_CONNECT_RETRIES", "15")),
        db_connect_delay=float(os.getenv("DB_CONNECT_DELAY", "1.5")),
    )
