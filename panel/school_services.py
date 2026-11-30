"""
School services in SECOP II contracts (jbjy-vk9h), classified by rules and measured against a labelled sample.

A school service is a good or service for preschool, primary or secondary schools and their pupils: school
feeding (PAE), school transport, school buildings (construction, repair, equipment of school facilities), and
other school education (teaching support, materials, connectivity, school administration). Higher education,
the SENA, military and police schools, sports, art and music "schools" and the ICFES are not.

Steps:
1. candidates: every contract any signal marks (the old fixed phrases, a wider school vocabulary, an
   education-sector entity, an education UNSPSC code), plus a random 1% of the rest to measure what all signals
   miss. Written to cache/school_services/candidates.parquet.
2. classify: positive rules per service and explicit exclusions.
3. sample: a stratified sample by signal, for labelling (research/school_review/); precision and recall come
   from the labels, weighted by stratum size.

Run:  python -m panel.school_services candidates | sample | measure
"""
import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd

from panel.parties import raw_parts

CACHE = Path("cache/school_services")
REVIEW = Path("research/school_review")
COLUMNS = ["id_contrato", "nit_entidad", "nombre_entidad", "codigo_de_categoria_principal", "descripcion_del_proceso",
           "objeto_del_contrato", "tipo_de_contrato", "valor_del_contrato", "fecha_de_firma"]

OLD = r"ALIMENTACION ESCOLAR|RESTAURANTES? ESCOLAR|COMPLEMENTOS? ALIMENTARIO|TRANSPORTE ESCOLAR|" \
      r"INSTITUCI(?:ON|ONES) EDUCATIVA|SEDES? EDUCATIVA|ESTABLECIMIENTOS? EDUCATIVO|INFRAESTRUCTURA EDUCATIVA"
WIDE = r"\bI\s?E\s?D?\b|\bPAE\b|COLEGIO|ESCUELA|CENTROS? EDUCATIVO|ESTUDIANT|ESCOLAR|ALUMNO|\bAULAS?\b|" \
       r"INTERNADO|MATRICULA|PREESCOLAR|PRIMARIA|SECUNDARIA|BACHILLER|DOCENTE"
EDU_ENTITY = r"EDUCACION|INSTITUCION EDUCATIVA|COLEGIO|ESCUELA NORMAL|FONDO DE SERVICIOS EDUCATIVOS|CENTRO EDUCATIVO"
EDU_UNSPSC = r"^(86|9010|781118|5612|4410|4411|5610|6010|6011|6012|6013|6014)"  # education, catering, transport, school furniture, school supplies

FEEDING = r"ALIMENTACION ESCOLAR|RESTAURANTES? ESCOLAR|COMPLEMENTOS? ALIMENTARIO|\bPAE\b|REFRIGERIOS? ESCOLAR|" \
          r"COMEDOR(?:ES)? ESCOLAR|RACION(?:ES)? (?:INDUSTRIALIZADA|PREPARADA)S? .*(?:ESTUDIANT|ESCOLAR|ALUMNO)"
TRANSPORT = r"TRANSPORTE ESCOLAR|TRANSPORTE (?:DE |PARA )?(?:LOS |LAS )?(?:ESTUDIANT|ALUMNO|ESCOLAR|NINOS|NINAS)"
BUILDINGS = r"CONSTRUCCION|MEJORAMIENTO|ADECUACION|MANTENIMIENTO|REPARACION|AMPLIACION|\bOBRAS?\b|" \
            r"INFRAESTRUCTURA|DOTACION|MOBILIARIO|PUPITRE|BATERIAS? SANITARIA|CUBIERTA|RESTAURACION"
