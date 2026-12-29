from trello import TrelloClient
from dotenv import load_dotenv
import os
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

# Carregar variáveis de ambiente do arquivo .env que fica na pasta do agente
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))
# Credenciais da API do Trello
TRELLO_API_KEY = os.getenv('TRELLO_API_KEY')
TRELLO_TOKEN = os.getenv('TRELLO_TOKEN')

# Nome do quadro e nomes aceitos para a lista de tarefas novas
NOME_BOARD = 'dio_dxc'
NOMES_LISTA_A_FAZER = ('TO DO', 'A FAZER')
# Nomes (normalizados) da lista de tarefas concluídas
NOMES_LISTA_CONCLUIDO = ('concluido', 'concluida', 'concluidas', 'done', 'feito')

# Prioridades: nome da etiqueta no Trello e cor (melhoria do projeto)
PRIORIDADES = {
    'alta': ('Alta', 'red'),
    'media': ('Média', 'yellow'),
    'baixa': ('Baixa', 'green'),
}

# Fuso horário fixo do Brasil: assim as datas ficam certas mesmo que o agente
# rode em um computador ou servidor configurado com outro fuso (por exemplo, UTC)
FUSO_BRASIL = ZoneInfo('America/Sao_Paulo')

DIAS_DA_SEMANA = [
    'segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira',
    'sexta-feira', 'sábado', 'domingo',
]


# ---------------------------------------------------------------------------
# Funções auxiliares (usadas pelas ferramentas, não são chamadas pelo agente)
# ---------------------------------------------------------------------------

# Buscar o quadro do Trello; retorna None se ele não for encontrado
def obter_board():
    # O token do Trello vai em api_secret: se for passado em token=, a py-trello
    # tenta autenticar via OAuth1 e o Trello responde "invalid token".
    client = TrelloClient(
        api_key=TRELLO_API_KEY,
        api_secret=TRELLO_TOKEN
    )
    boards = [b for b in client.list_boards() if b.name == NOME_BOARD]
    return boards[0] if boards else None


# Converter data (e hora opcional) para o formato que o Trello entende, com fuso horário
def montar_prazo(due_date: str, due_time: str = "") -> str:
    # Sem fuso, o Trello trata "2026-12-26" como meia-noite UTC, que no Brasil
    # (UTC-3) vira 25/12 às 21h. Por isso enviamos a data com hora e com o fuso
    # do Brasil. Sem horário informado, usamos 12:00 para a data não mudar de dia.
    hora = due_time or "12:00"
    prazo = datetime.strptime(
        f"{due_date} {hora}", "%Y-%m-%d %H:%M"
    ).replace(tzinfo=FUSO_BRASIL)
    return prazo.isoformat()


# Normalizar texto para comparar nomes sem diferenciar maiúsculas e acentos
# (assim "Concluído", "concluido" e "CONCLUIDO" são considerados iguais)
def normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode('ascii')
    return sem_acento.strip().lower()


# Formatar o prazo de um card no horário do Brasil (o Trello devolve em UTC)
def formatar_prazo(card) -> str:
    if not card.due:
        return ""
    prazo = card.due_date.astimezone(FUSO_BRASIL)
    return f" (prazo: {prazo.strftime('%d/%m/%Y %H:%M')})"


# Formatar a prioridade de um card a partir das etiquetas dele
def formatar_prioridade(card) -> str:
    nomes = [normalizar(nome) for nome, _ in PRIORIDADES.values()]
    for etiqueta in card.labels:
        if normalizar(etiqueta.name or "") in nomes:
            return f" [prioridade: {etiqueta.name}]"
    return ""


# Buscar (ou criar, se ainda não existir) a etiqueta de prioridade no quadro
def obter_etiqueta_prioridade(board, priority: str):
    nome, cor = PRIORIDADES[normalizar(priority)]
    for etiqueta in board.get_labels():
        if normalizar(etiqueta.name or "") == normalizar(nome):
            return etiqueta
    return board.add_label(nome, cor)


# Procurar cards pelo id ou pelo nome (exato primeiro; se não achar, parte do nome)
# Com busca_parcial=False, considera apenas o nome exato (usado para evitar duplicatas)
# Retorna uma lista de pares (card, lista em que o card está)
def buscar_cards(listas, task_name: str, card_id: str = "", busca_parcial: bool = True):
    cards = [(card, lista) for lista in listas for card in lista.list_cards()]
    if card_id:
        return [(c, l) for c, l in cards if c.id == card_id]
    busca = normalizar(task_name)
    encontrados = [(c, l) for c, l in cards if normalizar(c.name) == busca]
    if not encontrados and busca_parcial:
        encontrados = [(c, l) for c, l in cards if busca in normalizar(c.name)]
    return encontrados


