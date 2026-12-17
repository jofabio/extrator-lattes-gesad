import unittest
from datetime import date
from io import BytesIO

from openpyxl import load_workbook

from src.exportacao_v2 import gerar_excel
from src.registros_software import (
    ColetorSoftware, SECAO_PRINCIPAL, consolidar_software, interpretar_item,
)


def registro(numero='BR512024003584-2', data='17/02/2021', titulo='Exemplo'):
    return interpretar_item(
        f'A. B. . {titulo}. Patente: Programa de Computador. Número do registro: '
        f'{numero}, data de registro: {data}, título: "{titulo}", Instituição de registro: INPI.',
        1, 1, SECAO_PRINCIPAL,
    )


class TestRegistrosSoftware(unittest.TestCase):
    def test_leitura_entre_paginas_e_secoes(self):
        coletor = ColetorSoftware()
        blocos = [
            (65, 'Patentes e registros', 65),
            (112, 'Programa de computador', 65),
            (95, '1.', 65),
            (141, 'Exemplo. Número do registro: 512024003584-2,', 65),
            (141, 'data de registro: 17/02/2021, título: "Exemplo".', 66),
            (65, 'Inovação', 66),
            (112, 'Programa de computador sem registro', 66),
            (95, '1.', 66),
            (141, 'Sem número de registro.', 66),
        ]
        for x, texto, pagina in blocos:
            coletor.ler_bloco(x, texto, pagina)
        item, = coletor.concluir()
        self.assertEqual(item['Número normalizado'], 'BR512024003584-2')
        self.assertEqual(item['Página no PDF'], 'pp. 65–66')
        self.assertEqual(item['Conferência da data'], 'Conferir data no INPI')

    def test_mesmo_numero_duas_fontes_e_dois_recortes(self):
        item = registro()
        repetido = {**item, 'Seção no Lattes': 'Inovação'}
        tabelas = consolidar_software([
            ([item, repetido], {'ID_Lattes': '1', 'Ano_Inicial_Software': 2023}),
            ([item], {'ID_Lattes': '2', 'Ano_Inicial_Software': 2021}),
        ])
        reg, = tabelas['RegistrosSoftware']
        self.assertEqual(reg['Recorte'], 'Incluído')
        self.assertEqual(reg['ID_Lattes'], '2')
        self.assertEqual([r['Recorte'] for r in tabelas['CurriculosSoftware']], ['Fora do recorte', 'Incluído'])

    def test_ano_invalido_e_numero_ausente_sao_auditaveis(self):
        tabelas = consolidar_software([
            ([registro(data='31/02/2021'), registro(numero='ilegível')], {'ID_Lattes': '1'}),
        ])
        reg, = tabelas['RegistrosSoftware']
        self.assertEqual(reg['Recorte'], 'Revisar')
        self.assertIsNone(reg['Ano no Lattes'])
        self.assertEqual(len(tabelas['RevisaoSoftware']), 1)

    def test_excel_preserva_data_e_tabela_nomeada(self):
        tabelas = consolidar_software([([registro(titulo='=1+1')], {'ID_Lattes': '1'})])
        wb = load_workbook(BytesIO(gerar_excel(tabelas)))
        aba = wb['RegistrosSoftware']
        self.assertIn('RegistrosSoftware', aba.tables)
        self.assertEqual(aba['C2'].value.date(), date(2021, 2, 17))
        self.assertEqual(aba['B2'].data_type, 's')
        aba_vazia = load_workbook(BytesIO(gerar_excel({})))['RegistrosSoftware']
        self.assertIn('RegistrosSoftware', aba_vazia.tables)

