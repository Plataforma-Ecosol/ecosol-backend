# ecosol-backend

Backend da **Plataforma de Rede da Economia Solidária de Niterói**
(Centro Público Casa Paul Singer · ITES / IFRJ). Django + DRF, arquitetura
Django-cêntrica com Supabase apenas como Postgres gerenciado + Storage.

Licença: GPLv3.

## Requisitos

- Python 3.12
- Docker + Docker Compose (caminho recomendado para desenvolvimento)

## Estrutura

```
ecosol-backend/
├── config/     # settings, urls, wsgi/asgi
├── rede/       # o domínio: models, serializers, views, admin
├── tests/      # suíte, bloqueante no CI
├── infra/      # docker-compose do ambiente de desenvolvimento local
└── docs/       # PRDs, guia de revisão de PR e revisões arquivadas
```

`infra/` e `docs/` vivem aqui dentro de propósito: clonar o repositório tem de
bastar para subir o sistema e entender por que ele é como é — é o que a
reaplicabilidade prometida na Seção 7 do PRD Técnico exige. Enquanto estavam
fora de qualquer repositório, essa promessa não se sustentava.

### Documentação

| Documento | O que traz |
|---|---|
| `docs/PRD/PRD_Tecnico_Ecosol_Niteroi_v4.1.md` | Arquitetura, modelo de dados, decisões e status. O documento mestre. |
| `docs/PRD/PRD_Implementacao_*.md` | Especificação de cada fatia entregue (models, endpoint de Coletivos, Django Admin, ambiente de homologação). |
| `docs/PRD/PRD_Admin_Unfold_e_Identidade_Casa_Azul_v1.md` | Tema Unfold no Admin e identidade visual da Casa Azul (cores, logo, menu em grupos, link para o site público). |
| `docs/GUIA_REVISAO_PR.md` | Como revisar um pull request neste projeto. |
| `docs/revisoes/` | Revisões arquivadas. |

## Dois ambientes, separados de propósito

| | **Local (Docker)** | **Supabase** |
|---|---|---|
| Como sobe | `cd infra && docker compose up` | `python manage.py runserver` na máquina |
| Banco | Postgres 16 em container | Postgres gerenciado do Supabase |
| Imagens | `media/`, na sua pasta | Supabase Storage |
| Configuração | declarada no `docker-compose.yml` | lida do seu `.env` |
| Para quê | desenvolver e testar à vontade | validar contra o ambiente real |

O ambiente local é **fechado**: não toca o Supabase por nenhum caminho, nem
banco nem imagem. Isso vale porque o compose liga `DJANGO_IGNORE_DOTENV=True`,
e aí o `settings.py` não lê o seu `.env`.

Não é preciosismo. O `read_env` do django-environ não sobrescreve o que já
existe no ambiente, mas **preenche as lacunas** — sem essa trava, toda variável
que o compose não declarasse (as credenciais do Storage, por exemplo) viria do
`.env` para dentro do container, e o ambiente "isolado" mandaria os uploads
para o Supabase de produção sem ninguém perceber. Ao acrescentar uma variável
nova ao `settings.py`, declare-a no compose se o ambiente local precisar dela.

### Local (Docker)

O caminho recomendado para o dia a dia. Clonar o repositório já basta — a
orquestração vem junto, em `infra/`:

```bash
git clone <url-do-ecosol-backend>
cd ecosol-backend/infra
docker compose up --build
```

- App: http://127.0.0.1:8001/health/ → `{"status": "ok"}`
- Admin: http://127.0.0.1:8001/admin/ (ver [Área administrativa](#área-administrativa)).
  Com o frontend no ar (compose do `ecosol-infra`), também em
  http://localhost:3000/admin/ — é por lá que a [Área da equipe](#api-da-equipe)
  enxerga o login.

### Supabase (sem Docker)