# Mensagem pedindo para o usuário escolher entre cards com nomes parecidos
def pedir_escolha(encontrados, task_name: str, ferramenta: str) -> str:
    opcoes = "\n".join(
        f"  - {c.name}{formatar_prazo(c)} na lista '{l.name}' [id: {c.id}]"
        for c, l in encontrados
    )
    return (
        f"Encontrei {len(encontrados)} cards parecidos com '{task_name}'. "
        f"Pergunte ao usuário qual deles é o correto e chame {ferramenta} de novo "
        f"informando o card_id:\n{opcoes}"
    )


# ---------------------------------------------------------------------------
# Ferramentas do agente
# ---------------------------------------------------------------------------

# Obter a data e a hora atual
def get_temporal_context() -> str:
    """Retorna a data, o dia da semana e a hora atual.

    Use no início da conversa e sempre que precisar interpretar datas
    como "hoje", "amanhã" ou "sexta que vem".
    """
    agora = datetime.now(FUSO_BRASIL)
    dia_semana = DIAS_DA_SEMANA[agora.weekday()]
    return (
        f"Hoje é {dia_semana}, {agora.strftime('%d/%m/%Y')} "
        f"(formato ISO: {agora.strftime('%Y-%m-%d')}). "
        f"Agora são {agora.strftime('%H:%M')}."
    )


# Adicionar tarefas
def add_tarefa(task_name: str, task_description: str = "", due_date: str = "", due_time: str = "", priority: str = "", allow_duplicate: bool = False) -> str:
    """Cria um card na lista 'A Fazer' do quadro do Trello.

    Args:
        task_name: Título curto e claro da tarefa.
        task_description: Detalhes da tarefa informados pelo usuário (opcional).
        due_date: Prazo no formato AAAA-MM-DD (opcional). Deixe vazio se o
            usuário não informou prazo.
        due_time: Horário no formato HH:MM, 24 horas (opcional). Use apenas se
            o usuário informou um horário, por exemplo "reunião às 10h" -> "10:00".
        priority: Prioridade da tarefa: "Alta", "Média" ou "Baixa" (opcional).
            Use apenas se o usuário informou a prioridade ou a urgência.
        allow_duplicate: Deixe False. Use True somente se a ferramenta avisou
            que já existe um card com esse nome e o usuário confirmou que quer
            criar outro mesmo assim.

    Returns:
        Mensagem confirmando a criação do card, avisando que já existe um card
        com o mesmo nome ou descrevendo o erro.
    """
    if priority and normalizar(priority) not in PRIORIDADES:
        return "Erro: prioridade inválida. Use Alta, Média ou Baixa."

    if due_date:
        try:
            due = montar_prazo(due_date, due_time)
        except ValueError:
            return "Erro: data ou horário em formato inválido. Use AAAA-MM-DD e HH:MM."
    else:
        due = None #"null"

    try:
        # Buscar o quadro do usuário
        meu_board = obter_board()
        if meu_board is None:
            return f"Erro: quadro '{NOME_BOARD}' não encontrado no Trello."

        todas_listas = meu_board.open_lists()

        # Obter a lista onde a tarefa será adicionada
        listas = [l for l in todas_listas if l.name.upper() in NOMES_LISTA_A_FAZER]
        if not listas:
            return f"Erro: lista 'A Fazer' não encontrada no quadro '{NOME_BOARD}'."
        minha_lista = listas[0]

        # Evitar duplicatas: procura um card com o mesmo nome exato entre as
        # tarefas ainda não concluídas (refazer uma tarefa concluída é permitido)
        if not allow_duplicate:
            pendentes = [l for l in todas_listas if normalizar(l.name) not in NOMES_LISTA_CONCLUIDO]
            existentes = buscar_cards(pendentes, task_name, busca_parcial=False)
            if existentes:
                card_existente, lista_existente = existentes[0]
                return (
                    f"Já existe o card '{card_existente.name}'{formatar_prazo(card_existente)} "
                    f"na lista '{lista_existente.name}'. O card NÃO foi criado. Pergunte ao "
                    f"usuário se ele quer criar outro mesmo assim; se confirmar, chame "
                    f"add_tarefa de novo com allow_duplicate=True."
                )

        # Etiqueta de prioridade, se informada
        etiquetas = [obter_etiqueta_prioridade(meu_board, priority)] if priority else None

        # Criar o card
        card = minha_lista.add_card(
            name=task_name,
            desc=task_description,
            due=due,
            labels=etiquetas
        )
    except Exception as erro:
        return f"Erro ao criar o card no Trello: {erro}"

    detalhes = ""
    if due_date:
        detalhes = f" com prazo para {datetime.strptime(due_date, '%Y-%m-%d').strftime('%d/%m/%Y')}"
        if due_time:
            detalhes += f" às {due_time}"
    if priority:
        detalhes += f" (prioridade {PRIORIDADES[normalizar(priority)][0]})"
    return f"Card '{card.name}' criado na lista '{minha_lista.name}'{detalhes}."


