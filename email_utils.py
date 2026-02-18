import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

def send_email_with_attachments(subject, body, recipient, attachments, smtp_server, smtp_user, smtp_password):
    try:
        msg = MIMEMultipart()
        msg["Subject"] = subject
        msg["From"] = smtp_user
        msg["To"] = recipient

        msg.attach(MIMEText(body, "plain"))

        # Enviar correo
        with smtplib.SMTP(smtp_server, 587) as smtp:
            smtp.starttls()
            smtp.login(smtp_user, smtp_password)
            smtp.sendmail(smtp_user, recipient, msg.as_string())

        logging.info("Correo enviado exitosamente.")

    except Exception as e:
        logging.error(f"Error enviando correo: {e}")
