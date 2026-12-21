"""Les données de la formation : fiches d'ateliers, parcours, référentiel. Aucune n'est écrite dans le code."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit(f"Il faut Python 3.11 ou plus (ici : {sys.version.split()[0]}). Sur Mac : brew install python")
import tomllib  # noqa: E402

RACINE = Path(__file__).resolve().parents[1]
ATELIERS = RACINE / "ateliers"
BRIQUES = RACINE / "briques"
TRAVAIL = Path(os.environ.get("FORMATION_TRAVAIL", RACINE / "travail"))  # la variable sert aux tests


def lire_toml(chemin: Path) -> dict:
    with chemin.open("rb") as f:
        return tomllib.load(f)


@dataclass(frozen=True)
class Atelier:
    identifiant: str
    dossier: Path

    @cached_property
    def fiche(self) -> dict:
        return lire_toml(self.dossier / "atelier.toml")

    @cached_property
    def github(self) -> dict:
        return lire_toml(self.dossier / "github.toml")

    @property
    def titre(self) -> str:
        return self.fiche["titre"]

    @property
    def travail(self) -> Path:
        return TRAVAIL / self.identifiant

    @property
    def readme(self) -> str:
        return f"ateliers/{self.identifiant}/README.md"


def ateliers() -> dict[str, Atelier]:
    """Les ateliers présents sur le disque, dans l'ordre alphabétique (l'ordre de jeu vit dans parcours.toml)."""
    return {
        d.name: Atelier(d.name, d)
        for d in sorted(ATELIERS.iterdir())
        if d.is_dir() and not d.name.startswith("_") and (d / "atelier.toml").exists()
    }


def atelier(identifiant: str) -> Atelier:
    connus = ateliers()
    if identifiant not in connus:
        sys.exit(f"Atelier inconnu : {identifiant or '(vide)'}. Choix : {', '.join(connus)}.")
    return connus[identifiant]


def parcours() -> dict[str, dict]:
    return lire_toml(RACINE / "parcours.toml")["parcours"]


def prevus() -> dict[str, str]:
    """Les ateliers annoncés mais pas encore écrits."""
    return lire_toml(RACINE / "parcours.toml").get("prevus", {})
