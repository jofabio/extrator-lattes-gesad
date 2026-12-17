"""Consolidação, diagnóstico e exportação em Excel/CSV com openpyxl."""
import csv
from collections import defaultdict
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

PRINCIPAIS = {'Periodico', 'Conferencia'}


def resumo_anual(registros):
    anos = defaultdict(lambda: {'Periodicos':0,'Conferencias':0,'Resumos_Expandidos':0,'Resumos':0,'Capitulos':0})
    keys = {'Periodico':'Periodicos','Conferencia':'Conferencias','Resumo expandido':'Resumos_Expandidos',
            'Resumo':'Resumos','Capitulo':'Capitulos'}
    for r in registros:
        if r['Ano'] is not None and r['Categoria'] in keys:
            anos[r['Ano']][keys[r['Categoria']]] += 1
    return [{'Ano':a,**v,'Total_Principal':v['Periodicos']+v['Conferencias']} for a,v in sorted(anos.items(),reverse=True)]


def exportar(registros, pasta):
    pasta=Path(pasta);pasta.mkdir(parents=True,exist_ok=True)
    resumo=resumo_anual(registros)
    campos=['ID_Lattes','Nome_Pesquisador','Atualizacao_Curriculo','Categoria','Numero_Lattes',
            'Titulo','Ano','DOI','Pagina_PDF','Status_Validacao','Revisao','Texto_Original']
    campos_resumo=['Ano','Periodicos','Conferencias','Resumos_Expandidos','Resumos','Capitulos','Total_Principal']
    for nome,rows,cols in [('Publicacoes',registros,campos),('ResumoAnual',resumo,campos_resumo)]:
        with (pasta/f'{nome}.csv').open('w',encoding='utf-8-sig',newline='') as f:
            wr=csv.DictWriter(f,fieldnames=cols,delimiter=';');wr.writeheader();wr.writerows(rows)
    wb = Workbook()
    wb.remove(wb.active)
    for nome, rows, cols in [('Publicacoes', registros, campos), ('ResumoAnual', resumo, campos_resumo)]:
        sh = wb.create_sheet(nome)
        sh.append(cols)
        for row in rows:
            sh.append([row.get(c, '') if row.get(c) is not None else '' for c in cols])
        sh.freeze_panes = 'A2'
        sh.auto_filter.ref = sh.dimensions
        for cell in sh[1]:
            cell.fill = PatternFill('solid', fgColor='16324F')
            cell.font = Font(bold=True, color='FFFFFF')
        sh.row_dimensions[1].height = 24
        for ci, c in enumerate(cols, start=1):
            width = 85 if c == 'Texto_Original' else 65 if c == 'Titulo' else 30 if c in ('Nome_Pesquisador','Categoria','Revisao') else 18
            sh.column_dimensions[get_column_letter(ci)].width = width
    destino = pasta / 'GESAD_Producao_Cientifica_PDF_MVP.xlsx'
    wb.save(destino)
    return destino, resumo
