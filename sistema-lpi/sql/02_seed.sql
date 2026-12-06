BEGIN;

-- -----------------------------------------------------------------------------
-- 1. USUÁRIOS DO LPI (Docentes, Pós-Graduação e Graduação)
-- -----------------------------------------------------------------------------
INSERT INTO usuario (nome, email, vinculo, orientador_projeto) VALUES
    ('Prof. Dr. Carlos Eduardo Mendes', 'carlos.mendes@nullen.br', 'docente', 'Coordenação LPI - Dinâmica Estrutural'),
    ('Profa. Dra. Fernanda Ribeiro',    'fernanda.ribeiro@nullen.br', 'docente', 'Projeto CNPq - Análise Modal Experimental'),
    ('Lucas Henrique Oliveira',         'lucas.oliveira@estudante.nullen.br', 'pos_graduacao', 'Prof. Carlos Mendes / Doutorado em Monitoramento Estrutural'),
    ('Mariana Costa Silva',             'mariana.silva@estudante.nullen.br', 'pos_graduacao', 'Profa. Fernanda Ribeiro / Mestrado em Compósitos'),
    ('Rafael Augusto Santos',           'rafael.santos@estudante.nullen.br', 'graduacao', 'Prof. Carlos Mendes / IC - Identificação Modal de Vigas'),
    ('Beatriz Almeida Souza',           'beatriz.souza@estudante.nullen.br', 'graduacao', 'Profa. Fernanda Ribeiro / TCC - Amortecimento em Placas');

-- -----------------------------------------------------------------------------
-- 2. EQUIPAMENTOS DO LPI
-- -----------------------------------------------------------------------------
INSERT INTO equipamento (identificacao, tipo, modelo, numero_serie, situacao, observacoes) VALUES
    ('LPI-DAQ-01',  'modulo_aquisicao', 'NI cDAQ-9174 + NI 9234 (4 canais IEPE)', 'NI9234-2023-001', 'disponivel',    'Calibração válida até 12/2027. Taxa máxima 51,2 kS/s.'),
    ('LPI-DAQ-02',  'modulo_aquisicao', 'NI cDAQ-9178 + 2x NI 9234 (8 canais)',   'NI9234-2024-008', 'disponivel',    'Chassi de 8 slots para ensaios multicanal.'),
    ('LPI-ACEL-01', 'acelerometro',     'PCB Piezotronics 352C33 (100 mV/g)',     'PCB-352C33-4102', 'disponivel',    'Sensibilidade nominal 101,2 mV/g. Uso geral.'),
    ('LPI-ACEL-02', 'acelerometro',     'PCB Piezotronics 352C33 (100 mV/g)',     'PCB-352C33-4103', 'disponivel',    'Sensibilidade nominal 99,8 mV/g. Uso geral.'),
    ('LPI-ACEL-03', 'acelerometro',     'PCB Piezotronics 356A15 Triaxial',       'PCB-356A15-8821', 'disponivel',    'Acelerômetro triaxial IEPE. Requer 3 canais.'),
    ('LPI-ACEL-04', 'acelerometro',     'Brüel & Kjær 4507-B-004',                'BK-4507-1904',    'em_manutencao', 'Enviado para recalibração periódica em nov/2026.'),
    ('LPI-MART-01', 'martelo_impacto',  'PCB Piezotronics 086C03 (Ponteiras kit)','PCB-086C03-3310', 'disponivel',    'Inclui ponteiras de aço, vinil e borracha.'),
    ('LPI-MART-02', 'martelo_impacto',  'PCB Piezotronics 086E80 (Miniatura)',    'PCB-086E80-5502', 'disponivel',    'Indicado para estruturas leves e pequenas.'),
    ('LPI-CABO-01', 'cabo',             'Kit 4 Cabos Coaxiais BNC-10/32 (3 m)',   'CABO-BNC-001',    'disponivel',    'Cabos de baixo ruído para sensores IEPE.'),
    ('LPI-CABO-02', 'cabo',             'Kit 4 Cabos Coaxiais BNC-10/32 (5 m)',   'CABO-BNC-002',    'disponivel',    'Uso em bancadas de médio porte.'),
    ('LPI-NOTE-01', 'notebook',         'Lenovo ThinkPad T14 (LabVIEW + Python)', 'LNV-T14-90412',   'disponivel',    'Software NI-DAQmx e scripts FRF pré-instalados.'),
    ('LPI-NOTE-02', 'notebook',         'Dell Precision 3570 (MATLAB + DAQ)',     'DLL-3570-77319',  'inativo',       'Aguardando substituição de bateria e placa-mãe.');