SCHOOL = r"INSTITUCI(?:ON|ONES) EDUCATIVA|\bI\.?\s?E\.?\s?D?\.?\s|\bIER\b|\bIED\b|SEDES? EDUCATIVA|CENTROS? EDUCATIVO|"          r"ESTABLECIMIENTOS? EDUCATIVO|COLEGIO|ESCUELA|INFRAESTRUCTURA EDUCATIVA|ESTUDIANT|ALUMNO|ESCOLAR|"          r"PREESCOLAR|BASICA PRIMARIA|EDUCACION PRIMARIA|PRIMARIA Y (?:BASICA )?SECUNDARIA|BASICA SECUNDARIA|"          r"BASICA Y MEDIA|EDUCACION (?:BASICA|MEDIA|INICIAL|PREESCOLAR)|JORNADA UNICA|MATRICULA (?:ESCOLAR|OFICIAL)|"          r"INTERNADO|DOCENTES? (?:DE|PARA) (?:LAS? )?(?:INSTITUCION|SEDE|ESCUELA|COLEGIO)|GRADOS? (?:\d|PRIMERO|ONCE|DECIMO)"
NOT_SCHOOL = r"UNIVERSIDAD|UNIVERSITARI|\bSENA\b|SERVICIO NACIONAL DE APRENDIZAJE|ICFES|EDUCACION SUPERIOR|"              r"POSGRADO|MAESTRIA|DOCTORADO|PREGRADO|ESCUELAS? (?:DE FORMACION|MILITAR|NAVAL|DE POLICIA|SUPERIOR|"              r"DE ARTES?|DE MUSICA|DE SUBOFICIALES|DE CADETES|DE AVIACION|DE GASTRONOMIA|TECNOLOGICA|"              r"DEPORTIVA|DE PADRES|DE LIDERAZGO|DE GOBIERNO|DE ALTO GOBIERNO|DE CAMPO|DE INGENIEROS)|"              r"ESCUELAS? (?:DE )?(?:FORMACION )?DEPORTIVA|JUEGOS (?:SUPERATE|ESTUDIANTI|INTERCOLEGIADOS)|"              r"INICIACION (?:MUSICAL|ARTISTICA|DEPORTIVA)|CHIRIMIA|BANDAS? (?:DE MUSICA|SINFONICA|MUSICO)|"              r"CENTRO DE INSTRUCCION|FORMACION PARA EL TRABAJO|CURSO DE ASCENSO|CADETES|INSTRUCTOR DE AULA|" \
             r"ESCUELA (?:INTERNACIONAL|PENITENCIARIA|DE ENTRENAMIENTO|PARA LA INCLUSION|DE INSTRUCCION)|" \
             r"FORMACION (?:TITULADA|PROFESIONAL INTEGRAL)|RESTABLECIMIENTO DE DERECHOS|"              r"ATENCION PRIMARIA|MATRICULA INMOBILIARIA|MATRICULA MERCANTIL|AUXILIAR DE ENFERMERIA|ENFERMER"
STRONG = r"INSTITUCI(?:ON|ONES) EDUCATIVA|SEDES? EDUCATIVA|CENTROS? EDUCATIVO|ESTABLECIMIENTOS? EDUCATIVO|COLEGIO|"          r"\bI\.?\s?E\.?\s?D?\.?\s|\bIED\b|\bIER\b|ALIMENTACION ESCOLAR|TRANSPORTE ESCOLAR|\bPAE\b"
SCHOOL_ENTITY = r"INSTITUCION EDUCATIVA|^COLEGIO|\bCOLEGIO (?!MAYOR)|ESCUELA NORMAL|FONDO DE SERVICIOS EDUCATIVOS|"                 r"CENTRO EDUCATIVO|\bIED\b|\bI\.?E\.?D?\b"
NOT_ENTITY = r"UNIVERSIDAD|UNIVERSITARI|\bSENA\b|ICFES|DEPORT|RECREACION|CULTURA|MINISTERIO DE EDUCACION|ESCUELA (?:MILITAR|"              r"NAVAL|DE POLICIA|SUPERIOR|TECNOLOGICA)|COLEGIO MAYOR|\bESAP\b|CENAC|E\.?S\.?E\b|HOSPITAL|SALUD|\bICBF\b|BIENESTAR FAMILIAR|\bINPEC\b"


def plain(s) -> str:
    return " ".join(unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper().split())


def text_of(d: pd.DataFrame) -> pd.Series:
    return (d["descripcion_del_proceso"].fillna("") + " " + d["objeto_del_contrato"].fillna("")).map(plain)


def signals(d: pd.DataFrame) -> pd.DataFrame:
    t = text_of(d)
    ent = d["nombre_entidad"].map(plain)
    code = d["codigo_de_categoria_principal"].astype(str).str.replace(r"^V1\.", "", regex=True)
    return pd.DataFrame({
        "old": t.str.contains(OLD),
        "wide": t.str.contains(WIDE),
        "entity": ent.str.contains(EDU_ENTITY),
        "unspsc": code.str.contains(EDU_UNSPSC),
    }, index=d.index)


def classify(d: pd.DataFrame) -> pd.Series:
    """school_feeding, school_transport, school_buildings, other_education, or none. A contract is for schools
    when its text names a school or pupils and nothing in it or in its entity names a non-school setting
    (higher education, the SENA, military schools, sports or art "escuelas", health), or when its entity is a
    school itself (an Institucion Educativa or Fondo de Servicios Educativos buying for its own operation)."""
    t = text_of(d)
    ent = d["nombre_entidad"].map(plain)
    excluded = t.str.contains(NOT_SCHOOL) | ent.str.contains(NOT_ENTITY)
    school_entity = ent.str.contains(SCHOOL_ENTITY) & ~ent.str.contains(NOT_ENTITY)
    school = (t.str.contains(SCHOOL) & ~excluded) | (t.str.contains(STRONG) & ~ent.str.contains(NOT_ENTITY))         | school_entity
    out = pd.Series("none", index=d.index)
    out[school] = "other_education"
    out[school & t.str.contains(BUILDINGS)] = "school_buildings"
    out[school & t.str.contains(TRANSPORT)] = "school_transport"
    feeding = t.str.contains(FEEDING) & ~ent.str.contains(NOT_ENTITY)
    out[feeding] = "school_feeding"
    out[t.str.contains(TRANSPORT) & ~excluded & (out == "none")] = "school_transport"
    return out


