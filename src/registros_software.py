"""Extração e consolidação dos registros formais de software dos PDFs Lattes."""
from collections import defaultdict
from datetime import date, datetime
import re

ANO_INICIAL_PADRAO = {
    '4278565937358466': 2023,  # Ismayle de Sousa Santos
    '2637595674644923': 2021,  # Matheus Henrique Esteves Paixão
}
SECAO_PRINCIPAL = 'Patentes e registros'
SECAO_COMPLEMENTAR = 'Inovação'
P_ITEM = re.compile(r'\s*(\d{1,3})\s*\.\s*')
P_NUMERO_REGISTRO = re.compile(
    r'\bn[úu]mero\s+(?:do|de)\s+registro\s*:\s*((?:BR\s*)?\d[\d.\s]*[-–]\s*\d)(?!\d)',
    re.IGNORECASE,
)
P_DATA = re.compile(r'\bdata\s+(?:do|de)\s+registro\s*:\s*(\d{1,2}/\d{1,2}/\d{4})\b', re.IGNORECASE)
P_TITULO = re.compile(r'\bt[íi]tulo\s*:\s*["“]([^"”]+)["”]', re.IGNORECASE)

COLUNAS_REGISTROS = [
    'Número normalizado', 'Título do software', 'Data no Lattes', 'Ano no Lattes', 'Ano no número',
    'Currículo de origem', 'Página no PDF', 'Recorte', 'Conferência da data', 'Número no PDF',
    'Entrada no Lattes',
]
COLUNAS_CURRICULOS = [
    'Número normalizado', 'ID_Lattes', 'Currículo de origem', 'Ano inicial do recorte', 'Recorte',
    'Data no Lattes', 'Ano no Lattes', 'Arquivo de origem', 'Página no PDF', 'Seção no Lattes',
    'Motivo do recorte', 'Conferência da data',
]
COLUNAS_REVISAO = [
    'ID_Lattes', 'Currículo de origem', 'Arquivo de origem', 'Página no PDF', 'Seção no Lattes',
    'Motivo da revisão', 'Entrada no Lattes',
]


def normalizar_numero(numero):
    """Mantém os formatos nacionais modernos e os números legados observados."""
    limpo = re.sub(r'[\s.]', '', numero.upper()).replace('–', '-')
    formato_atual = re.fullmatch(r'(?:BR)?(51\d{10}-\d)', limpo)
    if formato_atual:
        return 'BR' + formato_atual.group(1)
    return limpo if re.fullmatch(r'\d{4,7}-\d', limpo) else ''


def interpretar_item(texto, inicio, fim, secao):
    numero = P_NUMERO_REGISTRO.search(texto)
    numero_original = numero.group(1).strip() if numero else ''
    chave = normalizar_numero(numero_original)
    data = P_DATA.search(texto)
    data_lattes = None
    if data:
        try:
            data_lattes = datetime.strptime(data.group(1), '%d/%m/%Y').date()
        except ValueError:
            pass

    ano = data_lattes.year if data_lattes else None
    ano_numero = int(chave[4:8]) if chave.startswith('BR51') else None
    if ano is None:
        revisao_data = 'Data de registro ausente ou inválida'
    elif ano_numero is not None and ano != ano_numero:
        revisao_data = 'Conferir data no INPI'
    else:
        revisao_data = ''

    titulo = P_TITULO.search(texto)
    return {
        'Número normalizado': chave,
        'Título do software': titulo.group(1).strip() if titulo else '',
        'Data no Lattes': data_lattes,
        'Ano no Lattes': ano,
        'Ano no número': ano_numero,
        'Página no PDF': f'p. {inicio}' if inicio == fim else f'pp. {inicio}–{fim}',
        'Conferência da data': revisao_data,
        'Número no PDF': numero_original,
        'Entrada no Lattes': texto,
        'Seção no Lattes': secao,
    }


