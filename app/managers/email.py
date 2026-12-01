import smtplib
from email.message import EmailMessage
from email.utils import formataddr

from app.core.config import settings


class EmailManager:
    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        from_email: str,
        from_name: str,
        starttls: bool = False,
        ssl_tls: bool = False,
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._from_header = formataddr((from_name, from_email))
        self._starttls = starttls
        self._ssl_tls = ssl_tls

    def send_verification_otp(
        self, to_email: str, code: str, expire_minutes: int
    ) -> None:
        msg = EmailMessage()
        msg["Subject"] = "Verify your Asset Manager account"
        msg["From"] = self._from_header
        msg["To"] = to_email
        msg.set_content(
            f"Your verification code is: {code}\n\n"
            f"This code expires in {expire_minutes} minutes."
        )

        smtp_cls = smtplib.SMTP_SSL if self._ssl_tls else smtplib.SMTP
        with smtp_cls(self._host, self._port, timeout=10) as server:
            if self._starttls and not self._ssl_tls:
                server.starttls()
            if self._username and self._password:
                server.login(self._username, self._password)
            server.send_message(msg)


email_manager = EmailManager(
    host=settings.SMTP_HOST,
    port=settings.SMTP_PORT,
    username=settings.SMTP_USER,
    password=settings.SMTP_PASSWORD,
    from_email=settings.SMTP_FROM_EMAIL,
    from_name=settings.SMTP_FROM_NAME,
    starttls=settings.SMTP_STARTTLS,
    ssl_tls=settings.SMTP_SSL_TLS,
)