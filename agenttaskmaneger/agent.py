import logging

from google.adk.agents.llm_agent import Agent
from google.adk.models import FallbackModel
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from .prompt import PROMPT
from .tools import (
    get_temporal_context,
    add_tarefa,
    listar_tarefas,
    mover_tarefa,
    definir_prioridade,
    arquivar_tarefa,
)

logger = logging.getLogger(__name__)

# Modelos gratuitos do Gemini, em ordem de preferência. Se um estiver com alta
# demanda (erro 503) ou atingir o limite do plano gratuito (erro 429), o ADK
# tenta automaticamente o próximo da lista.
#
# A ordem importa: um erro 503 pode levar até ~20 segundos para chegar, e cada
# mensagem do usuário gera várias chamadas ao modelo, todas começando pelo
# primeiro da lista. Por isso os modelos "lite", que costumam estar disponíveis
# e respondem rápido, vêm primeiro; os mais disputados ficam como reserva.
MODELOS = [
    'gemini-3.5-flash-lite',
    'gemini-3.1-flash-lite',
    'gemini-3.6-flash',
    'gemini-3.5-flash',
    'gemini-3.8-flash',
]


# Resposta amigável caso todos os modelos da lista falhem
def erro_do_modelo(callback_context, llm_request, error):
    # Registra o erro real no terminal, para facilitar a investigação
    logger.error('Todos os modelos falharam. Último erro: %s', error)
    return LlmResponse(
        content=types.Content(
            role='model',
            parts=[types.Part(text=(
                'Desculpe, os modelos de IA estão sobrecarregados no momento e '
                'não consegui processar seu pedido. Tente novamente em alguns '
                'instantes.'
            ))],
        )
    )


root_agent = Agent(
    model=FallbackModel(models=MODELOS),
    name='root_agent',
    description=(
        'Assistente inteligente de produtividade que organiza, '
        'consulta e acompanha tarefas pessoais e profissionais '
        'por meio de integração com o Trello.'
    ),
    instruction=PROMPT,
    tools=[
        get_temporal_context,
        add_tarefa,
        listar_tarefas,
        mover_tarefa,
        definir_prioridade,
        arquivar_tarefa,
    ],
    on_model_error_callback=erro_do_modelo,
)