Da raiz do repositório:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env   # e preencha os valores
python manage.py migrate
python manage.py runserver
```

Nunca coloque `DJANGO_IGNORE_DOTENV` no seu `.env`: é o compose que a define,
e no `.env` ela se anularia.

## Deploy (homologação)

A homologação roda no **Render** (plano Free), publicando a branch `staging`, com
banco e Storage num **projeto Supabase próprio** (`ecosol-homolog`), separado do
de produção. É lá que a Sprint Review acontece. O passo a passo completo dos
painéis (Supabase, Render e Vercel) está na Seção 7 de
`docs/PRD/PRD_Implementacao_Homologacao_v1.md`.

O Render constrói a imagem a partir do `Dockerfile`: o `collectstatic` roda no
build, e o `gunicorn` escuta na porta que o Render injeta em `$PORT`. Os
estáticos do Admin são servidos pelo WhiteNoise, sem serviço extra.

### Variáveis do Render

| Variável | Valor |
|---|---|
| `DJANGO_SECRET_KEY` | gerar: `python -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_IGNORE_DOTENV` | `True` |
| `DJANGO_ALLOWED_HOSTS` | `ecosol-backend-homolog.onrender.com` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://ecosol-backend-homolog.onrender.com,https://ecosol-frontend.vercel.app` (com `https://`, sem barra no fim, separadas por vírgula; a segunda é o login pelo site) |
| `DJANGO_ATRAS_DE_PROXY_HTTPS` | `True` |
| `DJANGO_COOKIES_SEGUROS` | `True` |
| `DATABASE_URL` | Transaction pooler (porta 6543) do projeto **ecosol-homolog** |
| `DATABASE_DIRECT_URL` | Session pooler (porta 5432) do projeto **ecosol-homolog** |
| `DJANGO_DB_POOLER` | `True` |
| `DJANGO_USE_S3` | `True` |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | chave S3 do Storage do **ecosol-homolog** |
| `AWS_STORAGE_BUCKET_NAME` | `divulgacao` |
| `AWS_S3_ENDPOINT_URL` | `https://<ref-do-homolog>.supabase.co/storage/v1/s3` |
| `AWS_S3_REGION_NAME` | `sa-east-1` |
| `DJANGO_URL_SITE_PUBLICO` | `https://ecosol-frontend.vercel.app` (link "Ver site público" e item "Relatório" do Admin) |

Os valores de verdade ficam **só no painel do Render**. Não defina `PORT`: o
Render injeta sozinho. O host do serviço também entra em `ALLOWED_HOSTS` sem
ninguém digitar (`RENDER_EXTERNAL_HOSTNAME`), mas o CSRF **não**: se o nome do
serviço mudar, ajuste `DJANGO_CSRF_TRUSTED_ORIGINS`, senão o login do Admin dá
403.

Duas variáveis de deploy (`DJANGO_ATRAS_DE_PROXY_HTTPS` e
`DJANGO_COOKIES_SEGUROS`) ficam desligadas por padrão, e o compose e o CI não as
definem. **Não ligue nenhuma das duas no local**: confiar no cabeçalho do proxy
sem proxy na frente deixaria qualquer cliente se declarar HTTPS, e cookie
`Secure` em HTTP simplesmente não volta.

`DJANGO_CSRF_TRUSTED_ORIGINS` é diferente: no local ela vale
`http://localhost:3000` (no compose e no `.env.example`). O Admin também abre
pelo endereço do site, que repassa `/admin/` ao Django; no POST de login o
`Origin` é o do site e o `Host` é o do backend, e sem o site na lista o login
responde 403. Confiar numa origem fixa da própria máquina é seguro. **Nunca use
curinga** (`https://*.vercel.app`): confiaria em qualquer projeto da Vercel. Por
isso o login pelo site não funciona nos deploys de preview dos PRs, o que é
aceito (decisão 8.6 do PRD Técnico).

### Migrations e superusuário da homologação

O Render Free não tem terminal. Migrations e superusuário rodam da máquina de
quem desenvolve — e o seu `.env` aponta para o Supabase de **produção**. Por
isso a sessão abaixo liga `DJANGO_IGNORE_DOTENV=True`: nada do `.env` entra, e
só existem as variáveis de homologação definidas no próprio terminal. Fechar o
terminal apaga tudo.

Em PowerShell, na raiz do repositório, com o venv ativado:

```powershell
# 1. Isolar: nada do .env (que aponta para produção) entra nesta sessão.
$env:DJANGO_IGNORE_DOTENV = "True"
$env:DJANGO_SECRET_KEY    = "so-para-este-terminal"
$env:DJANGO_DB_DIRECT     = "True"
$env:DATABASE_DIRECT_URL  = "<Session pooler 5432 do ecosol-homolog>"

# 2. Conferir o destino ANTES de escrever qualquer coisa. Quem decide é a
#    linha USER: tem de ser postgres.<ref DO HOMOLOG>, e PORT tem de ser 5432.
#    O HOST não basta — é o mesmo para produção e homologação, os dois em
#    São Paulo. Se o USER tiver outro ref, PARE.
python -c "import django,os;os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings');django.setup();from django.conf import settings as s;d=s.DATABASES['default'];print('HOST:',d['HOST']);print('USER:',d['USER']);print('PORT:',d['PORT'])"

# 3. Aplicar as migrations e criar o superusuário.
python manage.py migrate
python manage.py createsuperuser

# 4. Encerrar a sessão (apaga as variáveis).
exit
```

