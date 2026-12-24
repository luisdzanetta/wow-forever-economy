# Plano de execução: economia do WoW: Forever

15/12/2026 · Luis Zanetta

## Como usar este plano

O plano leva o projeto da coleta até o relatório publicado em 7 fases. Cada tarefa traz um pedido pronto para colar no Copilot (modo Agent). As decisões de análise ficam fora do Copilot: quando aparecer **Ponto de decisão**, volte ao chat do Claude com o resultado.

**Regras para toda tarefa:**

- Uma tarefa por vez. Só passe para a próxima quando a anterior estiver no critério de "pronto".
- Leia o diff antes de aceitar. Se não entender uma parte, peça: "explica essa parte antes de eu aceitar".
- Ao terminar uma tarefa: `git add .`, `git commit -m "<o que mudou>"` e `git push`.
- Marque o checkbox da tarefa neste arquivo (`[ ]` vira `[x]`).

| Fase | Objetivo | Onde se decide |
| --- | --- | --- |
| 0 | Handover e coleta em corrente no ar | Copilot |
| 1 | Saber quantas horas a coleta pegou | Copilot, com uma decisão |
| 2 | Ter o "antes" de 09/12 com a Umbral Market | Claude decide se o histórico serve |
| 3 | Uma tabela diária limpa para analisar | Claude decide a métrica de preço |
| 4 | Responder a pergunta com números e gráficos | Claude interpreta |
| 5 | Dashboard no BigQuery e Looker Studio | Copilot, com uma decisão de layout |
| 6 | Relatório de uma página, README e LinkedIn | Claude revisa o texto |

Ritmo sugerido: fases 0 a 2 nesta semana, fases 3 e 4 até o fim de dezembro, fases 5 e 6 em janeiro, com pelo menos 4 semanas de dados depois das raides.

## Fase 0: handover e coleta no ar

Garante que o Copilot conhece o projeto e que a coleta em corrente (6 coletas por execução, a próxima disparada no final) está rodando.

- [x] **0.1 Colocar o handover.** Salve o `copilot-instructions.md` em `.github/copilot-instructions.md` e faça commit e push. Teste no chat do Copilot:

    > Leia o .github/copilot-instructions.md e me resuma em 5 linhas onde o projeto está e qual é o próximo passo. Não edite nada.

    Pronto quando: o resumo cita a pergunta (antes e depois de 09/12 mais a cauda longa), a cesta e a coleta horária.

- [x] **0.2 Conferir a versão da coleta.**

    > Abra .github/workflows/collect.yml e scripts/collect.py e me diga: (1) se o workflow coleta 6 vezes por execução e dispara a próxima com gh workflow run; (2) se o collect.py pula quando já existe snapshot dos últimos 40 minutos. Só responda, não edite.

    Pronto quando: os dois itens estão presentes. Se não estiverem, os arquivos novos não foram enviados: substitua pelos que o Claude mandou em 13/12 e faça push.

- [ ] **0.3 Iniciar a corrente.** No GitHub, Actions → Collect auction snapshot → Run workflow. A execução fica amarela por cerca de 6 horas, e isso é o esperado. Depois disso, deve aparecer sozinha a próxima execução, disparada por workflow_dispatch.

    Pronto quando: em 24 horas aparecem cerca de 24 commits "Snapshot ..." no repositório.

## Fase 1: qualidade da coleta

Mede quantas horas a coleta pegou e quais faltaram. Esse número entra no relatório como limitação.

- [ ] **1.1 Script de cobertura.**

    > Crie scripts/coverage.py, só com a biblioteca padrão do Python. Ele lê todos os CSVs de data/snapshots e mostra, por dia (UTC): quantos snapshots distintos entraram, de 24 possíveis, e a lista das horas sem snapshot. No final, mostra a cobertura total em %. Não altere outros arquivos. Antes de escrever, me explique o plano em 3 linhas.

    Pronto quando: roda com `.venv\Scripts\python scripts\coverage.py` e os dias depois de iniciar a corrente mostram perto de 24.

