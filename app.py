from flask import Flask, render_template, request, redirect, url_for, flash
from redis import Redis

app = Flask(__name__)
app.secret_key = "tp-redis-mandalorian"

r = Redis(host="localhost", port=6379, db=0, decode_responses=True)

SEGUNDOS_RESERVA = 240       # 4 minutos
SEGUNDOS_ALQUILER = 86400    # 24 horas

CHAPTERS = [
    {"id": 1, "temporada": 1, "capitulo": 1, "titulo": "The Mandalorian"},
    {"id": 2, "temporada": 1, "capitulo": 2, "titulo": "The Child"},
    {"id": 3, "temporada": 1, "capitulo": 3, "titulo": "The Sin"},
    {"id": 4, "temporada": 1, "capitulo": 4, "titulo": "Sanctuary"},
    {"id": 5, "temporada": 1, "capitulo": 5, "titulo": "The Gunslinger"},
    {"id": 6, "temporada": 1, "capitulo": 6, "titulo": "The Prisoner"},
    {"id": 7, "temporada": 1, "capitulo": 7, "titulo": "The Reckoning"},
    {"id": 8, "temporada": 1, "capitulo": 8, "titulo": "Redemption"},

    {"id": 9, "temporada": 2, "capitulo": 1, "titulo": "The Marshal"},
    {"id": 10, "temporada": 2, "capitulo": 2, "titulo": "The Passenger"},
    {"id": 11, "temporada": 2, "capitulo": 3, "titulo": "The Heiress"},
    {"id": 12, "temporada": 2, "capitulo": 4, "titulo": "The Siege"},
    {"id": 13, "temporada": 2, "capitulo": 5, "titulo": "The Jedi"},
    {"id": 14, "temporada": 2, "capitulo": 6, "titulo": "The Tragedy"},
    {"id": 15, "temporada": 2, "capitulo": 7, "titulo": "The Believer"},
    {"id": 16, "temporada": 2, "capitulo": 8, "titulo": "The Rescue"},

    {"id": 17, "temporada": 3, "capitulo": 1, "titulo": "The Apostate"},
    {"id": 18, "temporada": 3, "capitulo": 2, "titulo": "The Mines of Mandalore"},
    {"id": 19, "temporada": 3, "capitulo": 3, "titulo": "The Convert"},
    {"id": 20, "temporada": 3, "capitulo": 4, "titulo": "The Foundling"},
    {"id": 21, "temporada": 3, "capitulo": 5, "titulo": "The Pirate"},
    {"id": 22, "temporada": 3, "capitulo": 6, "titulo": "Guns for Hire"},
    {"id": 23, "temporada": 3, "capitulo": 7, "titulo": "The Spies"},
    {"id": 24, "temporada": 3, "capitulo": 8, "titulo": "The Return"},
]


def seed_data():
    if r.exists("mandalorian:seeded"):
        return

    for ch in CHAPTERS:
        r.rpush("mandalorian:capitulos", ch["id"])
        r.hset(
            f"mandalorian:capitulo:{ch['id']}",
            mapping={
                "temporada": ch["temporada"],
                "capitulo": ch["capitulo"],
                "titulo": ch["titulo"],
            },
        )

    r.set("mandalorian:seeded", "1")


def formatear_tiempo(segundos):
    if segundos is None or segundos < 0:
        return ""
    horas = segundos // 3600
    minutos = (segundos % 3600) // 60
    segs = segundos % 60

    if horas > 0:
        return f"{horas}h {minutos}m {segs}s"
    return f"{minutos}m {segs}s"


