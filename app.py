from logging_conf import configurar_logging
import logging
from datetime import datetime
from services.api import DianApiClient
from services.invoice_json import InvoiceJsonBuilder
from excel_utils import ExcelUtils
import sys
import json
import pandas as pd

class FacturaApp:
    def __init__(self, con, cfg):
        self.con = con
        self.cfg = cfg

        self.excel_utils = ExcelUtils(cfg)
        self.api = DianApiClient(cfg)
        self.invoiceBuilder = InvoiceJsonBuilder(self.con, self.cfg)

    def leer_excel(self):
        terceros, documentos = self.excel_utils.leer_cargador()
        
        return terceros, documentos

    def insert_terceros(self, con, terceros):
        try:
            logging.info("Validando terceros...")

            if not terceros:
                logging.info("No hay terceros cargados del Excel.")
                return

            logging.info(f"Total terceros recibidos: {len(terceros)}")

            # 1. Definir columnas obligatorias y verificar consistencia de llaves
            # Asumimos que las llaves vienen del Excel tal cual
            OBLIGATORIOS = ["NIT", "Razon_Social", "Cod_Ciudad", "Direccion", "Telefono", "email", "Receptor", "Pais", "Respons"]

            # 2. Filtrar terceros válidos (que tengan datos obligatorios)
            def datos_completos(t):
                # Se usa t.get(col) para evitar KeyError si la columna no existe
                valido = all(
                    t.get(col) is not None
                    and not pd.isna(t.get(col))
                    and str(t.get(col)).strip() != ""
                    for col in OBLIGATORIOS
                )
                return valido

            terceros_validos = [t for t in terceros if datos_completos(t)]
            terceros_incompletos = [t for t in terceros if not datos_completos(t)]

            if terceros_incompletos:
                logging.warning(f"Terceros con datos faltantes ignorados: {len(terceros_incompletos)} {terceros_incompletos}")
                for t in terceros_incompletos:
                    logging.debug(f"Incompleto: {t}") # Use debug to avoid spamming info

            if not terceros_validos:
                logging.warning("No hay terceros válidos para procesar.")
                return

            # 3. Extraer NITs de los válidos para verificar existencia
            # Usamos list(set(...)) para evitar nits duplicados en la consulta
            nits_validos = list({str(t.get("NIT")) for t in terceros_validos})
            
            # Placeholder para MySQL suele ser %s
            placeholders = ",".join(["%s"] * len(nits_validos))

            with con.cursor() as cursor:
                # 4. Consultar existencia
                query_existencia = f"SELECT NIT FROM Terceros WHERE NIT IN ({placeholders})"
                cursor.execute(query_existencia, nits_validos)
                
                # Crear set de NITs existentes (asegurando tipo string para comparar)
                existentes = {str(row[0]) for row in cursor.fetchall()}

            logging.info(f"Terceros ya existentes en BD: {len(existentes)}")

            # 5. Filtrar los que NO están en existentes
            # Nota: iteramos sobre terceros_validos, no sobre nits, para tener el objeto completo
            terceros_a_insertar = [t for t in terceros_validos if str(t.get("NIT")) not in existentes]
            
            # Verificar duplicados 'locales' en el excel (si el mismo NIT viene 2 veces en el excel y es nuevo)
            # Para evitar intentar insertar el mismo NIT dos veces en la misma transacción
            terceros_unicos_a_insertar = {}

            ciudades_validas, paises_validos = self.cargar_datos_validos(con)
            for t in terceros_a_insertar:
                #validar ciudad y pais
                val = t.get("Cod_Ciudad")
                if val:
                    t["Cod_Ciudad"] = str(val).replace(".0", "").strip()
                ciudad = str(t.get("Cod_Ciudad", "")).strip().lower()
                pais = str(t.get("Pais", "")).strip().lower()
                
                if ciudad not in ciudades_validas or pais not in paises_validos:
                    logging.warning(f"Tercero inválido por ciudad o pais: {t}")
                    continue
                
                terceros_unicos_a_insertar[str(t.get("NIT"))] = t
            
            lista_final_insertar = list(terceros_unicos_a_insertar.values())

            if not lista_final_insertar:
                logging.info("No hay terceros nuevos para insertar (todos ya existen o inválidos).")
                return

            logging.info(f"Terceros nuevos reales a insertar: {len(lista_final_insertar)}")

            # 6. Insertar
            insert_sql = """
                INSERT INTO Terceros 
                (Nit, RazonSocial, Codciudad, Direccion, Telefono, Email, Receptor, Pais, responsabilidad)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """

            with con.cursor() as cursor:
                # Usamos executemany para mayor eficiencia
                datos_para_insertar = [
                    (
                        t.get("NIT"),
                        t.get("Razon_Social"),
                        t.get("Cod_Ciudad"),
                        t.get("Direccion"),
                        t.get("Telefono"),
                        t.get("Email"), # User code had 'email', but OBLIGATORIOS had 'Email'. Using 'Email' based on OBLIGATORIOS.
                        t.get("Receptor"),
                        t.get("Pais"),
                        t.get("Respons")
                    )
                    for t in lista_final_insertar
                ]
                cursor.executemany(insert_sql, datos_para_insertar)

            con.commit()
            logging.info(f"{len(lista_final_insertar)} terceros insertados correctamente.")

        except Exception as e:
            logging.error(f"Error insertando terceros: {e}")
            con.rollback()
            # Enviar error puede ser útil pero asegúrate de que no haga crash loop
            # enviar_error("Error DB Insert", str(e))
            raise


    def insert_documentos(self, con, documentos, cfg):
        try:
            logging.info("Validando documentos...")

            if not documentos:
                logging.info("No hay documentos cargados del Excel.")
                return

            logging.info(f"Total documentos recibidos: {len(documentos)}")

            # 1. Definir columnas obligatorias y verificar consistencia de llaves
            # Asumimos que las llaves vienen del Excel tal cual
            OBLIGATORIOS = ["Fecha_Doc", "Fecha_Vence", "Numero_Doc", "NIT", "Concepto", "Cantidad", "Vr_total", "Por_IVA", "TRM", "Prefijo"]

            # 2. Filtrar documentos válidos (que tengan datos obligatorios)
            def datos_completos_doc(t):
                # Se usa t.get(col) para evitar KeyError si la columna no existe
                valido = all(
                    t.get(col) is not None
                    and not pd.isna(t.get(col))
                    and str(t.get(col)).strip() != ""
                    for col in OBLIGATORIOS
                )
                return valido

            documentos_validos = [t for t in documentos if datos_completos_doc(t)]
            documentos_incompletos = [t for t in documentos if not datos_completos_doc(t)]

            if documentos_incompletos:
                logging.warning(f"Documentos con datos faltantes ignorados: {len(documentos_incompletos)}")
                for t in documentos_incompletos:
                    logging.debug(f"Incompleto: {t}") # Use debug to avoid spamming info

            if not documentos_validos:
                logging.warning("No hay documentos válidos para procesar.")
                return

            # 3. Extraer NITs de los válidos para verificar existencia
            # Usamos list(set(...)) para evitar nits duplicados en la consulta
            docs_validos = list({(str(t.get("Numero_Doc")), str(t.get("NIT"))) for t in documentos_validos})

            # Placeholder para MySQL suele ser %s
            placeholders = ",".join(["(%s, %s)"] * len(docs_validos))

            with con.cursor() as cursor:
                # 4. Consultar existencia
                query_existencia = f"SELECT Numero_Doc, Nit FROM Documentos WHERE (Numero_Doc, Nit) IN ({placeholders})"
                # Flatten the list of tuples to match the placeholders in the query
                flat_params = [item for pair in docs_validos for item in pair]
                cursor.execute(query_existencia, flat_params)
                
                # Crear set de NITs existentes (asegurando tipo string para comparar)
                existentes = {str(row[0]) for row in cursor.fetchall()}

            logging.info(f"Documentos ya existentes en BD: {len(existentes)}")

            # 5. Filtrar los que NO están en existentes
            # Nota: iteramos sobre terceros_validos, no sobre nits, para tener el objeto completo
            docs_a_insertar = [t for t in documentos_validos if str(t.get("Numero_Doc")) not in existentes]
            
            # Verificar duplicados 'locales' en el excel (si el mismo NIT viene 2 veces en el excel y es nuevo)
            # Para evitar intentar insertar el mismo NIT dos veces en la misma transacción
            docs_unicos_a_insertar = {}

            nits_validos = self.cargar_datos_terceros(con)

            for t in docs_a_insertar:
                nit = str(t.get("NIT")).strip().upper()

                # 1. Validar existencia del NIT
                if nit not in nits_validos:
                    logging.warning(f"Documento inválido por NIT: {t}")
                    continue

                # 2. Validar TRM según país
                pais = str(nits_validos[nit]).strip().upper()
                trm_raw = float(t.get("TRM") or 1)

                # Si NO es local y la TRM es distinta de 1
                if pais != "CO" and trm_raw == 1.0:
                    logging.warning(f"NIT {nit} es del país {pais}, TRM inválida {trm_raw}: {t}")
                    continue

                # 3. Solo ingresar docs válidos
                docs_unicos_a_insertar[str(t.get("Numero_Doc"))] = t

            
            lista_final_insertar = list(docs_unicos_a_insertar.values())

            if not lista_final_insertar:
                logging.info("No hay documentos nuevos para insertar (todos ya existen o inválidos).")
                return

            logging.info(f"Documentos nuevos reales a insertar: {len(lista_final_insertar)}")

            # 6. Insertar
            insert_sql = """
                INSERT INTO Documentos 
                (Fecha, Fecha_vence, Numero_doc, Nit, Concepto, Cantidad,
                    Vr_unitario, PorIVA, IVA, Vr_Total, Enviado, Aprobado, Prefix, Receptor, TRM)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """

            with con.cursor() as cursor:
                datos_para_insertar = []
                for t in lista_final_insertar:
                    # Normalizar valores numéricos
                    trm = float(t.get("TRM") or 1)
                    por_iva = float(t.get("Por_IVA") or 0)
                    vr_total_raw = float(t.get("Vr_total") or 0)

                    # 1. Aplicar TRM
                    if t.get("TRM") != 1:
                        vr_total = vr_total_raw * float(t.get("TRM"))
                    else:
                        vr_total = vr_total_raw

                    # 2. Calcular Vr_unitario según IVA
                    if por_iva != 0:
                        vr_unitario = (vr_total / (1 + por_iva/100)) / float(t.get("Cantidad")) 
                        iva = vr_total - vr_unitario
                    else:
                        vr_unitario = vr_total / float(t.get("Cantidad"))
                        iva = 0
                    
                    # 3. Agregar al listado con valores ya calculados
                    datos_para_insertar.append(
                        (
                            t.get("Fecha_Doc"),
                            t.get("Fecha_Vence"),
                            t.get("Numero_Doc"),
                            t.get("NIT"),
                            t.get("Concepto"),
                            t.get("Cantidad"),
                            vr_unitario,
                            por_iva,
                            iva,
                            vr_total,
                            "0",            # Enviado
                            "0",            # Aprobado
                            t.get("Prefijo"),
                            cfg["NIT"],
                            trm
                        )
                    )

                cursor.executemany(insert_sql, datos_para_insertar)
                con.commit()

            logging.info(f"{len(lista_final_insertar)} documentos insertados correctamente.")

        except Exception as e:
            logging.error(f"Error insertando documentos: {e}")
            con.rollback()
            raise

    def enviar_dian(self, con, cfg):
        with con.cursor() as cursor:
            # Obtiene los empleados que no han sido enviados
            cursor.execute(f"SELECT DISTINCT  Numero_doc, Prefix, Nit FROM Documentos WHERE "
            "APROBADO='0' AND Receptor =  %s", [cfg["NIT"]])
            documentos = cursor.fetchall()            

        #Envia el documento individual
        documents=[]
        for (doc) in documentos:
            #Verifica si el documento ya fue enviado
            if doc[0] in documents:
                continue

            numdoc= doc[0].replace(" ","")
            prefijo= doc[1]
            proveedor= doc[2]
            logging.info(f"Procesando documento {numdoc}")

            #Obtener rango y consecutivo
            try:
                rango, ultima, type, auto = self.api.obtener_rango(prefijo)
                intID = int(ultima) + 1
            except Exception as e:
                logging.exception("Error consultando rango DIAN")
                enviar_error("Error consultando rango DIAN", str(e))
                return
            if rango == '':
                pass

            #Consultamos el encabezado del documento
            with con.cursor() as cursor:
                if cfg["agrupar"] == 1:
                    cursor.execute("SELECT * FROM V_ENC_DOC_SOPORTE_NEW "
                    "WHERE documentNumber= %s", [proveedor])
                    df_doc_header = cursor.fetchall()
                    documents = [t[43] for t in df_doc_header]
                else:
                    cursor.execute("SELECT * FROM V_ENC_DOC_SOPORTE_NEW "
                    "WHERE DOCUMENTO = %s", [numdoc])
                    df_doc_header = cursor.fetchone()
                    documents = [df_doc_header[43]]

            Continuar = True
            while Continuar == True:
                #Genera el JSON
                invoice = self.invoiceBuilder.build_json(
                    df_doc_header,
                    rango,
                    intID,
                    auto,
                    cfg
                )

                data = {}
                data['invoice']=invoice
               
                aprobado, cune, tascode, mensaje = self.api.enviarapi(data, numdoc, self.cfg)
                if aprobado == "1":
                    texterror = mensaje.replace("'","")
                    logging.info(f"Documento enviado exitosamente: {numdoc}")
                    break
                else:
                    texterror=mensaje.replace("'","")
                    if texterror == 'El intID ya fué usado previamente':
                        intID = intID + 10
                        logging.info(f"IntID usado previamente: {numdoc}")
                    else: 
                        texterror = texterror.replace("'","")
                        Continuar = False

            # Actualiza el estado del documento
            with con.cursor() as cursor:
                # documents may be string or list
                if isinstance(documents, str):
                    documents = [documents]

                placeholders = ",".join(["%s"] * len(documents))
                query = (
                    f"UPDATE Documentos SET Enviado='1', "
                    "Aprobado=%s, CUDS=%s, tascode=%s, Document=%s "
                    f"WHERE Numero_doc IN ({placeholders})"
                )

                params = (aprobado, cune, tascode, texterror, *documents)
                cursor.execute(query, params)
                con.commit()


        logging.info("Proceso DIAN finalizado")

    def cargar_datos_validos(self, con):
        with con.cursor() as cursor:
            cursor.execute("SELECT Codciudad FROM Ciudad;")
            ciudades = {row[0].strip().lower() for row in cursor.fetchall()}
            
            cursor.execute("SELECT ISO FROM Paises;")
            paises = {row[0].strip().lower() for row in cursor.fetchall()}
          
        return ciudades, paises


    def cargar_datos_terceros(self, con):
        with con.cursor() as cursor:
            cursor.execute("SELECT Nit, Pais FROM Terceros;")
            registros = cursor.fetchall()

        # Diccionario limpio: NIT NORMALIZADO y PAIS NORMALIZADO
        return {
            str(row[0]).strip().upper(): str(row[1]).strip().upper()
            for row in registros
            if row[0]
        }
