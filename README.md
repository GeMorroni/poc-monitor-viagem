# POC — Projeto 07: Monitor de Prontidão para Viagem

**Green Belt · IA Praxian · Domínio: Preparação & Retenção**  
**Integrantes:** Geovana Morroni e João Alberto Mariano

Monitor automatizado para a equipe de Preparação da **New Tech Intercâmbio** (empresa fictícia). O sistema avalia diariamente o checklist pré-embarque dos alunos contratados contra os parâmetros oficiais da política, classifica o risco de cada aluno de forma determinística em código e aciona o Gemini apenas para redigir rascunhos de planos de intervenção em JSON validados para os casos críticos, mantendo aprovação humana obrigatória antes de qualquer envio.

---
## Como o Sistema Funciona (Visão Geral)

1. **Leitura e atualização diária:** O orquestrador carrega a base fictícia dos alunos, as regras da política e, opcionalmente, um arquivo CSV de atualizações do dia, aplicando mudanças de status, datas ou entregas antes da avaliação.
2. **Classificação determinística em código:** Calcula prazos e janelas com base na data de referência informada, identifica pendências (passaporte, visto, seguro, pagamento, vídeo de preparação, interação recente) e define o status de cada aluno (`critico`, `atencao` ou `pronto`).
3. **Geração de plano de ação apenas para casos críticos:** Para alunos classificados como `critico`, monta um payload mínimo (sem expor dados de contato desnecessários), envia ao `gemini-3.5-flash-lite` com instruções de segurança e valida o JSON retornado com **Pydantic** e checagens extras em código.
4. **Fila de aprovação humana:** Os rascunhos de intervenção e os relatórios diários são salvos na pasta `saida/` com `"aprovado": false`, garantindo que nenhum contato seja disparado automaticamente sem revisão de um analista.

```mermaid
flowchart LR
    dados[("dados/<br/>alunos_viagem.json<br/>prazos_preparacao.json<br/>atualizacoes.csv")] --> main["src/main.py<br/>Orquestrador CLI"]
    main --> regras["src/regras.py<br/>Regras determinísticas"]
    regras -->|"casos críticos"| plano["src/plano_acao.py<br/>Pydantic + guardrails"]
    plano <--> gemini[("Gemini<br/>gemini-3.5-flash-lite")]
    plano --> main
    main --> saida[("saida/<br/>relatório + fila<br/>aprovado: false")]
```

---
## Princípios de Arquitetura

- **O código decide, o LLM interpreta:** Cálculo de datas, verificação de prazos, detecção de conflitos (como entrevista de visto marcada após o prazo limite) e definição de status (`critico`, `atencao`, `pronto`) são 100% determinísticos em Python. O modelo de linguagem não decide o status nem faz conta de calendário.
- **Saída validada:** Todo retorno do Gemini passa por validação de esquema via **Pydantic** e por validações em código, com nova tentativa automática caso o JSON venha inválido ou fora das regras.
- **Segurança e Guardrails:** Apenas dados mínimos necessários seguem para o prompt; o campo livre de observações é tratado como dado não confiável (proteção contra *prompt injection*); o modelo é impedido de prometer aprovação consular ou prazos garantidos; e todo item da fila nasce com `"aprovado": false`.
- **Apenas dados fictícios:** Todos os alunos, e-mails, telefones, documentos e cenários são fictícios para fins de demonstração e teste.

---
## Limitações Conhecidas e Próximos Passos

- **Limitações atuais:** O motor calcula prazos e janelas usando dias corridos (sem calendário de dias úteis ou feriados consulares por destino) e lê arquivos locais; datas fora do padrão ISO (`AAAA-MM-DD`) interrompem o processamento da linha.
- **Próximos passos:** Implementar higienização e quarentena de registros inválidos na ingestão, adicionar calendário de feriados/dias úteis por destino, integrar ao CRM da agência e criar uma interface simples para revisão e aprovação da equipe.

---
## Estrutura do Repositório