# Listar tarefas
def listar_tarefas(list_name: str = "") -> str:
    """Lista os cards do quadro do Trello, agrupados pela lista em que estão.

    Use para responder perguntas como "o que tenho pendente?" e antes de mover
    um card, para encontrar o nome exato dele.

    Args:
        list_name: Nome da lista a consultar, por exemplo "A fazer",
            "Em andamento" ou "Concluido" (opcional). Deixe vazio para listar
            os cards de todas as listas.

    Returns:
        Os cards de cada lista, com prazo e prioridade quando houver, ou uma
        mensagem de erro. O id de cada card serve apenas para as ferramentas
        mover_tarefa e definir_prioridade e não deve ser mostrado ao usuário.
    """
    try:
        meu_board = obter_board()
        if meu_board is None:
            return f"Erro: quadro '{NOME_BOARD}' não encontrado no Trello."

        listas = meu_board.open_lists()
        if list_name:
            listas = [l for l in listas if normalizar(l.name) == normalizar(list_name)]
            if not listas:
                return f"Erro: lista '{list_name}' não encontrada no quadro '{NOME_BOARD}'."

        linhas = []
        for lista in listas:
            cards = lista.list_cards()
            linhas.append(f"Lista '{lista.name}' ({len(cards)} card(s)):")
            if not cards:
                linhas.append("  - (vazia)")
            for card in cards:
                linhas.append(f"  - {card.name}{formatar_prazo(card)}{formatar_prioridade(card)} [id: {card.id}]")
    except Exception as erro:
        return f"Erro ao listar os cards do Trello: {erro}"

    return "\n".join(linhas)


# Mover tarefas
def mover_tarefa(task_name: str, destination_list: str, card_id: str = "") -> str:
    """Move um card para outra lista do quadro do Trello.

    Use quando o usuário disser que começou uma tarefa (mover para
    "Em andamento") ou que terminou uma tarefa (mover para "Concluido").

    Args:
        task_name: Nome do card a mover. Pode ser parte do nome, por exemplo
            "relatório" para o card "Mandar relatório".
        destination_list: Nome da lista de destino: "A fazer", "Em andamento"
            ou "Concluido".
        card_id: Id do card (opcional). Use apenas quando houver mais de um
            card com nome parecido e o usuário já tiver escolhido qual mover.

    Returns:
        Mensagem confirmando a mudança, pedindo para escolher entre cards
        parecidos ou descrevendo o erro.
    """
    try:
        meu_board = obter_board()
        if meu_board is None:
            return f"Erro: quadro '{NOME_BOARD}' não encontrado no Trello."

        listas = meu_board.open_lists()
        destino = [l for l in listas if normalizar(l.name) == normalizar(destination_list)]
        if not destino:
            nomes = ", ".join(f"'{l.name}'" for l in listas)
            return f"Erro: lista '{destination_list}' não encontrada. Listas disponíveis: {nomes}."
        lista_destino = destino[0]

        encontrados = buscar_cards(listas, task_name, card_id)
        if not encontrados:
            return f"Nenhum card encontrado com o nome '{task_name}'."
        if len(encontrados) > 1:
            return pedir_escolha(encontrados, task_name, "mover_tarefa")

        card, lista_atual = encontrados[0]
        if lista_atual.id == lista_destino.id:
            return f"O card '{card.name}' já está na lista '{lista_destino.name}'."

        card.change_list(lista_destino.id)
    except Exception as erro:
        return f"Erro ao mover o card no Trello: {erro}"

    return f"Card '{card.name}' movido de '{lista_atual.name}' para '{lista_destino.name}'."


