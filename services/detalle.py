import logging

def construir_items(df_detalle, cfg, df_doc_header):
    """
    Construye lista de ítems desde df_detalle (tupla o DataFrame)
    Regresa un list de dict listo para 'invoice['items']'
    """

    def normalizar(texto):
        if texto is None:
            return ""
        return (
            str(texto)
            .replace('Á','A').replace('É','E').replace('Í','I')
            .replace('Ó','O').replace('Ú','U')
            .replace('Ñ','N').replace('ñ','n')
            .replace('&','y').replace('º','')
        )
    
    try:
        items = []
        if cfg['agrupar'] == 1:
            for row in df_detalle:
                codigo = str(row[32])
                descripcion = normalizar(row[27])
                qty = float(row[24])
                precio = float(row[25])
                total = float(row[26])
                iva_valor = float(row[37] or 0)
                percent = str(row[38])
                item = construir_items_agrupados(
                    codigo, descripcion, qty, precio, total, iva_valor, percent, df_doc_header
                )
                items.append(item)
        else:
            row = df_detalle
            codigo = str(row[32])
            descripcion = normalizar(row[27])
            qty = float(row[24])
            precio = float(row[25])
            total = float(row[26])
            iva_valor = float(row[37] or 0)
            percent = str(row[38])
            item = construir_items_agrupados(
                codigo, descripcion, qty, precio, total, iva_valor, percent, df_doc_header
            )
            items.append(item)

        logging.info(f"Detalle construido exitosamente.")
        return items
    except Exception as e:
        logging.error(f"Error al construir el detalle: {e}")
        raise

def construir_items_agrupados(codigo, descripcion, qty, precio, total, iva_valor, percent, df_doc_header):

    producto = {
        "quantity": f"{qty:.2f}",       # <-- "5.00"
        "unitPrice": f"{precio:.2f}",
        "total": f"{total:.2f}",
        "description": descripcion,
        "brand": "LF",
        "model": "Soporte",
        "code": codigo,
        "supplier": {
            "startDate": str(df_doc_header[0]).replace('-', ''),
            "description": "2"
        }
    }

    # IVA directo
    if iva_valor > 0:
        producto["taxes"] = [{
            "ID": "01",
            "taxAmount": f"{iva_valor:.2f}",
            "percent": percent
        }]

    return producto
