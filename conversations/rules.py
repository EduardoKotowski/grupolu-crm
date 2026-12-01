from datetime import timedelta

NEXT = {
    'pendente': ('sincronizando', 'desconectado'),
    'sincronizando': ('ativo', 'desconectado'),
    'ativo': ('desconectado',),
    'desconectado': (),
}


class RuleError(ValueError):
    pass


def check_send(*, state, sends, consent, last_customer, now, template):
    if state != 'ativo':
        raise RuleError('A conexão simulada precisa estar ativa.')
    if not consent:
        raise RuleError('O contato não tem opt-in registrado.')
    if sends >= 500:
        raise RuleError('Limite de 500 envios simulados atingido.')
    if not template and (last_customer is None or not timedelta(0) <= now-last_customer < timedelta(hours=24)):
        raise RuleError('Fora da janela de 24 horas: selecione um modelo simulado.')
