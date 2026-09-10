# ============================================================
# email_config.py - Configuração de envio de email
# ============================================================

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# ============================================================
# ⚠️ CONFIGURE SEU EMAIL AQUI!
# ============================================================

EMAIL_REMETENTE = "SEUEMAIL@gmail.com"      # ← Seu email
SENHA_APP = "SUASENHA"               # ← Senha de app do Gmail
NOME_REMETENTE = "Sistema de Consulta"

# ============================================================
# FUNÇÃO PARA ENVIAR EMAIL
# ============================================================

def enviar_email(destinatario, assunto, corpo):
    try:
        msg = MIMEMultipart()
        msg['From'] = f"{NOME_REMETENTE} <{EMAIL_REMETENTE}>"
        msg['To'] = destinatario
        msg['Subject'] = assunto

        msg.attach(MIMEText(corpo, 'plain', 'utf-8'))

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as servidor:
            servidor.login(EMAIL_REMETENTE, SENHA_APP)
            servidor.send_message(msg)

        print(f"✅ Email enviado para {destinatario}")
        return True

    except Exception as erro:
        print(f"❌ Erro ao enviar email: {erro}")
        return False

# ============================================================
# FUNÇÃO PARA FORMATAR OS RESULTADOS
# ============================================================

def formatar_resultados(resultados, termo):
    linhas = []
    linhas.append(f"🔍 Resultados da consulta: '{termo}'")
    linhas.append("=" * 50)
    linhas.append(f"📊 Total: {len(resultados)} resultado(s)")
    linhas.append("=" * 50)
    linhas.append("")

    if len(resultados) == 0:
        linhas.append("😕 Nenhum resultado encontrado.")
    else:
        for i, item in enumerate(resultados, 1):
            linhas.append(f"{i}. {item.get('nome', 'Sem nome')}")
            if item.get('descricao'):
                linhas.append(f"   📝 {item['descricao']}")
            if item.get('categoria'):
                linhas.append(f"   🏷️ {item['categoria']}")
            linhas.append("-" * 40)
            linhas.append("")

    linhas.append("=" * 50)
    linhas.append("📧 Email enviado automaticamente pelo Sistema de Consulta.")
    return "\n".join(linhas)