-- -----------------------------------------------------------------------------
-- 3. RESERVAS (Histórico concluído, reservas ativas futuras e uma cancelada)
-- -----------------------------------------------------------------------------
INSERT INTO reserva (id_usuario, data_hora_inicio, data_hora_fim, finalidade, situacao) VALUES
    -- Reserva 1 (Concluída)
    (5, '2026-11-18 09:00:00', '2026-11-18 12:00:00', 'Ensaio modal de viga engastada-livre de alumínio 6061 (IC)', 'concluida'),
    -- Reserva 2 (Concluída)
    (4, '2026-11-22 14:00:00', '2026-11-22 17:30:00', 'Caracterização modal de placa laminada de fibra de carbono', 'concluida'),
    -- Reserva 3 (Concluída)
    (3, '2026-11-25 08:30:00', '2026-11-25 11:30:00', 'Ensaio de pórtico metálico para validação de modelo em elementos finitos', 'concluida'),
    -- Reserva 4 (Concluída)
    (6, '2026-11-28 13:30:00', '2026-11-28 16:30:00', 'Avaliação de amortecimento em placa de aço com manta viscoelástica (TCC)', 'concluida'),
    -- Reserva 5 (Cancelada - para demonstrar histórico e regra que bloqueia ensaio)
    (5, '2026-11-30 10:00:00', '2026-11-30 12:00:00', 'Repetição de ensaio na viga de alumínio (cancelada por ajuste na bancada)', 'cancelada'),
    -- Reserva 6 (Ativa - futura)
    (3, '2026-12-10 09:00:00', '2026-12-10 12:00:00', 'Aquisição de FRFs em estrutura tubular com sensor triaxial', 'ativa'),
    -- Reserva 7 (Ativa - futura, mesmo dia à tarde, sem conflito)
    (4, '2026-12-10 14:00:00', '2026-12-10 17:00:00', 'Ensaio modal comparativo em corpo de prova compósito pós-fadiga', 'ativa');

-- -----------------------------------------------------------------------------
-- 4. ASSOCIAÇÃO RESERVA <-> EQUIPAMENTOS (N:N)
-- -----------------------------------------------------------------------------
INSERT INTO reserva_equipamento (id_reserva, id_equipamento) VALUES
    -- Reserva 1: DAQ-01, ACEL-01, MART-01, CABO-01, NOTE-01
    (1, 1), (1, 3), (1, 7), (1, 9), (1, 11),
    -- Reserva 2: DAQ-01, ACEL-01, ACEL-02, MART-02, CABO-01, NOTE-01
    (2, 1), (2, 3), (2, 4), (2, 8), (2, 9), (2, 11),
    -- Reserva 3: DAQ-02, ACEL-03, MART-01, CABO-02, NOTE-01
    (3, 2), (3, 5), (3, 7), (3, 10), (3, 11),
    -- Reserva 4: DAQ-01, ACEL-02, MART-01, CABO-01, NOTE-01
    (4, 1), (4, 4), (4, 7), (4, 9), (4, 11),
    -- Reserva 5 (cancelada): DAQ-01, ACEL-01
    (5, 1), (5, 3),
    -- Reserva 6 (ativa - 10/12 manhã): DAQ-02, ACEL-03, MART-01, CABO-02, NOTE-01
    (6, 2), (6, 5), (6, 7), (6, 10), (6, 11),
    -- Reserva 7 (ativa - 10/12 tarde): DAQ-01, ACEL-01, ACEL-02, MART-02, CABO-01, NOTE-01
    (7, 1), (7, 3), (7, 4), (7, 8), (7, 9), (7, 11);

-- -----------------------------------------------------------------------------
-- 5. ENSAIOS REALIZADOS
-- -----------------------------------------------------------------------------
INSERT INTO ensaio (id_reserva, data_ensaio, descricao, corpo_prova, condicoes_ensaio) VALUES
    (
        1,
        '2026-11-18 09:45:00',
        'Ensaio de impacto por martelo com acelerômetro fixo na extremidade livre e excitação em 5 pontos ao longo do vão.',
        'Viga engastada-livre de Alumínio 6061 (500 x 25 x 5 mm)',
        'Temperatura ambiente 22,5°C; engaste em morsa rígida com torque de 35 N.m; ponteira de aço; taxa de amostragem 2048 Hz; 5 médias por ponto; janela exponencial.'
    ),
    (
        2,
        '2026-11-22 15:00:00',
        'Levantamento de funções de resposta em frequência (FRF) em malha 3x3 com martelo miniatura.',
        'Placa laminada de fibra de carbono/epóxi [0/90]4s (300 x 200 x 2,4 mm)',
        'Temperatura 21,8°C; condição livre-livre suspensa por fios elásticos de nylon; ponteira de vinil; taxa 4096 Hz; 8 médias; coerência verificada > 0,97.'
    ),
    (
        3,
        '2026-11-25 09:20:00',
        'Análise modal experimental triaxial para identificação de modos flexionais e torcionais do pórtico.',
        'Pórtico metálico em aço SAE 1020 de dois pavimentos (altura 800 mm)',
        'Temperatura 23,0°C; base parafusada à mesa inercial; ponteira de borracha dura; taxa 1024 Hz; 10 médias lineares.'
    ),
    (
        4,
        '2026-11-28 14:10:00',
        'Ensaio de referência da placa de aço sem camada viscoelástica (configuração baseline).',
        'Placa retangular de aço galvanizado (400 x 250 x 1,5 mm) - Sem manta',
        'Temperatura 22,0°C; suspensão livre-livre; taxa 2048 Hz; 6 médias; janela força-exponencial.'
    ),
    (
        4,
        '2026-11-28 15:25:00',
        'Ensaio comparativo após aplicação de manta viscoelástica de 2 mm na face posterior da placa.',
        'Placa retangular de aço galvanizado (400 x 250 x 1,5 mm) - Com manta viscoelástica',
        'Temperatura 22,2°C; suspensão livre-livre; taxa 2048 Hz; 6 médias; mesmas posições de excitação do baseline.'
    );

