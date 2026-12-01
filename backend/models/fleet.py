import re
import uuid
from datetime import datetime, timezone
from typing import List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

_EMAIL_RX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _id() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------- Cadastros ----------
class DiretoriaIn(BaseModel):
    nome: str = Field(min_length=1)


class Diretoria(DiretoriaIn):
    id: str = Field(default_factory=_id)


class VehicleIn(BaseModel):
    placa: str = Field(min_length=1)
    modelo: str = Field(min_length=1)
    vagas: int = Field(ge=1, le=5, description="Assentos totais, incluindo o motorista; a frota tem no máximo 5")
    ativo: bool = True


class Vehicle(VehicleIn):
    id: str = Field(default_factory=_id)


class DriverIn(BaseModel):
    nome: str = Field(min_length=1)
    telefone: str = ""
    email: str = ""
    cnh: str = ""
    ativo: bool = True

    @field_validator("email")
    @classmethod
    def valid_email(cls, v: str) -> str:
        v = (v or "").strip()
        if v and not _EMAIL_RX.match(v):
            raise ValueError("e-mail inválido")
        return v


class Driver(DriverIn):
    id: str = Field(default_factory=_id)


# ---------- Solicitações ----------
TripStatus = Literal["pendente", "deferida", "indeferida", "concluida", "cancelada"]


class Destino(BaseModel):
    municipio: str = Field(min_length=1)
    local: str = Field(min_length=1)
    endereco: str = Field(min_length=1)
    email: Optional[EmailStr] = None

    @field_validator("email", mode="before")
    @classmethod
    def empty_email_is_none(cls, value):
        return value.strip() or None if isinstance(value, str) else value


class ServidorAcompanhante(BaseModel):
    nome: str = Field(min_length=1)
    celular: str = Field(min_length=8)
    email: EmailStr
    setor: str = Field(min_length=1)

    @field_validator("nome", "setor")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("campo obrigatório")
        return value


class TripIn(BaseModel):
    solicitante_nome: str = Field(min_length=1)
    solicitante_email: EmailStr
    solicitante_celular: str = ""
    setor: str = ""
    ramal: str = ""
    diretoria: str = Field(min_length=1)
    tipo: Literal["Emergencial", "Rotina"]
    data_servico: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    data_saida: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    hora_saida: str = Field(pattern=r"^\d{2}:\d{2}$")
    hora_retorno: str = Field(pattern=r"^\d{2}:\d{2}$")
    roteiro: Literal["Ida e volta", "Somente ida", "Somente volta"]
    motorista_aguarda: bool
    motorista_necessario: bool = True
    condutor_nome: str = Field(default="", max_length=150)
    servidor_local_embarque: str = Field(default="", max_length=500)
    passageiros: int = Field(default=1, ge=1, le=60)
    servidores: List[ServidorAcompanhante] = Field(default_factory=list)
    observacoes: str = Field(default="", max_length=1000)
    destinos: List[Destino] = Field(min_length=1, max_length=10)
    objetivo: str = Field(min_length=1)

    @field_validator("solicitante_nome", "diretoria", "objetivo")
    @classmethod
    def strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("campo obrigatório")
        return v

    @field_validator("condutor_nome", "servidor_local_embarque")
    @classmethod
    def strip_optional_trip_text(cls, value: str) -> str:
        return value.strip()


class TripCreate(TripIn):
    """Corpo do formulário público — celular e setor obrigatórios em novas solicitações."""
    solicitante_celular: str = Field(min_length=8)
    setor: str = Field(min_length=1)
    passageiros: int = Field(default=1, ge=1, le=4)

    @model_validator(mode="after")
    def validate_accompanying_servers(self):
        expected = self.passageiros - 1
        if len(self.servidores) != expected:
            raise ValueError(f"Informe os dados dos {expected} servidor(es) acompanhante(s)")
        if not self.motorista_necessario and not self.condutor_nome:
            raise ValueError("Informe o nome completo do condutor credenciado")
        return self


class Trip(TripIn):
    id: str = Field(default_factory=_id)
    protocolo: str
    status: TripStatus = "pendente"
    vehicle_id: Optional[str] = None
    driver_id: Optional[str] = None
    admin_obs: str = ""
    alerta_enviado: bool = False
    created_at: datetime = Field(default_factory=_now)
    decided_at: Optional[datetime] = None


