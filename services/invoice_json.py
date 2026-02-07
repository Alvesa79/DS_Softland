from .encabezado import construir_encabezado
import logging
import json
import sys
from .detalle import construir_items

class InvoiceJsonBuilder:

    def __init__(self, conn, cfg):
        self.conn = conn
        self.cfg = cfg

    def build_json(self, df_doc_header, rango, intID, type, auto):

        #Se crea el encabezado del json
        json_data = construir_encabezado(
            df_doc_header,
            rango,
            intID,
            auto,
            self.cfg
        )

        #Consultamos los items de la factura
        items = construir_items(df_doc_header,self.cfg, df_doc_header[0])

        json_data['items'] = items

        return json_data