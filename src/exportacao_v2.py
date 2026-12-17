"""Excel Power BI em modelo relacional, sem formulas para contagens preliminares."""
from io import BytesIO
from collections import defaultdict
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from src.mapa_qualis import estrato_publicacao, resumo_qualis
from src.registros_software import COLUNAS_REGISTROS, COLUNAS_CURRICULOS, COLUNAS_REVISAO

PRINCIPAIS = {'Periodico','Conferencia'}


def tabelas(pesquisadores, publicacoes, autorias, observacoes, registros_excluidos=None, estratos_referencia=()):
    anual = defaultdict(lambda: {'Periodicos':0,'Conferencias':0,'Total_Principal':0})
    for p in publicacoes:
        ano = p.get('Ano')
        if ano is None: continue
        if p['Categoria'] == 'Periodico': anual[ano]['Periodicos'] += 1
        if p['Categoria'] == 'Conferencia': anual[ano]['Conferencias'] += 1
        if p['Categoria'] in PRINCIPAIS: anual[ano]['Total_Principal'] += 1
    for p in publicacoes:
        if p.get('Ano') is not None and p.get('Categoria') == 'Periodico':
            ano = p['Ano']
            anual[ano].setdefault('Periodicos_Qualis_A', 0)
            anual[ano].setdefault('Periodicos_Classificados', 0)
            if p.get('Qualis_Estrato'):
                anual[ano]['Periodicos_Classificados'] += 1
            if p.get('Qualis_A'):
                anual[ano]['Periodicos_Qualis_A'] += 1
    for p in publicacoes:
        if p.get('Ano') is not None and p.get('Categoria') == 'Conferencia':
            ano = p['Ano']
            anual[ano].setdefault('Conferencias_Qualis_A', 0)
            anual[ano].setdefault('Conferencias_Classificadas', 0)
            if p.get('Evento_Qualis_Estrato'):
                anual[ano]['Conferencias_Classificadas'] += 1
            if p.get('Evento_Qualis_A'):
                anual[ano]['Conferencias_Qualis_A'] += 1
    resumo_anual = [{'Ano':a,**{'Periodicos':0,'Conferencias':0,'Total_Principal':0,'Periodicos_Qualis_A':0,'Periodicos_Classificados':0,'Conferencias_Classificadas':0,'Conferencias_Qualis_A':0},**vals} for a,vals in sorted(anual.items(), reverse=True)]
    ids_pub = {p['ID_Publicacao']:p for p in publicacoes}
    por_pesquisador = defaultdict(lambda: {'Periodicos':0,'Conferencias':0,'Total_Principal':0})
    for a in autorias:
        p = ids_pub[a['ID_Publicacao']]
        id_lattes = a['ID_Lattes']
        if p['Categoria'] == 'Periodico': por_pesquisador[id_lattes]['Periodicos'] += 1
        if p['Categoria'] == 'Conferencia': por_pesquisador[id_lattes]['Conferencias'] += 1
        if p['Categoria'] in PRINCIPAIS: por_pesquisador[id_lattes]['Total_Principal'] += 1
    for a in autorias:
        p = ids_pub[a['ID_Publicacao']]
        if p.get('Categoria') == 'Periodico' and p.get('Qualis_A'):
            por_pesquisador[a['ID_Lattes']].setdefault('Periodicos_Qualis_A', 0)
            por_pesquisador[a['ID_Lattes']]['Periodicos_Qualis_A'] += 1
    for a in autorias:
        p = ids_pub[a['ID_Publicacao']]
        if p.get('Categoria') == 'Conferencia':
            if p.get('Evento_Qualis_Estrato'):
                por_pesquisador[a['ID_Lattes']].setdefault('Conferencias_Classificadas', 0)
                por_pesquisador[a['ID_Lattes']]['Conferencias_Classificadas'] += 1
            if p.get('Evento_Qualis_A'):
                por_pesquisador[a['ID_Lattes']].setdefault('Conferencias_Qualis_A', 0)
                por_pesquisador[a['ID_Lattes']]['Conferencias_Qualis_A'] += 1
    resumo_pesquisadores = [{'ID_Lattes':r['ID_Lattes'],'Nome_Pesquisador':r['Nome_Pesquisador'],
                             'Ano_Ingresso_GESAD':r.get('Ano_Ingresso_GESAD'),
                             'Ano_Inicial_Efetivo':r.get('Ano_Inicial_Efetivo'),
                             'Ano_Final_Analise':r.get('Ano_Final_Analise'),
                             **por_pesquisador[r['ID_Lattes']]} for r in pesquisadores]
    return {
        'Pesquisadores':pesquisadores,
        'Publicacoes':[{**p, 'Estrato_BI': estrato_publicacao(p) if p['Categoria'] in PRINCIPAIS else ''} for p in publicacoes],
        'MapaQualis': resumo_qualis(publicacoes, estratos_referencia),
        'AutoriaPublicacoes':autorias,
        'ResumoAnual':resumo_anual,
        'ResumoPesquisadores':resumo_pesquisadores,
        'ControleColetas':[{'ID_Lattes':r['ID_Lattes'],'Atualizacao_Curriculo':r['Atualizacao_Curriculo'],'Origem':'PDF enviado pelo usuario',
                           'Ano_Ingresso_GESAD':r.get('Ano_Ingresso_GESAD'), 'Ano_Inicial_Efetivo':r.get('Ano_Inicial_Efetivo'),
                           'Ano_Final_Analise':r.get('Ano_Final_Analise'),
                           'Situacao_Ingresso':r.get('Situacao_Ingresso',''), 'Arquivo_Origem':r.get('Arquivo_Origem',''),
                           'Status':'Extraido - revisao pendente'} for r in pesquisadores],
        'RegistrosExcluidos': registros_excluidos or [],
        'RevisaoExtracao':observacoes,
        'ClassificacaoQualis':[
            {'ID_Publicacao':p['ID_Publicacao'], 'ISSN':p.get('ISSN',''),
             'Estrato':p.get('Qualis_Estrato',''), 'Qualis_A':p.get('Qualis_A',False),
             'Area':p.get('Qualis_Area',''), 'Periodo':p.get('Qualis_Periodo',''),
             'Status':p.get('Qualis_Status',''), 'Fonte':p.get('Qualis_Fonte',''),
             'Evento':p.get('Evento_Identificado',''), 'Sigla_Evento':p.get('Evento_Sigla',''),
             'Estrato_Evento':p.get('Evento_Qualis_Estrato',''),
             'Qualis_A_Evento':p.get('Evento_Qualis_A',False),
             'Status_Evento':p.get('Evento_Qualis_Status',''),
             'Referencia_Evento':p.get('Evento_Qualis_Referencia',''),
             'Ano_Publicacao':p.get('Ano'),
             'Criterio_Periodicos':p.get('Qualis_Criterio_Aplicacao',''),
             'Criterio_Conferencias':p.get('Evento_Qualis_Criterio_Aplicacao',''),
             'Revista':p.get('Revista_Identificada',''),
             'Metodo_ISSN':p.get('ISSN_Metodo',''),
             'Fonte_ISSN':p.get('ISSN_Fonte','')}
            for p in publicacoes
        ],
    }

