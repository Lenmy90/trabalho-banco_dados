from __future__ import annotations

import os
import unittest
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from app.db import AppError, Database
from app.services import LPIService, _parse_datetime, _parse_optional_decimal


class _FakeCursor:
    """Cursor em memória usado nos testes unitários de validação de domínio."""

    def __init__(self, responses: list):
        self._responses = list(responses)
        self.executed: list[tuple[str, object]] = []

    def execute(self, query: str, params=None):
        self.executed.append((query, params))

    def fetchone(self):
        return self._responses.pop(0) if self._responses else None

    def fetchall(self):
        return self._responses.pop(0) if self._responses else []


class _FakeDatabase:
    def __init__(self, responses: list | None = None):
        self.cursor = _FakeCursor(responses or [])

    @contextmanager
    def transaction(self):
        yield self.cursor


class TestValidacoesDominio(unittest.TestCase):
    """Testa validações de entrada e regras de negócio na camada de serviço."""

    def test_parse_datetime_aceita_iso_e_rejeita_invalido(self):
        dt = _parse_datetime("2026-12-05T14:30", "Início")
        self.assertEqual(dt, datetime(2026, 12, 5, 14, 30))
        with self.assertRaises(AppError):
            _parse_datetime("data-invalida", "Início")

    def test_parse_decimal_limites(self):
        self.assertEqual(
            _parse_optional_decimal("42,50", "Frequência", strictly_positive=True),
            Decimal("42.50"),
        )
        with self.assertRaises(AppError):
            _parse_optional_decimal("0", "Frequência", strictly_positive=True)
        with self.assertRaises(AppError):
            _parse_optional_decimal("120", "Amortecimento", min_value=Decimal("0"), max_value=Decimal("100"))

    def test_usuario_aluno_exige_orientador(self):
        svc = LPIService(_FakeDatabase())
        with self.assertRaises(AppError) as ctx:
            svc.create_usuario(
                {
                    "nome": "Aluno Sem Orientador",
                    "email": "aluno@nullen.br",
                    "vinculo": "graduacao",
                    "orientador_projeto": "",
                }
            )
        self.assertIn("orientador/projeto", ctx.exception.message.lower())

    def test_reserva_rejeita_fim_menor_ou_igual_inicio(self):
        svc = LPIService(_FakeDatabase())
        with self.assertRaises(AppError) as ctx:
            svc.create_reserva(
                {
                    "id_usuario": 1,
                    "data_hora_inicio": "2026-12-10T10:00",
                    "data_hora_fim": "2026-12-10T09:00",
                    "finalidade": "Ensaio de viga",
                    "equipamentos_ids": [1],
                }
            )
        self.assertIn("posterior", ctx.exception.message.lower())

    def test_reserva_rejeita_sem_equipamentos(self):
        svc = LPIService(_FakeDatabase())
        with self.assertRaises(AppError) as ctx:
            svc.create_reserva(
                {
                    "id_usuario": 1,
                    "data_hora_inicio": "2026-12-10T09:00",
                    "data_hora_fim": "2026-12-10T11:00",
                    "finalidade": "Ensaio de placa",
                    "equipamentos_ids": [],
                }
            )
        self.assertIn("pelo menos um equipamento", ctx.exception.message.lower())

    def test_reserva_bloqueia_equipamento_em_manutencao(self):
        fake_db = _FakeDatabase(
            responses=[
                {"id_usuario": 1, "nome": "Prof. Carlos", "ativo": True},
                [{"id_equipamento": 6, "identificacao": "LPI-ACEL-04", "situacao": "em_manutencao"}],
            ]
        )
        svc = LPIService(fake_db)
        with self.assertRaises(AppError) as ctx:
            svc.create_reserva(
                {
                    "id_usuario": 1,
                    "data_hora_inicio": "2026-12-10T09:00",
                    "data_hora_fim": "2026-12-10T11:00",
                    "finalidade": "Teste modal",
                    "equipamentos_ids": [6],
                }
            )
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("LPI-ACEL-04", ctx.exception.message)

    def test_reserva_bloqueia_conflito_de_horario(self):
        fake_db = _FakeDatabase(
            responses=[
                {"id_usuario": 3, "nome": "Lucas", "ativo": True},
                [{"id_equipamento": 1, "identificacao": "LPI-DAQ-01", "situacao": "disponivel"}],
                [
                    {
                        "identificacao": "LPI-DAQ-01",
                        "id_reserva": 7,
                        "data_hora_inicio": datetime(2026, 12, 10, 14, 0),
                        "data_hora_fim": datetime(2026, 12, 10, 17, 0),
                        "usuario_nome": "Mariana Costa Silva",
                    }
                ],
            ]
        )
        svc = LPIService(fake_db)
        with self.assertRaises(AppError) as ctx:
            svc.create_reserva(
                {
                    "id_usuario": 3,
                    "data_hora_inicio": "2026-12-10T15:00",
                    "data_hora_fim": "2026-12-10T18:00",
                    "finalidade": "Ensaio sobreposto",
                    "equipamentos_ids": [1],
                }
            )
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("Conflito de horário", ctx.exception.message)
        self.assertIn("LPI-DAQ-01", ctx.exception.message)

    def test_ensaio_bloqueia_reserva_cancelada(self):
        fake_db = _FakeDatabase(responses=[{"id_reserva": 5, "situacao": "cancelada"}])
        svc = LPIService(fake_db)
        with self.assertRaises(AppError) as ctx:
            svc.create_ensaio(
                {
                    "id_reserva": 5,
                    "data_ensaio": "2026-12-01T10:00",
                    "descricao": "Ensaio de impacto na viga",
                    "corpo_prova": "Viga de alumínio",
                    "condicoes_ensaio": "22°C, taxa 2048 Hz",
                }
            )
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("cancelada", ctx.exception.message.lower())

    def test_resultado_exige_ao_menos_uma_grandeza_e_caminho(self):
        svc = LPIService(_FakeDatabase())
        with self.assertRaises(AppError):
            svc.create_resultado(
                1,
                {
                    "modo_vibracao": "1º Modo",
                    "caminho_arquivo_dados": "/dados_lpi/teste.csv",
                },
            )
        with self.assertRaises(AppError):
            svc.create_resultado(
                1,
                {
                    "frequencia_natural_hz": "25.4",
                    "caminho_arquivo_dados": "",
                },
            )
        with self.assertRaises(AppError):
            svc.create_resultado(
                1,
                {
                    "frequencia_natural_hz": "25.4",
                    "caminho_arquivo_dados": None,
                },
            )
        with self.assertRaises(AppError):
            svc.create_resultado(
                1,
                {
                    "frequencia_natural_hz": "1000000",
                    "caminho_arquivo_dados": "/dados_lpi/teste.csv",
                },
            )

    def test_usuario_rejeita_nulo_e_aceita_docente_sem_orientador(self):
        fake_db = _FakeDatabase(
            responses=[
                {
                    "id_usuario": 10,
                    "nome": "Prof. Teste",
                    "email": "prof.teste@nullen.br",
                    "vinculo": "docente",
                    "orientador_projeto": None,
                    "ativo": True,
                    "criado_em": datetime(2026, 12, 4, 10, 0),
                }
            ]
        )
        svc = LPIService(fake_db)
        with self.assertRaises(AppError):
            svc.create_usuario({"nome": None, "email": "x@nullen.br", "vinculo": "docente"})
        with self.assertRaises(AppError):
            svc.create_usuario({"nome": "Nome Valido", "email": "email-invalido", "vinculo": "docente"})
        criado = svc.create_usuario(
            {"nome": "Prof. Teste", "email": "PROF.TESTE@NULLEN.BR", "vinculo": "docente"}
        )
        self.assertEqual(criado["email"], "prof.teste@nullen.br")

    def test_equipamento_rejeita_campos_nulos_e_tipo_invalido(self):
        svc = LPIService(_FakeDatabase())
        with self.assertRaises(AppError):
            svc.create_equipamento(
                {
                    "identificacao": None,
                    "tipo": "acelerometro",
                    "modelo": "PCB 352C33",
                    "numero_serie": "SN-01",
                }
            )
        with self.assertRaises(AppError):
            svc.create_equipamento(
                {
                    "identificacao": "LPI-ACEL-99",
                    "tipo": "osciloscopio",
                    "modelo": "Tektronix",
                    "numero_serie": "SN-02",
                }
            )

    def test_reserva_rejeita_booleano_e_finalidade_nula(self):
        svc = LPIService(_FakeDatabase())
        with self.assertRaises(AppError):
            svc.create_reserva(
                {
                    "id_usuario": True,
                    "data_hora_inicio": "2026-12-10T09:00",
                    "data_hora_fim": "2026-12-10T11:00",
                    "finalidade": "Ensaio de viga",
                    "equipamentos_ids": [1],
                }
            )
        with self.assertRaises(AppError):
            svc.create_reserva(
                {
                    "id_usuario": 1,
                    "data_hora_inicio": "2026-12-10T09:00",
                    "data_hora_fim": "2026-12-10T11:00",
                    "finalidade": None,
                    "equipamentos_ids": [1],
                }
            )

    def test_cancelar_reserva_com_ensaios_e_bloqueado(self):
        fake_db = _FakeDatabase(
            responses=[
                {"id_reserva": 1, "situacao": "ativa"},
                {"total": 2},
            ]
        )
        svc = LPIService(fake_db)
        with self.assertRaises(AppError) as ctx:
            svc.update_reserva_situacao(1, "cancelada")
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("ensaios registrados", ctx.exception.message.lower())

    def test_disponibilidade_e_historico_validam_intervalos(self):
        svc = LPIService(_FakeDatabase())
        with self.assertRaises(AppError):
            svc.check_disponibilidade("2026-12-10T12:00", "2026-12-10T10:00")
        with self.assertRaises(AppError):
            svc.search_historico(data_inicio="2026-12-10T12:00", data_fim="2026-12-09T12:00")

    def test_update_usuario_ativo_valida_booleano_e_atualiza(self):
        svc_err = LPIService(_FakeDatabase())
        with self.assertRaises(AppError):
            svc_err.update_usuario_ativo(1, "sim")

        fake_db = _FakeDatabase(
            responses=[
                {
                    "id_usuario": 5,
                    "nome": "Rafael Augusto Santos",
                    "email": "rafael.santos@estudante.nullen.br",
                    "vinculo": "graduacao",
                    "orientador_projeto": "Prof. Carlos",
                    "ativo": False,
                    "criado_em": datetime(2026, 12, 4, 10, 0),
                }
            ]
        )
        svc = LPIService(fake_db)
        atualizado = svc.update_usuario_ativo(5, False)
        self.assertFalse(atualizado["ativo"])


