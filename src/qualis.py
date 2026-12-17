"""Classificação histórica Qualis, apenas por ISSN + período + área.

Não faz chamadas ao CNPq/CAPES e não infere estratos pelo título.
"""
import csv
import io
import re
import unicodedata
from collections import defaultdict

import pandas as pd

ESTRATOS = {'A1', 'A2', 'A3', 'A4', 'B1', 'B2', 'B3', 'B4', 'B5', 'C'}
A = {'A1', 'A2', 'A3', 'A4'}
CRITERIO_2025_2026 = (
    'Referência histórica adotada na pesquisa para publicações de 2025 e 2026. '
    'Ano de publicação e período informado na base registrados separadamente.'
)


def simples(s):
    s = unicodedata.normalize('NFKD', str(s or ''))
    return re.sub(r'[^a-z0-9]', '', ''.join(c for c in s if not unicodedata.combining(c)).lower())


def issn_valido(s):
    """Valida formato e dígito verificador ISSN (ISO 3297)."""
    t = re.sub(r'[^0-9Xx]', '', str(s or '')).upper()
    if len(t) != 8:
        return ''
    soma = sum(int(x) * (8-i) for i, x in enumerate(t[:7]))
    check = (11 - soma % 11) % 11
    esperado = 'X' if check == 10 else str(check)
    return t[:4] + '-' + t[4:] if t[-1] == esperado else ''


def issns_no_texto(s):
    encontrados = re.findall(r'(?<!\d)(\d{4})[ -]?(\d{3}[\dXx])(?!\d)', str(s or ''))
    return sorted({i for p, q in encontrados if (i := issn_valido(p+q))})


def _carregar_tabela(dados, nome='qualis.csv'):
    if len(dados) > 15 * 1024 * 1024:
        raise ValueError('A tabela Qualis excede o limite de 15 MB.')
    if nome.lower().endswith('.csv'):
        try:
            df = pd.read_csv(io.BytesIO(dados), sep=None, engine='python', dtype=str, encoding='utf-8-sig', keep_default_na=False)
        except UnicodeDecodeError:
            df = pd.read_csv(io.BytesIO(dados), sep=None, engine='python', dtype=str, encoding='latin-1', keep_default_na=False)
    elif nome.lower().endswith('.xlsx'):
        df = pd.read_excel(io.BytesIO(dados), dtype=str, keep_default_na=False)
    else:
        raise ValueError('Use uma tabela Qualis CSV ou XLSX.')
    if len(df) > 100_000:
        raise ValueError('Limite de 100 mil linhas na tabela. Filtre a planilha antes de importar.')
    nomes = {simples(k): k for k in df.columns}
    aliases = {'ISSN': ['issn', 'issnimpresso', 'issnonline', 'issneletronico'],
               'Estrato': ['estrato', 'classificacao', 'qualis'],
               'Area': ['area', 'areadeavaliacao', 'areamae'],
               'Periodo': ['periodo', 'quadrenio', 'quadrienio', 'eventodeclassificacao']}
    cols = {}
    for campo, alternativos in aliases.items():
        cols[campo] = next((nomes[a] for a in alternativos if a in nomes), None)
    faltantes = [k for k, v in cols.items() if v is None]
    if faltantes:
        raise ValueError('Colunas obrigatórias ausentes: ' + ', '.join(faltantes) + '. Use ISSN, Estrato, Area e Periodo.')
    linhas, rejeitadas = [], []
    for i, row in df.iterrows():
        issn = issn_valido(row[cols['ISSN']])
        estrato = str(row[cols['Estrato']]).strip().upper()
        area = str(row[cols['Area']]).strip()
        periodo = str(row[cols['Periodo']]).strip()
        if not issn or estrato not in ESTRATOS or not area or not periodo:
            rejeitadas.append(i + 2)
            continue
        linhas.append({'ISSN': issn, 'Estrato': estrato, 'Area': area, 'Periodo': periodo})
    if not linhas:
        raise ValueError('Nenhuma linha válida na tabela Qualis. Confira ISSN, estrato, área e período.')
    return linhas, rejeitadas


def ler_qualis(conteudo, nome='qualis.csv'):
    """Retorna registros validados e números de linhas inválidas."""
    return _carregar_tabela(conteudo, nome)


def revista_na_referencia(texto):
    """Lê o veículo imediatamente anterior aos metadados de volume/páginas."""
    nomes = re.findall(r'\.\s+([^.;]+?)\s*,\s*(?:v|p|n)\.', str(texto or ''), re.I)
    nomes = {re.sub(r'\s+', ' ', nome).strip() for nome in nomes}
    return next(iter(nomes)) if len(nomes) == 1 else ''


