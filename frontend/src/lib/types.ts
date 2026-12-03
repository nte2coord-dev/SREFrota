// Hand-written mirrors of backend/models/fleet.py — keep in sync.
export interface Diretoria { id: string; nome: string }
export interface DiretoriaIn { nome: string }

export interface VehicleIn { placa: string; modelo: string; vagas: number; ativo: boolean }
export interface Vehicle extends VehicleIn { id: string }

export interface DriverIn { nome: string; telefone: string; email: string; cnh: string; ativo: boolean }
export interface Driver extends DriverIn { id: string }

export interface DriverTrip {
  id: string;
  protocolo: string;
  status: TripStatus;
  tipo: Tipo;
  data_servico: string;
  data_saida: string;
  hora_saida: string;
  hora_retorno: string;
  roteiro: Roteiro;
  motorista_aguarda: boolean;
  solicitante_nome: string;
  solicitante_celular: string;
  diretoria: string;
  setor: string;
  objetivo: string;
  destinos: Destino[];
  passageiros: number;
  vehicle: Vehicle | null;
}

export type TripStatus = "pendente" | "deferida" | "indeferida" | "concluida" | "cancelada";
export type DirectTripStatus = Extract<TripStatus, "concluida" | "cancelada">;
export type CaronaStatus = "pendente" | "deferida" | "indeferida" | "cancelada";
export type Tipo = "Emergencial" | "Rotina";
export type Roteiro = "Ida e volta" | "Somente ida" | "Somente volta";

export interface Destino { municipio: string; local: string; endereco: string; email: string | null }
export interface ServidorAcompanhante { nome: string; celular: string; email: string; setor: string }

export interface TripIn {
  solicitante_nome: string;
  solicitante_email: string;
  solicitante_celular: string;
  setor: string;
  ramal: string;
  diretoria: string;
  tipo: Tipo;
  data_servico: string;
  data_saida: string;
  hora_saida: string;
  hora_retorno: string;
  roteiro: Roteiro;
  motorista_aguarda: boolean;
  motorista_necessario: boolean;
  condutor_nome: string;
  servidor_local_embarque: string;
  passageiros: number;
  servidores: ServidorAcompanhante[];
  observacoes?: string;
  destinos: Destino[];
  objetivo: string;
}

export interface Trip extends TripIn {
  id: string;
  protocolo: string;
  status: TripStatus;
  vehicle_id: string | null;
  driver_id: string | null;
  admin_obs: string;
  alerta_enviado: boolean;
  created_at: string;
  decided_at: string | null;
}

export interface CaronaBrief {
  id: string;
  protocolo: string;
  nome: string;
  celular: string;
  email: string;
  diretoria: string;
  setor: string;
  motivo: string;
  status: string;
}

export interface TripAdmin extends Trip {
  vehicle: Vehicle | null;
  driver: Driver | null;
  vagas_disponiveis: number | null;
  caronas_pendentes: number;
  caronas: CaronaBrief[];
}

export interface TripDecision {
  acao: "deferir" | "indeferir";
  vehicle_id?: string | null;
  driver_id?: string | null;
  obs: string;
}

export interface TripDetailsUpdate {
  data_saida: string;
  hora_saida: string;
  hora_retorno: string;
  motorista_aguarda: boolean;
  admin_obs: string;
}

export interface CaronaIn { trip_id: string; nome: string; celular: string; email: string; diretoria: string; setor: string; motivo: string }
export interface Carona extends CaronaIn {
  id: string;
  protocolo: string;
  status: CaronaStatus;
  admin_obs: string;
  created_at: string;
  decided_at: string | null;
}
export interface CaronaAdmin extends Carona {
  trip_protocolo: string;
  trip_status: string;
  trip_data_saida: string;
  trip_destino: string;
  vagas_disponiveis: number;
}
export interface CaronaDecision { acao: "deferir" | "indeferir"; obs: string }

export interface RideOffer {
  trip_id: string;
  protocolo: string;
  status: TripStatus;
  solicitante_nome: string;
  diretoria: string;
  data_saida: string;
  hora_saida: string;
  hora_retorno: string;
  roteiro: string;
  objetivo: string;
  destinos: Destino[];
  veiculo: string | null;
  vagas_totais: number | null;
  vagas_ocupadas: number | null;
  vagas_disponiveis: number | null;
}

export interface TrackTrip {
  protocolo: string;
  solicitante_nome: string;
  tipo: string;
  data_saida: string;
  hora_saida: string;
  hora_retorno: string;
  destinos: Destino[];
  status: TripStatus;
  admin_obs: string;
  veiculo: string | null;
  motorista: string | null;
  created_at: string;
  cancelavel_ate: string;
  pode_cancelar: boolean;
  guia_nte: boolean;
}
export interface TrackCarona {
  protocolo: string;
  nome: string;
  status: CaronaStatus;
  admin_obs: string;
  trip_protocolo: string;
  data_saida: string;
  hora_saida: string;
  destino: string;
  created_at: string;
  cancelavel_ate: string | null;
  pode_cancelar: boolean;
}
export interface TrackResult { trips: TrackTrip[]; caronas: TrackCarona[] }

export interface CancelIn { protocolo: string; email: string }
export interface CancelResult { protocolo: string; tipo: "viagem" | "carona"; status: string }

export interface GuideCarona { nome: string; diretoria: string; celular: string; email: string; protocolo: string }
export interface DriverGuide {
  trip: Trip;
  vehicle: Vehicle | null;
  driver: Driver | null;
  caronas: GuideCarona[];
  emitido_em: string;
}

export interface Escola {
  codigo_municipio: string;
  codigo: string;
  nome: string;
  municipio: string;
  endereco: string;
  numero: string;
  bairro: string;
  cep: string;
  telefone: string;
  email: string;
}

export interface Me { admin: boolean }
