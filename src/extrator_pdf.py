"""Leitor experimental de PDFs textuais exportados pela Plataforma Lattes.

Nao faz requisicoes ao CNPq. Cada registro guarda pagina de origem.
"""
import re
import unicodedata
from pathlib import Path
import fitz
from src.registros_software import ColetorSoftware

SECOES = {
    'Artigos completos publicados em periódicos': 'Periodico',
    'Capítulos de livros publicados': 'Capitulo',
    'Trabalhos completos publicados em anais de congressos': 'Conferencia',
    'Resumos expandidos publicados em anais de congressos': 'Resumo expandido',
    'Resumos publicados em anais de congressos': 'Resumo',
}
ENCERRAM = ('Apresentações de Trabalho', 'Produção técnica', 'Demais tipos de produção técnica')
P_NUMERO = re.compile(r'^\s*(\d[\d\s]{0,5})\s*\.\s*$')
P_ANO = re.compile(r'\b(?:19|20)\d{2}\b')
P_ISSN = re.compile(r'(?<!\d)\d{4}[- ]?\d{3}[\dXx](?!\d)')
P_DOI = re.compile(r'\b10\.\d{4,9}/[^\s;]+', re.I)


def blocos_ordenados(pagina):
    """Ordena blocos por leitura visual, e não pela ordem interna do PDF."""
    blocks = []
    for x0,y0,x1,y1,text,*_ in pagina.get_text('blocks'):
        if text.strip():
            blocks.append((round(y0, 1), round(x0, 1), text.strip()))
    return sorted(blocks)


def extrair_metadados(doc):
    primeira = doc[0].get_text()
    match_id = re.search(r'ID Lattes:\s*(\d{16})', primeira)
    match_data = re.search(r'[ÚU]ltima atualização do currículo em\s*(\d{2}/\d{2}/\d{4})', primeira, re.I)
    nome_match = re.search(r'^Nome\s*\n\s*([^\n]+)', primeira, re.M)
    nome = nome_match.group(1).strip() if nome_match else ''
    return {'Nome_Pesquisador': nome, 'ID_Lattes': match_id.group(1) if match_id else '',
            'Atualizacao_Curriculo': match_data.group(1) if match_data else ''}


def limpar_texto(s):
    return re.sub(r'\s+', ' ', s.replace('\u00a0', ' ')).strip()


def ano_registro(s):
    # Ano final do registro costuma preceder p. / v. / final de pontuação.
    anos = [int(a) for a in P_ANO.findall(s)]
    anos = [a for a in anos if 1950 <= a <= 2100]
    return anos[-1] if anos else None


def titulo_registro(s, tipo):
    # Separador dos autores e do título é normalmente " . "; confira os casos ambíguos.
    m = re.search(r'\s\.\s+', s)
    if not m:
        return ''
    restante = s[m.end():]
    if tipo in ('Conferencia','Resumo','Resumo expandido'):
        return limpar_texto(re.split(r'\.\s+In:\s*', restante, maxsplit=1, flags=re.I)[0]).rstrip('.')
    return limpar_texto(re.split(r'\.\s+(?=[A-ZÁÉÍÓÚÀÂÊÔÃÕ])', restante, maxsplit=1)[0]).rstrip('.')


def montar_registro(textos, tipo, numero, pagina, metadados):
    bruto = limpar_texto(' '.join(textos))
    doi = P_DOI.search(bruto)
    titulo = titulo_registro(bruto, tipo)
    ano = ano_registro(bruto)
    problema = []
    if not titulo: problema.append('Titulo nao identificado')
    if ano is None: problema.append('Ano nao identificado')
    if len(bruto) < 35: problema.append('Registro muito curto')
    return {**metadados, 'Categoria':tipo, 'Numero_Lattes':numero,
            'Titulo':titulo, 'Ano':ano, 'DOI':doi.group(0).rstrip('.,)') if doi else '',
            'ISSN_Bruto': '; '.join(P_ISSN.findall(bruto)),
            'Pagina_PDF':pagina, 'Status_Validacao':'Pendente', 'Texto_Original':bruto,
            'Revisao': '; '.join(problema)}


def ler_metadados_pdf(conteudo):
    """Lê a identificação da primeira página para configurar os recortes."""
    with fitz.open(stream=conteudo, filetype='pdf') as doc:
        if doc.needs_pass or not doc.page_count:
            return {}
        return extrair_metadados(doc)


def extrair_curriculo(caminho):
    """Extrai publicações e software durante a mesma leitura dos blocos do PDF."""
    caminho = Path(caminho)
    if not caminho.is_file(): raise FileNotFoundError(f'Arquivo nao encontrado: {caminho}')
    if caminho.suffix.lower() != '.pdf': raise ValueError('Informe um arquivo PDF.')
    doc = fitz.open(str(caminho))
    try:
        if doc.needs_pass: raise ValueError('PDF protegido por senha.')
        if not doc.page_count: raise ValueError('PDF vazio.')
        metadados = extrair_metadados(doc)
        tipo = None
        pendente = None
        itens = []
        coletor_software = ColetorSoftware()
        houve_texto = False
        for pi, pg in enumerate(doc):
            for y,x,t in blocos_ordenados(pg):
                if t.strip(): houve_texto = True
                label = limpar_texto(t)
                coletor_software.ler_bloco(x, label, pi+1)
                if label in SECOES:
                    if pendente:
                        itens.append(montar_registro(pendente['textos'],tipo,pendente['numero'],pendente['pagina'],metadados))
                        pendente=None
                    tipo=SECOES[label]
                    continue
                if label in ENCERRAM and tipo:
                    if pendente:
                        itens.append(montar_registro(pendente['textos'],tipo,pendente['numero'],pendente['pagina'],metadados))
                        pendente=None
                    tipo=None
                    continue
                if not tipo: continue
                # números ficam numa coluna estreita, à esquerda da referência
                m = P_NUMERO.fullmatch(t)
                if 72 <= x <= 124 and m:
                    if pendente:
                        itens.append(montar_registro(pendente['textos'],tipo,pendente['numero'],pendente['pagina'],metadados))
                    pendente={'numero':int(re.sub(r'\s','',m.group(1))), 'pagina':pi+1, 'textos':[]}
                elif pendente and x >= 125 and len(label)>2 and not label.startswith('Ordenar por'):
                    # Evita cabeçalhos/rodapés que não pertencem à referência.
                    pendente['textos'].append(t)
        if pendente and tipo:
            itens.append(montar_registro(pendente['textos'],tipo,pendente['numero'],pendente['pagina'],metadados))
        if not houve_texto: raise ValueError('PDF sem texto selecionável; OCR não faz parte deste MVP.')
        software = coletor_software.concluir()
        if not itens and not software: raise ValueError('Nenhum registro reconhecido. Confira se é um PDF textual exportado do Lattes.')
        return itens, software, metadados
    finally:
        doc.close()


def extrair_pdf(caminho):
    """Mantém a interface de extração de publicações usada pelo CLI original."""
    itens, _, metadados = extrair_curriculo(caminho)
    if not itens:
        raise ValueError('Nenhum registro reconhecido. Confira se é um PDF textual exportado do Lattes.')
    return itens, metadados
