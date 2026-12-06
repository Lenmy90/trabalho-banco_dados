-- Limpeza opcional para recriação a partir de uma base limpa
DROP TABLE IF EXISTS resultado CASCADE;
DROP TABLE IF EXISTS ensaio CASCADE;
DROP TABLE IF EXISTS reserva_equipamento CASCADE;
DROP TABLE IF EXISTS reserva CASCADE;
DROP TABLE IF EXISTS equipamento CASCADE;
DROP TABLE IF EXISTS usuario CASCADE;

DROP FUNCTION IF EXISTS fn_validar_reserva_usuario() CASCADE;
DROP FUNCTION IF EXISTS fn_validar_reserva_equipamento() CASCADE;
DROP FUNCTION IF EXISTS fn_validar_atualizacao_reserva() CASCADE;
DROP FUNCTION IF EXISTS fn_validar_ensaio_reserva() CASCADE;

-- =============================================================================
-- 1. TABELA: usuario
-- Armazena alunos de graduação, pós-graduação e docentes usuários do LPI.
-- =============================================================================
CREATE TABLE usuario (
    id_usuario         SERIAL       PRIMARY KEY,
    nome               VARCHAR(120) NOT NULL,
    email              VARCHAR(150) NOT NULL,
    vinculo            VARCHAR(20)  NOT NULL,
    orientador_projeto VARCHAR(200),
    ativo              BOOLEAN      NOT NULL DEFAULT TRUE,
    criado_em          TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_usuario_email UNIQUE (email),
    CONSTRAINT ck_usuario_nome_nao_vazio CHECK (LENGTH(TRIM(nome)) > 0),
    CONSTRAINT ck_usuario_email_formato CHECK (email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$'),
    CONSTRAINT ck_usuario_vinculo CHECK (vinculo IN ('graduacao', 'pos_graduacao', 'docente')),
    CONSTRAINT ck_usuario_orientador_alunos CHECK (
        vinculo = 'docente' OR (orientador_projeto IS NOT NULL AND LENGTH(TRIM(orientador_projeto)) > 0)
    )
);

-- =============================================================================
-- 2. TABELA: equipamento
-- Armazena equipamentos utilizados em ensaios de análise modal no LPI.
-- =============================================================================
CREATE TABLE equipamento (
    id_equipamento SERIAL       PRIMARY KEY,
    identificacao  VARCHAR(50)  NOT NULL,
    tipo           VARCHAR(30)  NOT NULL,
    modelo         VARCHAR(100) NOT NULL,
    numero_serie   VARCHAR(80)  NOT NULL,
    situacao       VARCHAR(20)  NOT NULL DEFAULT 'disponivel',
    observacoes    TEXT,
    criado_em      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_equipamento_identificacao UNIQUE (identificacao),
    CONSTRAINT uq_equipamento_numero_serie UNIQUE (numero_serie),
    CONSTRAINT ck_equipamento_identificacao_nao_vazia CHECK (LENGTH(TRIM(identificacao)) > 0),
    CONSTRAINT ck_equipamento_modelo_nao_vazio CHECK (LENGTH(TRIM(modelo)) > 0),
    CONSTRAINT ck_equipamento_numero_serie_nao_vazio CHECK (LENGTH(TRIM(numero_serie)) > 0),
    CONSTRAINT ck_equipamento_tipo CHECK (
        tipo IN ('modulo_aquisicao', 'acelerometro', 'martelo_impacto', 'cabo', 'notebook')
    ),
    CONSTRAINT ck_equipamento_situacao CHECK (
        situacao IN ('disponivel', 'em_manutencao', 'inativo')
    )
);

-- =============================================================================
-- 3. TABELA: reserva
-- Registra agendamentos de uso de equipamentos com janela temporal definida.
-- =============================================================================
CREATE TABLE reserva (
    id_reserva       SERIAL       PRIMARY KEY,
    id_usuario       INTEGER      NOT NULL,
    data_hora_inicio TIMESTAMP    NOT NULL,
    data_hora_fim    TIMESTAMP    NOT NULL,
    finalidade       VARCHAR(250) NOT NULL,
    situacao         VARCHAR(20)  NOT NULL DEFAULT 'ativa',
    criado_em        TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_reserva_usuario
        FOREIGN KEY (id_usuario) REFERENCES usuario (id_usuario)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT ck_reserva_intervalo_valido CHECK (data_hora_fim > data_hora_inicio),
    CONSTRAINT ck_reserva_finalidade_nao_vazia CHECK (LENGTH(TRIM(finalidade)) > 0),
    CONSTRAINT ck_reserva_situacao CHECK (situacao IN ('ativa', 'concluida', 'cancelada'))
);

-- =============================================================================
-- 4. TABELA ASSOCIATIVA: reserva_equipamento
-- Resolve o relacionamento N:N entre reserva e equipamento.
-- =============================================================================
CREATE TABLE reserva_equipamento (
    id_reserva     INTEGER NOT NULL,
    id_equipamento INTEGER NOT NULL,

    CONSTRAINT pk_reserva_equipamento PRIMARY KEY (id_reserva, id_equipamento),
    CONSTRAINT fk_re_reserva
        FOREIGN KEY (id_reserva) REFERENCES reserva (id_reserva)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_re_equipamento
        FOREIGN KEY (id_equipamento) REFERENCES equipamento (id_equipamento)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- =============================================================================
-- 5. TABELA: ensaio
-- Registra ensaios de análise modal vinculados a uma reserva do laboratório.
-- =============================================================================
CREATE TABLE ensaio (
    id_ensaio        SERIAL       PRIMARY KEY,
    id_reserva       INTEGER      NOT NULL,
    data_ensaio      TIMESTAMP    NOT NULL,
    descricao        TEXT         NOT NULL,
    corpo_prova      VARCHAR(200) NOT NULL,
    condicoes_ensaio TEXT         NOT NULL,
    criado_em        TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_ensaio_reserva
        FOREIGN KEY (id_reserva) REFERENCES reserva (id_reserva)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT ck_ensaio_descricao_nao_vazia CHECK (LENGTH(TRIM(descricao)) > 0),
    CONSTRAINT ck_ensaio_corpo_prova_nao_vazio CHECK (LENGTH(TRIM(corpo_prova)) > 0),
    CONSTRAINT ck_ensaio_condicoes_nao_vazias CHECK (LENGTH(TRIM(condicoes_ensaio)) > 0)
);

-- =============================================================================
-- 6. TABELA: resultado
-- Armazena grandezas modais obtidas em um ensaio e o caminho dos dados brutos.
-- =============================================================================
CREATE TABLE resultado (
    id_resultado            SERIAL        PRIMARY KEY,
    id_ensaio               INTEGER       NOT NULL,
    modo_vibracao           VARCHAR(60),
    frequencia_natural_hz   NUMERIC(10,4),
    fator_amortecimento_pct NUMERIC(7,4),
    outras_grandezas        TEXT,
    observacoes             TEXT,
    caminho_arquivo_dados   VARCHAR(500)  NOT NULL,
    registrado_em           TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_resultado_ensaio
        FOREIGN KEY (id_ensaio) REFERENCES ensaio (id_ensaio)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT ck_resultado_frequencia_positiva CHECK (
        frequencia_natural_hz IS NULL OR frequencia_natural_hz > 0
    ),
    CONSTRAINT ck_resultado_amortecimento_faixa CHECK (
        fator_amortecimento_pct IS NULL
        OR (fator_amortecimento_pct >= 0 AND fator_amortecimento_pct <= 100)
    ),
    CONSTRAINT ck_resultado_alguma_grandeza CHECK (
        frequencia_natural_hz IS NOT NULL
        OR fator_amortecimento_pct IS NOT NULL
        OR (outras_grandezas IS NOT NULL AND LENGTH(TRIM(outras_grandezas)) > 0)
    ),
    CONSTRAINT ck_resultado_caminho_nao_vazio CHECK (LENGTH(TRIM(caminho_arquivo_dados)) > 0)
);

-- =============================================================================
-- ÍNDICES PARA OTIMIZAÇÃO DE CONSULTAS DE DISPONIBILIDADE E HISTÓRICO
-- =============================================================================
CREATE UNIQUE INDEX uq_usuario_email_lower ON usuario (LOWER(email));
CREATE INDEX idx_reserva_usuario ON reserva (id_usuario);
CREATE INDEX idx_reserva_intervalo_situacao ON reserva (situacao, data_hora_inicio, data_hora_fim);
CREATE INDEX idx_reserva_equipamento_equip ON reserva_equipamento (id_equipamento);
CREATE INDEX idx_ensaio_reserva ON ensaio (id_reserva);
CREATE INDEX idx_ensaio_data ON ensaio (data_ensaio DESC);
CREATE INDEX idx_resultado_ensaio ON resultado (id_ensaio);
CREATE INDEX idx_equipamento_tipo_situacao ON equipamento (tipo, situacao);

-- =============================================================================
-- REGRAS DE INTEGRIDADE NO SGBD (FUNÇÕES E TRIGGERS PL/pgSQL)
-- =============================================================================

-- Trigger 0: Impede criar reserva ativa para usuário inativo.
CREATE OR REPLACE FUNCTION fn_validar_reserva_usuario()
RETURNS TRIGGER AS $$
DECLARE
    v_usuario_ativo BOOLEAN;
BEGIN
    IF NEW.situacao = 'ativa' THEN
        SELECT ativo
          INTO v_usuario_ativo
          FROM usuario
         WHERE id_usuario = NEW.id_usuario;

        IF v_usuario_ativo IS DISTINCT FROM TRUE THEN
            RAISE EXCEPTION 'Usuário #% está inativo e não pode realizar reservas ativas.',
                NEW.id_usuario
                USING ERRCODE = 'P0001';
        END IF;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validar_reserva_usuario
BEFORE INSERT ON reserva
FOR EACH ROW
EXECUTE FUNCTION fn_validar_reserva_usuario();

-- Trigger 1: Impede associar equipamento indisponível ou com conflito de horário
-- em reservas ativas.
CREATE OR REPLACE FUNCTION fn_validar_reserva_equipamento()
RETURNS TRIGGER AS $$
DECLARE
    v_inicio          TIMESTAMP;
    v_fim             TIMESTAMP;
    v_situacao_res    VARCHAR(20);
    v_situacao_equip  VARCHAR(20);
    v_identificacao   VARCHAR(50);
    v_conflito_id     INTEGER;
BEGIN
    SELECT data_hora_inicio, data_hora_fim, situacao
      INTO v_inicio, v_fim, v_situacao_res
      FROM reserva
     WHERE id_reserva = NEW.id_reserva;

    SELECT situacao, identificacao
      INTO v_situacao_equip, v_identificacao
      FROM equipamento
     WHERE id_equipamento = NEW.id_equipamento
       FOR UPDATE;

    -- Só valida disponibilidade e conflito se a reserva estiver ativa
    IF v_situacao_res = 'ativa' THEN
        IF v_situacao_equip <> 'disponivel' THEN
            RAISE EXCEPTION 'Equipamento % não está disponível para reserva (situação atual: %).',
                v_identificacao, v_situacao_equip
                USING ERRCODE = 'P0001';
        END IF;

        SELECT r.id_reserva
          INTO v_conflito_id
          FROM reserva r
          JOIN reserva_equipamento re ON re.id_reserva = r.id_reserva
         WHERE re.id_equipamento = NEW.id_equipamento
           AND r.id_reserva <> NEW.id_reserva
           AND r.situacao = 'ativa'
           AND r.data_hora_inicio < v_fim
           AND r.data_hora_fim > v_inicio
         LIMIT 1;

        IF v_conflito_id IS NOT NULL THEN
            RAISE EXCEPTION 'Conflito de horário: equipamento % já está reservado na reserva #% no período solicitado.',
                v_identificacao, v_conflito_id
                USING ERRCODE = 'P0001';
        END IF;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validar_reserva_equipamento
BEFORE INSERT OR UPDATE ON reserva_equipamento
FOR EACH ROW
EXECUTE FUNCTION fn_validar_reserva_equipamento();

-- Trigger 2: Impede cancelar reserva que já possui ensaios (RN05) e impede
-- alterar horário ou reativar uma reserva caso o usuário esteja inativo, algum
-- equipamento esteja indisponível ou haja conflito com outra reserva ativa.
CREATE OR REPLACE FUNCTION fn_validar_atualizacao_reserva()
RETURNS TRIGGER AS $$
DECLARE
    v_identificacao    VARCHAR(50);
    v_situacao_equip   VARCHAR(20);
    v_conflito_id      INTEGER;
    v_usuario_ativo    BOOLEAN;
    v_qtd_ensaios      INTEGER;
BEGIN
    IF NEW.situacao = 'cancelada' THEN
        SELECT COUNT(*)
          INTO v_qtd_ensaios
          FROM ensaio
         WHERE id_reserva = NEW.id_reserva;

        IF v_qtd_ensaios > 0 THEN
            RAISE EXCEPTION 'Não é possível cancelar a reserva #% pois ela já possui % ensaio(s) registrado(s).',
                NEW.id_reserva, v_qtd_ensaios
                USING ERRCODE = 'P0001';
        END IF;
    END IF;

    IF NEW.situacao = 'ativa' THEN
        SELECT ativo
          INTO v_usuario_ativo
          FROM usuario
         WHERE id_usuario = NEW.id_usuario;

        IF v_usuario_ativo IS DISTINCT FROM TRUE THEN
            RAISE EXCEPTION 'Usuário #% está inativo e não pode manter reserva ativa.',
                NEW.id_usuario
                USING ERRCODE = 'P0001';
        END IF;

        -- Bloqueia os equipamentos da reserva em ordem determinística para evitar corrida
        PERFORM e.id_equipamento
          FROM reserva_equipamento re
          JOIN equipamento e ON e.id_equipamento = re.id_equipamento
         WHERE re.id_reserva = NEW.id_reserva
         ORDER BY e.id_equipamento
           FOR UPDATE OF e;

        -- Verifica se algum equipamento associado deixou de estar disponível
        SELECT e.identificacao, e.situacao
          INTO v_identificacao, v_situacao_equip
          FROM reserva_equipamento re
          JOIN equipamento e ON e.id_equipamento = re.id_equipamento
         WHERE re.id_reserva = NEW.id_reserva
           AND e.situacao <> 'disponivel'
         LIMIT 1;

        IF v_identificacao IS NOT NULL THEN
            RAISE EXCEPTION 'Não é possível ativar/alterar a reserva #%: equipamento % não está disponível (situação atual: %).',
                NEW.id_reserva, v_identificacao, v_situacao_equip
                USING ERRCODE = 'P0001';
        END IF;

        -- Verifica sobreposição de horário com outras reservas ativas
        SELECT e.identificacao, r2.id_reserva
          INTO v_identificacao, v_conflito_id
          FROM reserva_equipamento re1
          JOIN equipamento e ON e.id_equipamento = re1.id_equipamento
          JOIN reserva_equipamento re2 ON re2.id_equipamento = re1.id_equipamento
          JOIN reserva r2 ON r2.id_reserva = re2.id_reserva
         WHERE re1.id_reserva = NEW.id_reserva
           AND r2.id_reserva <> NEW.id_reserva
           AND r2.situacao = 'ativa'
           AND r2.data_hora_inicio < NEW.data_hora_fim
           AND r2.data_hora_fim > NEW.data_hora_inicio
         LIMIT 1;

        IF v_conflito_id IS NOT NULL THEN
            RAISE EXCEPTION 'Conflito de horário ao atualizar reserva: equipamento % já está alocado na reserva #%.',
                v_identificacao, v_conflito_id
                USING ERRCODE = 'P0001';
        END IF;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validar_atualizacao_reserva
BEFORE UPDATE OF id_usuario, data_hora_inicio, data_hora_fim, situacao ON reserva
FOR EACH ROW
EXECUTE FUNCTION fn_validar_atualizacao_reserva();

-- Trigger 3: Impede vincular um ensaio a uma reserva cancelada.
CREATE OR REPLACE FUNCTION fn_validar_ensaio_reserva()
RETURNS TRIGGER AS $$
DECLARE
    v_situacao_res VARCHAR(20);
BEGIN
    SELECT situacao
      INTO v_situacao_res
      FROM reserva
     WHERE id_reserva = NEW.id_reserva;

    IF v_situacao_res = 'cancelada' THEN
        RAISE EXCEPTION 'Não é permitido registrar ensaio para a reserva #% pois ela está cancelada.',
            NEW.id_reserva
            USING ERRCODE = 'P0001';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validar_ensaio_reserva
BEFORE INSERT OR UPDATE OF id_reserva ON ensaio
FOR EACH ROW
EXECUTE FUNCTION fn_validar_ensaio_reserva();
