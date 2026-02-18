from logging_conf import configurar_logging
import logging
from datetime import datetime
from services.api import DianApiClient
from services.invoice_json import InvoiceJsonBuilder
import sys
import json

class FacturaApp:
    def __init__(self, conn, cfg, cfg_email):
        self.conn = conn
        self.cfg = cfg
        self.cfg_email = cfg_email
        self.api = DianApiClient(cfg)
        self.invoiceBuilder = InvoiceJsonBuilder(self.conn, self.cfg)

    def insert_new(self):
        try:
            with self.conn.cursor() as cursor:
                logging.info("Consultando documentos nuevos...")
                #inicio_mes = datetime.now().replace(day=1).strftime('%Y-%m-%d')
                inicio_mes = datetime.now().replace(day=1).replace(month=9).replace(year=2025).strftime('%Y-%m-%d')
                cursor.execute(
                    f"SELECT DISTINCT DOCUMENTO "
                    f"FROM {self.cfg['compania']}.V_DOCUMENTOS_SOPORTE_DATA_SOFT "
                    f"WHERE FECHA >= ?",
                    (inicio_mes,)
                )
                df_nuevos = [row[0] for row in cursor.fetchall()]

                if not df_nuevos:
                    logging.info("No hay nuevos documentos para insertar en ProcesarFE.")
                    return
                
                logging.info(f"Documentos encontrados: {len(df_nuevos)}")

                placeholders = ",".join(["?"] * len(df_nuevos))
                cursor.execute(
                    f"SELECT DOCUMENTO FROM {self.cfg['compania']}.PROCESAR_DS "
                    f"WHERE DOCUMENTO IN ({placeholders})",
                    df_nuevos
                )
                documentos_existentes = {row[0] for row in cursor.fetchall()}

                documentos_a_insertar = [
                    doc for doc in df_nuevos if doc not in documentos_existentes
                ]

                if not documentos_a_insertar:
                    logging.info("Todos los documentos ya existen en PROCESAR_DS.")
                    return
                
                logging.info(f"Insertando {len(documentos_a_insertar)} documentos nuevos...")

                placeholders_insert = ",".join(["?"] * len(documentos_a_insertar))
                insert_query = (
                    f"INSERT INTO {self.cfg['compania']}.PROCESAR_DS "
                    "(FECHA, PROVEEDOR, DOCUMENTO, ENVIADO, APROBADO, CUNE, TASCODE, DOCUMENT, INTID, TIPODCTO, TIPOFE) "
                    f"SELECT FECHA, NUMERO_DOC_NIT, DOCUMENTO, '', '', '', '', '', '', PAQUETE, 'DS' "
                    f"FROM {self.cfg['compania']}.V_DOCUMENTOS_SOPORTE_DATA_SOFT "
                    f"WHERE DOCUMENTO IN ({placeholders_insert})"
                )

                cursor.execute(insert_query, documentos_a_insertar)
                self.conn.commit()

                logging.info(f"Insertados correctamente {len(documentos_a_insertar)} registros.")

                
        except Exception as exc:
            self.conn.rollback()
            logging.error(f"Error en insert_new: {exc}")
            raise


    def enviar_dian(self):
        with self.conn.cursor() as cursor:
            # Obtiene los empleados que no han sido enviados
            cursor.execute("""SELECT DISTINCT DOCUMENTO, PROVEEDOR 
            FROM """+self.cfg['compania']+""".PROCESAR_DS WHERE APROBADO=0 AND 
            TIPOFE='DS'""")
            documentos = cursor.fetchall()

        if not documentos:
            logging.info("No hay documentos pendientes de envío.")
            return

        # Obtener rango y consecutivo UNA SOLA VEZ antes del loop
        try:
            rango, ultima, type, auto = self.api.obtener_rango()
            intID = int(ultima) + 1
        except Exception as e:
            logging.exception("Error consultando rango DIAN")
            return
        if not rango:
            logging.error("No se encontró rango activo. Proceso detenido.")
            return

        #Envia el documento individual
        documents=[]
        for (doc, proveedor) in documentos:
            #Verifica si el documento ya fue enviado
            if doc in documents:
                continue

            numdoc = doc.replace(" ", "")
            logging.info(f"Procesando documento {numdoc}")

            #Consultamos el encabezado del documento
            with self.conn.cursor() as cursor:
                if self.cfg["agrupar"] == 1:
                    cursor.execute("SELECT * FROM "+self.cfg['compania']+".V_ENC_DOC_SOPORTE "
                    "WHERE documentNumber= ?", [proveedor])
                    df_doc_header = cursor.fetchall()
                    documents = [t[43] for t in df_doc_header]
                else:
                    cursor.execute("SELECT * FROM "+self.cfg['compania']+".V_ENC_DOC_SOPORTE "
                    "WHERE DOCUMENTO = ?", [numdoc])
                    df_doc_header = cursor.fetchone()
                    documents = [df_doc_header[43]]

            Continuar = True
            while Continuar:
                #Genera el JSON
                invoice = self.invoiceBuilder.build_json(
                    df_doc_header,
                    rango,
                    intID,
                    auto,
                    self.cfg
                )

                data = {'invoice': invoice}

                aprobado, cune, tascode, mensaje = self.api.enviarapi(data, numdoc, self.cfg)
                if aprobado == "1":
                    texterror = mensaje.replace("'", "")
                    logging.info(f"Documento enviado exitosamente: {numdoc}")
                    break
                else:
                    texterror = mensaje.replace("'", "")
                    if texterror == 'El intID ya fué usado previamente':
                        intID += 10
                        logging.info(f"IntID usado previamente: {numdoc}")
                    else:
                        texterror = texterror.replace("'", "")
                        Continuar = False

            # Actualiza el estado del documento
            with self.conn.cursor() as cursor:
                if isinstance(documents, str):
                    documents = [documents]

                placeholders = ",".join(["?"] * len(documents))
                query = (
                    f"UPDATE "+self.cfg['compania']+".Procesar_DS SET Enviado='1', "
                    "Aprobado=?, CUNE=?, tascode=?, Document=? "
                    f"WHERE Documento IN ({placeholders})"
                )
                params = (aprobado, cune, tascode, texterror, *documents)
                cursor.execute(query, params)
                intID += 1

        self.conn.commit()
        logging.info("Proceso DIAN finalizado")
