import os, random, string
from flask import Flask, render_template, request, redirect
import requests

app = Flask(__name__)

TURSO_URL = "libsql://donatrack-paulinavalente74-bot.aws-sa-east-1.turso.io"
TURSO_TOKEN = "eyJhbGciOiJFZERTQSIsInR5cCI6IkpXVCJ9.eyJhIjoicnciLCJpYXQiOjE3OTg2NTQyNjgsImlkIjoiMDFhMmM4MjMtN2UwMS03NDU4LTlmMDUtZDE5ZGQ3YTI0ZGZkIiwia2lkIjoiSExSLWR5YS1fMGU4eEZiejE1Zzd6cHA4V3FhYWkwb1VzWVpvd25EeUFmZyIsInJpZCI6ImJmODIzNjMyLTFhNjMtNGRmMy1hMzBkLTY1ZTc0NDMyOThlOSJ9.dNfUZOSz4why2No8rzKpEnbM02otkZ5iyq_wvblx5XXYLInSz3dlFGhtAe9RQQ7jzDPdj4qlRzmOCy-Z8vYKDg"

HTTP_URL = TURSO_URL.replace("libsql://", "https://") + "/v2/pipeline"

def arg(v):
    if v is None: return {"type": "null"}
    if isinstance(v, int): return {"type": "integer", "value": str(v)}
    if isinstance(v, float): return {"type": "float", "value": v}
    return {"type": "text", "value": str(v)}

def ejecutar(sql, args=[]):
    data = {"requests": [{"type": "execute", "stmt": {"sql": sql, "args": [arg(a) for a in args]}}, {"type": "close"}]}
    r = requests.post(HTTP_URL, json=data, headers={"Authorization": f"Bearer {TURSO_TOKEN}"})
    r.raise_for_status()
    result = r.json()["results"][0]
    if result["type"] == "error": raise Exception(result["error"]["message"])
    return result["response"]["result"]

def consultar(sql, args=[]):
    res = ejecutar(sql, args)
    cols = [c["name"] for c in res["cols"]]
    filas = []
    for row in res["rows"]:
        fila = {}
        for i, col in enumerate(cols): fila[col] = row[i].get("value")
        filas.append(fila)
    return filas

def crear_tablas():
    ejecutar("CREATE TABLE IF NOT EXISTS campanas (id INTEGER PRIMARY KEY AUTOINCREMENT, codigo TEXT, organizador TEXT, organizacion TEXT, nombre TEXT, descripcion TEXT, beneficiarios TEXT, meta REAL, fecha_inicio TEXT, fecha_fin TEXT)")
    ejecutar("CREATE TABLE IF NOT EXISTS donaciones (id INTEGER PRIMARY KEY AUTOINCREMENT, codigo_campana TEXT, donante TEXT, tipo TEXT, descripcion TEXT, cantidad REAL, fecha TEXT, estado TEXT)")

@app.route("/")
def index():
    crear_tablas()
    campanas = consultar("SELECT * FROM campanas ORDER BY id DESC")
    donaciones = consultar("SELECT * FROM donaciones ORDER BY id DESC")
    for c in campanas:
        total = sum(float(d["cantidad"]) for d in donaciones if d["codigo_campana"]==c["codigo"] and d["tipo"]=="dinero")
        c["total"] = total
        c["especie"] = len([d for d in donaciones if d["codigo_campana"]==c["codigo"] and d["tipo"]=="especie"])
        c["porcentaje"] = round((total/float(c["meta"])*100),2) if float(c["meta"])>0 else 0
        c["faltante"] = max(float(c["meta"])-total, 0)
    return render_template("index.html", campanas=campanas, donaciones=donaciones)

@app.route("/campana", methods=["POST"])
def campana():
    crear_tablas()
    codigo = "DT-" + "".join(random.choices(string.digits, k=4))
    ejecutar("INSERT INTO campanas (codigo,organizador,organizacion,nombre,descripcion,beneficiarios,meta,fecha_inicio,fecha_fin) VALUES (?,?,?,?,?,?,?,?,?)",
        [codigo, request.form.get("organizador"), request.form["organizacion"], request.form["nombre"], request.form["descripcion"], request.form["beneficiarios"], float(request.form["meta"]), request.form["fecha_inicio"], request.form["fecha_fin"]])
    return redirect(f"/?rol=organizador&codigo={codigo}")

@app.route("/donar", methods=["POST"])
def donar():
    crear_tablas()
    codigo = request.form["codigo_campana"].strip()
    if not consultar("SELECT * FROM campanas WHERE codigo=?", [codigo]):
        return "La campaña no existe. <a href='/'>Volver</a>"
    ejecutar("INSERT INTO donaciones (codigo_campana,donante,tipo,descripcion,cantidad,fecha,estado) VALUES (?,?,?,?,?,?,?)",
        [codigo, request.form.get("donante") or "Anónimo", request.form["tipo"], request.form["descripcion"], float(request.form["cantidad"]), request.form["fecha"], "recibido"])
    return redirect("/?rol=donante&mensaje=Donacion registrada correctamente")

@app.route("/estado/<int:id>", methods=["POST"])
def estado(id):
    ejecutar("UPDATE donaciones SET estado=? WHERE id=?", [request.form["estado"], id])
    return redirect("/?rol=organizador")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