COLS = {
    'Pesquisadores':['ID_Lattes','Nome_Pesquisador','Atualizacao_Curriculo','Ano_Ingresso_GESAD','Ano_Inicial_Efetivo','Ano_Final_Analise','Situacao_Ingresso','Arquivo_Origem'],
    'Publicacoes':['ID_Publicacao','Titulo','Ano','Categoria','DOI','Pagina_PDF','Situacao_Duplicidade','ISSN','Qualis_Estrato','Qualis_A','Qualis_Area','Qualis_Periodo','Qualis_Status','Evento_Identificado','Evento_Sigla','Evento_Qualis_Estrato','Evento_Qualis_A','Evento_Qualis_Status','Evento_Qualis_Referencia',
                   'Qualis_Fonte','Qualis_Criterio_Aplicacao','Evento_Qualis_Criterio_Aplicacao',
                   'Revista_Identificada','ISSN_Metodo','ISSN_Fonte','Estrato_BI'],
    'MapaQualis':['Estrato','Periódicos','Conferências'],
    'AutoriaPublicacoes':['ID_Publicacao','ID_Lattes'],
    'ResumoAnual':['Ano','Periodicos','Conferencias','Total_Principal','Periodicos_Classificados','Periodicos_Qualis_A','Conferencias_Classificadas','Conferencias_Qualis_A'],
    'ResumoPesquisadores':['ID_Lattes','Nome_Pesquisador','Ano_Ingresso_GESAD','Ano_Inicial_Efetivo','Ano_Final_Analise','Periodicos','Conferencias','Total_Principal','Periodicos_Classificados','Periodicos_Qualis_A','Conferencias_Classificadas','Conferencias_Qualis_A'],
    'ControleColetas':['ID_Lattes','Atualizacao_Curriculo','Origem','Status','Ano_Ingresso_GESAD','Ano_Inicial_Efetivo','Ano_Final_Analise','Situacao_Ingresso','Arquivo_Origem'],
    'RegistrosExcluidos':['ID_Lattes','Nome_Pesquisador','Ano_Ingresso_GESAD','Ano_Inicial_Efetivo','Arquivo_Origem','Categoria','Titulo','Ano','DOI','Pagina_PDF','Motivo_Exclusao'],
    'ClassificacaoQualis':['ID_Publicacao','ISSN','Estrato','Qualis_A','Area','Periodo','Status','Fonte','Evento','Sigla_Evento','Estrato_Evento','Qualis_A_Evento','Status_Evento','Referencia_Evento',
                          'Ano_Publicacao','Criterio_Periodicos','Criterio_Conferencias',
                          'Revista','Metodo_ISSN','Fonte_ISSN'],
    'RevisaoExtracao':['ID_Observacao','ID_Publicacao','ID_Lattes','Nome_Pesquisador','Categoria','Numero_Lattes','Titulo','Ano','DOI','Pagina_PDF','Situacao_Duplicidade','Revisao','Texto_Original'],
    'RegistrosSoftware': COLUNAS_REGISTROS,
    'CurriculosSoftware': COLUNAS_CURRICULOS,
    'RevisaoSoftware': COLUNAS_REVISAO,
}

