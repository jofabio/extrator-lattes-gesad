import argparse
from pathlib import Path
from src.extrator_pdf import extrair_pdf
from src.relatorios import exportar


def main():
    p=argparse.ArgumentParser(description='MVP: PDF Lattes para Excel')
    p.add_argument('pdf',help='Caminho do PDF do Lattes')
    p.add_argument('--saida',default='saida',help='Diretorio dos relatórios')
    args=p.parse_args()
    try:
        registros,info=extrair_pdf(args.pdf)
        destino,resumo=exportar(registros,args.saida)
        print(f"Pesquisador: {info['Nome_Pesquisador']} | Lattes: {info['ID_Lattes']}")
        print(f'Registros identificados: {len(registros)}')
        print(f'Registros para revisao: {sum(bool(r["Revisao"]) for r in registros)}')
        print(f'Planilha: {destino.resolve()}')
        for linha in resumo:print(linha)
        print('ATENÇÃO: resultados preliminares; validar antes de usar no TCC.')
    except (FileNotFoundError,ValueError,RuntimeError) as e:
        p.exit(1,f'Erro: {e}\n')

if __name__=='__main__': main()