Nunca rode `pytest` nessa sessão.

### Limitações do Render Free

- **Dorme após 15 minutos** sem requisição e leva cerca de 1 minuto para
  acordar. A primeira página depois de um tempo parado demora, ou dá erro e
  funciona ao recarregar. Antes de cada Sprint Review, abra o site uns minutos
  antes.
- **Sem terminal** (nem SSH nem shell no painel): por isso a seção acima.
- **Portas de SMTP bloqueadas** (25, 465 e 587). O envio de e-mail vai precisar
  de um provedor com API HTTP, não SMTP.
- O projeto Supabase gratuito é **pausado** após 7 dias sem uso. Se o site
  inteiro cair, confira o painel do Supabase antes de qualquer outra coisa.

## Conexão com o Supabase (duas conexões)

- **App (runtime):** Transaction Pooler, porta **6543** → `DATABASE_URL`.
  Exige os ajustes do pooler (`DJANGO_DB_POOLER=True`): sem server-side
  cursors e sem prepared statements.
- **Migrations:** conexão direta, porta **5432** → `DATABASE_DIRECT_URL`,
  usada com `DJANGO_DB_DIRECT=True`. Se o IPv4 der timeout, troque pela
  Session Pooler (host do pooler, porta 5432).

Rodar migrations contra o Supabase:

```powershell
$env:DJANGO_DB_DIRECT="True"; python manage.py migrate
```

## API pública

Somente leitura (`GET`) e sem autenticação — qualquer método de escrita
responde `405`. Chaves em `snake_case`, datas em ISO 8601 (`AAAA-MM-DD`) e
data-hora em ISO 8601 com fuso (`2026-08-15T18:00:00-03:00`), listas com o
envelope do DRF (`count`, `next`, `previous`, `results`). Duas exceções ao
envelope, por serem respostas curtas que o site precisa inteiras: as opções
dos filtros e a listagem do Saiba mais, agrupada por subgrupo.

| Rota | Descrição |
|---|---|
| `GET /api/coletivos/` | Lista paginada dos coletivos **ativos** |
| `GET /api/coletivos/{slug}/` | Detalhe de um coletivo, buscado pelo slug |
| `GET /api/eventos/` | Lista paginada dos eventos **ativos** |
| `GET /api/eventos/{slug}/` | Detalhe de um evento, buscado pelo slug |
| `GET /api/pontos-de-interesse/` | Lista paginada dos pontos **ativos** |
| `GET /api/pontos-de-interesse/{id}/` | Detalhe de um ponto, buscado pelo id |
| `GET /api/filtros/coletivos/` | Opções do painel de filtros de coletivos (categorias e bairros) |
| `GET /api/filtros/eventos/` | Opções do painel de filtros da agenda (bairros) |
| `GET /api/saiba-mais/` | Seções **publicadas** do Saiba mais, agrupadas por subgrupo, sem paginação |
| `GET /api/saiba-mais/{slug}/` | Detalhe de uma seção, buscada pelo slug |

`ativo` **não** é parâmetro em nenhuma rota: é a chave de visibilidade
pública, com que a equipe do Centro Público tira um registro do ar. Aceitá-lo
permitiria listar justamente o que se decidiu não exibir. Desligar `ativo`
some da listagem e faz o detalhe responder `404`.

Parâmetros comuns a todas as listagens: `page` (padrão 1; página fora da
faixa → `404`) e `page_size` (padrão 20, **máximo 100**).

**A paginação é estável.** Nenhum campo de `ordering` é único — dois eventos
podem começar no mesmo instante, dois pontos podem ter o mesmo nome —, então
toda listagem desempata pela chave primária por baixo dos panos. Sem isso, os
registros empatados viriam em ordem arbitrária a cada consulta e um deles
poderia repetir na página seguinte, ou não aparecer em nenhuma. O desempate não
é parâmetro e não muda o contrato: só garante que percorrer as páginas devolva
cada registro exatamente uma vez.

### Coletivos

**Parâmetros da listagem**

| Parâmetro | Tipo | Comportamento |
|---|---|---|
| `q` | string | Busca textual, ignorando maiúsculas, em `nome` e `descricao` |
| `categoria` | int, pode repetir | Filtra pelo id da categoria. Repetida (`?categoria=1&categoria=3`), traz só os coletivos que estão em **todas** — combina com "e", não com "ou". Máximo de 10. Valor não numérico ou acima do máximo → `400`; id inexistente → lista vazia |
| `bairro` | string | Filtra por bairro, ignorando maiúsculas |
| `ordering` | string | `nome`, `-nome`, `criado_em`, `-criado_em`. Padrão: `nome` |

