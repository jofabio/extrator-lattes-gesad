"""Recorte por ano de publicacao e ano de ingresso declarado no GESAD.

O ano de ingresso e uma regra temporal, nao prova vinculacao institucional.
"""


def aplicar_recorte(registros, ano_inicio, ano_fim, ano_ingresso=None):
    if not isinstance(ano_inicio, int) or not isinstance(ano_fim, int) or ano_inicio > ano_fim:
        raise ValueError('Intervalo global invalido.')
    if ano_ingresso is not None and (not isinstance(ano_ingresso, int) or not 1900 <= ano_ingresso <= 2100):
        raise ValueError('Ano de ingresso invalido.')
    inicio_efetivo = max(ano_inicio, ano_ingresso) if ano_ingresso is not None else ano_inicio
    incluidos, excluidos = [], []
    for reg in registros:
        ano = reg.get('Ano')
        if not isinstance(ano, int):
            motivo = 'Ano da publicacao nao identificado'
        elif ano < ano_inicio or ano > ano_fim:
            motivo = 'Fora do periodo geral'
        elif ano_ingresso is not None and ano < ano_ingresso:
            motivo = 'Anterior ao ingresso no GESAD'
        else:
            incluidos.append(dict(reg))
            continue
        excluidos.append({**reg, 'Motivo_Exclusao': motivo})
    return incluidos, excluidos, inicio_efetivo