```text
poc-monitor-viagem/
├── .env.example                    # Modelo de configuração da variável GEMINI_API_KEY
├── .gitignore                      # Ignora .env, .venv/, __pycache__/ e saida/
├── requirements.txt                # Dependências Python (ex.: Pydantic e SDK do Gemini)
├── README.md                       # Documentação principal, setup e comandos de execução
├── PLANO_PROJETO.md                # Escopo detalhado, Golden Set e falha conhecida
├── dados/
│   ├── alunos_viagem.json          # Base fictícia com 15 alunos
│   ├── atualizacoes_2026-12-15.csv # Atualizações do dia seguinte para simulação
│   └── prazos_preparacao.json      # Parâmetros e prazos oficiais da política de Preparação
├── src/
│   ├── __init__.py                 # Marca src como pacote Python
│   ├── regras.py                   # Regras determinísticas de prazo, risco e atualizações
│   ├── plano_acao.py               # Integração Gemini, guardrails e validação Pydantic
│   └── main.py                     # Orquestrador CLI e gravação dos arquivos em saida/
├── tests/
│   ├── __init__.py                 # Marca tests como pacote Python
│   └── test_regras_p07.py          # Testes unitários, casos de borda, adversariais e Golden Set
└── saida/                          # Gerada automaticamente ao rodar src.main (ignorada no Git)
```
> **Nota sobre a pasta `saida/`:** Ela não é criada manualmente nem versionada no GitHub (está no `.gitignore`). Ao executar `python -m src.main`, o sistema cria `saida/` automaticamente e grava os arquivos `relatorio_diario_<data>.json` e `fila_aprovacao_<data>.json`.

---
## Configuração do Ambiente

Execute estes comandos uma vez na raiz do projeto (`poc-monitor-viagem`) para preparar o ambiente:

```bash
python -m venv .venv
source .venv/bin/activate  # No Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
```

- **`python -m venv .venv`**: cria um ambiente virtual isolado na pasta `.venv` para manter as bibliotecas deste projeto separadas do Python global da máquina.
- **`source .venv/bin/activate`** *(ou `.venv\Scripts\Activate.ps1` no Windows PowerShell)*: ativa o ambiente virtual para que `python` e `pip` utilizem o ambiente criado para o projeto.
- **`pip install -r requirements.txt`**: instala todas as dependências necessárias listadas em `requirements.txt`.
- **`cp .env.example .env`**: cria o arquivo local `.env` a partir do modelo `.env.example`. Depois de copiar, abra o `.env` e preencha sua `GEMINI_API_KEY` (esse arquivo não vai para o GitHub por segurança; em um Codespace novo ou *fork*, lembre-se de configurar a chave no `.env` ou nos *Secrets* do ambiente correspondente).

---
## Execução e Testes

Com o ambiente virtual ativo e o `.env` configurado com a `GEMINI_API_KEY`, execute os comandos abaixo na raiz do repositório:

### 1. Rodar os testes automatizados e o Golden Set

```bash
python -m unittest discover -s tests -v
```

- **O que faz:** Executa a suíte de testes (`tests/test_regras_p07.py`), cobrindo casos normais, regras de prazo/validade, casos ambíguos, regras complementares e testes adversariais (`GS-01` a `GS-08`), verificando tanto a lógica determinística quanto as proteções aplicadas ao retorno do modelo.
- **Saída esperada:** Todos os testes executados concluindo com `OK`.

### 2. Executar o monitor na data de referência (`2026-12-14`)

```bash
python -m src.main --pasta-dados dados --data-ref 2026-12-14
```

- **O que faz:** Avalia os 15 alunos (`T01` a `T15`) usando a data de referência `2026-12-14`, classifica cada um em `critico`, `atencao` ou `pronto`, solicita ao Gemini os rascunhos de plano de intervenção apenas para os alunos críticos e salva `saida/relatorio_diario_2026-12-14.json` e `saida/fila_aprovacao_2026-12-14.json` (com `"aprovado": false`).
- **Saída esperada:** Resumo com **5 críticos, 5 em atenção e 5 prontos** e geração dos dois arquivos JSON na pasta `saida/`.

### 3. Simular o dia seguinte (`2026-12-15`) com atualizações do CSV

```bash
python -m src.main --pasta-dados dados --data-ref 2026-12-15 --atualizacoes dados/atualizacoes_2026-12-15.csv
```

- **O que faz:** Aplica as alterações registradas em `dados/atualizacoes_2026-12-15.csv`, recalcula prazos e riscos na data `2026-12-15`, reclassifica os alunos conforme as novas informações e gera `saida/relatorio_diario_2026-12-15.json` e `saida/fila_aprovacao_2026-12-15.json`.
- **Saída esperada:** Redução de **5 para 3 casos críticos** (ex.: `T02` passa a `pronto`) e geração dos arquivos de `2026-12-15` na pasta `saida/`.
````