**Campos da resposta:** `id`, `nome`, `slug`, `descricao`, `bairro`, `site`,
`foto` (URL absoluta ou `null`), `foto_descricao` (texto, pode vir vazio),
`categorias` (lista de `{id, nome, slug}`), `criado_em`, `atualizado_em` — e,
quando houver consentimento, `telefone`, `email` e `instagram`.

A foto não é contato: sem arquivo ela vem `null`, no mesmo formato do
`imagem_capa` do ponto. A equipe só a envia com autorização de uso de imagem
das pessoas que aparecem nela.

**Duas regras de exposição**

1. **Omissão por consentimento.** `telefone`, `email` e `instagram` só entram
   na resposta se a flag correspondente estiver ligada. Sem consentimento a
   **chave é removida** do JSON: não vem `null`, não vem string vazia. No
   cliente, o tipo é `telefone?: string`, e não `string | null`.
2. **`301` de slug antigo.** Trocar o slug de um coletivo não quebra os links
   já publicados: o endereço antigo responde `301` com `Location` na URL
   canônica. Vale só para coletivo ativo — slug antigo de coletivo inativo
   responde `404`, como qualquer slug inexistente.

Nenhum dado de Pessoa, endereço, dado cadastral ou flag de consentimento é
exposto por qualquer caminho. `bairro` é o único dado geográfico público.
Isso é garantido por uma suíte de regressão de LGPD, bloqueante no CI.

### Opções dos filtros

`GET /api/filtros/coletivos/` e `GET /api/filtros/eventos/` dizem ao cliente
o que oferecer num painel de filtros. Sem paginação: são listas curtas.

```json
// /api/filtros/coletivos/
{ "categorias": [{ "id": 1, "nome": "Alimentação", "slug": "alimentacao" }],
  "bairros": ["Centro", "Icaraí"] }

// /api/filtros/eventos/
{ "bairros": ["Centro", "Fonseca"] }
```

1. **Só o que está em uso por registro ativo.** Uma categoria sem coletivo
   ativo levaria a um resultado vazio de propósito, e um bairro que só existe
   num registro tirado do ar denunciaria que ele existe.
2. **Um bairro por grafia.** "Centro" e "centro" já são o mesmo filtro
   (`bairro` compara sem maiúsculas), então viram uma opção só, com a grafia
   mais usada. Espaço sobrando não é limpo, porque o filtro não o ignora.
3. **Ordem alfabética sem acento:** "Ícaro" vem entre "Barreto" e "Zona Sul".

Ficam em `/api/filtros/`, e não em `/api/coletivos/filtros/`: lá, a rota
esconderia o perfil de um coletivo cujo slug fosse `filtros`.

### Eventos

**Parâmetros da listagem**

| Parâmetro | Tipo | Comportamento |
|---|---|---|
| `q` | string | Busca textual, ignorando maiúsculas, em `titulo`, `descricao` e `local` |
| `periodo` | string | `proximos`, `passados` ou `todos`. Padrão: `todos`. Valor fora da lista → `400` |
| `de` | data | Eventos cuja **data de início** é a partir deste dia, inclusive |
| `ate` | data | Eventos cuja **data de início** é até este dia, inclusive |
| `bairro` | string | Filtra por bairro, ignorando maiúsculas |
| `ordering` | string | `data_inicio`, `-data_inicio`, `titulo`, `-titulo`. Padrão: `data_inicio` |

`de` e `ate` aceitam **só** `AAAA-MM-DD` — `15/08/2026` responde `400`. Os
dois comparam a **data**, não o instante: `ate=2026-08-15` inclui o evento das
19h do dia 15. Podem ser combinados com `periodo`.

**Campos da resposta:** `id`, `titulo`, `slug`, `descricao`, `data_inicio`,
`data_fim` (`null` quando não houver), `local`, `bairro`, `link`, `imagens`
(lista de `{id, imagem, legenda, ordem}`, ordenada por `ordem`, com URL
absoluta), `criado_em`, `atualizado_em`.

**Duas regras da agenda**

1. **O evento em andamento continua em `proximos`.** O recorte é "ainda não
   terminou": uma feira de três dias não some da agenda no segundo dia.
   `passados` é o complemento exato — todo evento ativo cai em um dos dois,
   nunca em nenhum e nunca nos dois.
2. **A rota nua não recorta o tempo.** Sem `periodo`, vêm todos os eventos
   ativos. A agenda pública pede `?periodo=proximos`; quem monta um histórico
   da rede pede `?periodo=passados&ordering=-data_inicio`. Um recorte
   implícito, que o cliente não pediu e não consegue desligar, faria a rota
   mentir sobre o tamanho da base.