class CaronaBrief(BaseModel):
    id: str
    protocolo: str
    nome: str
    celular: str = ""
    email: str
    diretoria: str = ""
    setor: str = ""
    motivo: str = ""
    status: str


class TripAdmin(Trip):
    vehicle: Optional[Vehicle] = None
    driver: Optional[Driver] = None
    vagas_disponiveis: Optional[int] = None
    caronas_pendentes: int = 0
    caronas: List[CaronaBrief] = []


class TripDecision(BaseModel):
    acao: Literal["deferir", "indeferir"]
    vehicle_id: Optional[str] = None
    driver_id: Optional[str] = None
    obs: str = ""


class TripDetailsUpdate(BaseModel):
    data_saida: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    hora_saida: str = Field(pattern=r"^\d{2}:\d{2}$")
    hora_retorno: str = Field(pattern=r"^\d{2}:\d{2}$")
    motorista_aguarda: bool
    admin_obs: str = ""


class TripStatusUpdate(BaseModel):
    status: Literal["concluida", "cancelada", "deferida"]


# ---------- Caronas ----------
CaronaStatus = Literal["pendente", "deferida", "indeferida", "cancelada"]


class CaronaIn(BaseModel):
    trip_id: str
    nome: str = Field(min_length=2)
    celular: str = Field(min_length=8)
    email: EmailStr
    diretoria: str = ""
    setor: str = ""
    motivo: str = Field(default="", max_length=500)


class Carona(CaronaIn):
    celular: str = ""
    id: str = Field(default_factory=_id)
    protocolo: str
    status: CaronaStatus = "pendente"
    admin_obs: str = ""
    created_at: datetime = Field(default_factory=_now)
    decided_at: Optional[datetime] = None


class CaronaAdmin(Carona):
    trip_protocolo: str = ""
    trip_status: str = ""
    trip_data_saida: str = ""
    trip_destino: str = ""
    vagas_disponiveis: int = 0


class CaronaDecision(BaseModel):
    acao: Literal["deferir", "indeferir"]
    obs: str = ""


# ---------- Público ----------
class RideOffer(BaseModel):
    """Viagem pendente ou deferida aberta a caronas — sem e-mail/telefone do solicitante."""
    trip_id: str
    protocolo: str
    status: TripStatus
    solicitante_nome: str
    diretoria: str
    data_saida: str
    hora_saida: str
    hora_retorno: str
    roteiro: str
    objetivo: str
    destinos: List[Destino]
    veiculo: Optional[str] = None
    vagas_totais: Optional[int] = None
    vagas_ocupadas: Optional[int] = None
    vagas_disponiveis: Optional[int] = None


class TrackTrip(BaseModel):
    protocolo: str
    solicitante_nome: str
    tipo: str
    data_saida: str
    hora_saida: str
    hora_retorno: str
    destinos: List[Destino]
    status: TripStatus
    admin_obs: str
    veiculo: Optional[str] = None
    motorista: Optional[str] = None
    created_at: datetime
    cancelavel_ate: datetime
    pode_cancelar: bool
    guia_nte: bool = False


class TrackCarona(BaseModel):
    protocolo: str
    nome: str
    status: CaronaStatus
    admin_obs: str
    trip_protocolo: str
    data_saida: str
    hora_saida: str
    destino: str
    created_at: datetime
    cancelavel_ate: Optional[datetime] = None
    pode_cancelar: bool = False


class TrackResult(BaseModel):
    trips: List[TrackTrip]
    caronas: List[TrackCarona]


class CancelIn(BaseModel):
    protocolo: str = Field(min_length=3)
    email: EmailStr


class CancelResult(BaseModel):
    protocolo: str
    tipo: Literal["viagem", "carona"]
    status: str


class GuideCarona(BaseModel):
    nome: str
    diretoria: str = ""
    celular: str = ""
    email: str = ""
    protocolo: str


class DriverGuide(BaseModel):
    trip: Trip
    vehicle: Optional[Vehicle] = None
    driver: Optional[Driver] = None
    caronas: List[GuideCarona]
    emitido_em: datetime


class Escola(BaseModel):
    codigo_municipio: str = ""
    codigo: str
    nome: str
    municipio: str
    endereco: str
    numero: str = ""
    bairro: str = ""
    cep: str = ""
    telefone: str = ""
    email: str = ""


class LoginIn(BaseModel):
    password: str


class Me(BaseModel):
    admin: bool


class CronAck(BaseModel):
    ok: bool
    duplicate: bool = False