def estado_capitulo(capitulo_id):
    reserva_key = f"mandalorian:reserva:{capitulo_id}"
    alquiler_key = f"mandalorian:alquiler:{capitulo_id}"

    if r.exists(alquiler_key):
        ttl = r.ttl(alquiler_key)
        precio = r.hget(alquiler_key, "precio")
        return {
            "estado": "alquilado",
            "ttl": ttl,
            "tiempo_restante": formatear_tiempo(ttl),
            "precio": precio,
        }

    if r.exists(reserva_key):
        ttl = r.ttl(reserva_key)
        return {
            "estado": "reservado",
            "ttl": ttl,
            "tiempo_restante": formatear_tiempo(ttl),
            "precio": None,
        }

    return {
        "estado": "disponible",
        "ttl": None,
        "tiempo_restante": "",
        "precio": None,
    }


def obtener_capitulos():
    ids = r.lrange("mandalorian:capitulos", 0, -1)
    capitulos = []

    for cap_id in ids:
        data = r.hgetall(f"mandalorian:capitulo:{cap_id}")
        estado = estado_capitulo(cap_id)

        capitulos.append({
            "id": int(cap_id),
            "temporada": int(data["temporada"]),
            "capitulo": int(data["capitulo"]),
            "titulo": data["titulo"],
            "estado": estado["estado"],
            "ttl": estado["ttl"],
            "tiempo_restante": estado["tiempo_restante"],
            "precio": estado["precio"],
        })

    return capitulos


@app.route("/")
@app.route("/capitulos")
def listar_capitulos():
    seed_data()
    capitulos = obtener_capitulos()
    return render_template("index.html", capitulos=capitulos)


@app.post("/alquilar/<int:capitulo_id>")
def alquilar_capitulo(capitulo_id):
    seed_data()

    reserva_key = f"mandalorian:reserva:{capitulo_id}"
    alquiler_key = f"mandalorian:alquiler:{capitulo_id}"

    if r.exists(alquiler_key):
        flash(f"El capítulo {capitulo_id} ya está alquilado.", "error")
        return redirect(url_for("listar_capitulos"))

    reservado = r.set(reserva_key, "pendiente_pago", ex=SEGUNDOS_RESERVA, nx=True)

    if reservado:
        flash(f"El capítulo {capitulo_id} quedó reservado por 4 minutos.", "ok")
    else:
        flash(f"El capítulo {capitulo_id} ya está reservado.", "error")

    return redirect(url_for("listar_capitulos"))


@app.post("/confirmar-pago")
def confirmar_pago():
    seed_data()

    capitulo_id = request.form.get("capitulo_id", "").strip()
    precio = request.form.get("precio", "").strip().replace(",", ".")

    if not capitulo_id or not precio:
        flash("Debés completar capítulo y precio.", "error")
        return redirect(url_for("listar_capitulos"))

    try:
        capitulo_id = int(capitulo_id)
        precio_num = float(precio)
        if precio_num <= 0:
            raise ValueError
    except ValueError:
        flash("El número de capítulo o el precio no son válidos.", "error")
        return redirect(url_for("listar_capitulos"))

    reserva_key = f"mandalorian:reserva:{capitulo_id}"
    alquiler_key = f"mandalorian:alquiler:{capitulo_id}"

    if not r.exists(reserva_key):
        flash(
            f"No hay una reserva activa para el capítulo {capitulo_id}. Puede haber expirado.",
            "error",
        )
        return redirect(url_for("listar_capitulos"))

    if r.exists(alquiler_key):
        flash(f"El capítulo {capitulo_id} ya estaba alquilado.", "error")
        return redirect(url_for("listar_capitulos"))

    pipe = r.pipeline()
    pipe.delete(reserva_key)
    pipe.hset(alquiler_key, mapping={"precio": f"{precio_num:.2f}"})
    pipe.expire(alquiler_key, SEGUNDOS_ALQUILER)
    pipe.execute()

    flash(
        f"Pago confirmado para el capítulo {capitulo_id}. Queda alquilado por 24 horas.",
        "ok",
    )
    return redirect(url_for("listar_capitulos"))


if __name__ == "__main__":
    seed_data()
    app.run(debug=True)