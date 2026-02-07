import requests
import logging
import os
import json
from requests.auth import HTTPBasicAuth
import sys

class DianApiClient:

    def __init__(self, cfg):
        self.urlrangos = cfg.get("urlrangos")
        self.urlapi = cfg.get("urlApi")
        self.user = cfg.get("user")
        self.password = cfg.get("password")
        self.path = cfg.get("path")

    def obtener_rango(self, prefijo):
        url = self.urlrangos
        payload = {
            "getRanges": {
                "mode": "active",
                "type": "CO.documentoSoporte"
            }
        }

        response = requests.post(
            url,
            json=payload,
            auth=(self.user, self.password),
            timeout=20
        )

        response.raise_for_status()
        data = response.json()
       
        # Accedemos a los rangos y buscamos el que coincide con el prefijo
        ranges = data['generalResult'].get('ranges', [])

        rango, last, type, auto = '', 0, '', ''
        for range_info in ranges:
            if range_info.get('prefix') == prefijo:
                rango = range_info.get('rangeKey')
                last = range_info.get('last', 0)
                type= range_info.get('type', 0)
                auto= range_info.get('auto', 0)
                break  # Terminamos el ciclo si encontramos la coincidencia
        if not rango:
            logging.error("No existen rangos activos")

        return rango, last, type, auto


    def enviarapi(self, data, numdoc, cfg):
        """
        Envía la factura individual al API y procesa la respuesta.
        Retorna: (Aprobado, CUNE, tascode, mensaje)
        """

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }

        urlApi = cfg["urlApi"]

        try:
            response = requests.post(
                urlApi,
                json=data,
                headers=headers,
                auth=HTTPBasicAuth(
                    cfg["user"],
                    cfg["password"]
                ),
                timeout=30
            )
        except requests.RequestException as e:
            logging.error(f"Error de conexión: {str(e)}")   
            return "0", "", 0, f"Error de conexión: {str(e)}"

        # Intentar parsear respuesta JSON
        try:
            response_json = response.json()
        except ValueError:
            logging.error("Respuesta no válida del API (no es JSON)")
            return "0", "", "", "Respuesta no válida del API (no es JSON)"

        # Si HTTP no es exitoso
        if response.status_code not in (200, 201):
            self._guardar_rechazo(cfg, numdoc, data, response_json)
            logging.error("Error HTTP: {}".format(response.status_code))
            return "0", "", "", response_json.get("message", "Error HTTP")

        # Procesar estructura esperada
        try:
            resultado = response_json["invoiceResult"]
            status = resultado["status"]
            codigo_estado = status["code"]
            mensaje = status["text"]
            
        except KeyError:
            self._guardar_rechazo(cfg, numdoc, data, response_json)
            logging.error("Error al enviar el documento al API: {}".format(numdoc))
            return "0", "", "", "Estructura inesperada en la respuesta del API"

        if codigo_estado == 200:
            documento = resultado.get("documento", {})
            tascode = documento.get("tascode", 0)
            CUNE = documento.get("CUNE", "")
            return "1", CUNE, tascode, mensaje
        else:
            self._guardar_rechazo(cfg, numdoc, data, response_json)
            logging.error("Error al enviar el documento al API: {} - {}".format(numdoc, mensaje))
            return "0", "", "", mensaje


    def _guardar_rechazo(self, cfg, numdoc, data, response_json):
        try:
            ruta_rechazo = os.path.join(cfg["path"], "Rechazo")
            ruta_json = os.path.join(cfg["path"], "Json")

            os.makedirs(ruta_rechazo, exist_ok=True)
            os.makedirs(ruta_json, exist_ok=True)

            with open(f"{ruta_rechazo}/DS_{numdoc}.json", "w", encoding="utf-8") as f:
                json.dump(response_json, f, indent=4, ensure_ascii=False)

            with open(f"{ruta_json}/DS_{numdoc}.json", "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
            logging.info("Archivos de Error guardados exitosamente: {}".format(numdoc))
        except Exception as e:
            logging.error(f"Error guardando archivos de rechazo: {e}")
