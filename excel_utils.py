
import pandas as pd
import os
import logging

class ExcelUtils:
    def __init__(self, cfg):
        self.path = cfg.get("path")

    def leer_cargador(self):
        try:
            ruta = os.path.join(self.path, "Cargador_DS.xlsx")
            terceros = pd.read_excel(ruta, sheet_name="Terceros", engine="openpyxl")
            documentos = pd.read_excel(ruta, sheet_name="Documentos", engine="openpyxl")
            logging.info("Cargador Excel leído correctamente")
            return terceros.to_dict(orient="records"), documentos.to_dict(orient="records")
        except Exception as e:
            logging.error(f"Error al leer Cargador_DS.xlsx: {e}")
            return [], []