@unittest.skipUnless(
    os.getenv("RUN_DB_TESTS") == "1",
    "Defina RUN_DB_TESTS=1 com PostgreSQL ativo para executar testes de integração.",
)
class TestIntegracaoPostgreSQL(unittest.TestCase):
    """Testes ponta a ponta diretamente no PostgreSQL real."""

    @classmethod
    def setUpClass(cls):
        cls.db = Database()
        cls.svc = LPIService(cls.db)
        root = Path(__file__).resolve().parent.parent
        with cls.db.connect() as conn:
            conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute((root / "sql" / "01_schema.sql").read_text(encoding="utf-8"))
                cur.execute((root / "sql" / "02_seed.sql").read_text(encoding="utf-8"))

    def test_fluxo_completo_reserva_ensaio_resultado_e_conflito(self):
        # Cria reserva sem conflito
        res = self.svc.create_reserva(
            {
                "id_usuario": 5,
                "data_hora_inicio": "2026-12-12T08:00",
                "data_hora_fim": "2026-12-12T10:00",
                "finalidade": "Teste automatizado de integração",
                "equipamentos_ids": [1, 3],
            }
        )
        self.assertGreater(res["id_reserva"], 0)

        # Tenta reservar mesmo equipamento em horário sobreposto -> deve falhar (409)
        with self.assertRaises(AppError) as ctx:
            self.svc.create_reserva(
                {
                    "id_usuario": 4,
                    "data_hora_inicio": "2026-12-12T09:30",
                    "data_hora_fim": "2026-12-12T11:30",
                    "finalidade": "Conflito esperado",
                    "equipamentos_ids": [1],
                }
            )
        self.assertEqual(ctx.exception.status_code, 409)

        # Reserva adjacente (10:00 às 12:00) deve ser aceita sem conflito
        adj = self.svc.create_reserva(
            {
                "id_usuario": 4,
                "data_hora_inicio": "2026-12-12T10:00",
                "data_hora_fim": "2026-12-12T12:00",
                "finalidade": "Reserva adjacente válida",
                "equipamentos_ids": [1],
            }
        )
        self.assertGreater(adj["id_reserva"], res["id_reserva"])

        # Registra ensaio e resultado vinculados à reserva criada
        ens = self.svc.create_ensaio(
            {
                "id_reserva": res["id_reserva"],
                "data_ensaio": "2026-12-12T08:30",
                "descricao": "Ensaio modal automatizado",
                "corpo_prova": "Viga de teste",
                "condicoes_ensaio": "22°C, 2048 Hz",
            }
        )
        rslt = self.svc.create_resultado(
            ens["id_ensaio"],
            {
                "modo_vibracao": "1º Modo",
                "frequencia_natural_hz": "33.75",
                "fator_amortecimento_pct": "0.52",
                "caminho_arquivo_dados": "/dados_lpi/2026/12/teste_integracao.csv",
            },
        )
        self.assertGreater(rslt["id_resultado"], 0)

        # Não permite cancelar reserva que já possui ensaio (RN05: aplicação + trigger)
        with self.assertRaises(AppError) as ctx_cancel:
            self.svc.update_reserva_situacao(res["id_reserva"], "cancelada")
        self.assertEqual(ctx_cancel.exception.status_code, 409)

        # Verifica que o trigger do PostgreSQL também bloqueia cancelamento direto via SQL
        with self.assertRaises(AppError) as ctx_trg:
            with self.db.transaction() as cur:
                cur.execute(
                    "UPDATE reserva SET situacao = 'cancelada' WHERE id_reserva = %s;",
                    (res["id_reserva"],),
                )
        self.assertEqual(ctx_trg.exception.status_code, 409)

        # Verifica índice único case-insensitive em usuario(LOWER(email))
        with self.assertRaises(AppError) as ctx_email:
            with self.db.transaction() as cur:
                cur.execute(
                    """
                    INSERT INTO usuario (nome, email, vinculo, orientador_projeto)
                    VALUES ('Duplicado Case', 'CARLOS.MENDES@NULLEN.BR', 'docente', NULL);
                    """
                )
        self.assertEqual(ctx_email.exception.status_code, 409)

        # Desativa usuário e verifica bloqueio tanto na aplicação quanto no trigger do SGBD
        desativado = self.svc.update_usuario_ativo(6, False)
        self.assertFalse(desativado["ativo"])
        with self.assertRaises(AppError):
            self.svc.create_reserva(
                {
                    "id_usuario": 6,
                    "data_hora_inicio": "2026-12-15T09:00",
                    "data_hora_fim": "2026-12-15T11:00",
                    "finalidade": "Reserva por usuário inativo",
                    "equipamentos_ids": [1],
                }
            )
        with self.assertRaises(AppError) as ctx_trg_usr:
            with self.db.transaction() as cur:
                cur.execute(
                    """
                    INSERT INTO reserva (id_usuario, data_hora_inicio, data_hora_fim, finalidade, situacao)
                    VALUES (6, '2026-12-15 09:00:00', '2026-12-15 11:00:00', 'Teste trigger inativo', 'ativa');
                    """
                )
        self.assertEqual(ctx_trg_usr.exception.status_code, 409)
        self.svc.update_usuario_ativo(6, True)


if __name__ == "__main__":
    unittest.main()