A ordenação padrão é cronológica **crescente** (o próximo evento primeiro), ao
contrário do Admin, que mostra o último cadastro no topo.

Trocar o slug de um evento **quebra** o link antigo: o `301` de slug é
mecanismo do Coletivo, cujo endereço é ativo permanente de visibilidade,
enquanto o link de um evento tem a vida útil do evento.

### Pontos de interesse

**Parâmetros da listagem**

| Parâmetro | Tipo | Comportamento |
|---|---|---|
| `q` | string | Busca textual, ignorando maiúsculas, em `nome`, `descricao` e `endereco` |
| `tipo` | string | `orgao_es`, `loja_fisica` ou `feira_arariboia`. Valor fora dessas opções → `400` |
| `ordering` | string | `nome`, `-nome`. Padrão: `nome` |

**Campos da resposta:** `id`, `nome`, `tipo`, `tipo_display`, `descricao`,
`latitude`, `longitude`, `endereco`, `imagem_capa` (URL absoluta ou `null`),
`coletivo` (`{id, nome, slug}` ou `null`), `criado_em`, `atualizado_em`.

**Três regras do mapa**

1. **Coordenadas são número, não string.** `latitude` e `longitude` saem como
   `-22.883712`, com as seis casas do cadastro (~0,1 m), prontas para o
   Leaflet. Sem isso, cada cliente teria de converter — e a primeira conversão
   esquecida vira um marcador que não aparece, sem erro no console.
2. **O vínculo respeita a visibilidade do coletivo.** `coletivo` só é exposto
   quando o coletivo está **ativo**. Caso contrário vem `null`, exatamente o
   mesmo valor de "este ponto não tem coletivo vinculado" — um vínculo oculto
   fica indistinguível da ausência de vínculo, e a chave de visibilidade do
   Coletivo não tem porta lateral. No cliente, o tipo é
   `coletivo: {…} | null`.
3. **O detalhe é por `id`, não por slug.** O ponto não é página indexável, é
   marcador de mapa: o cliente carrega a listagem e abre o detalhe a partir do
   objeto que já tem em mãos.

> **Dica para o frontend do mapa:** peça `?page_size=100` e desenhe todos os
> marcadores de uma vez. O teto de 100 continua valendo: o mapa não ganha a
> exceção de "listagem sem paginação" do Saiba mais, porque pontos crescem com
> a rede. No dia em que a rede passar de 100 pontos de referência, o mapa
> pagina como qualquer outro cliente.

### Saiba mais

A listagem não aceita parâmetro nenhum: sem paginação, busca, filtro ou
`ordering`. Parâmetro na URL é ignorado.

```json
{
  "subgrupos": [
    {"slug": "casa-azul", "nome": "Casa Azul", "secoes": [ ... ]},
    {"slug": "economia-solidaria", "nome": "Economia Solidária", "secoes": [ ... ]},
    {"slug": "ites-ifrj", "nome": "ITES/IFRJ", "secoes": []}
  ]
}
```

**Campos da seção** (iguais na listagem e no detalhe): `id`, `slug`,
`subgrupo`, `titulo`, `texto`, `imagem` (URL absoluta ou `null`),
`imagem_descricao` (texto, pode vir vazio sem imagem), `atualizado_em`.

**Quatro regras**

1. **Os três subgrupos vêm sempre**, na ordem do menu do site, mesmo sem seção
   publicada (`secoes: []`). O `slug` do subgrupo é o mesmo valor do campo
   `subgrupo` da seção e o mesmo da rota `/saiba-mais/<subgrupo>` do site.
2. **Só o publicado sai.** `publicado` funciona como o `ativo` das outras
   rotas: é filtro fixo, não é parâmetro e não aparece na resposta. A seção
   despublicada some da listagem, e o detalhe dela responde `404`, como o de
   um slug que não existe.
3. **A ordem é a do Admin**: dentro do subgrupo, por `ordem` e, no empate, por
   id. A `ordem` não sai na resposta, porque a posição na lista já é a ordem.
   Por isso também não há `ordering`: quem ordena o Saiba mais é a equipe.
4. **Texto simples.** Sem HTML nem Markdown. Os parágrafos vêm separados por
   linha em branco (`\n\n`), e o site mostra o texto com `whitespace-pre-line`.

Trocar o slug de uma seção quebra o detalhe antigo, sem `301`, como no
evento: a seção é um bloco dentro da página do subgrupo, e não um endereço
publicado. Não há `?subgrupo=` de propósito: com uma URL só, o ISR do site
guarda uma entrada de cache só, e todas as páginas do Saiba mais revalidam
juntas.