ABAS_SOFTWARE = {'RegistrosSoftware', 'CurriculosSoftware', 'RevisaoSoftware'}

def gerar_excel(tabelas_dict):
    """Exporta tabelas para Excel em memoria usando openpyxl."""
    wb = Workbook()
    wb.remove(wb.active)
    for nome, cols in COLS.items():
        sh = wb.create_sheet(nome)
        sh.append(cols)
        for registro in tabelas_dict.get(nome, []):
            sh.append([registro.get(col, '') if registro.get(col) is not None else '' for col in cols])
            if nome in ABAS_SOFTWARE:
                for cell in sh[sh.max_row]:
                    if cell.data_type == 'f':
                        cell.data_type = 's'
                    elif cell.data_type == 'd':
                        cell.number_format = 'dd/mm/yyyy'
        sh.freeze_panes = 'A2'
        if nome in ABAS_SOFTWARE:
            # A tabela nomeada continua disponível para o Power BI em lotes sem registros.
            ref = f'A1:{get_column_letter(len(cols))}{max(2, sh.max_row)}'
            tabela = Table(displayName=nome, ref=ref)
            tabela.tableStyleInfo = TableStyleInfo(name='TableStyleMedium2', showRowStripes=True)
            sh.add_table(tabela)
        else:
            sh.auto_filter.ref = sh.dimensions
        for cell in sh[1]:
            cell.fill = PatternFill('solid', fgColor='16324F')
            cell.font = Font(bold=True, color='FFFFFF')
            cell.alignment = Alignment(vertical='center')
        sh.row_dimensions[1].height = 24
        for i, col in enumerate(cols, start=1):
            sh.column_dimensions[get_column_letter(i)].width = (
                65 if col in ('Titulo', 'Texto_Original', 'Título do software', 'Entrada no Lattes')
                else 34 if col in ('Nome_Pesquisador', 'Situacao_Duplicidade', 'Currículo de origem', 'Conferência da data', 'Motivo da revisão')
                else 22
            )
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
