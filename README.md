POC — Projeto 07: Monitor de Prontidão para Viagem

Green Belt · Praxian AI · Domínio: Preparation & Retention

**Integrantes:** Geovana Morroni e João Alberto Mariano

Monitor automatizado para a equipe de Preparação da New Tech Intercâmbio (empresa fictícia). O sistema avalia diariamente o checklist pré-embarque dos alunos contratados (T01 a T15) contra as regras da política (prazos_preparacao.json), classifica o risco de cada aluno em código e aciona o Gemini apenas para redigir rascunhos de planos de intervenção em JSON validado para os casos críticos, exigindo aprovação humana antes de qualquer envio.

Princípios de Arquitetura

O código decide, o LLM interpreta: Cálculo de datas, verificação de prazos e definição de status (critico, atencao, pronto) são 100% determinísticos em Python (src/regras.py), sem uso de date.today().

Saída validada: Todo retorno do Gemini passa por validação de schema (Pydantic) e validação de consistência em código (src/plano_acao.py).

Human-in-the-Loop: Nenhum contato é disparado automaticamente. Os planos gerados ficam salvos como rascunho na fila de aprovação (aprovado: false).

Apenas dados fictícios: Todos os registros (T01 a T15), e-mails (.exemplo), telefones (DDDs inexistentes) e documentos são fictícios.

## Estrutura do Repositório

```text
poc-monitor-viagem/
├── .env.example                    # Modelo de configuração da chave GEMINI_API_KEY
├── .gitignore                      # Ignora .env, ambientes virtuais e saídas temporárias
├── requirements.txt                # Dependências Python do projeto
├── README.md                       # Instruções de instalação e Teste Rápido
├── PLANO_PROJETO.md                # Escopo, critérios do Golden Set e falha conhecida
├── dados/
│   ├── alunos_viagem.json          # Base fictícia de 15 alunos (T01 a T15)
│   ├── atualizacoes_2026-12-15.csv # Atualizações do dia seguinte
│   └── prazos_preparacao.json      # Parâmetros oficiais da política de Preparação
├── src/
│   ├── __init__.py
│   ├── regras.py                   # Regras determinísticas de prazo, risco e atualização
│   ├── plano_acao.py               # Integração Gemini, guardrails e validação JSON
│   └── main.py                     # Orquestrador CLI e geração dos relatórios
├── tests/
│   ├── __init__.py
│   └── test_regras_p07.py          # Testes unitários e Golden Set
└── saida/                          # Relatórios e fila de aprovação humana (gerado em execução)
```

Teste Rápido (5 comandos)

## Configuração do Ambiente

Execute estes comandos uma vez na raiz do projeto (`poc-monitor-viagem`) para preparar o ambiente:

```bash
python -m venv .venv
source .venv/bin/activate  # No Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
```

python -m venv .venv: cria um ambiente virtual isolado na pasta .venv para não misturar pacotes do projeto com o Python global do sistema.

source .venv/bin/activate (ou .venv\Scripts\Activate.ps1 no Windows): ativa o ambiente virtual para que python e pip usem o ambiente isolado do projeto.

pip install -r requirements.txt: instala todas as dependências listadas no requirements.txt (como Pydantic e o SDK do Gemini).

cp .env.example .env: copia o arquivo modelo .env.example para .env (que é ignorado pelo Git); em seguida, abra o .env e preencha sua GEMINI_API_KEY.
Comandos Adicionais

Simulação do dia seguinte (2026-12-15 com atualizações)

Aplica o arquivo dados/atualizacoes_2026-12-15.csv e reavalia todos os alunos na data seguinte:

python -m src.main --pasta-dados dados --data-ref 2026-12-15 --atualizacoes dados/atualizacoes_2026-12-15.csv

Execução e Testes
Com o ambiente ativo e o .env configurado, use os comandos abaixo conforme o objetivo:

1. Rodar os testes automatizados e o Golden Set

```bash
python -m unittest discover -s tests -v
```

Executa os testes unitários, casos de borda, cenários ambíguos e testes adversariais para garantir que as regras determinísticas e os guardrails funcionam como esperado.

2. Executar o monitor na data de referência (2026-12-14)

```bash
python -m src.main --pasta-dados dados --data-ref 2026-12-14
```
Lê os dados iniciais dos 15 alunos e as regras em dados/, classifica os riscos em código (critico, atencao, pronto), gera rascunhos de intervenção com o Gemini apenas para os casos críticos e salva os resultados na pasta saida/ (relatorio_diario_2026-12-14.json e fila_aprovacao_2026-12-14.json, com aprovado: false).

3. Simular o dia seguinte (2026-12-15) com atualizações

```bash
python -m src.main --pasta-dados dados --data-ref 2026-12-15 --atualizacoes dados/atualizacoes_2026-12-15.csv
```
Aplica as atualizações do arquivo dados/atualizacoes_2026-12-15.csv, reavalia todos os alunos na data 2026-12-15 (atualizando status conforme novas entregas/prazos) e gera os novos arquivos correspondentes na pasta saida/.
