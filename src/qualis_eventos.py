"""Qualis histórico de eventos (Computação): conferência -> sigla/nome do evento.

Associa estrato do veículo ao trabalho completo; não afirma avaliação individual
nem equivalência entre classificação histórica e o ano de publicação.
"""
import io
import re
import unicodedata
from collections import defaultdict

import pandas as pd
from src.qualis import CRITERIO_2025_2026, A, ESTRATOS

# Alias em português que não consta como nome principal na base de eventos.
# Correspondências revisadas explicitamente; ampliar apenas após verificação.
ALIASES_CONFIRMADOS = {'sbes': {'simposio brasileiro de engenharia de software'},
                       'sbqs': {'simposio brasileiro de qualidade de software'},
                       'sbbd': {'simposio brasileiro de banco de dados'},
                       'sbsc': {'simposio brasileiro de sistemas colaborativos'}}

def normal(s):
    s = unicodedata.normalize('NFKD', str(s or ''))
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9]+', ' ', s)).strip()


def ler_eventos(conteudo, nome):
    if len(conteudo) > 15 * 1024 * 1024:
        raise ValueError('Tabela de eventos ultrapassa 15 MB.')
    if nome.lower().endswith('.csv'):
        try:
            df = pd.read_csv(io.BytesIO(conteudo), sep=None, engine='python', dtype=str, encoding='utf-8-sig', keep_default_na=False)
        except UnicodeDecodeError:
            df = pd.read_csv(io.BytesIO(conteudo), sep=None, engine='python', dtype=str, encoding='latin1', keep_default_na=False)
    elif nome.lower().endswith('.xlsx'):
        df = pd.read_excel(io.BytesIO(conteudo), dtype=str, keep_default_na=False)
    else:
        raise ValueError('Envie CSV ou XLSX para os eventos.')
    cols = {normal(x).replace(' ', ''): x for x in df.columns}
    aliases = {'Sigla':('sigla','acronimo'), 'Nome_Evento':('nomeevento','evento','nome'),
               'Estrato':('estrato','classificacao','qualis'), 'Area':('area','areadeavaliacao')}
    campos={ch: next((cols[a] for a in alts if a in cols),None) for ch,alts in aliases.items()}
    if any(v is None for v in campos.values()):
        raise ValueError('Colunas necessárias: Sigla, Nome_Evento, Estrato, Area.')
    saida=[]; rejeitadas=[]
    for i,r in df.iterrows():
        sigla=str(r[campos['Sigla']]).strip()
        nome_evento=str(r[campos['Nome_Evento']]).strip()
        estrato=str(r[campos['Estrato']]).strip().upper()
        area=str(r[campos['Area']]).strip()
        if not (nome_evento or sigla) or estrato not in ESTRATOS or normal(area)!='computacao':
            rejeitadas.append(i+2);continue
        saida.append({'Sigla':sigla,'Nome_Evento':nome_evento,'Estrato':estrato,'Area':area})
    if not saida: raise ValueError('Nenhum evento válido da área COMPUTAÇÃO.')
    return saida,rejeitadas


def recortar_evento(texto):
    """Isola evento após In:, sem usar título do artigo nem nome dos anais."""
    m=re.search(r'\bIn\s*:\s*(.+)',str(texto or ''),re.I)
    if not m: return ''
    s=m.group(1)
    # No Lattes: In: Nome do evento, 2025, Cidade. Anais..., 2025.
    s=re.split(r',\s*(?:(?:19|20)\d{2})\b',s,maxsplit=1)[0]
    return s[:240].strip(' ,.;')


def _siglas_texto(s):
    """Somente siglas maiúsculas (>=3 letras), fora de nomes de artigos."""
    return set(re.findall(r'(?<![A-Za-z])([A-Z][A-Z0-9-]{2,15})(?![A-Za-z])',s))


def classificar_eventos(publicacoes, observacoes, tabela, referencia='Classificação de Eventos 2025'):
    """Não classifica no caso de conflitos nem em correspondência fraca.

    Primeiro usa nome completo; depois sigla explícita no campo do evento.
    Filtro de ano de publicação é feito na interface, nunca nos estratos.
    """
    por_id=defaultdict(list)
    for o in observacoes:
        if o.get('Categoria')=='Conferencia':
            trecho=recortar_evento(o.get('Texto_Original',''))
            if trecho: por_id[o['ID_Publicacao']].append(trecho)
    nomes=defaultdict(list);siglas=defaultdict(list)
    for r in tabela:
        chave=normal(r['Nome_Evento'])
        if len(chave)>=12: nomes[chave].append(r)
        for alias in ALIASES_CONFIRMADOS.get(normal(r['Sigla']), set()):
            nomes[alias].append(r)
        sigla=r['Sigla'].upper().strip()
        if re.fullmatch(r'[A-Z][A-Z0-9-]{2,15}',sigla): siglas[sigla].append(r)
    saida=[]; avisos=[]
    for pub in publicacoes:
        p=dict(pub)
        p.update({'Evento_Identificado':'','Evento_Sigla':'','Evento_Qualis_Estrato':'',
                  'Evento_Qualis_A':False,'Evento_Qualis_Status':'Nao aplicavel',
                  'Evento_Qualis_Referencia':referencia if tabela else '',
                  'Evento_Qualis_Criterio_Aplicacao':''})
        if p.get('Categoria')!='Conferencia': saida.append(p);continue
        if tabela and p.get('Ano') in (2025, 2026):
            p['Evento_Qualis_Criterio_Aplicacao'] = CRITERIO_2025_2026
        trechos=por_id.get(p['ID_Publicacao'],[])
        if not trechos:
            p['Evento_Qualis_Status']='Sem nome do evento: revisar';saida.append(p);continue
        p['Evento_Identificado']='; '.join(dict.fromkeys(trechos))[:480]
        encontrados=[]
        for trecho in trechos:
            chave=normal(trecho)
            coincidencias=[(len(n), r) for n,rows in nomes.items()
                            if n==chave or (len(n)>=18 and re.search(r'(?<![a-z0-9])'+re.escape(n)+r'(?![a-z0-9])',chave))
                            for r in rows]
            if coincidencias:
                maior=max(k for k,r in coincidencias)
                encontrados.extend((r,'nome') for k,r in coincidencias if k==maior)
            else:
                # Siglas só são aceitas quando visíveis, em maiúsculas, no campo do evento.
                for sigla in _siglas_texto(trecho):
                    encontrados.extend((r,'sigla') for r in siglas.get(sigla,[]))
        # Se múltiplos currículos discordam sobre o evento, não escolhemos arbitrariamente.
        referencias={(r['Sigla'],r['Nome_Evento'],r['Estrato']) for r,via in encontrados}
        if not referencias:
            p['Evento_Qualis_Status']='Sem correspondencia confiavel: revisar'
        elif len(referencias)>1:
            p['Evento_Qualis_Status']='Correspondencias conflitantes: revisar'
            avisos.append('Conflito no evento da publicação '+str(p['ID_Publicacao']))
        else:
            r,via=encontrados[0]
            p['Evento_Sigla']=r['Sigla'];p['Evento_Qualis_Estrato']=r['Estrato']
            p['Evento_Qualis_A']=r['Estrato'] in A
            p['Evento_Qualis_Status']='Classificado por '+('nome do evento' if via=='nome' else 'sigla explicita')
        saida.append(p)
    return saida,avisos