- [ ] **1.2 Registrar no README.** Sem Copilot: escreva com as suas palavras, na seção Status do README, as descobertas de 11/12 (casas iguais para todos os rulesets, empilháveis em /commodities, Natural Flasks já à venda, Brilliant Oils ausentes) e a cobertura medida.

**Ponto de decisão (Claude):** leve a saída do coverage.py. Decidimos juntos se os dias de 11 a 13/12, com 1 ou 2 snapshots, entram na análise ou viram só um registro.

## Fase 2: o "antes" com a Umbral Market

A nossa coleta começou em 11/12, dois dias depois das raides. O histórico diário da Umbral Market pode cobrir de 04/11 a 10/12. Regra fixa: onde os dados deles aparecerem, mostrar o link "Data by Umbral Market" para https://umbralmarket.com/forever.

- [x] **2.1 Explorar a API de histórico.**

    > Crie scripts/umbral_probe.py. Ele chama https://umbralmarket.com/api/forever/v1/history/13510?region=us&house=111 testando period=7d, 30d, 60d e all, e imprime para cada um: status HTTP, número de pontos, primeira e última data, e os nomes dos campos de um ponto. Use requests com timeout. Não salve nada ainda.

    Pronto quando: sabemos qual `period` vai mais longe e se a série começa antes de 09/12.

- [ ] **2.2 Baixar o histórico da cesta.** (só depois do 2.1)

    > Crie scripts/fetch_umbral.py. Para cada item ativo do basket.md (reaproveite load_basket de scripts/collect.py) e para cada casa ativa do houses.csv (ruleset diferente de reserved), baixe o histórico diário com o period que funcionou no umbral_probe e salve em data/umbral/history.csv com colunas date, house_id, item_id e os campos de preço e quantidade que a API devolve. Respeite o limite de 200 requisições por minuto (pausa entre chamadas). Pule itens que derem 404 e liste-os no final. Libere data/umbral/ no .gitignore.

    Pronto quando: o CSV existe e o script lista quantos itens e casas vieram.

- [x] **2.3 Validar contra a nossa coleta.**

    > Crie scripts/validate_umbral.py. Para os dias em que existem dados nossos (data/snapshots) e da Umbral (data/umbral/history.csv), compare por item e casa o preço mediano diário nosso com o deles. Mostre a diferença percentual mediana e os 10 itens com maior diferença.

**Ponto de decisão (Claude):** leve a saída do 2.1 e do 2.3. Decidimos se o histórico da Umbral serve como "antes" e qual janela usar como linha de base (proposta: 02 a 08/12, a semana anterior às raides).

**Decisão (22/12):** série principal = campo `med` da Umbral Market, de 19/11 em diante. Motivo: na validação contra a nossa coleta (11.971 pares), a diferença mediana foi ~0% (sem viés); usar uma fonte só evita um degrau artificial em 11/12, perto do evento analisado. A nossa coleta fica para validação e análise hora a hora. Linha de base: 02 a 08/12. O ruído se concentra em mercados rasos (casas RP e itens pouco negociados), então a Fase 3 terá um filtro de liquidez.

- [ ] **2.4 Automatizar a coleta da Umbral Market.**

    > Crie `.github/workflows/umbral.yml`. Rode uma vez por dia às 05:23 UTC e também por `workflow_dispatch`. Instale `requirements.txt`, execute `python scripts/fetch_umbral.py`, faça commit de `data/umbral` com a mensagem `Umbral history update`, depois execute `git pull --rebase` e `git push`. Use o concurrency group `umbral`, `permissions: contents: write` e `timeout-minutes: 40`. Use o estilo de `.github/workflows/collect.yml`.

    Pronto quando: a execução diária está agendada e uma execução manual completa o commit dos arquivos acumulados.

## Fase 3: tabela de análise diária

Junta as duas fontes numa tabela só, com uma linha por dia, item e casa. É a base da análise e do dashboard.