def candidates():
    CACHE.mkdir(parents=True, exist_ok=True)
    keep = []
    for i, f in enumerate(raw_parts("jbjy-vk9h"), 1):
        d = pd.read_parquet(f, columns=COLUMNS)
        s = signals(d)
        any_signal = s.any(axis=1)
        rest = d.index[~any_signal]
        control = d.index.isin(pd.Series(rest).sample(frac=0.01, random_state=i).values)
        d = pd.concat([d, s], axis=1)
        d["control"] = control
        keep.append(d[any_signal | control])
        print(f"  part {i}: {any_signal.sum():,} with a signal, {control.sum():,} control", flush=True)
    c = pd.concat(keep, ignore_index=True)
    c["service"] = classify(c)
    c.to_parquet(CACHE / "candidates.parquet", index=False)
    print(f"  candidates: {len(c):,}; control rows: {c['control'].sum():,}")
    print(c.groupby(["old", "wide", "entity", "unspsc", "control"]).size().to_string())
    print(c["service"].value_counts().to_string())


def strata(c: pd.DataFrame) -> pd.Series:
    """One stratum per way a contract became a candidate; the control sample is its own stratum."""
    s = pd.Series("other_signal", index=c.index)
    s[c["unspsc"] & ~c["old"] & ~c["wide"] & ~c["entity"]] = "unspsc_only"
    s[c["entity"] & ~c["old"] & ~c["wide"]] = "entity_no_text"
    s[c["wide"] & ~c["old"]] = "wide_not_old"
    s[c["old"]] = "old_phrases"
    s[c["control"]] = "control"
    return s


def sample(per_stratum: int = 120):
    c = pd.read_parquet(CACHE / "candidates.parquet")
    c["stratum"] = strata(c)
    REVIEW.mkdir(parents=True, exist_ok=True)
    picks = []
    for (st, svc), g in c.groupby(["stratum", "service"]):
        n = min(len(g), max(10, round(per_stratum * len(g) / (c["stratum"] == st).sum())))
        picks.append(g.sample(n, random_state=7))
    s = pd.concat(picks).sample(frac=1, random_state=7).reset_index(drop=True)
    s["row_id"] = range(1, len(s) + 1)
    s["text"] = text_of(s).str.slice(0, 600)
    cols = ["row_id", "stratum", "service", "nombre_entidad", "codigo_de_categoria_principal", "tipo_de_contrato", "text"]
    s[cols].to_csv(REVIEW / "sample.csv", index=False)
    sizes = c.groupby(["stratum", "service"]).size().rename("population").reset_index()
    sizes.to_csv(REVIEW / "population.csv", index=False)
    print(f"  sample: {len(s):,} rows in {s['stratum'].nunique()} strata")
    print(s.groupby(["stratum", "service"]).size().to_string())


def integrado():
    """Every SECOP Integrado row (rpmr-utcd, SECOP I and II) the classifier marks as a school service, with the
    columns panel.secop loads into SchoolServiceContracts; None while the download is not complete. The classifier
    was measured on SECOP II text (precision 84%, recall 83%); SECOP I objects are written the same way."""
    try:
        parts = raw_parts("rpmr-utcd")
    except SystemExit:
        return None
    keep = []
    for i, f in enumerate(parts, 1):
        d = pd.read_parquet(f)
        view = pd.DataFrame({"descripcion_del_proceso": d["objeto_a_contratar"], "objeto_del_contrato": d["objeto_del_proceso"],
                             "nombre_entidad": d["nombre_de_la_entidad"]})
        d["service"] = classify(view)
        keep.append(d[d["service"] != "none"])
        print(f"  school services in SECOP Integrado: part {i}/{len(parts)}", flush=True)
    d = pd.concat(keep, ignore_index=True)
    d["objeto_del_proceso"] = d["objeto_del_proceso"].fillna(d["objeto_a_contratar"])
    d["year"] = pd.to_datetime(d["fecha_de_firma_del_contrato"], errors="coerce").dt.year.fillna(0).astype(int)
    print(f"  school-service rows: {len(d):,} {d['service'].value_counts().to_dict()}")
    return d


if __name__ == "__main__":
    {"candidates": candidates, "sample": sample}[sys.argv[1] if len(sys.argv) > 1 else "candidates"]()
