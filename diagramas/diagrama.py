import glob
import os

from graphviz import Source

# Carpeta donde está este script (diagramas/)
base_dir = os.path.dirname(os.path.abspath(__file__))

# -----------------------------
# 1️⃣ Generar SVGs a partir de los .gv existentes
# -----------------------------
gv_files = glob.glob(os.path.join(base_dir, "*.gv"))
expected_outputs = {os.path.splitext(gv_path)[0] for gv_path in gv_files}

# Borrar SOLO las imágenes (.png/.svg) que correspondan a un .gv existente.
for image_path in glob.glob(os.path.join(base_dir, "*.png")) + glob.glob(
    os.path.join(base_dir, "*.svg")
):
    stem = os.path.splitext(image_path)[0]
    if stem in expected_outputs:
        os.remove(image_path)

for gv_path in gv_files:
    s = Source.from_file(gv_path)
    output_path = os.path.splitext(gv_path)[0]
    s.render(filename=output_path, format="svg", view=False, cleanup=True)
