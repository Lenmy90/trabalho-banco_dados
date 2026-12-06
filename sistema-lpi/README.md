# Sistema de reservas e ensaios do LPI

Projeto final da disciplina Tópicos em Bancos de Dados e Engenharia de Software. O sistema organiza reservas de equipamentos do LPI e registra ensaios de análise modal e seus resultados.

## Problema e objetivo

A agenda de equipamentos era mantida em papel no laboratório. Isso dificultava consultar horários à distância, evitar sobreposições e recuperar informações sobre quem usou cada instrumento e quais resultados obteve.

O projeto implementa uma aplicação web ligada a um banco de dados relacional. Ela permite cadastrar usuários e equipamentos, consultar disponibilidade, registrar reservas e associar ensaios e resultados a cada reserva.

## Implementação

A aplicação foi desenvolvida em Python, com Flask para as rotas e as páginas web. A interface usa HTML, CSS e JavaScript. O PostgreSQL 16 armazena os registros. A configuração do projeto define os serviços da aplicação e do banco com Docker Compose.

O modelo relacional contém seis tabelas:

- usuario guarda nome, e-mail, vínculo com o laboratório e situação do cadastro.
- equipamento registra identificação, tipo, modelo, número de série e situação operacional.
- reserva armazena o responsável, o período, a finalidade e a situação do agendamento.
- reserva_equipamento associa reservas a equipamentos e permite incluir vários instrumentos em uma reserva.
- ensaio vincula descrição, corpo de prova e condições experimentais a uma reserva.
- resultado guarda frequências, fatores de amortecimento, outras grandezas e o caminho do arquivo bruto.

O arquivo sql/01_schema.sql define as tabelas, chaves, restrições e gatilhos do banco. Os dados iniciais estão em sql/02_seed.sql. O arquivo sql/03_consultas_exemplo.sql reúne consultas para verificar disponibilidade, histórico e utilização dos equipamentos.

A aplicação valida e-mails e identificadores únicos, campos obrigatórios, situações dos cadastros e disponibilidade dos equipamentos. Ao registrar uma reserva, verifica conflitos de horário. Gatilhos no PostgreSQL também protegem a integridade dos dados. Uma reserva pode reunir vários instrumentos, e cada instrumento pode participar de reservas em períodos diferentes.

A interface organiza as operações em abas para painel, reservas, ensaios e resultados, equipamentos, usuários e histórico. As rotas da API Flask recebem solicitações da página, validam os dados e acessam o banco com consultas parametrizadas usando psycopg.

## Estrutura do projeto

- app/main.py reúne as rotas da aplicação e da API.
- app/services.py contém operações e regras de negócio.
- app/db.py configura a conexão com o PostgreSQL.
- app/templates contém a página HTML.
- app/static contém estilos, scripts e imagens.
- sql contém a estrutura do banco, os dados iniciais e as consultas.
- scripts contém um inicializador auxiliar do banco.
- tests contém testes das regras de negócio e da integração.
- Dockerfile e docker-compose.yml definem os serviços da aplicação e do banco.
- requirements.txt lista as bibliotecas Python.

## Tecnologias e validação

O projeto usa Python 3.12, Flask 3.1, PostgreSQL 16, psycopg 3, HTML, CSS, JavaScript, Docker Compose e unittest.

Os testes cobrem regras de negócio e integração com PostgreSQL. Na validação registrada em 4 de dezembro de 2026, passaram 15 testes unitários e um teste de integração em banco descartável. Também foi verificado um conflito de horário do equipamento LPI-DAQ-02. O histórico recuperou uma reserva, seu ensaio e um resultado simulado de 33,75 Hz após a recriação dos contêineres.

## Integrantes

- Luiz Eduardo Naciben Pires, RA 824542
- Augusto de Souza Graceto, RA 812392
- Marquês do Nascimento Rodrigues, RA 812044

## Uso de inteligência artificial

Os integrantes realizaram a maior parte do trabalho. O ChatGPT (Codex, da OpenAI) foi usado como apoio para orientar a implementação da interface e dos botões, investigar e corrigir bugs e erros surgidos durante a compilação e a execução, e revisar a documentação. O grupo é responsável pelo projeto e pelo conteúdo.