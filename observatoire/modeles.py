"""Modèles Pydantic : ce qu'est une donnée « valide » pour l'observatoire."""
from datetime import date

from pydantic import BaseModel, Field, field_validator


class Livre(BaseModel):
    id: int
    titre: str = Field(min_length=1)
    auteur: str = Field(min_length=1)
    categorie: str = Field(min_length=1)
    isbn: str
    prix: int = Field(gt=0)                 # en FCFA
    note: int = Field(ge=0, le=5)
    en_stock: bool
    disponibilite: str | None = None
    parution: date | None = None
    url: str
    jeton: str = Field(min_length=1)
    collecte_le: date

    @field_validator("isbn")
    @classmethod
    def isbn_13_format(cls, v: str) -> str:
        """Format seulement : 13 chiffres commençant par 978 ou 979.
        La clé de contrôle n'est PAS exigée : sur ce site, 3 ISBN sur 4 ont une
        clé fausse (données générées). On la signale avec isbn_cle_ok."""
        chiffres = v.replace("-", "").strip()
        if len(chiffres) != 13 or not chiffres.isdigit() or chiffres[:3] not in ("978", "979"):
            raise ValueError("ISBN-13 attendu (13 chiffres, préfixe 978 ou 979)")
        return chiffres

    @property
    def isbn_cle_ok(self) -> bool:
        somme = sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(self.isbn[:12]))
        return (10 - somme % 10) % 10 == int(self.isbn[12])

def normaliser_isbn(v: str) -> str:
    chiffres = v.replace("-", "").replace(" ", "").strip()
    if len(chiffres) != 13 or not chiffres.isdigit() or chiffres[:3] not in ("978", "979"):
        raise ValueError("ISBN-13 attendu (13 chiffres, préfixe 978 ou 979)")
    return chiffres


class LigneFacture(BaseModel):
    """Une ligne de facture PDF. On garde le total imprimé (et non recalculé)
    pour pouvoir détecter les erreurs de calcul en mission 4."""
    rang: int = Field(ge=1)
    isbn: str
    titre: str = Field(min_length=1)
    quantite: int = Field(gt=0)
    prix_unitaire: int = Field(gt=0)        # FCFA
    total: int = Field(ge=0)                # FCFA, tel qu'imprimé

    @field_validator("isbn")
    @classmethod
    def isbn_format(cls, v: str) -> str:
        return normaliser_isbn(v)


class Facture(BaseModel):
    numero: str = Field(min_length=1)
    date: date
    total_liste: int | None = None          # total affiché dans la liste /compte
    total_affiche: int                      # « Total TTC » imprimé sur le PDF
    lignes: list[LigneFacture] = Field(min_length=1)
    jeton: str = Field(min_length=1)
    collecte_le: date


class Composant(BaseModel):
    produit: str = Field(min_length=1)      # identifiant technique (nginx, php...)
    libelle: str
    version: str = Field(min_length=1)
    serveur: str
    exposition: str
    collecte_le: date
