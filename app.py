import argparse
import json
import os
import re
import smtplib
import sys
import time
from datetime import datetime
from email.message import EmailMessage

import requests
from bs4 import BeautifulSoup

try:
  from zoneinfo import ZoneInfo
except ImportError:
  ZoneInfo = None

try:
  from plyer import notification
except ImportError:
  notification = None

URL = "https://www.fundatec.org.br/portal/concursos/publicacoes_v2.php?concurso=1092"
DATA_CORTE = datetime(2026, 11, 26)  # Ignora tudo antes de 26/11/2026

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SMTP_SERVIDOR = "smtp.gmail.com"
SMTP_PORTA = 465

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def obter_caminhos(modo_unico):
  """Define onde salvar histórico e log conforme o ambiente de execução."""
  em_github = os.environ.get("GITHUB_ACTIONS", "").lower() == "true"
  if em_github or modo_unico or sys.platform != "win32":
    diretorio_dados = BASE_DIR
    gravar_arquivo_log = not em_github
  else:
    diretorio_dados = r"C:\MonitorFundatecDados"
    os.makedirs(diretorio_dados, exist_ok=True)
    gravar_arquivo_log = True

  arquivo_historico = os.environ.get(
      "ARQUIVO_HISTORICO",
      os.path.join(diretorio_dados, "historico_fundatec_v2.json"),
  )
  arquivo_log = os.path.join(diretorio_dados, "log_monitoramento.txt")
  return arquivo_historico, arquivo_log, gravar_arquivo_log


def agora_brasilia():
  if ZoneInfo is not None:
    try:
      return datetime.now(ZoneInfo("America/Sao_Paulo"))
    except Exception:
      pass
  return datetime.now()


def registrar_log(texto, arquivo_log=None, gravar_arquivo=False):
  agora = agora_brasilia().strftime("%d/%m/%Y %H:%M:%S")
  linha = f"[{agora}] {texto}"
  print(linha)
  if gravar_arquivo and arquivo_log:
    with open(arquivo_log, "a", encoding="utf-8") as f:
      f.write(linha + "\n")


def emitir_alerta_sonoro():
  if os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
    return
  try:
    if sys.platform == "win32":
      import winsound

      for _ in range(3):
        winsound.Beep(1000, 300)
        time.sleep(0.1)
    else:
      print("\a" * 3)
  except Exception:
    pass


def notificar_desktop(titulo, mensagem, arquivo_log=None, gravar_arquivo=False):
  if notification is None or os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
    return
  try:
    notification.notify(
        title=titulo,
        message=mensagem[:250],
        app_name="Monitor Fundatec",
        timeout=15,
    )
  except Exception as e:
    registrar_log(
        f"Falha ao exibir notificação visual: {e}", arquivo_log, gravar_arquivo
    )


def enviar_email_gmail(assunto, corpo, arquivo_log=None, gravar_arquivo=False):
  remetente = os.environ.get("EMAIL_REMETENTE", "").strip()
  destinatario = (
      os.environ.get("EMAIL_DESTINATARIO", "").strip() or remetente
  )
  senha = os.environ.get("EMAIL_SENHA_APP", "").replace(" ", "").strip()

  if not remetente or not senha:
    registrar_log(
        "E-mail não enviado: configure as variáveis EMAIL_REMETENTE e"
        " EMAIL_SENHA_APP.",
        arquivo_log,
        gravar_arquivo,
    )
    return False

  msg = EmailMessage()
  msg["Subject"] = assunto
  msg["From"] = remetente
  msg["To"] = destinatario
  msg.set_content(corpo)

  try:
    with smtplib.SMTP_SSL(SMTP_SERVIDOR, SMTP_PORTA, timeout=20) as smtp:
      smtp.login(remetente, senha)
      smtp.send_message(msg)
    registrar_log(
        f"E-mail enviado via Gmail para {destinatario}.",
        arquivo_log,
        gravar_arquivo,
    )
    return True
  except Exception as e:
    registrar_log(
        f"Erro ao enviar e-mail via Gmail: {e}", arquivo_log, gravar_arquivo
    )
    return False


def limpar_url(href):
  match = re.search(r"https?://[^\s'\"]+", href)
  url_limpa = (match.group(0) if match else href.strip()).split("?")[0]
  if url_limpa.startswith("/"):
    url_limpa = "https://www.fundatec.org.br" + url_limpa
  return url_limpa