## API da equipe

Separada da API pública (`rede/views_equipe.py`): só entra quem tem sessão de
equipe no Admin. Quem a chama é o **servidor do Next**, na Área da equipe,
repassando o cookie `sessionid`; o navegador continua sem falar com a API, e o
backend continua sem CORS.

| Rota | Descrição |
|---|---|
| `GET /api/equipe/eu/` | Diz se a sessão é de equipe; devolve `{"nome": "..."}` (nome curto, ou o usuário) |
| `GET /api/equipe/relatorio/distribuicao/` | Relatório: coletivos por bairro, por categoria e por mês de cadastro, para os gráficos |
| `GET /api/equipe/relatorio/indicadores/` | Relatório: totais da rede (coletivos, por situação, aptos x não aptos, membros) |

| Situação | Status |
|---|---|
| Sem sessão | `403` |
| Logado sem `is_staff` | `403` |
| Logado com `is_staff` | `200` |

- **Só sessão.** Basic Auth e qualquer outro esquema são recusados.
- **Sem cache.** Toda resposta sai com `Cache-Control: no-store, private` (e
  afins): uma resposta de quem está logado não pode ser servida a outra pessoa.
- **Anônimo recebe 403, não 401**: com só `SessionAuthentication` o DRF não
  define `WWW-Authenticate`. O frontend trata os dois da mesma forma.
