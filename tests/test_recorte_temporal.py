import unittest
from io import BytesIO
from openpyxl import load_workbook
from src.recorte_temporal import aplicar_recorte
from src.consolidacao import consolidar
from src.exportacao_v2 import tabelas, gerar_excel


def pub(nome, ano, doi, categoria='Conferencia'):
    return {'Titulo':nome,'Ano':ano,'DOI':doi,'Categoria':categoria,'Pagina_PDF':2,'Revisao':''}


class RecorteTemporalTests(unittest.TestCase):
    def test_recorte_individual_inclusivo(self):
        registros=[pub('Antigo',2022,'10.9999/antigo'), pub('Inicio',2023,'10.9999/inicio'),pub('Novo',2026,'10.9999/novo')]
        dentro, fora, inicio=aplicar_recorte(registros,2020,2026,2023)
        self.assertEqual([p['Ano'] for p in dentro],[2023,2026])
        self.assertEqual([p['Motivo_Exclusao'] for p in fora],['Anterior ao ingresso no GESAD'])
        self.assertEqual(inicio,2023)

    def test_global_e_individual(self):
        registros=[pub('A',2020,'10.9999/a'),pub('B',2024,'10.9999/b'),pub('C',2027,'10.9999/c')]
        dentro, fora, inicio=aplicar_recorte(registros,2022,2026,2021)
        self.assertEqual([r['Ano'] for r in dentro],[2024])
        self.assertEqual(inicio,2022)
        self.assertEqual([r['Motivo_Exclusao'] for r in fora],['Fora do periodo geral','Fora do periodo geral'])

    def test_nao_informado_aplica_global(self):
        dentro, _, inicio=aplicar_recorte([pub('A',2020,'10.9999/a')],2020,2026,None)
        self.assertEqual(len(dentro),1)
        self.assertEqual(inicio,2020)

    def test_doispesquisadores_com_cortes_diferentes_e_doi_compartilhado(self):
        base=[pub('Compartilhado',2023,'10.9999/comp'),pub('Antigo',2022,'10.9999/ant')]
        a,ex_a,ini_a=aplicar_recorte(base,2020,2026,2023)
        b,ex_b,ini_b=aplicar_recorte(base,2020,2026,2021)
        lote=[(a,{'ID_Lattes':'1','Nome_Pesquisador':'A','Ano_Ingresso_GESAD':2023,'Ano_Inicial_Efetivo':ini_a}),
              (b,{'ID_Lattes':'2','Nome_Pesquisador':'B','Ano_Ingresso_GESAD':2021,'Ano_Inicial_Efetivo':ini_b})]
        pes,pubs,aut,obs,erros=consolidar(lote)
        self.assertEqual(len(pubs),2)
        self.assertEqual(len(aut),3)
        tab=tabelas(pes,pubs,aut,obs,ex_a+ex_b)
        self.assertEqual(len(tab['RegistrosExcluidos']),1)
        self.assertEqual({r['Nome_Pesquisador']:r['Total_Principal'] for r in tab['ResumoPesquisadores']},{'A':1,'B':2})
        excel=gerar_excel(tab)
        wb=load_workbook(BytesIO(excel),read_only=True)
        self.assertIn('RegistrosExcluidos',wb.sheetnames)
        self.assertIn('Ano_Ingresso_GESAD',[c.value for c in next(wb['Pesquisadores'].rows)])
        wb.close()

if __name__=='__main__': unittest.main()