- [x] **3.0 Perfil de liquidez.**

    > Crie `scripts/liquidity_profile.py`, só com a biblioteca padrão. Use `data/umbral/daily.csv` e a linha de base de 02 a 08/12/2026. Para cada par house_id + item_id, calcule quantos dias-base têm dado e a mediana de qty nesses dias. Mostre cobertura por quantidade de dias, percentis da mediana de qty e os pares que restam em quatro filtros de liquidez. Para o filtro dias >= 6 e qty >= 10, conte os itens distintos restantes por categoria do basket.md. Não salve arquivos.

    Pronto quando: a saída mostra os percentis e os tamanhos dos filtros antes da decisão de quais casas e itens entram na Fase 3.

**Ponto de decisão antes de começar (Claude):** definir três coisas, que mudam o resultado:

1. Métrica de preço do dia: mediana por anúncio, percentil 25 ou mediana ponderada por quantidade.
2. Quais casas entram: só PvE (111, 114, 117), todas, ou as quatro grandes (PvP e PvE).
3. Regra para dias com poucos snapshots ou item sem anúncio.

- [x] **3.1 Montar a tabela.** (adapte o pedido com as decisões acima)

    > Crie scripts/build_daily.py. Ele lê data/snapshots/*.csv e data/umbral/history.csv e gera data/processed/daily_prices.csv com: date, house_id, ruleset, faction, item_id, item_name, category, group, tag, source (ours ou umbral), price_gold, quantity, n_snapshots. Regras: [colar aqui as decisões]. Pegue nome, categoria, grupo e tag do basket.md e ruleset e facção do houses.csv. Preço em ouro (cobre dividido por 10.000). Nos dias com as duas fontes, use a nossa. Libere data/processed/ no .gitignore.

    Pronto quando: o arquivo existe, não tem linhas duplicadas por dia, item e casa, e um item conhecido (Flask of the Titans, casa 111) tem uma série contínua.

- [x] **3.2 Checar a tabela.** (checagem feita na saída de `scripts/build_daily.py`)

    > Crie scripts/check_daily.py que mostre: número de linhas, intervalo de datas, quantos itens por categoria, e dias com item faltando por categoria.

## Fase 4: análise

Responde a pergunta com números e gráficos. Cada tarefa gera uma figura em `figures/`. A interpretação é feita no Claude, não no Copilot.

- [x] **4.1 Índice de preços da cesta.**

    > Use apenas linhas com `liquid = true` de `data/processed/daily_prices.csv`. Para cada par casa-item, calcule o índice diário usando a média de preço de 02 a 08/12/2026 como linha de base; agregue pela mediana diária de cada categoria, agrupando Alcohol, Chili, Scroll e Rune / regen como Other. Salve `data/processed/index_by_category.csv` com date, category, index e n_pairs, e o gráfico `figures/index_by_category.png`. Repita com as casas 110, 111, 113 e 114 para `index_by_category_big4.csv` e `figures/index_by_category_big4.png`.

- [ ] **4.2 Antes e depois.** (substituída por 4.5/4.6)

    > Crie scripts/before_after.py. Para cada categoria, compare o índice médio da linha de base com o dos primeiros 7 dias depois de 09/12 e o das semanas seguintes. Mostre uma tabela com a variação em % e salve em data/processed/before_after.csv.

- [ ] **4.3 Cauda longa.** (substituída por 4.5/4.6)

    > Crie scripts/tail.py. Para cada categoria, encontre o pico do índice depois de 09/12 e conte quantos dias levou para voltar a menos de 10% acima da linha de base (ou mostre que ainda não voltou). Salve a tabela e um gráfico em figures/tail.png.

- [ ] **4.4 Comparações entre itens.** (substituída por 4.5/4.6)

    > Crie scripts/comparisons.py com três gráficos de índice ao longo do tempo: (a) Greater Fire Protection contra as outras poções de proteção; (b) frascos clássicos contra Natural Flasks; (c) frascos contra poções e elixires. Salve em figures/ com nomes claros.

- [x] **4.5 Efeito do hotfix de 11/12 (diff-in-diff).** Comparar os 25 itens que tiveram o custo cortado (data/dec11_treated_items.csv) com os itens não afetados das mesmas categorias (Flask, Elixir, Potion), antes e depois de 12/12.

- [x] **4.6 Efeito do hotfix das ervas (17/12) e os insumos.** (a) Quais insumos subiram depois de 18/12, com preço e quantidade. (b) Diff-in-diff: consumíveis feitos com ervas (Flask, Elixir, Potion) contra consumíveis que não usam ervas (Explosive, Oil / stone, Food), antes e depois de 18/12.

**Ponto de decisão (Claude):** leve as figuras e tabelas. Interpretamos juntos e escolhemos as 2 ou 3 descobertas principais para o relatório e o dashboard. A pergunta que precisa de resposta: a sua previsão (os preços sobem com as raides) se confirmou?

## Fase 5: dashboard no BigQuery e Looker Studio

Publica os dados num dashboard público, com a stack que você já usa no trabalho. Use uma conta Google pessoal, não a do trabalho.

- [ ] **5.1 Projeto no Google Cloud.** Sem Copilot: crie um projeto pessoal no Google Cloud (o sandbox do BigQuery é grátis), um dataset `wow_forever` e instale o Google Cloud CLI (`winget install Google.CloudSDK`), depois rode `gcloud auth login`.

- [ ] **5.2 Carregar as tabelas.**

    > Crie scripts/load_bigquery.ps1 que carregue no dataset wow_forever, com bq load e substituindo as tabelas: data/processed/daily_prices.csv como daily_prices, data/processed/index_by_category.csv como index_by_category, houses.csv como houses. Use autodetect de schema e cabeçalho. Me explique cada comando antes.

- [ ] **5.3 Views em SQL.**

    > Escreva em sql/ as views do BigQuery para o dashboard: (1) índice diário por categoria; (2) antes e depois por categoria; (3) preço diário por item, com nome e categoria. Siga o padrão: CTEs nomeadas, palavras-chave em maiúsculas, uma coluna por linha.

- [ ] **5.4 Montar o dashboard.** Sem Copilot, no Looker Studio, conectado às views.

**Ponto de decisão (Claude), antes do 5.4:** desenhar juntos o layout (quais 3 ou 4 gráficos contam a história, em que ordem, e onde fica o link "Data by Umbral Market").

Pronto quando: o dashboard abre por link público, sem login.

## Fase 6: relatório, README e publicação

Transforma o projeto em algo que alguém da Blizzard lê em 2 minutos. Todo texto final em inglês.

- [ ] **6.1 Relatório de uma página (Claude).** (rascunho pronto, em revisão) Escrevemos juntos: a pergunta, a abordagem, as 2 ou 3 descobertas com um número cada, as limitações (cobertura, buracos, mapa de casas não confirmado) e o que você recomendaria ao time de live ops. Você revisa com as suas palavras.

- [ ] **6.2 README de portfólio.**

    > Reescreva o README.md como página de portfólio em inglês, nesta ordem: título e uma frase sobre o projeto; a pergunta; principais descobertas (vou colar o texto); link do dashboard; como os dados foram coletados (API da Blizzard, Umbral Market com o link "Data by Umbral Market"); estrutura do repositório; como rodar. Mantenha a seção de status no final. Me mostre o texto antes de salvar.

- [ ] **6.3 Limpeza do repositório.**

    > Mova os scripts de exploração (check_*.py, item_names.py, list_realms.py, save_snapshot.py, investigate.py, umbral_probe.py) para scripts/exploration/ e atualize os caminhos citados no README e no copilot-instructions.md. Não mude a lógica de nenhum script.

- [ ] **6.4 Publicar (Claude).** Revisamos juntos o post do LinkedIn com o link do dashboard e do GitHub, e a mensagem de acompanhamento para quem já aceitou o seu convite.

Pronto quando: o repositório público tem README, dashboard e relatório, e o post foi publicado.
