#!/usr/bin/env python3
"""Trae los archivos de cada commit con otro nombre. El commit lo hace usted.

Edite el NOMBRE y ejecute desde la raiz de su repositorio:
    python traer_commit.py 1    (revise, haga commit y siga con 2, 3, 4 y 5)
"""
import re
import subprocess
import sys
from pathlib import Path

# ============ SOLO CAMBIE ESTO ============
MODELO = "Persona"    # singular, ej. Producto
PLURAL = "personas"   # plural,   ej. productos
# ==========================================

URL = "https://github.com/VemaFest/backendestudiante.git"
COMMITS = {
    1: ("6aa4de45734cece7d5fc9b07db256e28f0a0d70c", "Crear tabla {p}"),
    2: ("084ea1878f3f27aa80736ae692738d7bafc7c5f5", "Mostrar registros"),
    3: ("5d0375a314c981fb7088e1d4d87d734a2c5a8d2d", "Crear registros"),
    4: ("eb1d30990526abd7ea78086a87fc84c061d8ee12", "Actualizar registros"),
    5: ("9238876459522f4614be35a3282428fded09302e", "Eliminar registros"),
}
CONTROL = "backend/app/Http/Controllers/EstudianteController.php"
RUTAS = "backend/routes/api.php"


def salir(mensaje):
    sys.exit("ERROR: " + mensaje)


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        salir(f"git {' '.join(args)}\n{r.stderr or r.stdout}")
    return r.stdout


def renombrar(texto):
    var = MODELO[0].lower() + MODELO[1:]
    return (texto.replace("Estudiante", MODELO)
                 .replace("estudiantes", PLURAL)
                 .replace("estudiante", var))


def leer(commit, ruta):
    return renombrar(git("show", f"{commit}:{ruta}"))


def escribir(ruta, texto):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto.rstrip() + "\n", encoding="utf-8", newline="\n")


def lineas_nuevas(commit, ruta):
    """Lineas que ese commit agrego a un archivo."""
    diff = git("show", "--format=", commit, "--", ruta)
    cuerpo = diff[diff.index("\n@@"):]
    return renombrar("\n".join(l[1:] for l in cuerpo.splitlines() if l.startswith("+")))


def rutas_de(commit):
    patron = r"^Route::\w+\('/estudiantes[^\n]*\)(?:;|\n[ \t]*->whereNumber\('id'\);)"
    return re.findall(patron, git("show", f"{commit}:{RUTAS}"), re.MULTILINE)


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("1", "2", "3", "4", "5"):
        salir("Indique el paso: python traer_commit.py 1  (hasta 5)")
    paso = int(sys.argv[1])
    if not re.fullmatch(r"[A-Z][A-Za-z0-9]*", MODELO) or MODELO in ("Request", "Controller", "Rule", "Route", "User"):
        salir("MODELO debe empezar con mayuscula, sin espacios ni tildes, y no ser un nombre de Laravel.")
    if not re.fullmatch(r"[a-z][a-z0-9_]*", PLURAL):
        salir("PLURAL debe ir en minusculas, sin espacios ni tildes.")

    raiz = Path(git("rev-parse", "--show-toplevel").strip())
    if git("status", "--porcelain", "--untracked-files=no").strip():
        salir("Hay cambios sin commit. Haga commit antes de seguir.")
    # El proyecto Laravel puede estar en la raiz o en backend/
    if (raiz / "backend" / "artisan").exists():
        base = raiz / "backend"
    elif (raiz / "artisan").exists():
        base = raiz
    else:
        salir("No encuentro un proyecto Laravel (archivo artisan) en la raiz ni en backend/.")

    git("fetch", "-q", URL, "main")
    commit, mensaje = COMMITS[paso]
    modelo = base / "app" / "Models" / f"{MODELO}.php"
    control = base / "app" / "Http" / "Controllers" / f"{MODELO}Controller.php"
    rutas = base / "routes" / "api.php"

    if paso == 1:
        carpeta = base / "database" / "migrations"
        if modelo.exists() or list(carpeta.glob(f"*_create_{PLURAL}_table.php")):
            salir(f"Ya existen archivos de {MODELO}. No se sobrescribe nada.")
        original = "backend/database/migrations/2026_12_02_005628_create_estudiantes_table.php"
        migracion = carpeta / renombrar(Path(original).name)
        escribir(modelo, leer(commit, "backend/app/Models/Estudiante.php"))
        escribir(migracion, leer(commit, original))
        archivos = [modelo, migracion]
    else:
        if not modelo.exists():
            salir("Primero ejecute el paso 1.")
        firmas = {2: "index", 3: "store", 4: "update", 5: "destroy"}
        texto = control.read_text(encoding="utf-8") if control.exists() else ""
        if f"function {firmas[paso]}(" in texto:
            salir(f"El paso {paso} ya se ejecuto.")
        if paso > 2 and f"function {firmas[paso - 1]}(" not in texto:
            salir(f"Primero ejecute el paso {paso - 1}.")

        # Controlador: se agrega el metodo al final, sin tocar sus cambios
        if paso == 2:
            escribir(control, leer(commit, CONTROL))
        else:
            antes = texto[:texto.rstrip().rfind("}")].rstrip()
            escribir(control, antes + "\n\n" + lineas_nuevas(commit, CONTROL).strip("\n") + "\n}")

        # Rutas: se agregan sin borrar las que ya tenia
        anteriores = rutas_de(COMMITS[paso - 1][0]) if paso > 2 else []
        nuevas = [renombrar(r) for r in rutas_de(commit) if r not in anteriores]
        api = rutas.read_text(encoding="utf-8-sig") if rutas.exists() else "<?php\n"
        for linea in ("use Illuminate\\Support\\Facades\\Route;",
                      f"use App\\Http\\Controllers\\{MODELO}Controller;"):
            if linea not in api:
                api = api.replace("<?php", "<?php\n\n" + linea, 1)
        escribir(rutas, api.rstrip() + "\n\n" + "\n".join(nuevas))
        archivos = [control, rutas]

    print("Listo. Cambie sus campos y luego haga commit:")
    print("    git add " + " ".join(f'"{a.as_posix()}"' for a in archivos))
    print(f'    git commit -m "{mensaje.format(p=PLURAL)}"')
    if paso == 5:
        app = base / "bootstrap" / "app.php"
        print("Al terminar ejecute 'php artisan migrate' en la carpeta de Laravel.")
        if app.exists() and "api:" not in app.read_text(encoding="utf-8"):
            print("AVISO: las rutas API no estan activadas. Ejecute 'php artisan install:api'.")


if __name__ == "__main__":
    main()
