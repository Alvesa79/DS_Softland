from logging_conf import configurar_logging
from db import connect_to_aws, connect_to_erp
from app import FacturaApp

def main():
    configurar_logging()
    cfg_email, cfg = connect_to_aws()
    conn = connect_to_erp(cfg)
    cursor = conn.cursor()

    # Crea la app (Lógica)
    app = FacturaApp(conn, cfg, cfg_email)
    app.insert_new()
    app.enviar_dian()

if __name__ == "__main__":
    main()