def obter_publicacoes_recentes(
    arquivo_log=None, gravar_arquivo=False, tentativas=3
):
  resposta = None
  for tentativa in range(1, tentativas + 1):
    try:
      resposta = requests.get(URL, headers=HEADERS, timeout=20)
      resposta.raise_for_status()
      break
    except Exception as e:
      if tentativa == tentativas:
        registrar_log(
            f"Erro de conexão ao verificar site: {e}",
            arquivo_log,
            gravar_arquivo,
        )
        return None
      time.sleep(5)

  resposta.encoding = resposta.apparent_encoding
  html = resposta.text
  pos_publicacoes = html.find("Publicações")
  if pos_publicacoes != -1:
    html = html[pos_publicacoes:]

  soup = BeautifulSoup(html, "html.parser")
  itens_encontrados = {}

  data_atual = None
  data_str_atual = ""

  # Percorre datas (DD/MM/AAAA) e links na ordem em que aparecem na página
  for elemento in soup.find_all(["p", "div", "span", "td", "li", "a"]):
    if elemento.name == "a" and elemento.has_attr("href"):
      if not data_atual or data_atual < DATA_CORTE:
        continue

      texto = " ".join(elemento.get_text().split())
      href = elemento["href"].strip()

      if not texto or len(texto) < 5 or href.startswith("#"):
        continue

      url_limpa = limpar_url(href)
      identificador = url_limpa.split("/")[-1] or texto
      chave = f"{data_str_atual}_{identificador}"

      itens_encontrados[chave] = {
          "data": data_str_atual,
          "texto": texto,
          "link": url_limpa,
      }
    else:
      texto_elem = " ".join(elemento.get_text().split())
      # Só atualiza data_atual quando o elemento é curto (evita pegar blocos grandes com várias datas)
      if len(texto_elem) <= 20:
        match_data = re.search(r"\b(\d{2}/\d{2}/\d{4})\b", texto_elem)
        if match_data:
          try:
            data_str_atual = match_data.group(1)
            data_atual = datetime.strptime(data_str_atual, "%d/%m/%Y")
          except ValueError:
            pass

  return itens_encontrados


def carregar_historico(arquivo_historico):
  if not os.path.exists(arquivo_historico):
    return {}
  try:
    with open(arquivo_historico, "r", encoding="utf-8") as f:
      conteudo = json.load(f)
    return conteudo if isinstance(conteudo, dict) else {}
  except Exception:
    return {}


def salvar_historico(arquivo_historico, dados):
  with open(arquivo_historico, "w", encoding="utf-8") as f:
    json.dump(dados, f, ensure_ascii=False, indent=4)


def verificar_atualizacoes(
    arquivo_historico, arquivo_log, gravar_arquivo, dry_run=False
):
  atuais = obter_publicacoes_recentes(arquivo_log, gravar_arquivo)
  if atuais is None:
    return False

  anteriores = carregar_historico(arquivo_historico)
  novidades = []

  for chave, dados in atuais.items():
    if chave not in anteriores:
      novidades.append(dados)

  if novidades:
    resumo = []
    detalhes_email = []

    for item in novidades:
      registrar_log(
          f"NOVA POSTAGEM ({item['data']}): {item['texto']} | {item['link']}",
          arquivo_log,
          gravar_arquivo,
      )
      resumo.append(f"[{item['data']}] {item['texto']}")
      detalhes_email.append(
          f"Data: {item['data']}\nTítulo: {item['texto']}\nLink:"
          f" {item['link']}\n"
      )

    if dry_run:
      registrar_log(
          "Modo dry-run ativo: e-mail não enviado e histórico não alterado.",
          arquivo_log,
          gravar_arquivo,
      )
      return True

    emitir_alerta_sonoro()
    notificar_desktop(
        "🚨 Atualização no Concurso 1092!",
        "\n".join(resumo),
        arquivo_log,
        gravar_arquivo,
    )
    email_ok = enviar_email_gmail(
        assunto="Atualização no Concurso 1092 (Fundatec)",
        corpo="Publicações encontradas a partir de 26/11/2026:\n\n"
        + "\n".join(detalhes_email),
        arquivo_log=arquivo_log,
        gravar_arquivo=gravar_arquivo,
    )

    if email_ok:
      anteriores.update(atuais)
      salvar_historico(arquivo_historico, anteriores)
    else:
      registrar_log(
          "Histórico mantido sem alteração para tentar reenviar na próxima"
          " execução.",
          arquivo_log,
          gravar_arquivo,
      )
      return False
  else:
    registrar_log(
        "Verificação concluída: nenhuma novidade desde 26/11/2026.",
        arquivo_log,
        gravar_arquivo,
    )

  return True


def main():
  parser = argparse.ArgumentParser(
      description="Monitor de publicações da Fundatec (Concurso 1092)."
  )
  parser.add_argument(
      "--once",
      action="store_true",
      help="Executa apenas uma verificação e encerra (ideal para GitHub Actions).",
  )
  parser.add_argument(
      "--dry-run",
      action="store_true",
      help="Executa uma verificação sem enviar e-mail nem alterar o histórico.",
  )
  args = parser.parse_args()

  modo_unico = args.once or args.dry_run
  arquivo_historico, arquivo_log, gravar_arquivo = obter_caminhos(modo_unico)

  if modo_unico:
    registrar_log(
        "Executando verificação única (filtro a partir de 26/11/2026)...",
        arquivo_log,
        gravar_arquivo,
    )
    ok = verificar_atualizacoes(
        arquivo_historico, arquivo_log, gravar_arquivo, dry_run=args.dry_run
    )
    if not ok:
      sys.exit(1)
    return

  intervalo_segundos = 300  # Verifica a cada 5 minutos
  registrar_log(
      "Iniciando monitoramento v2 (filtro a partir de 26/11/2026)...",
      arquivo_log,
      gravar_arquivo,
  )
  while True:
    verificar_atualizacoes(arquivo_historico, arquivo_log, gravar_arquivo)
    time.sleep(intervalo_segundos)


if __name__ == "__main__":
  main()
