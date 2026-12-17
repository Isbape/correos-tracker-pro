import json
import os
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ("centers", "codired_overrides", "products", "routes")
LAYERS = (
    "interzonal_estrella",
    "interzonal_abanico",
    "corredor_transversal",
    "aereo_maritimo",
    "zonal_cta_ctp",
    "comarcal_ur",
    "ultima_milla_rural",
    "internacional",
)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def user_catalogs(base):
    """Copia solo las plantillas que falten para preservar las ediciones locales."""
    target = Path(base) / "data"
    target.mkdir(parents=True, exist_ok=True)
    for name in (*FILES, "connection"):
        destination = target / f"{name}.json"
        if not destination.exists():
            source = "connection.example.json" if name == "connection" else destination.name
            shutil.copyfile(ROOT / "data" / source, destination)
    return target


class Catalog:
    def __init__(self, directory=ROOT / "data"):
        self.directory = Path(directory)
        self.data = {
            k: json.loads((self.directory / f"{k}.json").read_text(encoding="utf-8-sig")) for k in FILES
        }
        self.validate(self.data)

    def validate(self, data):
        centers, aliases, products, routes = (data[k] for k in FILES)
        require(
            all(isinstance(x, dict) for x in (centers, aliases, products)) and isinstance(routes, list),
            "Formato de catálogo incorrecto.",
        )
        prefixes = []
        for k, c in centers.items():
            require(
                k.strip()
                and isinstance(c, dict)
                and all(
                    isinstance(c.get(f), str) and c[f].strip()
                    for f in ("name", "type", "province", "area")
                ),
                f"Revisa los campos del centro {k}.",
            )
            xy = c.get("coords")
            require(
                isinstance(xy, list)
                and len(xy) == 2
                and all(
                    isinstance(x, (int, float)) and abs(x) <= limit for x, limit in zip(xy, [90, 180])
                ),
                f"Coordenadas incorrectas en {k}.",
            )
            ps = c.get("prefixes")
            require(
                isinstance(ps, list) and all(isinstance(p, str) for p in ps),
                f"Prefijos incorrectos en {k}.",
            )
            if c["type"] == "CTA":
                prefixes.extend(ps)
            require(
                isinstance(c.get("notes", ""), str) and isinstance(c.get("rural", False), bool),
                f"Notas o rural incorrectos en {k}.",
            )
            if c.get("postal"):
                require(bool(re.fullmatch("[0-9]{5}", c["postal"])), "CP inválido.")
        postal_codes = [c["postal"] for c in centers.values() if c.get("postal")]
        require(len(postal_codes) == len(set(postal_codes)), "El mismo CP aparece dos veces.")
        provinces = {f"{i:02}" for i in range(1, 53)}
        require(
            sorted(prefixes) == sorted(provinces | {"080"})
            and provinces | {"colon", "oci", "cti"} <= centers.keys(),
            "Conserva las 52 claves provinciales, colon, oci, cti y una cobertura CTA única, incluido 080.",
        )
        for k, a in aliases.items():
            require(
                re.fullmatch("[0-9]{7}", k)
                and isinstance(a, dict)
                and a.get("center") in centers
                and a.get("name")
                and a.get("type"),
                f"Alias o centro incorrecto en {k}.",
            )
        for k, p in products.items():
            require(
                re.fullmatch("[A-Z0-9]{2}", k) and isinstance(p, dict) and p.get("name"),
                f"Producto inválido {k}.",
            )
            h = p.get("hours")
            require(
                h is None
                or (
                    isinstance(h, list)
                    and len(h) == 2
                    and all(isinstance(n, int) for n in h)
                    and 0 < h[0] <= h[1] <= 8760
                ),
                "Usa [mínimo, máximo] en horas o null.",
            )
        for i, r in enumerate(routes):
            require(
                isinstance(r, dict)
                and all(r.get(f) in centers for f in ("from", "to"))
                and r.get("layer") in LAYERS
                and all(isinstance(r.get(k), str) and r[k].strip() for k in ("vehicle", "corridor"))
                and isinstance(r.get("priority_support"), list)
                and isinstance(r.get("cost", 1), (int, float))
                and 0 < r.get("cost", 1) < 10000,
                f"Revisa la ruta {i + 1}, sus extremos y su coste.",
            )

    def save(self, key, value):
        candidate = {**self.data, key: value}
        self.validate(candidate)
        path = self.directory / f"{key}.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf8"
        )
        os.replace(tmp, path)
        self.data = candidate

    @property
    def centers(self):
        return self.data["centers"]

    def hub(self, postal):
        prefix = "080" if re.fullmatch(r"080(?:[0-9]{2}|[xX]{2})", postal) else postal[:2]
        return next(
            (k for k, c in self.centers.items() if c["type"] == "CTA" and prefix in c["prefixes"]), None
        )

    def destination(self, cp):
        if not cp:
            return None
        return next(
            (k for k, v in self.centers.items() if v.get("postal") == cp),
            self.hub(cp) if cp.startswith("080") else (cp[:2] if cp[:2] in self.centers else None),
        )

    def resolve(self, code):
        code = str(code or "")
        if code in self.data["codired_overrides"]:
            return dict(self.data["codired_overrides"][code], level="VERIFICADO")
        p = code[:2]
        if re.fullmatch("[0-9]{2}(?:[0-9]{5}|[xX]{5})", code) and self.hub(p):
            c = self.centers[p]
            return dict(
                center=p,
                name="Red provincial de " + c["province"],
                type=c["type"],
                level="INFERIDO POR PROVINCIA",
                notes="Referencia aproximada · " + c["name"],
            )
        return dict(center=None, name="Sin ubicación", type="", level="DESCONOCIDO", notes="")