- Todo endpoint novo da equipe herda de `VisaoDaEquipe` (os do Relatório,
  backend#56 a #58, inclusive). "Equipe" é `is_staff`; papéis mais finos ficam
  para o Spike de permissões (backend#31).

### Relatório: distribuição dos coletivos

`GET /api/equipe/relatorio/distribuicao/` devolve só contagens, nunca um
coletivo ou uma pessoa. As contas ficam em `rede/relatorio.py`.

**Parâmetros (todos opcionais)**

| Parâmetro | Tipo | Comportamento |
|---|---|---|
| `de` | data | Coletivos cadastrados a partir deste dia, inclusive |
| `ate` | data | Coletivos cadastrados até este dia, inclusive |
| `situacao` | string | `regular`, `em_transicao` ou `encerrado`. Valor fora da lista → `400` |

As datas seguem a regra da agenda: só `AAAA-MM-DD`, comparando a **data** no
fuso de São Paulo, e não o instante. `ate=2026-03-31` inclui o cadastro das
23h30 do dia 31. Data inválida → `400`, com o nome do parâmetro na resposta.

```json
{
  "total": 12,
  "por_bairro": [
    { "bairro": "Centro", "total": 5 },
    { "bairro": "Fonseca", "total": 4 },
    { "bairro": null, "total": 3 }
  ],
  "por_categoria": [
    { "id": 1, "nome": "Alimentação", "slug": "alimentacao", "total": 7 },
    { "id": 3, "nome": "Artesanato", "slug": "artesanato", "total": 4 },
    { "id": null, "nome": null, "slug": null, "total": 2 }
  ],
  "por_mes": [
    { "mes": "2026-09", "total": 4 },
    { "mes": "2026-10", "total": 0 },
    { "mes": "2026-11", "total": 8 }
  ]
}
```

1. **O recorte é o cadastro.** `de`, `ate` e `por_mes` olham `criado_em`, o
   dia em que o coletivo entrou no sistema, e não `data_inicio`, o dia em que
   o grupo começou. Coletivo inativo conta: o Relatório mede a rede
   cadastrada, não o que está no ar.
2. **Bairro tem a regra das opções de filtro.** "Centro" e "centro" são um
   bairro só, com a grafia mais usada. Quem não tem bairro vem por último, com
   `bairro: null`, e a soma de `por_bairro` é sempre o `total`.
3. **Categoria conta o coletivo em cada uma.** Um coletivo em duas categorias
   entra nas duas, então a soma pode passar do `total`. Quem não tem categoria
   vem por último, com `id`, `nome` e `slug` nulos. Categoria sem coletivo no
   recorte não aparece.
4. **A série de meses não tem buraco.** Vai do primeiro ao último mês com
   cadastro, com `total: 0` nos meses vazios do meio. O mês é o de São Paulo:
   um cadastro das 23h30 de 31/03 é de março, embora em UTC já seja abril.
5. **Ordem:** do maior total para o menor; empate em ordem alfabética,
   ignorando acento e maiúscula. As linhas `null` vêm sempre por último.

### Relatório: indicadores gerais

`GET /api/equipe/relatorio/indicadores/` devolve os totais dos cartões do
Relatório. Aceita os mesmos parâmetros da distribuição (`de`, `ate`,
`situacao`), com as mesmas regras: só AAAA-MM-DD, pela data do cadastro, e
valor inválido responde `400` dizendo qual parâmetro. Sem parâmetros, os
números são da rede inteira. Com `situacao`, `por_situacao` continua com as
três situações, e as que ficaram fora do recorte vêm com `total: 0`.

```json
{
  "total_coletivos": 12,
  "por_situacao": [
    { "slug": "regular", "nome": "Regular", "total": 9 },
    { "slug": "em_transicao", "nome": "Em transição", "total": 2 },
    { "slug": "encerrado", "nome": "Encerrado", "total": 1 }
  ],
  "aptidao": { "minimo_de_pessoas": 3, "aptos": 8, "nao_aptos": 4 },
  "total_membros": 57
}
```

1. **Coletivo inativo conta**, como na distribuição: em `total_coletivos`, na
   aptidão e com as pessoas dele em `total_membros`.
2. **`por_situacao` tem sempre todas as situações do model**, na ordem de
   `Coletivo.Situacao` e com `total: 0` na que não tiver coletivo. O `slug` é o
   valor que o filtro `situacao` da distribuição aceita.
3. **Apto é o coletivo com pelo menos 3 pessoas cadastradas**
   (`MINIMO_DE_PESSOAS_PARA_APTIDAO`, em `rede/relatorio.py`), calculado a cada
   consulta. Não existe campo de aptidão marcado à mão. É a única parte
   calculável da regra do PRD Técnico 4.1 ("no mínimo 3 pessoas e
   interfamiliar"): família não é entidade do modelo, e o caráter interfamiliar
   continua verificação humana. É indicador, não validação, e nada impede
   cadastrar um coletivo com menos pessoas. `aptos + nao_aptos` é sempre
   `total_coletivos`.

## Área administrativa

O back-office da equipe do Centro Público. O endereço oficial é o **do site**,
`/admin/` (na homologação, `https://ecosol-frontend.vercel.app/admin/`; no
local, http://localhost:3000/admin/): o Next repassa a requisição ao Django, e o
cookie de sessão fica gravado no endereço do site, onde a Área da equipe o
enxerga (decisão 8.6 do PRD Técnico). O endereço do backend
(http://localhost:8001/admin/, ou o do Render) continua respondendo, mas nenhum
link aponta para ele, e quem logar por lá precisa logar de novo pelo site para
abrir o Relatório.
Substitui a planilha de cadastro por um formulário estruturado. Tudo em
português; só entra quem tem conta — não há autocadastro.

O visual é o do [Unfold](https://unfoldadmin.com/), com as cores, a logo e o
nome da Casa Paul Singer, e o menu lateral é montado à mão em quatro grupos
(Cadastros, Agenda e mapa, Acesso, Equipe). Cada item de cadastro aparece só
para quem pode ver aquele cadastro; o "Relatório" (grupo Equipe) aparece para
toda a equipe (`is_staff`) e abre `/equipe/relatorio` no site, não no Admin. Tudo por configuração (`UNFOLD` no `config/settings.py`, cores
em `config/identidade.py`), sem template nem CSS próprio. O link "Ver site
público" usa `DJANGO_URL_SITE_PUBLICO` (sem a variável, `http://localhost:3000`).

O Unfold não traz tradução para o português. Os textos dele que o Django não
traduz ficam em `locale/pt_BR/LC_MESSAGES/django.po`, e o `.mo` compilado vai
versionado, para o build e o CI não dependerem do gettext. Depois de editar o
`.po`, recompile (a partir de `infra/`):

```bash
docker compose run --rm backend sh -c "apt-get update -qq && apt-get install -y -qq gettext && msgfmt --check -o locale/pt_BR/LC_MESSAGES/django.mo locale/pt_BR/LC_MESSAGES/django.po"
```

Ao atualizar o Unfold, `tests/test_identidade_admin.py` lista o texto novo que
ficou sem tradução.

### Primeiro acesso

Criar a conta inicial (uma vez, com o ambiente no ar):

```bash
cd infra
docker compose exec backend python manage.py createsuperuser
```

As demais contas da equipe são criadas pelo próprio Admin, em **Usuários**. No
MVP há um papel único (Administrador, com acesso completo); a granularidade por
grupo do Django existe e pode ser ligada depois, sem código.

### O que se administra

| Entidade | Destaques da tela |
|---|---|
| **Coletivos** | Campos em blocos; `ativo` editável direto na listagem; categorias por seletor duplo; listas somente leitura de quem compõe o coletivo e dos endereços anteriores |
| **Pessoas** | ~25 campos em blocos; bloco socioeconômico recolhido e rotulado como sensível; coletivo por autocomplete |
| **Categorias** | Slug automático; coluna com o número de coletivos |
| **Eventos** | Galeria de imagens inline com miniatura; navegação por data |
| **Pontos de Interesse** | Latitude/longitude em graus decimais, imagem de capa, vínculo opcional com coletivo |
| **Saiba mais** | Seções por subgrupo (Casa Azul, Economia Solidária, ITES/IFRJ); reordenar arrastando as linhas; `publicado` editável direto na listagem; seção nova nasce despublicada |
| **Usuários** | Contas da equipe (formulários de usuário do Django, com senha em hash) |
| **Grupos** | Grupos de permissão do Django; sem uso no MVP (papel único) |

### As regras de visibilidade que o Admin opera

A API pública apenas **obedece** ao que se define aqui:

- **`ativo`** decide se o coletivo existe para o público. Desligar tira da
  listagem e faz o detalhe responder `404`.
- **`situação`** é rótulo cadastral informativo e **independente** de `ativo`:
  um coletivo pode estar "em transição" e continuar visível, ou "regular" e
  fora do ar.
- **`exibir_*_publicamente`** decide, contato a contato, se telefone, e-mail e
  instagram saem no JSON público. Sem consentimento registrado, deixe
  desmarcada — a chave some da resposta. Por isso cada contato aparece
  imediatamente acima da sua flag, no mesmo bloco.
- **Editar o slug** troca o endereço público, mas não quebra links: o endereço
  antigo é registrado sozinho e passa a responder `301` para o novo.

Endereço completo, dados cadastrais e **todos** os dados de Pessoa nunca são
públicos, por nenhum caminho.

> **Dados sensíveis.** O bloco socioeconômico e de identidade de Pessoa
> (cor/raça, sexo, identidade de gênero, orientação sexual, deficiência, renda,
> programas sociais) é editável na ficha, mas **nunca** vira coluna, filtro ou
> busca da listagem — filtrar pessoas por atributo protegido transformaria o
> cadastro em ferramenta de segmentação. Há teste automatizado bloqueando isso.

### Imagens

No ambiente local os uploads vão para `media/` (fora do Git) e são servidos pelo
Django enquanto `DEBUG=True`. Em homologação e produção vão para o Supabase
Storage, ligado por `DJANGO_USE_S3=True` — sem alteração de código.

| Pasta | Origem | Nome do arquivo |
|---|---|---|
| `coletivos/` | Foto do coletivo (até 5 MB) | Único a cada envio: `coletivos/<uuid>.<ext>` |
| `eventos/` | Galeria do evento | Nome original |
| `pontos-de-interesse/` | Capa do ponto | Nome original |

A foto do coletivo ignora o nome original de propósito. Com
`AWS_S3_FILE_OVERWRITE` no padrão `True`, dois coletivos que enviassem
`foto.jpg` gravariam a mesma chave, e o primeiro passaria a mostrar a foto do
segundo. O nome novo a cada envio também muda a URL quando a foto é trocada, o
que dispensa limpar cache. A foto antiga continua no bucket.

## Testes e lint

Rode dentro do container. É o caminho recomendado, e é o único em que o
ambiente da suíte é o mesmo do CI:

```bash
cd infra
docker compose run --rm backend pytest
docker compose run --rm --no-deps backend ruff check .
```

**A suíte se recusa a rodar contra banco remoto**, e isso não é preciosismo: o
`.env` da máquina aponta para o Supabase de produção, e o pytest-django cria e
derruba um banco `test_<nome>` na instância que encontrar. Já sobrou um
`test_postgres` órfão lá por causa disso. A guarda está em `conftest.py`, na
raiz, e interrompe a sessão antes de qualquer conexão — com a mensagem dizendo
o que fazer.

Para rodar da máquina, aponte antes para o Postgres do compose:

```powershell
$env:DJANGO_IGNORE_DOTENV = "True"
$env:DATABASE_URL = "postgres://ecosol:ecosol@localhost:5432/ecosol"
pytest
```

A outra metade do isolamento é o storage, em `tests/conftest.py`: uma fixture
`autouse` troca o backend de arquivos por um temporário, para que nenhum upload
de teste alcance o bucket `divulgacao`.

## Fluxo Git

`main` e `staging` protegidas; trabalho em branches `feat/ fix/ chore/ docs/
refactor/ test/`; Conventional Commits; PR com revisão. CI (GitHub Actions)
roda lint + checagem de migrations + testes em todo PR.