-- -----------------------------------------------------------------------------
-- 6. RESULTADOS DOS ENSAIOS
-- -----------------------------------------------------------------------------
INSERT INTO resultado (
    id_ensaio, modo_vibracao, frequencia_natural_hz, fator_amortecimento_pct,
    outras_grandezas, observacoes, caminho_arquivo_dados
) VALUES
    -- Ensaio 1 (Viga de Alumínio)
    (1, '1º Modo Flexional',  16.4200, 0.4800, 'Coerência = 0,994; Pico FRF = 42,8 m/s²/N', 'Excelente concordância com modelo analítico de Euler-Bernoulli (erro < 1,5%).', '/dados_lpi/2026/11/ensaio_01_viga_al6061_modo1.csv'),
    (1, '2º Modo Flexional', 102.8500, 0.3500, 'Coerência = 0,991; Pico FRF = 31,2 m/s²/N', 'Nó modal identificado próximo a 78% do comprimento.', '/dados_lpi/2026/11/ensaio_01_viga_al6061_modo2.csv'),
    (1, '3º Modo Flexional', 287.6000, 0.2900, 'Coerência = 0,985; Pico FRF = 19,5 m/s²/N', 'Leve redução de amplitude acima de 250 Hz devido à ponteira.', '/dados_lpi/2026/11/ensaio_01_viga_al6061_modo3.csv'),

    -- Ensaio 2 (Placa Compósito)
    (2, '1º Modo Torcional',  68.1500, 1.1200, 'Coerência = 0,988; MAC diagonal = 0,96', 'Amortecimento superior ao de metais devido à matriz epóxi.', '/dados_lpi/2026/11/ensaio_02_placa_cfrp_frf.tdms'),
    (2, '1º Modo Flexional', 114.9000, 1.0500, 'Coerência = 0,992; MAC diagonal = 0,98', 'Modo bem isolado, sem acoplamento significativo.', '/dados_lpi/2026/11/ensaio_02_placa_cfrp_frf.tdms'),
    (2, '2º Modo Torcional', 196.4000, 1.2400, 'Coerência = 0,979', 'Pequena assimetria atribuída ao ponto de colagem do sensor.', '/dados_lpi/2026/11/ensaio_02_placa_cfrp_frf.tdms'),

    -- Ensaio 3 (Pórtico Metálico)
    (3, '1º Modo Lateral (X)',  8.7400, 0.6200, 'Razão modal topo/meio = 1,61', 'Modo dominante em fase entre os dois pavimentos.', '/dados_lpi/2026/11/ensaio_03_portico_triaxial.csv'),
    (3, '2º Modo Lateral (X)', 24.3100, 0.5400, 'Razão modal topo/meio = -0,63', 'Pavimentos em oposição de fase; dados usados na calibração MEF.', '/dados_lpi/2026/11/ensaio_03_portico_triaxial.csv'),
    (3, '1º Modo Torcional',   31.8500, 0.7100, 'Componente Z desprezível', 'Identificado claramente no canal Y do sensor triaxial.', '/dados_lpi/2026/11/ensaio_03_portico_triaxial.csv'),

    -- Ensaio 4 (Placa Aço Baseline)
    (4, '1º Modo Flexional',  44.2000, 0.3100, 'Coerência = 0,995', 'Referência sem tratamento viscoelástico.', '/dados_lpi/2026/11/ensaio_04_aco_baseline.csv'),

    -- Ensaio 5 (Placa Aço com Manta Viscoelástica)
    (5, '1º Modo Flexional',  41.8500, 2.8400, 'Coerência = 0,990; Ganho de amortecimento ~9x', 'Aumento expressivo do fator de amortecimento com leve queda de frequência pela massa adicional.', '/dados_lpi/2026/11/ensaio_05_aco_viscoelastica.csv'),
    (5, '2º Modo Flexional', 118.3000, 3.1500, 'Coerência = 0,986', 'Efeito dissipativo ainda mais pronunciado no segundo modo.', '/dados_lpi/2026/11/ensaio_05_aco_viscoelastica.csv');

COMMIT;
