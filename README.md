# TaskFlow AI — Agente que organiza suas tarefas no Trello

Projeto desenvolvido para o Desafio de Projeto **DIO + DXC**: um agente de IA em Python que organiza as tarefas do dia em um quadro do Trello a partir de uma conversa em linguagem natural.

O agente foi construído com o **Google ADK** (Agent Development Kit) e o modelo **Gemini**, e usa a biblioteca **py-trello** para criar, listar e mover os cards do quadro.

## O que o agente faz

Você conversa normalmente e o agente cuida do Trello:

| Você diz | O agente faz |
|---|---|
| "Oi" | Cumprimenta com a data de hoje e pergunta quais são as tarefas do dia |
| "Reunião às 10h, mandar relatório e ir à academia" | Cria três cards na lista **A fazer** (a reunião com horário) |
| "Pagar a conta de luz hoje, é urgente" | Cria o card com prazo para hoje e etiqueta **Alta** |
| "O que tenho pendente?" | Lista os cards de **A fazer** e **Em andamento**, por prioridade e prazo |
| "Comecei o relatório" | Move o card para **Em andamento** |
| "Terminei a reunião" | Move o card para **Concluido** |
| "A academia pode ficar como baixa prioridade" | Troca a etiqueta do card para **Baixa** |
| "Cancela a academia" | Pede confirmação e arquiva o card |

Se houver dois cards com nomes parecidos, o agente pergunta qual é o certo antes de mexer em qualquer um. E, se você pedir uma tarefa que já está pendente no quadro, ele avisa antes de criar outra igual.

## Melhoria: prioridade com etiquetas coloridas

Além das ferramentas básicas (criar, listar e mover), adicionei **prioridades** às tarefas, registradas como etiquetas coloridas no Trello:

- 🔴 **Alta**: urgente ou com prazo próximo
- 🟡 **Média**: importante, mas sem urgência
- 🟢 **Baixa**: pode esperar

O agente entende a prioridade tanto de forma direta ("prioridade alta") quanto indireta ("é urgente", "isso pode esperar"). Ele também usa a prioridade para ordenar as pendências e planejar o dia. As etiquetas são criadas automaticamente no quadro na primeira vez que são usadas.

Outros ajustes feitos no projeto, incluindo cinco das ideias sugeridas no desafio:

- **Data com um dia a menos (ideia do desafio):** sem fuso, o Trello interpretava a data como meia-noite UTC e o card aparecia com um dia a menos no Brasil. O agente agora envia data, hora e o fuso `America/Sao_Paulo`.
- **"Concluído" com acento e variações (ideia do desafio):** nomes de listas e de cards são comparados sem acento e sem diferenciar maiúsculas. "concluído", "Concluido" e "CONCLUIDO" funcionam. A busca de cards também aceita parte do nome ("terminei o relatório" encontra "Mandar relatório").
- **Remover tarefa (ideia do desafio):** a ferramenta `arquivar_tarefa` tira o card do quadro. Ela **arquiva** em vez de excluir, então o card pode ser recuperado no Trello em *Menu > Itens arquivados*, e só age depois da confirmação do usuário. Tarefa concluída não é arquivada: vai para "Concluido", para manter o histórico.
- **try/except em todas as ferramentas (ideia do desafio):** qualquer erro do Trello vira uma mensagem clara para o agente repassar, em vez de quebrar a conversa.
- **Conexão com o Trello em uma função só (ideia do desafio):** a função `obter_board()` concentra a conexão e a busca do quadro e é usada por todas as ferramentas.
- **Evitar cards duplicados:** antes de criar, `add_tarefa` procura uma tarefa pendente com o mesmo nome e, se encontrar, pede confirmação.
- **Troca automática de modelo:** os modelos gratuitos do Gemini às vezes ficam sobrecarregados (erro 503) ou atingem o limite de uso (erro 429). Com o `FallbackModel` do ADK, o agente tenta automaticamente o próximo modelo de uma lista. Se todos falharem, responde com uma mensagem amigável em vez de mostrar o erro técnico.
- **Data atual:** a ferramenta `get_temporal_context` informa a data e a hora ao agente, para ele entender "hoje", "amanhã" e "sexta que vem".

## Ferramentas do agente

| Ferramenta | Função |
|---|---|
| `get_temporal_context` | Retorna data, dia da semana e hora atual |
| `add_tarefa` | Cria um card na lista "A fazer" (título, descrição, prazo, horário e prioridade) |
| `listar_tarefas` | Lista os cards agrupados por lista, com prazo e prioridade |
| `mover_tarefa` | Move um card para outra lista |
| `definir_prioridade` | Define ou altera a prioridade de um card |
| `arquivar_tarefa` | Arquiva o card de uma tarefa cancelada, após confirmação |

## Estrutura do projeto

```
agent04/
├── agenttaskmaneger/
│   ├── __init__.py
│   ├── agent.py        # definição do agente: modelo, prompt e ferramentas
│   ├── prompt.py       # instruções do agente (personalidade, regras, exemplos)
│   ├── tools.py        # ferramentas que acessam o Trello
│   └── .env.exemplo    # modelo do arquivo de credenciais
├── docs/prints/        # prints da conversa e do quadro
├── requirements.txt
└── README.md
```

## Como executar

