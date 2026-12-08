# Monitor Fundatec (Concurso 1092) — Execução no GitHub Actions

Este projeto monitora novas publicações do concurso 1092 da Fundatec a partir de **26/11/2026** e envia alertas por e-mail via Gmail quando há novidades, rodando automaticamente no **GitHub Actions** sem precisar deixar o computador ligado.

## Arquivos principais

- `app.py` — Script de monitoramento (suporta `--once` para execução única no GitHub Actions e `--dry-run` para testes sem envio de e-mail).
- `historico_fundatec_v2.json` — Histórico das publicações já notificadas (atualizado automaticamente pelo workflow quando surge novidade).
- `.github/workflows/monitor.yml` — Workflow agendado do GitHub Actions.
- `requirements.txt` — Dependências Python (`requests` e `beautifulsoup4`).

## Como colocar para rodar no GitHub

### 1. Crie um repositório no GitHub
1. Acesse [github.com](https://github.com) e faça login.
2. Clique em **+** → **New repository** (ex.: `monitor-fundatec`).
3. Escolha **Public** (ações ilimitadas gratuitas no GitHub Actions) ou **Private** (limite gratuito de 2.000 minutos/mês — neste caso, altere o cron em `.github/workflows/monitor.yml` de `*/5 * * * *` para `*/30 * * * *`).
4. Clique em **Create repository**.

### 2. Envie os arquivos do projeto
Envie os arquivos `app.py`, `historico_fundatec_v2.json`, `requirements.txt`, `.gitignore`, `README.md` e a pasta `.github/workflows/monitor.yml`.

> **Importante:** se você usar o upload pela interface web do GitHub, garanta que o arquivo `.github/workflows/monitor.yml` esteja exatamente nesse caminho (`.github/workflows/monitor.yml`).

### 3. Configure os Secrets (credenciais do Gmail)
No repositório no GitHub, vá em **Settings** → **Secrets and variables** → **Actions** → **New repository secret** e crie:

- `EMAIL_REMETENTE`: seu endereço Gmail remetente (ex.: `seuemail@gmail.com`)
- `EMAIL_DESTINATARIO`: endereço que receberá os avisos (pode ser o mesmo e-mail)
- `EMAIL_SENHA_APP`: sua **Senha de App** do Google (16 letras, sem colocar no código-fonte)

### 4. Ative e teste
1. Vá na aba **Actions** do repositório.
2. Se aparecer um aviso pedindo para habilitar workflows, clique em **I understand my workflows, go ahead and enable them**.
3. Clique em **Monitor Fundatec** → **Run workflow** → **Run workflow** para testar manualmente.

> **Observação sobre o agendamento:** o GitHub Actions executa o `cron: '*/5 * * * *'` automaticamente em segundo plano, podendo ter variações de alguns minutos conforme a fila do GitHub. Se o repositório ficar 60 dias sem novos commits, o GitHub pausa workflows agendados — basta clicar em **Enable workflow** na aba **Actions**.
