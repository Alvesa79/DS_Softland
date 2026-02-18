import logging
import numero_letras
import sys

def construir_encabezado(df_doc_header, rango, intID, auto, cfg):
    """
    Construye el encabezado JSON para factura o nota crédito.
    df_doc_header: fila iterable (Pandas Series o tuple)
    tipo: 'invoice' → factura; cualquier otro → NC/ND
    auto: bool. Si True no incluye nodo 'additional'
    """
    if df_doc_header is None:
        raise ValueError("df_doc_header no puede ser None")
  
    
    # Definimos la nota 2
    note_2 = ""      

    # Caculamos los campos que se agrupan
    if cfg['agrupar'] == 1:
        total_amount = 0
        tax_amount = 0
        pay_amount = 0
        documents = []

        for r in df_doc_header:
            total_amount += float(r[19])
            tax_amount += float(r[22])
            pay_amount += float(r[23])
            documents.append(r[43])
        if df_doc_header[0][45] > 1:
            note_2 = "Documentos en USD agrupados {0}".format(documents)
        else:
            note_2= "Documentos agrupados {0}".format(documents)
        
        #Se toma el primer registro para los campos del encabezado
        df_doc_header = df_doc_header[0]

    else:
        total_amount = df_doc_header[19]
        tax_amount = df_doc_header[22]
        pay_amount = df_doc_header[23]


    # Normalización común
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
    
    # Construimos el monto en letras
    monto = numero_letras.numero_to_letras(pay_amount)

    try:
        encabezado = {
            "rangeKey": rango,
            "intID": str(intID),
            "issueDate": str(df_doc_header[0]).replace('-',''),
            "issueTime": "100521",
            "note1": monto,
            "note2": note_2,
            "amounts": {
                "totalAmount": "{:.2f}".format(total_amount),
                "discountAmount": "0.00",
                "taxAmount": "{:.2f}".format(tax_amount),
                "payAmount": "{:.2f}".format(pay_amount),
                "flexAmount": "true"
            }
        }

        encabezado.update({
            "dueDate": str(df_doc_header[2]).replace('-',''),
            "paymentType": str(df_doc_header[3]),
            "paymentCode": str(df_doc_header[4]),
            "supplier": {
                "additionalAccountID": '1',
                "name": normalizar(df_doc_header[8]),
                "city": normalizar(df_doc_header[11]),
                "countrySubentity": str(df_doc_header[13]),
                "addressLine": normalizar(df_doc_header[14]),
                "documentNumber": str(df_doc_header[15]),
                "documentType": str(df_doc_header[16]),
                "telephone": str(df_doc_header[17]),
                "email": str(df_doc_header[18]),
                "countryCode": str(df_doc_header[10]),
                "countryName": str(df_doc_header[9])
            }
        })

        if df_doc_header[45] > 1:
            encabezado["exchangeRate"] = {
                "currencyCode":"COP",
                "currencyRate":"1.00",
                "currencyDate":str(df_doc_header[0].replace('-',''))
            }
        
        # Solo incluir nodo additional si auto es False
        if not auto:
            encabezado["additional"] = {
                "documento_gn": {
                    "prefijo": str(df_doc_header[48]),
                    "documento": str(df_doc_header[43])
                }
            }
        logging.info(f"Encabezado construido exitosamente: {str(df_doc_header[43])}")
        return encabezado

    except Exception as e:
        logging.error(f"Error al construir el encabezado: {e}")

        raise


