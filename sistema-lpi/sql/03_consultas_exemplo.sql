-- 1. Resumo geral de registros no banco
SELECT 'usuario' AS tabela, COUNT(*) AS total FROM usuario
UNION ALL SELECT 'equipamento', COUNT(*) FROM equipamento
UNION ALL SELECT 'reserva', COUNT(*) FROM reserva
UNION ALL SELECT 'reserva_equipamento', COUNT(*) FROM reserva_equipamento
UNION ALL SELECT 'ensaio', COUNT(*) FROM ensaio
UNION ALL SELECT 'resultado', COUNT(*) FROM resultado;

-- 2. Consultar equipamentos disponíveis em um intervalo específico
SELECT e.id_equipamento, e.identificacao, e.tipo, e.modelo, e.situacao
  FROM equipamento e
 WHERE e.situacao = 'disponivel'
   AND NOT EXISTS (
       SELECT 1
         FROM reserva_equipamento re
         JOIN reserva r ON r.id_reserva = re.id_reserva
        WHERE re.id_equipamento = e.id_equipamento
          AND r.situacao = 'ativa'
          AND r.data_hora_inicio < TIMESTAMP '2026-12-10 11:00:00'
          AND r.data_hora_fim > TIMESTAMP '2026-12-10 09:30:00'
   )
 ORDER BY e.tipo, e.identificacao;

-- 3. Histórico completo vinculando Usuário -> Reserva -> Equipamentos -> Ensaio -> Resultados
SELECT
    u.nome AS responsavel,
    u.vinculo,
    r.id_reserva,
    r.data_hora_inicio,
    r.situacao AS situacao_reserva,
    COALESCE(
        (
            SELECT STRING_AGG(eq.identificacao, ', ' ORDER BY eq.identificacao)
              FROM reserva_equipamento re
              JOIN equipamento eq ON eq.id_equipamento = re.id_equipamento
             WHERE re.id_reserva = r.id_reserva
        ),
        ''
    ) AS equipamentos_utilizados,
    e.id_ensaio,
    e.corpo_prova,
    res.modo_vibracao,
    res.frequencia_natural_hz,
    res.fator_amortecimento_pct,
    res.caminho_arquivo_dados
  FROM resultado res
  JOIN ensaio e ON e.id_ensaio = res.id_ensaio
  JOIN reserva r ON r.id_reserva = e.id_reserva
  JOIN usuario u ON u.id_usuario = r.id_usuario
 ORDER BY e.data_ensaio DESC, res.id_resultado ASC;

-- 4. Ranking de utilização de equipamentos (reservas não canceladas)
SELECT
    eq.identificacao,
    eq.tipo,
    eq.modelo,
    eq.situacao,
    COUNT(r.id_reserva) AS total_reservas
  FROM equipamento eq
  LEFT JOIN reserva_equipamento re ON re.id_equipamento = eq.id_equipamento
  LEFT JOIN reserva r ON r.id_reserva = re.id_reserva AND r.situacao <> 'cancelada'
 GROUP BY eq.id_equipamento
 ORDER BY total_reservas DESC, eq.identificacao;

-- 5. Agenda de reservas ativas com responsável e equipamentos alocados
SELECT
    r.id_reserva,
    u.nome AS responsavel,
    u.vinculo,
    r.data_hora_inicio,
    r.data_hora_fim,
    r.finalidade,
    STRING_AGG(eq.identificacao, ', ' ORDER BY eq.identificacao) AS equipamentos
  FROM reserva r
  JOIN usuario u ON u.id_usuario = r.id_usuario
  JOIN reserva_equipamento re ON re.id_reserva = r.id_reserva
  JOIN equipamento eq ON eq.id_equipamento = re.id_equipamento
 WHERE r.situacao = 'ativa'
 GROUP BY r.id_reserva, u.nome, u.vinculo
 ORDER BY r.data_hora_inicio ASC;

-- 6. Resumo de atividade no laboratório agrupado por vínculo do usuário
SELECT
    u.vinculo,
    COUNT(DISTINCT u.id_usuario) AS total_usuarios,
    COUNT(DISTINCT r.id_reserva) FILTER (WHERE r.situacao <> 'cancelada') AS reservas_validas,
    COUNT(DISTINCT e.id_ensaio) AS total_ensaios,
    COUNT(DISTINCT res.id_resultado) AS total_resultados
  FROM usuario u
  LEFT JOIN reserva r ON r.id_usuario = u.id_usuario
  LEFT JOIN ensaio e ON e.id_reserva = r.id_reserva
  LEFT JOIN resultado res ON res.id_ensaio = e.id_ensaio
 GROUP BY u.vinculo
 ORDER BY u.vinculo;
