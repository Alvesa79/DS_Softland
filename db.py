
import pyodbc
import MySQLdb
import json
import logging
import sys


def connect_to_aws():
    #Lee el archivo configDS.json
    with open("C:/ConfigFE/configDS.json", "r") as f:
        cfg = json.load(f)

    try:
        #Conecta a la base de datos MySQL
        con = MySQLdb.connect(
            host="pronosneco.cog7zhynxhqk.us-east-1.rds.amazonaws.com",
            user="admin",
            passwd="Sanchez8779",
            db="Databoard"
        )
        cur = con.cursor()
        logging.info("Conectado a la base de datos MySQL")
    except Exception as e:
        logging.error(f"Error al conectar a la base de datos: {e}")
        sys.exit(1)
    
    #Consulta la base de datos de clientes
    cur.execute("SELECT * FROM Databoard.Clientes WHERE nit=%s", [cfg["NIT"]])
    data = cur.fetchone()

    #Consulta la base de datos de URL
    mode = data[3]
    cur.execute("SELECT * FROM Databoard.URL WHERE modo=%s", [mode])
    data_api = cur.fetchone()

    if data[2] == 1:
        logging.info(data[1] + " se encuentra Activo")
    else:
        logging.info(data[1] + " se encuentra Inactivo")
        sys.exit(1)
    
    urlrangos = ""
    urlApi = ""
    if data_api:
        urlrangos = data_api[1]
        urlApi = data_api[2]

    return con, {
        "path": data[4],
        "user": data[10],
        "password": data[11],
        "urlApi": urlApi,
        "urlrangos": urlrangos,
        'Razon_Social': data[1],
        'compania' : data[9],
        'NIT': data[0], 
        'agrupar' : data[24]
    }