### 1. Pré-requisitos

- Python 3.10 ou superior
- Uma conta no [Trello](https://trello.com) com um quadro chamado `dio_dxc` e as listas **A fazer**, **Em andamento** e **Concluido**
- Uma chave de API do Gemini, gerada no [Google AI Studio](https://aistudio.google.com/apikey)

### 2. Credenciais do Trello

1. Acesse o [painel de Power-Ups do Trello](https://trello.com/power-ups/admin) e crie um novo aplicativo.
2. Copie a **API Key**.
3. Na mesma página, clique no link para gerar um **Token** e autorize o acesso.

> O portal também mostra um **Secret**, mas este projeto não precisa dele: a autenticação usa apenas a API Key e o Token.
>
> O código procura um quadro chamado `dio_dxc`. Se o seu tiver outro nome, ajuste a constante `NOME_BOARD` em `agenttaskmaneger/tools.py`.

### 3. Instalação

```bash
# Criar e ativar o ambiente virtual
python -m venv .venv
.venv\Scripts\activate        # Windows
source .venv/bin/activate     # Linux/macOS

# Instalar as dependências
pip install -r requirements.txt
```

### 4. Configurar o `.env`

Copie `agenttaskmaneger/.env.exemplo` para `agenttaskmaneger/.env` e preencha com as suas chaves:

```env
GOOGLE_GENAI_USE_ENTERPRISE=0
GOOGLE_API_KEY=sua_chave_do_gemini
TRELLO_API_KEY=sua_api_key_do_trello
TRELLO_TOKEN=seu_token_do_trello
```

> O arquivo `.env` está no `.gitignore` e nunca deve ser enviado para o GitHub.

### 5. Rodar o agente

Na pasta raiz do projeto:

```bash
adk web
```

Abra o endereço mostrado no terminal (normalmente http://localhost:8000), escolha o agente `agenttaskmaneger` e comece a conversa com um "oi".

## Como testei

1. **Ferramentas isoladas, sem alterar o quadro:** chamei cada função direto no Python para conferir os casos de erro: card e lista que não existem, prioridade inválida, data em formato errado e nomes repetidos (dois cards "Reunião"). Também conferi as datas simulando um computador configurado em UTC, para garantir que o fuso `America/Sao_Paulo` é sempre usado.
2. **Duplicatas:** pedi para criar "REUNIAO" e "estudos de ingles", que já existiam no quadro com acento e outra capitalização. As duas foram reconhecidas como duplicatas e não foram criadas.
3. **Troca de modelo:** medi quais modelos gratuitos respondiam com a minha chave. Num momento em que o `gemini-3.8-flash` e o `gemini-3.6-flash` devolviam 503, o agente continuou respondendo normalmente pelos modelos "lite".
4. **Conversa completa no `adk web`:** cumprimento com a data, criação de tarefas (uma urgente e outra com horário), listagem, mudança de prioridade, movimentação entre as três listas e arquivamento com confirmação, conferindo cada mudança no quadro do Trello.

## Demonstração

As imagens mostram a conversa no `adk web` (à esquerda) ao lado do quadro do Trello (à direita).

### Início da conversa
Ao receber "olá", o agente chama `get_temporal_context`, cumprimenta com a data de hoje e pergunta as tarefas do dia.

![Início da conversa ao lado do quadro](docs/prints/conversa-inicio.png)

### Criar tarefa com data, horário e prioridade
O usuário pede "crie a tarefa urgente reunião equipe às 9 no dia 29/12". O agente chama `add_tarefa`, e o card **Reunião equipe** aparece em **A fazer**:

- com a data **29 de dez.**, sem o dia a menos que acontecia antes da correção do fuso;
- com horário às **09:00**;
- com a etiqueta vermelha de prioridade **Alta**, porque o agente entendeu "urgente".

![Criação de tarefa ao lado do quadro](docs/prints/conversa-criar-tarefa.png)

### Prioridades e andamento das tarefas
O usuário pede para mudar prioridades ("a reunião deve ficar como baixa", "a tarefa criar função deve ser média"). O agente chama `definir_prioridade` para cada card, e as etiquetas coloridas aparecem no quadro, com as tarefas distribuídas entre **A fazer**, **Em andamento** e **Concluido**.

![Prioridades definidas pela conversa](docs/prints/conversa-prioridades.png)

### Arquivamento com confirmação
O usuário pede "arquive as tarefas do dia 26". O agente lista as tarefas, localiza os dois cards e **pergunta antes de arquivar**. Na primeira chamada, `arquivar_tarefa` só encontra os cards. Depois do "sim", o agente chama a ferramenta de novo com a confirmação, e os cards saem da lista **Concluido**.

![Arquivamento pedido na conversa](docs/prints/conversa-arquivamento.png)

Os cards arquivados continuam disponíveis no Trello, em *Menu > Itens arquivados*, com as opções de restaurar ou excluir:

![Itens arquivados no Trello](docs/prints/trello-itens-arquivados.png)

## Tecnologias

- [Python](https://www.python.org/)
- [Google ADK](https://google.github.io/adk-docs/)
- [Gemini](https://ai.google.dev/)
- [py-trello](https://github.com/sarumont/py-trello)
- [python-dotenv](https://github.com/theskumar/python-dotenv)
