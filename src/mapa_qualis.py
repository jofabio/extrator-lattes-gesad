"""Campos de análise compartilhados pelo extrator e pelo relatório."""
from collections import Counter

TIPOS = {'Periodico': 'Periódico', 'Conferencia': 'Conferência'}
SEM_ESTRATO = 'Sem classificação'


def estrato_publicacao(p):
    campo = 'Qualis_Estrato' if p['Categoria'] == 'Periodico' else 'Evento_Qualis_Estrato'
    return p.get(campo) or SEM_ESTRATO


def resumo_qualis(publicacoes, estratos_referencia):
    contagens = Counter((p['Categoria'], estrato_publicacao(p))
                        for p in publicacoes if p['Categoria'] in TIPOS)
    estratos = set(estratos_referencia) | {e for _, e in contagens} | {SEM_ESTRATO}
    return [{'Estrato': e, 'Periódicos': contagens['Periodico', e],
             'Conferências': contagens['Conferencia', e]}
            for e in sorted(estratos)]
