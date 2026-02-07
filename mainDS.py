from logging_conf import configurar_logging
from db import connect_to_aws
from app import FacturaApp

def main():
    configurar_logging()
    con, cfg = connect_to_aws()
    # Crea la app (Lógica)
    app = FacturaApp(con, cfg)
    terceros, documentos = app.leer_excel()
    app.insert_terceros(con, terceros)
    app.insert_documentos(con, documentos, cfg)
    app.enviar_dian(con, cfg)

if __name__ == "__main__":
    main()