def classificar(publicacoes, observacoes, tabela, area, periodo, revisoes=None,
                fonte='Tabela externa importada', catalogo=None):
    """Retorna cópias classificadas e avisos.

    Uma chave com dois estratos diferentes é conflitante e não vira Qualis A.
    Sem ISSN explícito, pode usar o nome exato da revista em catálogo conferido.
    """
    indice = defaultdict(set)
    for r in tabela:
        if simples(r['Area']) == simples(area) and simples(r['Periodo']) == simples(periodo):
            indice[r['ISSN']].add(r['Estrato'])
    por_pub = defaultdict(set)
    revistas_por_pub = defaultdict(set)
    for o in observacoes:
        por_pub[o['ID_Publicacao']].update(issns_no_texto(o.get('Texto_Original', '')))
        por_pub[o['ID_Publicacao']].update(issns_no_texto(o.get('ISSN', '')))
        revista = revista_na_referencia(o.get('Texto_Original', ''))
        if revista:
            revistas_por_pub[o['ID_Publicacao']].add(revista)
    issns_por_revista = defaultdict(set)
    fontes_por_issn = defaultdict(set)
    for registro in catalogo or []:
        issn = issn_valido(registro.get('ISSN', ''))
        revista = simples(registro.get('Revista', ''))
        if issn and revista:
            issns_por_revista[revista].add(issn)
            fontes_por_issn[(revista, issn)].add(registro.get('Fonte_ISSN', ''))
    revisoes = revisoes or {}
    resultado = []
    avisos = []
    for p in publicacoes:
        r = dict(p)
        for k, v in {'ISSN': '', 'Qualis_Estrato': '', 'Qualis_A': False,
                     'Qualis_Area': area, 'Qualis_Periodo': periodo,
                     'Qualis_Status': '', 'Qualis_Fonte': fonte if tabela else '',
                     'Qualis_Criterio_Aplicacao': '', 'Revista_Identificada': '',
                     'ISSN_Metodo': '', 'ISSN_Fonte': ''}.items():
            r[k] = v
        if r.get('Categoria') != 'Periodico':
            r['Qualis_Status'] = 'Nao aplicavel: categoria diferente de periodico'
        else:
            if tabela and r.get('Ano') in (2025, 2026):
                r['Qualis_Criterio_Aplicacao'] = CRITERIO_2025_2026
            revistas = revistas_por_pub.get(r['ID_Publicacao'], set())
            r['Revista_Identificada'] = '; '.join(sorted(revistas))
            issns = sorted(por_pub.get(r['ID_Publicacao'], set()) | ({revisoes[r['ID_Publicacao']]} if r['ID_Publicacao'] in revisoes else set()))
            candidatos_catalogo = set()
            metodo_catalogo = False
            if issns:
                r['ISSN_Metodo'] = 'Revisão importada e/ou referência no PDF'
            else:
                candidatos_catalogo = set().union(*(issns_por_revista[simples(nome)] for nome in revistas))
                if len(candidatos_catalogo) == 1:
                    issns = sorted(candidatos_catalogo)
                    metodo_catalogo = True
                    r['ISSN_Metodo'] = 'Nome exato da revista em catálogo de ISSNs conferidos'
                    fontes = set().union(*(fontes_por_issn[(simples(nome), issns[0])] for nome in revistas))
                    r['ISSN_Fonte'] = '; '.join(sorted(fonte_issn for fonte_issn in fontes if fonte_issn))
            r['ISSN'] = '; '.join(issns)
            if not issns:
                r['Qualis_Status'] = ('Revista com ISSNs conflitantes no catálogo: revisar manualmente'
                                     if len(candidatos_catalogo) > 1 else 'Sem ISSN no PDF: revisar manualmente')
            else:
                estratos = set().union(*(indice.get(issn, set()) for issn in issns))
                if not estratos:
                    r['Qualis_Status'] = 'ISSN sem correspondencia na area/periodo'
                elif len(estratos) != 1:
                    r['Qualis_Status'] = 'Conflito de estratos: revisar manualmente'
                    avisos.append(f"Conflito Qualis na publicacao {r['ID_Publicacao']}")
                else:
                    r['Qualis_Estrato'] = next(iter(estratos))
                    r['Qualis_A'] = r['Qualis_Estrato'] in A
                    r['Qualis_Status'] = 'Classificado por ISSN (revisao manual incluida)' if r['ID_Publicacao'] in revisoes else 'Classificado por ISSN'
                    if metodo_catalogo:
                        r['Qualis_Status'] = 'Classificado por ISSN identificado pelo nome exato da revista'
        resultado.append(r)
    return resultado, avisos


def modelo_csv():
    # ISSNs de exemplo sintéticos, com dígito verificador válido; estratos FICTÍCIOS.
    return ('ISSN;Estrato;Area;Periodo\n'
            '1234-5679;A1;CIENCIA DA COMPUTACAO;2017-2020\n'
            '2049-3630;B1;CIENCIA DA COMPUTACAO;2017-2020\n').encode('utf-8-sig')


def modelo_revisao(publicacoes):
    output = io.StringIO()
    writer = csv.writer(output, delimiter=';')
    writer.writerow(['ID_Publicacao', 'Titulo', 'ISSN'])
    for p in publicacoes:
        if p.get('Categoria') == 'Periodico':
            writer.writerow([p['ID_Publicacao'], p.get('Titulo', ''), ''])
    return ('\ufeff' + output.getvalue()).encode('utf-8')


def ler_revisao(conteudo, nome, ids_validos):
    if len(conteudo) > 10 * 1024 * 1024:
        raise ValueError('Arquivo de revisão excede 10 MB.')
    if nome.lower().endswith('.csv'):
        try:
            df = pd.read_csv(io.BytesIO(conteudo), dtype=str, sep=';', encoding='utf-8-sig', keep_default_na=False)
        except UnicodeDecodeError:
            df = pd.read_csv(io.BytesIO(conteudo), dtype=str, sep=';', encoding='latin-1', keep_default_na=False)
    elif nome.lower().endswith('.xlsx'):
        df = pd.read_excel(io.BytesIO(conteudo), dtype=str, keep_default_na=False)
    else:
        raise ValueError('Arquivo de revisão deve ser CSV ou XLSX.')
    if not {'ID_Publicacao', 'ISSN'}.issubset(df.columns):
        raise ValueError('A revisão precisa das colunas ID_Publicacao e ISSN.')
    overrides = {}
    erros = []
    for i, row in df.iterrows():
        pid = str(row['ID_Publicacao']).strip()
        raw = str(row['ISSN']).strip()
        if not raw: continue
        issn = issn_valido(raw)
        if pid not in ids_validos or not issn or (pid in overrides and overrides[pid] != issn):
            erros.append(i+2)
        else:
            overrides[pid] = issn
    return overrides, erros