class ColetorSoftware:
    """Acompanha as seções do Lattes entre páginas durante a leitura de blocos."""

    def __init__(self):
        self.secao = ''
        self.lendo = False
        self.inicio = None
        self.fim = None
        self.textos = []
        self.itens = []

    def _fechar_item(self):
        if self.textos:
            self.itens.append(interpretar_item(' '.join(self.textos), self.inicio, self.fim, self.secao))
        self.inicio = self.fim = None
        self.textos = []

    def ler_bloco(self, x, texto, pagina):
        if x <= 124.5:
            if P_ITEM.fullmatch(texto):
                self._fechar_item()
                if self.lendo:
                    self.inicio = self.fim = pagina
                return
            self._fechar_item()
            if x < 85 or texto in (SECAO_PRINCIPAL, SECAO_COMPLEMENTAR):
                self.secao = texto if texto in (SECAO_PRINCIPAL, SECAO_COMPLEMENTAR) else ''
            self.lendo = (
                self.secao == SECAO_PRINCIPAL and texto in ('Programa de computador', 'Programas de computador')
                or self.secao == SECAO_COMPLEMENTAR and texto in ('Programa de computador registrado', 'Programas de computador registrados')
            )
        elif self.inicio is not None:
            self.fim = pagina
            self.textos.append(texto)

    def concluir(self):
        self._fechar_item()
        return self.itens


def _prioridade(item):
    return (
        item['Recorte'] != 'Incluído',
        item['Data no Lattes'] is None,
        not item['Título do software'],
        item['Seção no Lattes'] != SECAO_PRINCIPAL,
        item['ID_Lattes'],
        item['Data no Lattes'] or date.max,
    )


def _conferir_datas(item, alternativas):
    datas = {r['Data no Lattes'] for r in alternativas if r['Data no Lattes']}
    if len(datas) > 1:
        aviso = 'Datas divergentes para o mesmo número de registro'
        anterior = item['Conferência da data']
        if aviso not in anterior:
            return {**item, 'Conferência da data': '. '.join(filter(None, (anterior, aviso)))}
    return item


def consolidar_software(lotes):
    """Uma linha por número e uma por número/currículo, com o recorte de cada fonte."""
    por_fonte = defaultdict(list)
    pendencias = []
    for itens, info in lotes:
        inicio = info.get('Ano_Inicial_Software')
        origem = {
            'ID_Lattes': info['ID_Lattes'],
            'Currículo de origem': info.get('Nome_Pesquisador', ''),
            'Ano inicial do recorte': inicio,
            'Arquivo de origem': info.get('Arquivo_Origem', ''),
        }
        for item in itens:
            reg = {**item, **origem}
            numero = reg['Número normalizado']
            ano = reg['Ano no Lattes']
            if not numero:
                pendencias.append({**reg, 'Motivo da revisão': 'Número de registro ausente ou ilegível'})
                continue
            if ano is None:
                reg.update({'Recorte': 'Revisar', 'Motivo do recorte': 'Ano de registro indisponível'})
            elif inicio is not None and ano < inicio:
                reg.update({'Recorte': 'Fora do recorte', 'Motivo do recorte': 'Anterior ao ano inicial do pesquisador'})
            else:
                reg.update({'Recorte': 'Incluído', 'Motivo do recorte': ''})
            if not reg['Título do software']:
                pendencias.append({**reg, 'Motivo da revisão': 'Título de registro ausente ou ilegível'})
            por_fonte[(numero, origem['ID_Lattes'])].append(reg)

    por_numero = defaultdict(list)
    curriculos = []
    for (numero, _), alternativas in sorted(por_fonte.items()):
        preferido = _conferir_datas(min(alternativas, key=_prioridade), alternativas)
        curriculos.append(preferido)
        por_numero[numero].extend(alternativas)
    registros = [
        _conferir_datas(min(alternativas, key=_prioridade), alternativas)
        for alternativas in por_numero.values()
    ]
    registros.sort(key=lambda r: (r['Data no Lattes'] or date.max, r['Número normalizado']))
    return {
        'RegistrosSoftware': registros,
        'CurriculosSoftware': curriculos,
        'RevisaoSoftware': pendencias,
    }

