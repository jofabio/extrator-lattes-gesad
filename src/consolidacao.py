"""Consolidacao conservadora: DOI coincide => mesmo trabalho; sem DOI,
correspondencia EXATA de titulo normalizado+ano+categoria+veiculo (se presente)
fica sinalizada como candidata, NAO mesclada automaticamente.
"""
import hashlib
import re
import unicodedata
from collections import defaultdict


def normalizar(texto):
    texto = unicodedata.normalize('NFKD', str(texto or ''))
    texto = ''.join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9 ]', ' ', texto.lower())).strip()


def normalizar_doi(texto):
    s = str(texto or '').strip().lower()
    s = re.sub(r'^https?://(?:dx\.)?doi\.org/', '', s)
    s = re.sub(r'^doi\s*:\s*', '', s)
    return s.strip(' .;,()[]')


def chave_publicacao(reg):
    doi = normalizar_doi(reg.get('DOI', ''))
    ano = reg.get('Ano')
    titulo = normalizar(reg.get('Titulo', ''))
    tipo = reg.get('Categoria', '')
    if doi and re.fullmatch(r'10\.\d{4,9}/\S+', doi):
        return 'doi:' + doi, 'DOI'
    if titulo and ano and tipo:
        # Provisorio: nao fazemos mesclagem automatica para sem DOI.
        return 'titulo:' + '|'.join([titulo, str(ano), tipo]), 'Candidato sem DOI'
    return None, 'Incompleto'


def consolidar(lotes):
    """lotes: lista de (lista_de_registros, metadados)."""
    pesquisadores = {}
    observacoes = []
    erros = []
    for registros, info in lotes:
        id_lattes = str(info.get('ID_Lattes', '')).strip()
        nome = str(info.get('Nome_Pesquisador', '')).strip()
        if not id_lattes:
            erros.append(f'Curriculo sem ID Lattes: {nome or "sem nome"}; revise manualmente.')
            continue
        pesquisadores[id_lattes] = {'ID_Lattes': id_lattes, 'Nome_Pesquisador': nome,
                                  'Atualizacao_Curriculo': info.get('Atualizacao_Curriculo', ''),
                                  'Ano_Ingresso_GESAD': info.get('Ano_Ingresso_GESAD'),
                                  'Ano_Inicial_Efetivo': info.get('Ano_Inicial_Efetivo'),
                                  'Ano_Final_Analise': info.get('Ano_Final_Analise'),
                                  'Situacao_Ingresso': info.get('Situacao_Ingresso', ''),
                                  'Arquivo_Origem': info.get('Arquivo_Origem', '')}
        for j, reg in enumerate(registros):
            registro = dict(reg)
            registro['ID_Lattes'] = id_lattes
            registro['Nome_Pesquisador'] = nome
            chave, metodo = chave_publicacao(registro)
            registro['Chave_Candidata'] = chave or ''
            registro['Criterio_Identificacao'] = metodo
            registro['ID_Observacao'] = hashlib.sha256(f'{id_lattes}|{j}|{registro.get("Categoria")}|{registro.get("Titulo")}|{registro.get("Ano")}'.encode()).hexdigest()[:16]
            observacoes.append(registro)

    # DOI claro: mesclagem; sem DOI: manter observacoes distintas e sinalizar revisao.
    grupos = defaultdict(list)
    for i, reg in enumerate(observacoes):
        if reg['Chave_Candidata']:
            grupos[reg['Chave_Candidata']].append(i)
    for i, reg in enumerate(observacoes):
        chave = reg['Chave_Candidata']
        if chave and chave.startswith('doi:'):
            identidade = chave
            reg['Situacao_Duplicidade'] = 'DOI repetido' if len(grupos[chave]) > 1 else 'Sem duplicidade DOI'
        else:
            identidade = 'observacao:' + reg['ID_Observacao']
            reg['Situacao_Duplicidade'] = ('Revisar coincidencia sem DOI' if chave and len(grupos[chave]) > 1
                                            else 'Sem DOI: nao consolidado')
        reg['ID_Publicacao'] = hashlib.sha256(identidade.encode()).hexdigest()[:18]

    # 1 registro canonico por ID_Publicacao (DOI ou observacao)
    publicacoes = {}
    autorias = {}
    for r in observacoes:
        pid = r['ID_Publicacao']
        if pid not in publicacoes:
            publicacoes[pid] = {k:r.get(k,'') for k in ['ID_Publicacao','Titulo','Ano','Categoria','DOI','Pagina_PDF','Situacao_Duplicidade']}
        autorias[(pid,r['ID_Lattes'])] = {'ID_Publicacao':pid, 'ID_Lattes':r['ID_Lattes']}
    return list(pesquisadores.values()), list(publicacoes.values()), list(autorias.values()), observacoes, erros