# Definir prioridade (melhoria do projeto)
def definir_prioridade(task_name: str, priority: str, card_id: str = "") -> str:
    """Define ou altera a prioridade de um card, usando etiquetas coloridas.

    Alta = vermelho, Média = amarelo, Baixa = verde. Use somente quando o
    usuário pedir para definir ou mudar a prioridade de uma tarefa.

    Args:
        task_name: Nome do card. Pode ser parte do nome.
        priority: Nova prioridade: "Alta", "Média" ou "Baixa".
        card_id: Id do card (opcional). Use apenas quando houver mais de um
            card com nome parecido e o usuário já tiver escolhido qual alterar.

    Returns:
        Mensagem confirmando a alteração, pedindo para escolher entre cards
        parecidos ou descrevendo o erro.
    """
    if normalizar(priority) not in PRIORIDADES:
        return "Erro: prioridade inválida. Use Alta, Média ou Baixa."

    try:
        meu_board = obter_board()
        if meu_board is None:
            return f"Erro: quadro '{NOME_BOARD}' não encontrado no Trello."

        encontrados = buscar_cards(meu_board.open_lists(), task_name, card_id)
        if not encontrados:
            return f"Nenhum card encontrado com o nome '{task_name}'."
        if len(encontrados) > 1:
            return pedir_escolha(encontrados, task_name, "definir_prioridade")

        card, _ = encontrados[0]
        nova = obter_etiqueta_prioridade(meu_board, priority)

        # Remover a prioridade anterior, mantendo as outras etiquetas do card
        nomes = [normalizar(nome) for nome, _ in PRIORIDADES.values()]
        for etiqueta in card.labels:
            if normalizar(etiqueta.name or "") in nomes and etiqueta.id != nova.id:
                card.remove_label(etiqueta)

        if nova.id not in [e.id for e in card.labels]:
            card.add_label(nova)
    except Exception as erro:
        return f"Erro ao definir a prioridade no Trello: {erro}"

    return f"Prioridade do card '{card.name}' definida como {nova.name}."


# Arquivar tarefas (o card sai do quadro, mas pode ser recuperado no Trello)
def arquivar_tarefa(task_name: str, card_id: str = "", confirmed: bool = False) -> str:
    """Arquiva um card do quadro do Trello (tarefa cancelada ou que não é mais necessária).

    O card sai do quadro, mas pode ser recuperado no Trello em
    "Menu > Itens arquivados". Não use para tarefas concluídas: nesse caso,
    use mover_tarefa para a lista "Concluido".

    Args:
        task_name: Nome do card a arquivar. Pode ser parte do nome.
        card_id: Id do card (opcional). Use quando houver mais de um card com
            nome parecido e o usuário já tiver escolhido qual arquivar, e na
            chamada de confirmação.
        confirmed: Deixe False na primeira chamada: a ferramenta apenas localiza
            o card e pede confirmação. Use True somente depois que o usuário
            confirmar que quer arquivar aquele card.

    Returns:
        Pedido de confirmação, mensagem confirmando o arquivamento, pedido para
        escolher entre cards parecidos ou descrição do erro.
    """
    try:
        meu_board = obter_board()
        if meu_board is None:
            return f"Erro: quadro '{NOME_BOARD}' não encontrado no Trello."

        encontrados = buscar_cards(meu_board.open_lists(), task_name, card_id)
        if not encontrados:
            return f"Nenhum card encontrado com o nome '{task_name}'."
        if len(encontrados) > 1:
            return pedir_escolha(encontrados, task_name, "arquivar_tarefa")

        card, lista = encontrados[0]

        # Primeira chamada: só localiza o card e pede confirmação ao usuário
        if not confirmed:
            return (
                f"Encontrei o card '{card.name}'{formatar_prazo(card)} na lista "
                f"'{lista.name}'. O card NÃO foi arquivado ainda. Pergunte ao usuário "
                f"se ele confirma o arquivamento; se confirmar, chame arquivar_tarefa "
                f"de novo com card_id='{card.id}' e confirmed=True."
            )

        card.set_closed(True)
    except Exception as erro:
        return f"Erro ao arquivar o card no Trello: {erro}"

    return (
        f"Card '{card.name}' arquivado (estava na lista '{lista.name}'). "
        f"Ele pode ser recuperado no Trello em 'Menu > Itens arquivados'."
    )
