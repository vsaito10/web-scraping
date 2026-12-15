import os
from datetime import datetime
from time import monotonic, sleep
from zoneinfo import ZoneInfo

from selenium import webdriver
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    ElementNotInteractableException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

# Fuso da B3 (horário de Brasília), usado para determinar a "data de hoje"
TZ_SAO_PAULO = ZoneInfo('America/Sao_Paulo')

class ClassificacaoRiscoBR:
    def __init__(self):
        # Diretório do download do arquivo
        self.path_download = r'C:\B3\historico-arquivos\indicadores_macroeconomicos\classificacao_risco_br'
        os.makedirs(self.path_download, exist_ok=True)

        options = Options()
        #options.add_argument("--headless")
        options.set_preference("browser.download.folderList", 2)
        options.set_preference("browser.download.dir", self.path_download)
        options.set_preference("browser.download.useDownloadDir", True)
        options.set_preference("browser.download.manager.showWhenStarting", False)
        options.set_preference("browser.download.viewableInternally.enabledTypes", "")
        options.set_preference(
            "browser.helperApps.neverAsk.saveToDisk",
            "text/csv,application/csv,application/vnd.ms-excel,"
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,"
            "application/octet-stream",
        )
        options.set_preference("pdfjs.disabled", True)
        options.set_preference("plugin.disable_full_page_plugin_for_types", "application/pdf")

        self.driver = webdriver.Firefox(options=options)

    def acessar_site(self):
        self.driver.get('https://sisweb.tesouro.gov.br/apex/f?p=2810:2:0:&minimal=full&font=opensans')
        sleep(1)

    def download_arquivo(self):
        # Espera explícita: o painel/botão do APEX pode demorar a carregar
        wait = WebDriverWait(self.driver, 20)

        # Localiza o botão pelo texto visível "Download" (cobre <button> e <a>).
        # Mais estável que posição (li[3]) ou ID dinâmico do APEX.
        xpath_botao = (
            "//button[contains(normalize-space(.), 'Download')]"
            " | //a[contains(normalize-space(.), 'Download')]"
        )

        # Espera o botão ficar clicável e rola até ele
        botao_download = wait.until(EC.element_to_be_clickable((By.XPATH, xpath_botao)))
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", botao_download)

        # Registra os arquivos já existentes antes do clique para detectar apenas o novo download
        extensoes_validas = ('.xlsx', '.xls', '.csv', '.ods')
        arquivos_antes = {
            f: os.path.getmtime(os.path.join(self.path_download, f))
            for f in os.listdir(self.path_download)
        }

        # Tenta o clique normal; se algo interceptar, cai para o clique via JS
        try:
            botao_download.click()
        except (ElementClickInterceptedException, ElementNotInteractableException):
            # Algum overlay interceptou o clique -> aciona via JS
            self.driver.execute_script("arguments[0].click();", botao_download)

        # Aguarda o novo arquivo aparecer e o download terminar (sem arquivos .part)
        timeout_download = 60
        prazo = monotonic() + timeout_download
        novos_arquivos = []

        while monotonic() < prazo:
            arquivos_atuais = os.listdir(self.path_download)
            download_em_andamento = any(f.lower().endswith('.part') for f in arquivos_atuais)
            candidatos = [
                f for f in arquivos_atuais
                if f.lower().endswith(extensoes_validas)
                and (
                    f not in arquivos_antes
                    or os.path.getmtime(os.path.join(self.path_download, f)) > arquivos_antes[f]
                )
            ]
            if candidatos and not download_em_andamento:
                novos_arquivos = candidatos
                break
            sleep(0.5)

        if not novos_arquivos:
            raise FileNotFoundError(
                f'Nenhum arquivo de planilha foi baixado em {self.path_download} '
                f'após {timeout_download}s. O download pode ter falhado.'
            )

        # Obtendo o nome do último arquivo baixado no diretório de download
        novos_arquivos.sort(key=lambda x: os.path.getmtime(os.path.join(self.path_download, x)))
        nome_original = os.path.join(self.path_download, novos_arquivos[-1])

        # Obtendo a data em que foi feito o download e formantando a data
        data_hoje = datetime.now(tz=TZ_SAO_PAULO).date()
        data_formatada = data_hoje.strftime("%Y%m%d")

        # Novo nome do arquivo
        novo_nome = os.path.join(self.path_download, f'classificacao_risco_br_{data_formatada}.csv')

        # Renomeando o arquivo (sobrescreve se já existir arquivo da mesma data)
        os.replace(nome_original, novo_nome)

    def fechar_site(self):
        # Fechando o driver
        self.driver.quit()


def main():
    classificacao_risco = ClassificacaoRiscoBR()
    classificacao_risco.acessar_site()     
    classificacao_risco.download_arquivo()
    classificacao_risco.fechar_site()

if __name__ == "__main__":
    main()